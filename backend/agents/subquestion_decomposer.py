"""Agent 7: Recursive Sub-Question Decomposer (MECE Lenses + Question/Conclusion Clarity + Human-Stop Assessment)."""

from __future__ import annotations

from typing import Any

from backend.agents.hybrid_retriever import HybridRetriever
from backend.agents.llm_router import LLMRouter
from backend.db.repository import SrosRepository

DECOMPOSITION_LENSES: dict[str, dict[str, str]] = {
    "auto": {
        "label": "AI 自动选最优 MECE 维度",
        "logic": "按「财务单位经济 × 一线落地阻力 × 红军证伪边界」三维度正交拆解，互不重叠且直指拍板关键。",
        "prompt_hint": "结合当前节点深度与已有子题，自动选择最切中决策要害的 MECE 维度（如因果前提、价值链瓶颈、财务毛利或尽调核验）。",
    },
    "causal": {
        "label": "因果假设树（拆成立前提）",
        "logic": "按「结论成立必须同时满足的 3 个必要前置条件」拆解，任一前提被击穿即推翻原判断。",
        "prompt_hint": "按因果假设树（Why-Tree）拆解：把当前判断拆成 2–3 个必须同时成立的前置假设子问题。",
    },
    "value_chain": {
        "label": "产业链 / 流程环节（找卡点）",
        "logic": "按「上游技术供给 → 中游验证/放大 → 下游客户采购交付」全流程环节拆解，精准定位价值卡点。",
        "prompt_hint": "按产业链与业务流程环节（Process-Tree）拆解：分别追问上游供给、中游验证放大与下游商业交付中的关键瓶颈。",
    },
    "economics": {
        "label": "财务与单位经济（毛利 / 定价）",
        "logic": "按「收入定价上限 × 真实毛利与交付成本 × 现金流回本周期」三笔财务硬账拆解。",
        "prompt_hint": "按财务与单位经济（Unit Economics）拆解：聚焦下游毛利率承受力、隐性定制/算力成本、以及净现金流回收期。",
    },
    "red_team": {
        "label": "红军证伪与止损边界",
        "logic": "按「隐含假设漏洞 × 竞争替代反例 × 可量化止损红线」拆解，专门对抗确认偏误。",
        "prompt_hint": "按红军反证视角拆解：专门追问什么条件下当前结论会完全失效、历史上有哪些失败反例、以及可观测止损信号是什么。",
    },
    "dd_checklist": {
        "label": "尽调可执行核验（定量拷问）",
        "logic": "把抽象判断压缩为「技术盲测指标 × 合同/财务审计口径 × 客户访谈核验」三道现场定量考题，拆完即可收口。",
        "prompt_hint": "按尽调现场可执行核验清单拆解：生成可直接拿去问创始人或查数据的定量核验问题，方便用户在此层级后收口停止下钻。",
    },
}


def _clean_stem(title: str, max_len: int = 16) -> str:
    s = (title or "").strip().rstrip("？?。！!")
    for prefix in ("为什么", "为何", "如何", "怎么", "是否", "哪些", "哪三道"):
        if s.startswith(prefix) and len(s) > len(prefix) + 6:
            s = s[len(prefix):]
            break
    return s[:max_len]


def _ensure_question_title(title: str) -> str:
    t = (title or "").strip()
    if not t:
        return "该子问题的核心待验证前提是什么？"
    if t.endswith(("？", "?")):
        return t[:-1] + "？"
    return f"{t}？"


class SubQuestionDecomposerAgent:
    def __init__(self, repo: SrosRepository, llm: LLMRouter | None = None):
        self.repo = repo
        self.llm = llm or LLMRouter()
        self.retriever = HybridRetriever(repo)

    def decompose(self, topic_id: str, lens: str = "auto", custom_hint: str = "") -> dict[str, Any]:
        """Generate 2-3 orthogonal MECE child sub-questions (Question + Conclusion + Rationale) for ANY node at depth L1..Ln."""
        lens_key = lens if lens in DECOMPOSITION_LENSES else "auto"
        lens_meta = DECOMPOSITION_LENSES[lens_key]
        hint_clean = (custom_hint or "").strip()

        with self.repo.connect() as con:
            self.repo._ensure_v41_columns(con)
            topic = con.execute("SELECT * FROM topics WHERE topic_id = ?", (topic_id,)).fetchone()
            if not topic:
                raise ValueError("未找到目标问题节点")
            track = con.execute("SELECT * FROM tracks WHERE track_id = ?", (topic["track_id"],)).fetchone()
            blocks = [dict(b) for b in con.execute("SELECT * FROM conclusion_blocks WHERE topic_id = ?", (topic_id,)).fetchall()]
            existing_children = [
                dict(c) for c in con.execute("SELECT code, title FROM topics WHERE parent_topic_id = ?", (topic_id,)).fetchall()
            ]

        depth = int(topic["depth"] or 1)
        anchors = self.retriever.retrieve_anchors(
            f"{topic['title']} {topic['short_verdict']} {hint_clean}",
            track_ids=[topic["track_id"]],
            top_k=4,
        )
        llm_res = self._try_deepseek(
            dict(topic), dict(track), blocks, existing_children, anchors["relations"][:6], depth, lens_key, hint_clean
        )
        if llm_res:
            return {
                "ok": True,
                "engine_mode": f"deepseek_live ({self.llm.last_model_used})",
                "parent_topic_id": topic_id,
                "next_depth": depth + 1,
                "lens": lens_key,
                "lens_label": lens_meta["label"],
                **llm_res,
            }

        stem = _clean_stem(topic["title"])
        candidates = self._build_local_candidates(stem, depth, lens_key, hint_clean)
        logic_desc = (
            f"按用户指定维度「{hint_clean}」结合「{lens_meta['label']}」拆解为 {len(candidates)} 个互不重叠的子问题。"
            if hint_clean
            else lens_meta["logic"]
        )
        return {
            "ok": True,
            "engine_mode": "local_mece_decomposer",
            "parent_topic_id": topic_id,
            "next_depth": depth + 1,
            "lens": lens_key,
            "lens_label": lens_meta["label"],
            "decomposition_logic": logic_desc,
            "recommend_stop": depth >= 3 or lens_key == "dd_checklist",
            "stop_advice": (
                f"当前已下钻至第 L{depth} 层（或已进入尽调核验粒度），若以下子题已可直接拿去拍板/访谈，采纳后即可点击「⏹ 在此停止下钻」收口。"
                if (depth >= 3 or lens_key == "dd_checklist")
                else f"当前处于第 L{depth} 层，已按「{lens_meta['label']}」生成 3 个明确带问号的子问题与对应初步结论，可按需单个或全部采纳。"
            ),
            "candidates": candidates,
        }

    def _build_local_candidates(self, stem: str, depth: int, lens_key: str, custom_hint: str) -> list[dict[str, str]]:
        nxt = depth + 1
        hint_tag = f"（{custom_hint[:10]}）" if custom_hint else ""
        if lens_key == "causal":
            return [
                {
                    "title": f"「{stem}」成立的核心技术/物理前置前提是否已获独立复测？",
                    "split_dimension": f"L{nxt} · 因果前提 1（技术真伪）{hint_tag}",
                    "short_verdict": "需拿到第三方盲测或产线实测数据，剔除单方演示与同分布刷榜水分",
                    "headline": f"检验「{stem}」是否真正成立，第一步必须核实其底层技术前提在真实工况下可复现。",
                    "summary": "许多战略误判源于把实验室理想条件或单点 Demo 效果直接当成普适前提。",
                    "counter_headline": "若核心指标无法脱离定制环境复现，后续商业放大假设将整体塌陷",
                    "counter_summary": "必须区分“特定样本可跑通”与“跨场景稳定泛化”两道完全不同的技术门槛。",
                },
                {
                    "title": f"即便技术过关，「{stem}」的客户付费意愿与切换经济性成立吗？",
                    "split_dimension": f"L{nxt} · 因果前提 2（客户经济）{hint_tag}",
                    "short_verdict": "只有当新方案带来硬性降本、法规合规或无法回避的性能提升时，客户才愿承担切换风险",
                    "headline": "技术先进不自动等于客户买单，必须验证真实 ROI 与预算归口。",
                    "summary": "核算客户切换现有方案的隐性停线成本、验证周期与内部审批阻力。",
                    "counter_headline": "若改进幅度不足以覆盖切换与合规风险，项目将长期停留在免费 PoC",
                    "counter_summary": "需重点观察客户是否愿意为首期试点支付真实商业合同金额。",
                },
                {
                    "title": f"「{stem}」形成后的超额利润，能留在本方手里而不被上下游吞噬吗？",
                    "split_dimension": f"L{nxt} · 因果前提 3（价值留存）{hint_tag}",
                    "short_verdict": "只有卡住高频入口、私有闭环数据或交付认证权，才能防住开源与巨头挤压",
                    "headline": "创造价值不等于捕获价值，必须提前锁定长期不可替代的互补资产。",
                    "summary": "排查上游模型/原料降价与下游强势甲方压价双向挤压毛利的可能。",
                    "counter_headline": "缺乏独占性资产时，先发投入极易沦为替行业做免费市场教育",
                    "counter_summary": "必须在合同条款与产品架构中提前设计留存壁垒。",
                },
            ]
        if lens_key == "value_chain":
            return [
                {
                    "title": f"在「{stem}」的上游供给环节，核心算法/原料是否已被开源或商品化拉平？",
                    "split_dimension": f"L{nxt} · 流程上游（供给壁垒）{hint_tag}",
                    "short_verdict": "剥离已被开源拉平的浅层环节，聚焦仍具极高技术或供应链门槛的稀缺底座",
                    "headline": "上游环节价值分化剧烈：通用能力快速通缩，硬核卡脖子能力维持高溢价。",
                    "summary": "逐项盘点上游技术栈与核心器件的国产/开源替代进度，识别真实议价点。",
                    "counter_headline": "在已被开源拉平的上游环节重金投入，极易遭遇估值与毛利双杀",
                    "counter_summary": "应把有限资源优先配置在瓶颈最紧、替代最难的环节。",
                },
                {
                    "title": f"在「{stem}」的中游验证与放大环节，最大的良率或周期卡点在哪里？",
                    "split_dimension": f"L{nxt} · 流程中游（验证放大）{hint_tag}",
                    "short_verdict": "绝大多数项目死在从克级/试点到规模放大的工程与认证死亡之谷",
                    "headline": "中游工程化与标准认证往往决定了 80% 的真实成本与落地节奏。",
                    "summary": "拆解从原型、中试、可靠性测试到客户准入每一关的耗时与淘汰率。",
                    "counter_headline": "忽略中游放大约束只追逐上游提速，只会更快速地产出无法量产的样本",
                    "counter_summary": "需提前核查是否具备中试通道或短验证切口。",
                },
                {
                    "title": f"在「{stem}」的下游客户交付环节，谁是真正拍板买单人？如何签下首单？",
                    "split_dimension": f"L{nxt} · 流程下游（采购交付）{hint_tag}",
                    "short_verdict": "研发部门试用兴趣不等于生产/业务部门正式采购，必须打通合规与交付闭环",
                    "headline": "下游渠道与既有工作流嵌入度，直接决定了规模化复购速度。",
                    "summary": "明确采购决策链、信息安全/本地部署红线以及售后运维成本。",
                    "counter_headline": "若高度依赖单一标杆大客户定制，容易沦为低毛利项目外包",
                    "counter_summary": "需在首客突破与产品标准化之间设定明确营收集中度红线。",
                },
            ]
        if lens_key == "red_team":
            return [
                {
                    "title": f"如果「{stem}」最核心的乐观假设被击穿，最可能死在哪一步？",
                    "split_dimension": f"L{nxt} · 红军反证（致命失效点）{hint_tag}",
                    "short_verdict": "最致命的风险往往不是技术做不出来，而是验证周期超预期耗干现金流或客户拒绝切换",
                    "headline": "采用事前验尸（Pre-mortem）法，假设 24 个月后项目失败并倒推主因。",
                    "summary": "重点排查单点依赖、认证不可压缩、以及重资产折旧锁死现金流三类常见死因。",
                    "counter_headline": "若团队对失败情景缺乏预案，一旦遇到周期波动将完全失去纠错空间",
                    "counter_summary": "必须把最坏情景对应的现金流安全垫写进立项门槛。",
                },
                {
                    "title": f"在「{stem}」历史上，有哪些高估值标杆最终失败或证伪？共性教训是什么？",
                    "split_dimension": f"L{nxt} · 反例对照（防幸存者偏误）{hint_tag}",
                    "short_verdict": "把失败样本计入分母后，能迅速筛掉“重叙事、轻现金流与轻产线兼容”的伪命题",
                    "headline": "对比同类赛道成功与失败双样本，剥离融资光环看真实业务成色。",
                    "summary": "梳理历史反例（如重资产烧钱、外挂软件高流失、或大客户数据封锁导致无飞轮）。",
                    "counter_headline": "只看头部幸存者极易误判胜率与合理估值倍数",
                    "counter_summary": "每一项乐观判断旁边都必须配一条同构反例对照。",
                },
                {
                    "title": f"针对「{stem}」，应该写死哪 2–3 条可量化止损或转向触发指标？",
                    "split_dimension": f"L{nxt} · 止损红线（退出纪律）{hint_tag}",
                    "short_verdict": "提前约定 6–12 个月硬性观察指标（真实付费、复测误差、扣非现金流），未达标即果断转向",
                    "headline": "没有可观测止损条件的战略判断，本质上只是不可证伪的信念。",
                    "summary": "将抽象担忧转化为具体数字、时间节点与责任人，避免沉没成本偏误。",
                    "counter_headline": "若指标设定过于宽泛或依赖企业自报口径，止损闸门将形同虚设",
                    "counter_summary": "优先采用可第三方核验的客观财务与实测指标。",
                },
            ]
        if lens_key == "dd_checklist":
            return [
                {
                    "title": f"尽调「{stem}」时，哪 2 个盲测定量指标能直接验出技术真假？",
                    "split_dimension": f"L{nxt} · 尽调核验 1（盲测指标）{hint_tag}",
                    "short_verdict": "要求展示训练集外未知样本（OOD）误差与独立第三方复现率，拒绝只看内部精选 Demo",
                    "headline": "30 分钟现场技术尽调的核心是看盲测边界，而不是听架构故事。",
                    "summary": "提前准备好 2 道无法回避的定量技术拷问，直接区分真壁垒与浅层封装。",
                    "counter_headline": "回避盲测或只给单一提速倍数不给精度误差，直接触发红牌预警",
                    "counter_summary": "核验完毕即可作为可执行终点收口。",
                },
                {
                    "title": f"尽调「{stem}」的财务与合同时，必须穿透核查哪三项真实口径？",
                    "split_dimension": f"L{nxt} · 尽调核验 2（财务与合同）{hint_tag}",
                    "short_verdict": "① 扣掉硬件/算力转售后的纯软件毛利 ② 合同是否含脱敏数据再训练权 ③ 老客户次年真实续费率",
                    "headline": "穿透 TCV 总额与账面增速，直击单位经济与数据权属真相。",
                    "summary": "核查前五大客户合同条款、定制人天占比与应收账款账期，防止把项目外包按平台估值。",
                    "counter_headline": "若毛利过度依赖非经常性补贴或大客户一次性项目，估值需大幅折价",
                    "counter_summary": "此项核查完即可直接支撑投决/立项拍板。",
                },
                {
                    "title": f"访谈「{stem}」的一线客户与竞品时，哪 2 个问题最容易问出实话？",
                    "split_dimension": f"L{nxt} · 尽调核验 3（客户侧印证）{hint_tag}",
                    "short_verdict": "直接问「如果明天停用会耽误哪条产线/流程」以及「为什么选它而不内部自建」",
                    "headline": "客户侧交叉访谈是识别“伪刚需”与“真工作流粘性”的最快路径。",
                    "summary": "避开公关式好评，聚焦替换成本、实际使用频次与明年预算增减计划。",
                    "counter_headline": "只访谈创始团队推荐的友好样本极易得出失真结论",
                    "counter_summary": "必须包含至少 1–2 家未签约或已流失客户访谈。",
                },
            ]
        if lens_key == "economics":
            return [
                {
                    "title": f"「{stem}」的下游客户毛利率上限是多少？能支撑怎样的客单价与收费模式？",
                    "split_dimension": f"L{nxt} · 定价天花板（下游毛利）{hint_tag}",
                    "short_verdict": "收费模式必须服从下游真实净利率，绝不能把高毛利行业报价逻辑生搬到低净利制造",
                    "headline": "下游利润池厚度决定了上游工具与服务不可逾越的定价上限。",
                    "summary": "对比按席位订阅、按项目里程碑、按硬件整机与按销售分成四种账本的匹配度。",
                    "counter_headline": "错配收费模式会导致获客极慢或次年预算审查直接退订",
                    "counter_summary": "需测算客户单年可释放价值与收费占比（通常不宜超过客户净增收益的 20%）。",
                },
                {
                    "title": f"扣掉隐性定制、算力与硬件转售后，「{stem}」的可持续净毛利能守住多少？",
                    "split_dimension": f"L{nxt} · 真实成本与毛利底线{hint_tag}",
                    "short_verdict": "剥离一次性交付与算力/设备转售，核验规模化后的边际交付成本与毛利下限",
                    "headline": "识别“披着 SaaS 外衣的重人力定制”或“低毛利硬件集成”陷阱。",
                    "summary": "逐项拆解实施人天、推理算力开销、设备折旧与售后运维占营收比例。",
                    "counter_headline": "若定制占比过高，营收越增长反而越消耗现金流与组织带宽",
                    "counter_summary": "要求明确标准化产品占比提升路径与时间表。",
                },
                {
                    "title": f"「{stem}」从投入到净现金流打平需要多长 J 型曲线？资金安全垫够吗？",
                    "split_dimension": f"L{nxt} · 现金流回本周期{hint_tag}",
                    "short_verdict": "核验交付账期、认证周期与资本开支错配，避免在黎明前因现金流断裂出局",
                    "headline": "盈利能力之外，更要看回款节奏与 CapEx 回收期是否匹配融资周期。",
                    "summary": "测算最坏情况下验证延期 12 个月时的现金消耗速度与可切入的短平快造血业务。",
                    "counter_headline": "单押长周期重资产且无中期造血底盘的项目容错率极低",
                    "counter_summary": "需设立清晰的阶段性现金流里程碑。",
                },
            ]

        # Default "auto": balanced MECE 3-dimension split
        return [
            {
                "title": f"围绕「{stem}」，剥离定制与转售后真实可持续毛利底线是多少？",
                "split_dimension": f"L{nxt} · 财务与单位经济{hint_tag}",
                "short_verdict": "定价必须服从下游真实毛利率，剔除一次性项目与硬件转售后核验可持续净毛利",
                "headline": f"围绕「{stem}」，需先核实下游毛利率承受上限与真实付费预算来源。",
                "summary": "避免用高毛利行业（如创新药）的软件报价逻辑直接外推到低净利制造/工业场景。",
                "counter_headline": "警惕隐性定制交付与漫长验证周期吞噬毛利",
                "counter_summary": "若单客定制占比过高或复购率低，收入增长无法转化为平台级利润。",
            },
            {
                "title": f"「{stem}」在一线客户落地时，最大的采购阻力与数据保密红线是什么？",
                "split_dimension": f"L{nxt} · 组织与渠道落地{hint_tag}",
                "short_verdict": "决定落地速度的往往不是技术峰值，而是是否嵌入日常工作流及合同数据权属边界",
                "headline": "需区分“研发部门试用兴趣”与“业务/生产部门正式预算签单”两道完全不同的关口。",
                "summary": "识别一线采购决策人、本地化物理隔离要求与现有工作流替换成本。",
                "counter_headline": "强势甲方锁死数据回流可能阻断跨客户飞轮",
                "counter_summary": "如合同禁止脱敏负样本再训练，需重新评估该方向的长期壁垒。",
            },
            {
                "title": f"「{stem}」在什么条件下会彻底不成立？可提前观测的止损信号是什么？",
                "split_dimension": f"L{nxt} · 红军反证与止损线{hint_tag}",
                "short_verdict": "提前写死 12–18 个月可量化证伪指标与转向触发条件，避免沉没成本偏误",
                "headline": "设定可第三方核验的里程碑，未达标即自动触发止损或转向。",
                "summary": "用反事实对照（把失败样本计入分母、剥离行业周期红利）检验真实净增量。",
                "counter_headline": "若缺乏独立第三方数据对照，极易陷入幸存者偏误",
                "counter_summary": "必须把失败样本计入分母，才能做出经得起复盘的战略拍板。",
            },
        ]

    def _try_deepseek(
        self,
        topic: dict[str, Any],
        track: dict[str, Any],
        blocks: list[dict],
        existing_children: list[dict],
        rels: list[dict],
        depth: int,
        lens_key: str,
        custom_hint: str,
    ) -> dict[str, Any] | None:
        if not self.llm.configured:
            return None
        lens_meta = DECOMPOSITION_LENSES.get(lens_key, DECOMPOSITION_LENSES["auto"])
        blk_txt = "\n".join(f"- [{b['slot_label']}] {b['headline']}：{b['summary'][:120]}" for b in blocks[:4])
        rel_txt = "\n".join(f"- [{r['relation_type']}] {r['source_cn']} -> {r['target_cn']}: {r['explanation_cn'][:110]}" for r in rels)
        ex_txt = "、".join(c["title"] for c in existing_children) or "暂无"

        sys_p = (
            "你是 Strategic Research OS 的递归拆题智能体（MBB 级 MECE 问题树架构师）。\n"
            f"请按拆解视角【{lens_meta['label']}】（{lens_meta['prompt_hint']}）围绕给定研究问题，拆出 2–3 个**互不重叠、直指决策本质、大白话易懂**的下一层子问题（深度 L"
            f"{depth + 1}），并诚实评估当前层级是否已经足够细、建议人类停止下钻。\n"
            "【铁律 — 标题与结论必须绝对清晰】\n"
            "1. 每个候选的 title 必须是一个**明确具体的问句，且必须以中文问号「？」结尾**！严禁写“XX vs YY”“XX瓶颈”“XX分析”这类既不是问题也不是结论的名词短语！\n"
            "2. 每个候选的 short_verdict 必须是一句**直给判断的清晰结论/初步假设**（直接回答上面的 title 问题）。\n"
            "3. split_dimension 必须写清**拆解逻辑维度**（为什么从父问题拆出这一支，<=14字）。\n"
            "4. decomposition_logic 必须用 1 句话交代本次拆出这几个子问题的整体 MECE 逻辑。\n"
            "严格输出 JSON：\n"
            '{"decomposition_logic":"1句话交代整体MECE拆解逻辑","recommend_stop":bool,"stop_advice":"1-2句给决策者的直白建议",'
            '"candidates":[{"title":"<=30字明确问句且以？结尾","split_dimension":"<=14字拆解逻辑维度",'
            '"short_verdict":"<=44字直给判断的一句话结论","headline":"核心判断句","summary":"100-150字通俗论据",'
            '"counter_headline":"关键反面风险","counter_summary":"60-100字什么情况下会错"}]}'
        )
        usr_p = (
            f"所属大议题：{track['name']}（{track['question']}）\n"
            f"当前节点（第 L{depth} 层）：{topic['code']} {topic['title']}\n"
            f"当前一句话结论：{topic['short_verdict']}\n"
            f"用户选择的拆解视角：{lens_meta['label']}\n"
            f"用户补充的自定义拆解要求：{custom_hint or '无'}\n"
            f"已有下级子问题（请勿重复）：{ex_txt}\n\n"
            f"【当前节点论据】\n{blk_txt or '无'}\n\n"
            f"【相关底层证据链】\n{rel_txt or '无'}"
        )
        res = self.llm.chat_json(sys_p, usr_p, tier="heavy", temperature=0.3, max_tokens=2200)
        if res and isinstance(res.get("candidates"), list) and len(res["candidates"]) >= 2:
            norm_cands = []
            for c in res["candidates"][:3]:
                c_copy = dict(c)
                c_copy["title"] = _ensure_question_title(c_copy.get("title", ""))
                norm_cands.append(c_copy)
            return {
                "decomposition_logic": res.get("decomposition_logic") or lens_meta["logic"],
                "recommend_stop": bool(res.get("recommend_stop", depth >= 3 or lens_key == "dd_checklist")),
                "stop_advice": res.get("stop_advice") or f"已按「{lens_meta['label']}」拆出第 L{depth + 1} 层正交子问题，可单个或批量采纳。",
                "candidates": norm_cands,
            }
        return None

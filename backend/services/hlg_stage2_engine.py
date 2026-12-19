"""Embedded HLG Stage 2 Engine for Strategic Research OS (v5.4).

Brings Isophany HLG Stage 2 (Single/Batch Build HLG + Custom/Preset 3-Layer Schema +
Zero-LLM Deterministic Pre-Cleaning Gate + Semantic Clustered vs Raw Explorer +
Full-Corpus Cross-Collision Detection) natively into SR-OS on Pure DeepSeek + SQLite.
"""

from __future__ import annotations

import collections
import re
import uuid
from datetime import datetime
from typing import Any

from backend.agents.hlg_extractor import DeepSeekHLGExtractor
from backend.agents.llm_router import LLMRouter
from backend.db.repository import REL_META, SrosRepository, VALID_REL_TYPES, jdump, jload

STAGE1_SCHEMA_PRESETS: list[dict[str, Any]] = [
    {
        "schema_id": "v22_strategic",
        "name": "v2.2 战略信号 16 域框架（默认）",
        "tagline": "Anchor-First 16 核心战略域 × 8 类高信号关系 × 强制 Rationale-τ",
        "hierarchy_levels": [
            {
                "level": 3,
                "code": "T3",
                "name": "宏观战略域与理论锚点（16 域 + 受控扩展）",
                "description": "锚定 16 类核心战略研究框架（如价值创造与捕获、生产力与成本结构、组织边界、因果评估等），仅在结构性溢出时新增 <=2 个跨行业域。",
            },
            {
                "level": 2,
                "code": "T2",
                "name": "核心研究议题、争论与新兴议程",
                "description": "提炼可证伪、与战略决策直接挂钩的张力与问题（如局部提效为何未转化为端到端降本、G0 形成门价值 vs 净 DPI 黑箱）。",
            },
            {
                "level": 1,
                "code": "T1",
                "name": "可执行机制、验证方法与一线实证案例",
                "description": "落地到可对标的具体机制、定价架构、评测工具、标杆企业案例与监管政策，不堆砌孤立统计句子。",
            },
        ],
        "relation_types": [
            "Validates", "Challenges", "Shifts-Constraint", "Operationalizes",
            "Couples-With", "Signals", "Emerges-From", "Anchors",
        ],
    },
    {
        "schema_id": "ai4m_physics",
        "name": "AI4M 物理建模与商业化框架",
        "tagline": "多尺度物理深水区 × 数据-表征-工艺闭环 × 五大商业路径",
        "hierarchy_levels": [
            {
                "level": 3,
                "code": "T3",
                "name": "材料科学底层约束与产业终局（T3）",
                "description": "锚定物理精度与尺度权衡、实验合成/表征瓶颈、工业认证墙与五大商业路径。",
            },
            {
                "level": 2,
                "code": "T2",
                "name": "技术壁垒争论与商业验证关口（T2）",
                "description": "聚焦开源 MLIP 去溢价 vs 硬核深水区（电子/长程/反应/OOD）、短验证切口与软件/实体毛利边界。",
            },
            {
                "level": 1,
                "code": "T1",
                "name": "标杆企业打法、装备底盘与实验数据（T1）",
                "description": "具体公司与技术体系（DFT vs MD/FEP、Forge Nano ALD、鸿之微 DS-PAW、清析智研、青葵 vs ECL）。",
            },
        ],
        "relation_types": [
            "Validates", "Challenges", "Shifts-Constraint", "Operationalizes", "Couples-With", "Signals",
        ],
    },
    {
        "schema_id": "enterprise_bp",
        "name": "企业 BP / 董事会纪要诊断框架",
        "tagline": "战略前提 × 经营卡点 × 可执行杠杆（专为老板与投委设计）",
        "hierarchy_levels": [
            {
                "level": 3,
                "code": "T3",
                "name": "核心战略前提与资本配置假设（T3）",
                "description": "提炼 BP/纪要背后的核心押注、终局市场假设与单位经济底线。",
            },
            {
                "level": 2,
                "code": "T2",
                "name": "关键经营瓶颈、风险敞口与分歧（T2）",
                "description": "定位最紧约束环（交付/合规/第二客户/毛利/现金流）与管理层内部争论。",
            },
            {
                "level": 1,
                "code": "T1",
                "name": "具体执行动作、客户实绩与止损条款（T1）",
                "description": "抽取可审计的合同条款、客户留存数据、试验里程碑与止损触发器。",
            },
        ],
        "relation_types": [
            "Validates", "Challenges", "Shifts-Constraint", "Operationalizes", "Signals",
        ],
    },
]

STAGE2_SAMPLE_DOCS: list[dict[str, str]] = [
    {
        "id": "sample_ai_cost",
        "name": "示例1 · AI 多步推理成本与任务完整账本实证.md",
        "evidence_grade": "A-已核实事实",
        "track_hint": "ai",
        "text": (
            "2026 年企业生产环境监控显示，虽然主流大模型基准 API 单价每季度下降约 47%，"
            "但在引入多步自主 Agent（平均单任务触发 8–14 次工具调用与重试）后，客户月度算力总账单不降反升 28%（样本 N=142 家中大型软件企业）。\n"
            "更关键的约束迁移发生在验收端：首次验收率若低于 82%，人工复核工时与失败返工损失将吞噬 65% 以上的生成环节节省，"
            "且 74.7% 的企业采购委员会将权限隔离与合规审计列为上线红线。这直接挑战了『API 降价自动带来软件端到端降本』的线性假设，"
            "倒逼 B2B 软件定价从固定席位制转向『基础平台费 + 被验收任务阶梯计费』，并通过多模型路由（如 Cursor Router）压控推理毛利。"
        ),
    },
    {
        "id": "sample_studio_dpi",
        "name": "示例2 · Venture Studio 三本账与企业共创第二客户访谈纪要.md",
        "evidence_grade": "C-第三方估算",
        "track_hint": "studio",
        "text": (
            "某欧美 Venture Studio 路演材料宣称其组合平均 25 个月达 A 轮、标称账面 IRR 高达 53%，并称已孵化 17 家公司、累计融资逾 3 亿美元。\n"
            "但尽调穿透其三本账后发现：新公司设立时名义注资 70 万欧元换取 33.33% 初始股权，其中 40 万欧元以 Studio 共享服务费回流母体，"
            "仅 30 万欧元留存于新公司账户；同时缺乏完整 vintage 扣费后实收现金回报（DPI）审计披露，账面 MOIC 与实收现金存在显著剪刀差。\n"
            "在企业联合共创案例中，产业龙头虽然前置提供了运营数据与首单付费，但其 25% 持股与 3 年收购选择权令同业竞品产生数据泄露顾虑，"
            "使新公司卡死在非关联第二客户扩张关口。这说明 Studio 必须前置锁定脱敏算法衍生权与 18 个月非关联二客里程碑。"
        ),
    },
    {
        "id": "sample_ai4m_loop",
        "name": "示例3 · AI4M 自动表征保真与本地私有化实验工作站实证.md",
        "evidence_grade": "A-已核实事实",
        "track_hint": "ai4m",
        "text": (
            "开源原子势能模型（Orb/MACE/DPA）大幅降低了常规基态材料筛选的算力门槛，但在非平衡界面、长程电荷与未知体系（OOD）泛化上仍存在显著精度断层。\n"
            "同时，A-Lab 独立复核暴露纯自动 PXRD 定相存在高达 38% 的新相误判风险；最新多模态物理精修联合表征（PXRD + 电镜电子衍射 + 热力学相过滤）"
            "将误判率压降至 5.8%（样本 N=41 个固态无机相），验证了『AI 原生表征仪器』与『本地私有化自动化工作站（如青葵 NexoLab）』对工业大客户配方保密红线的刚性适配，"
            "形成对美国远程共享云实验室（ECL）重折旧模式的鲜明结构对照。"
        ),
    },
]

_FLUFF_WORDS = [
    "颠覆性", "范式重构", "范式转移", "全面赋能", "降维打击", "重塑格局",
    "史诗级", "划时代", "生态闭环", "无限可能", "指数级爆发", "全面领先", "绝对护城河",
]
_SELF_REPORT_CUES = [
    "公司称", "官方称", "自测", "宣布", "预计", "官网披露", "宣称", "路演材料",
    "self-reported", "claims", "announced", "projected",
]
_MOIC_WORDS = ["估值", "融资", "账面", "irr", "moic", "tvpi", "标称"]
_DPI_WORDS = ["dpi", "实收现金", "现金分配", "已退出回款", "审计净现金"]


def get_schema_by_id(schema_id: str | None) -> dict[str, Any]:
    for s in STAGE1_SCHEMA_PRESETS:
        if s["schema_id"] == schema_id:
            return s
    return STAGE1_SCHEMA_PRESETS[0]


def preclean_document(title: str, text: str, evidence_grade: str = "B-机构自报") -> dict[str, Any]:
    """Zero-LLM Deterministic Pre-Cleaning Gate (derived from SR-OS 2.1 Architecture Blueprint).

    Flags normative fluff, missing denominators on percentages, MOIC/DPI conflation risks,
    and self-reported PR claims before any LLM call runs.
    """
    raw = (text or "").strip()
    full = f"{title or ''}\n{raw}"
    low = full.lower()
    flags: list[dict[str, str]] = []
    score = 100
    grade_cap = evidence_grade or "B-机构自报"

    if len(raw) < 40:
        flags.append({
            "code": "TEXT_TOO_SHORT",
            "severity": "warn",
            "label": "文本过短（信息密度不足）",
            "detail": f"当前仅 {len(raw)} 字符，建议补充具体事实、数据口径或案例上下文后再抽取。",
        })
        score -= 22

    fluff_hits = [w for w in _FLUFF_WORDS if w in full]
    if len(fluff_hits) >= 2:
        flags.append({
            "code": "NORMATIVE_FLUFF_HEAVY",
            "severity": "warn",
            "label": f"空话套话偏高（命中 {len(fluff_hits)} 词）",
            "detail": f"检测到宣传/口号词：{'、'.join(fluff_hits[:5])}；抽取时将自动降权并剔除无依据形容词。",
        })
        score -= min(28, 8 * len(fluff_hits))

    pct_matches = re.findall(r"\d+(?:\.\d+)?%", full)
    has_denom = bool(re.search(r"(样本|N\s*=|家企业|家公司|个相|篇|份|cohort|总计|共\s*\d+|基数)", full, re.I))
    if pct_matches and not has_denom:
        flags.append({
            "code": "SAMPLE_DENOMINATOR_GAP",
            "severity": "warn",
            "label": f"分母/样本口径缺失（含 {len(pct_matches)} 处百分比）",
            "detail": f"出现 {', '.join(pct_matches[:4])} 但未明示样本量或统计分母，抽取边将自动标注口径核验前提。",
        })
        score -= 15

    has_moic = any(w in low for w in _MOIC_WORDS)
    has_dpi = any(w in low for w in _DPI_WORDS)
    if has_moic and not has_dpi:
        flags.append({
            "code": "MOIC_DPI_CONFLATION_RISK",
            "severity": "high",
            "label": "融资/账面估值与实收现金（DPI）区分预警",
            "detail": "文中提及融资额、估值或标称 IRR，但未披露审计实收现金回报（DPI），严禁将融资或账面指标视作已实现盈利/退出。",
        })
        score -= 12

    self_hits = [w for w in _SELF_REPORT_CUES if w in low]
    if self_hits:
        if grade_cap == "A-已核实事实":
            grade_cap = "B-机构自报"
        flags.append({
            "code": "SELF_REPORTED_CLAIM",
            "severity": "info",
            "label": "检测到机构自报/路演表述（封顶 B 级）",
            "detail": f"命中表述「{'、'.join(self_hits[:3])}」，证据等级上限已锁定为「{grade_cap}」，绝不自动升格为 A-已核实事实。",
        })
        score -= 6

    score = max(20, min(100, score))
    verdict = "pass" if score >= 80 and not any(f["severity"] == "high" for f in flags) else ("caution" if score >= 55 else "warning")
    return {
        "char_count": len(raw),
        "quality_score": score,
        "verdict": verdict,
        "recommended_grade": grade_cap,
        "flags": flags,
    }


def _tokenize_cn_en(text: str) -> set[str]:
    clean = re.sub(r"[^\u4e00-\u9fffa-zA-Z0-9]+", " ", (text or "").lower()).strip()
    tokens: set[str] = set()
    for part in clean.split():
        if re.match(r"^[a-z0-9]+$", part):
            if len(part) >= 2:
                tokens.add(part)
        else:
            # CJK bigrams for crisp semantic similarity without external ML dependencies
            if len(part) <= 2:
                tokens.add(part)
            else:
                for i in range(len(part) - 1):
                    tokens.add(part[i : i + 2])
    return tokens


def _extract_stage2_edges_for_doc(
    extractor: DeepSeekHLGExtractor,
    *,
    title: str,
    text: str,
    schema: dict[str, Any],
    evidence_grade: str,
    max_edges: int = 5,
) -> tuple[list[dict[str, Any]], str]:
    """Run Pure DeepSeek with Stage 1 Schema constraints, or smart multi-sentence deterministic fallback."""
    allowed_rels = [r for r in (schema.get("relation_types") or VALID_REL_TYPES) if r in VALID_REL_TYPES]
    if not allowed_rels:
        allowed_rels = list(VALID_REL_TYPES)

    if extractor.llm.configured:
        levels_desc = "\n".join(
            f"- {lv.get('code', 'T' + str(lv.get('level', 2)))}（{lv.get('name', '')}）: {lv.get('description', '')}"
            for lv in (schema.get("hierarchy_levels") or [])
        )
        sys_p = (
            "你是 Isophany HLG Stage 2 战略逻辑图谱构建引擎。请严格遵循用户指定的三层 Hierarchy 与受控关系集，"
            f"从输入文档抽取 {min(max_edges, 6)} 条高信号、可证伪的逻辑边，严格输出 JSON：\n"
            '{"edges":[{"source_cn":"<=22字自然中文概念","source_layer":"T1|T2|T3",'
            '"target_cn":"<=22字自然中文概念","target_layer":"T1|T2|T3",'
            f'"relation_type":"{"|".join(allowed_rels)}",'
            '"domain_id":"1-16数字字符串","evidence_grade":"A-已核实事实|B-机构自报|C-第三方估算|D-内部观点",'
            '"is_self_reported":bool,"confidence":0.65-0.96,"explanation_cn":"1-2句直白中文逻辑解释",'
            '"quote_snippet":"原文关键句摘录",'
            '"rationale_tau":{"mechanism":"作用机制","preconditions":"成立前提","invalidation_trigger":"何时失效"}}]}\n'
            f"【三层定义】：\n{levels_desc}\n"
            "【铁律】：1) 至少覆盖 T3/T2/T1 跨层连线，严禁把整段废话塞进节点名；"
            "2) 机构自报或路演宣称绝不得标为 A-已核实事实；"
            "3) 严禁把融资额/账面估值写成实收现金回报(DPI)；4) 每条边必须带完整 rationale_tau。"
        )
        usr_p = f"默认证据等级上限：{evidence_grade}\n文档标题：{title}\n文档正文：\n{text[:4200]}"
        res = extractor.llm.chat_json(sys_p, usr_p, tier="light", temperature=0.15, max_tokens=2600)
        if res and isinstance(res.get("edges"), list) and res["edges"]:
            valid = extractor.validate_edges(res["edges"], default_grade=evidence_grade)
            valid = [e for e in valid if e["relation_type"] in allowed_rels]
            if valid:
                return valid[:max_edges], "deepseek_live"

    # Rich deterministic multi-edge fallback so offline & no-key playground builds a real 3-layer graph!
    raw_edges = _deterministic_stage2_extract(title, text, evidence_grade, allowed_rels, max_edges)
    return extractor.validate_edges(raw_edges, default_grade=evidence_grade)[:max_edges], "local_deterministic"


def _deterministic_stage2_extract(
    title: str,
    text: str,
    evidence_grade: str,
    allowed_rels: list[str],
    max_edges: int,
) -> list[dict[str, Any]]:
    sents = [s.strip() for s in re.split(r"[。！？!\?\n]+", text or "") if len(s.strip()) >= 12]
    if not sents:
        sents = [(text or title or "战略材料要点").strip()]

    full = f"{title} {text}"
    # Detect domain anchor (T3) & core issue (T2) from text semantics
    if any(k in full for k in ("DPI", "Studio", "占股", "三本账", "共创", "孵化", "G0")):
        t3_node, dom = "组织边界与资本回报架构", "12"
        t2_main = "Studio G0 装配价值与净 DPI 兑现边界"
        t2_alt = "企业共创首客红利与非关联二客约束"
    elif any(k in full for k in ("MLIP", "DFT", "PXRD", "材料", "表征", "ALD", "AI4M", "青葵", "清析")):
        t3_node, dom = "科学建模与物理实验闭环壁垒", "5"
        t2_main = "底层物理深水区与自动表征保真瓶颈"
        t2_alt = "本地私有化交付与工业保密红线"
    else:
        t3_node, dom = "AI 生产力、成本结构与价值捕获", "6"
        t2_main = "单价下跌与端到端任务完整成本背离"
        t2_alt = "工作流权限入口与合规验收门槛"

    def pick_rel(preferred: str) -> str:
        return preferred if preferred in allowed_rels else allowed_rels[0]

    edges: list[dict[str, Any]] = []
    # 1. T3 -> T2 Anchor edge
    edges.append({
        "source_cn": t3_node,
        "source_layer": "T3",
        "target_cn": t2_main,
        "target_layer": "T2",
        "relation_type": pick_rel("Anchors"),
        "domain_id": dom,
        "evidence_grade": evidence_grade,
        "is_self_reported": evidence_grade == "B-机构自报",
        "confidence": 0.88,
        "explanation_cn": f"文档《{title[:22]}》将宏观战略域「{t3_node}」锚定至核心研究议题「{t2_main}」。",
        "quote_snippet": sents[0][:180],
        "rationale_tau": {
            "mechanism": f"以「{t3_node}」为理论锚点，框定「{t2_main}」的可证伪检验维度。",
            "preconditions": f"证据等级上限为 {evidence_grade}，需结合样本口径复核。",
            "invalidation_trigger": "若产业底层技术范式或商业核算口径发生根本切换。",
        },
    })

    # 2. Extract up to max_edges-1 T1 -> T2 empirical / challenge / constraint edges from distinct sentences
    for idx, sent in enumerate(sents[: max(1, max_edges - 1)]):
        is_challenge = any(k in sent for k in ("挑战", "不降反升", "误判", "卡死", "反例", "吞噬", "剪刀差", "缺乏", "失败", "顾虑", "低于"))
        is_shift = any(k in sent for k in ("约束迁移", "倒逼", "转向", "红线", "卡在", "切换", "瓶颈"))
        is_op = any(k in sent for k in ("定价", "路由", "锁定", "里程碑", "工作站", "仪器", "联合表征", "条款"))
        if is_challenge:
            rtype = pick_rel("Challenges")
        elif is_shift:
            rtype = pick_rel("Shifts-Constraint")
        elif is_op:
            rtype = pick_rel("Operationalizes")
        else:
            rtype = pick_rel("Validates")

        # Synthesize crisp <=20-char T1 mechanism label
        clean_s = re.sub(r"^[更但而同这其并][关键重要时，,、]*", "", sent).strip()
        t1_label = clean_s[:20] + ("…" if len(clean_s) > 20 else "")
        target_t2 = t2_main if idx % 2 == 0 else t2_alt
        edges.append({
            "source_cn": t1_label,
            "source_layer": "T1",
            "target_cn": target_t2,
            "target_layer": "T2",
            "relation_type": rtype,
            "domain_id": dom,
            "evidence_grade": evidence_grade,
            "is_self_reported": evidence_grade == "B-机构自报",
            "confidence": round(0.86 - idx * 0.03, 2),
            "explanation_cn": sent[:220],
            "quote_snippet": sent[:220],
            "rationale_tau": {
                "mechanism": f"一线实证/机制「{t1_label}」对「{target_t2}」形成 {REL_META.get(rtype, {}).get('cn', rtype)} 作用。",
                "preconditions": f"来源等级 {evidence_grade}；需核实对应样本范围、时间窗与行业边界。",
                "invalidation_trigger": "若后续更大样本独立第三方审计或跨行业对照得出相反趋势。",
            },
        })

    if len(edges) < max_edges and len(sents) >= 2:
        edges.append({
            "source_cn": t2_main,
            "source_layer": "T2",
            "target_cn": t2_alt,
            "target_layer": "T2",
            "relation_type": pick_rel("Couples-With"),
            "domain_id": dom,
            "evidence_grade": evidence_grade,
            "is_self_reported": evidence_grade == "B-机构自报",
            "confidence": 0.82,
            "explanation_cn": f"「{t2_main}」与「{t2_alt}」在文档中呈现显著联动耦合，单一环节优化无法绕开另一侧硬约束。",
            "quote_snippet": sents[-1][:180],
            "rationale_tau": {
                "mechanism": "上下游关键约束共变，一侧提效会把瓶颈传导至另一侧。",
                "preconditions": "在现有组织分工、合规门槛与定价结构下成立。",
                "invalidation_trigger": "若端到端交付架构重组消除中间摩擦层。",
            },
        })
    return edges[:max_edges]


def detect_corpus_collisions(repo: SrosRepository, edges: list[dict[str, Any]], limit: int = 8) -> list[dict[str, Any]]:
    """Cross-check newly extracted Stage 2 HLG edges against existing topics & explicit conflicts."""
    if not edges:
        return []
    edge_tokens = set()
    for e in edges:
        edge_tokens |= _tokenize_cn_en(f"{e.get('source_cn', '')} {e.get('target_cn', '')} {e.get('explanation_cn', '')}")
    if not edge_tokens:
        return []

    hits: list[dict[str, Any]] = []
    with repo.connect() as con:
        for cf in con.execute("SELECT conflict_id, track_id, title, root_cause FROM conflicts").fetchall():
            toks = _tokenize_cn_en(f"{cf['title']} {cf['root_cause']}")
            overlap = edge_tokens & toks
            if len(overlap) >= 2:
                score = round(len(overlap) / max(len(toks), 6), 3)
                hits.append({
                    "target_type": "conflict",
                    "target_id": cf["conflict_id"],
                    "track_id": cf["track_id"],
                    "title": cf["title"],
                    "overlap_terms": sorted(list(overlap))[:5],
                    "score": score,
                    "impact_hint": "命中显式结构性分歧，可一键挂载为正/反方新增依据",
                })
        for tp in con.execute("SELECT topic_id, track_id, code, title, short_verdict FROM topics").fetchall():
            toks = _tokenize_cn_en(f"{tp['title']} {tp['short_verdict']}")
            overlap = edge_tokens & toks
            if len(overlap) >= 3:
                score = round(len(overlap) / max(len(toks), 8), 3)
                hits.append({
                    "target_type": "topic",
                    "target_id": tp["topic_id"],
                    "track_id": tp["track_id"],
                    "title": f"{tp['code']} {tp['title']}",
                    "overlap_terms": sorted(list(overlap))[:5],
                    "score": score,
                    "impact_hint": "与既有研究子问题高度同构，建议核验是否强化或修正原判断",
                })
    hits.sort(key=lambda x: x["score"], reverse=True)
    return hits[:limit]


def run_stage2_batch(
    repo: SrosRepository,
    *,
    documents: list[dict[str, Any]],
    schema_id: str = "v22_strategic",
    custom_schema: dict[str, Any] | None = None,
    track_ids: list[str] | None = None,
    max_edges_per_doc: int = 5,
    persist: bool = False,
) -> dict[str, Any]:
    """Execute Isophany-style Stage 2 Single/Batch HLG extraction + pre-cleaning + collision check."""
    base_schema = get_schema_by_id(schema_id)
    schema = {
        "schema_id": (custom_schema or {}).get("schema_id") or base_schema["schema_id"],
        "name": (custom_schema or {}).get("name") or base_schema["name"],
        "hierarchy_levels": (custom_schema or {}).get("hierarchy_levels") or base_schema["hierarchy_levels"],
        "relation_types": (custom_schema or {}).get("relation_types") or base_schema["relation_types"],
    }
    extractor = DeepSeekHLGExtractor(repo, LLMRouter())
    job_id = f"stage2-{uuid.uuid4().hex[:10]}"

    doc_results: list[dict[str, Any]] = []
    merged_nodes: dict[str, dict[str, Any]] = {}
    merged_edges: list[dict[str, Any]] = []
    modes_used: set[str] = set()

    for idx, d in enumerate(documents[:10], start=1):
        name = (d.get("name") or d.get("title") or f"文档_{idx}").strip()
        text = (d.get("text") or "").strip()
        req_grade = d.get("evidence_grade") or "B-机构自报"
        preclean = preclean_document(name, text, evidence_grade=req_grade)
        effective_grade = preclean["recommended_grade"]

        edges, mode = _extract_stage2_edges_for_doc(
            extractor,
            title=name,
            text=text,
            schema=schema,
            evidence_grade=effective_grade,
            max_edges=max(2, min(int(max_edges_per_doc or 5), 6)),
        )
        modes_used.add(mode)

        l3_set, l2_set, l1_set = [], [], []
        doc_edges_out = []
        doc_id = d.get("id") or f"S2-DOC-{uuid.uuid4().hex[:8]}"

        for e_i, e in enumerate(edges):
            src_key = f"S2:{e['source_layer']}:{e['source_cn'][:24]}"
            tgt_key = f"S2:{e['target_layer']}:{e['target_cn'][:24]}"
            for key, cn, lay in ((src_key, e["source_cn"], e["source_layer"]), (tgt_key, e["target_cn"], e["target_layer"])):
                if lay == "T3" and cn not in l3_set:
                    l3_set.append(cn)
                elif lay == "T2" and cn not in l2_set:
                    l2_set.append(cn)
                elif lay == "T1" and cn not in l1_set:
                    l1_set.append(cn)
                if key not in merged_nodes:
                    merged_nodes[key] = {
                        "key": key,
                        "label": cn,
                        "layer": lay,
                        "doc_count": 0,
                        "docs": [],
                        "degree": 0,
                    }
                if doc_id not in merged_nodes[key]["docs"]:
                    merged_nodes[key]["docs"].append(doc_id)
                    merged_nodes[key]["doc_count"] += 1
                merged_nodes[key]["degree"] += 1

            meta = REL_META.get(e["relation_type"], {})
            rel_obj = {
                "rel_id": f"S2-REL-{idx}-{e_i + 1}-{uuid.uuid4().hex[:4]}",
                "doc_id": doc_id,
                "doc_title": name,
                "domain_id": e["domain_id"],
                "source_key": src_key,
                "source_cn": e["source_cn"],
                "source_layer": e["source_layer"],
                "target_key": tgt_key,
                "target_cn": e["target_cn"],
                "target_layer": e["target_layer"],
                "relation_type": e["relation_type"],
                "rel_cn": meta.get("cn", e["relation_type"]),
                "rel_color": meta.get("color", "#1c3d35"),
                "stance": meta.get("stance", "neutral"),
                "evidence_grade": e["evidence_grade"],
                "confidence": e["confidence"],
                "explanation_cn": e["explanation_cn"],
                "quote_snippet": e["quote_snippet"],
                "rationale_tau": e["rationale_tau"],
            }
            doc_edges_out.append(rel_obj)
            merged_edges.append(rel_obj)

        doc_results.append({
            "id": doc_id,
            "name": name,
            "status": "succeeded",
            "char_count": len(text),
            "evidence_grade": effective_grade,
            "preclean": preclean,
            "text_preview": text[:400],
            "raw_text": text[:8000],
            "hlg": {
                "Level3": l3_set,
                "Level2": l2_set,
                "Level1": l1_set,
                "relations": doc_edges_out,
            },
        })

    collisions = detect_corpus_collisions(repo, merged_edges, limit=8)
    result = {
        "id": job_id,
        "type": "stage2",
        "status": "succeeded",
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "mode": "deepseek_live" if "deepseek_live" in modes_used else "local_deterministic",
        "schema": schema,
        "progress": {"done": len(doc_results), "total": len(doc_results), "message": "Done"},
        "documents": doc_results,
        "merged_graph": {
            "nodes": list(merged_nodes.values()),
            "edges": merged_edges,
        },
        "collisions": collisions,
        "committed": False,
    }

    if persist and merged_edges:
        commit_info = commit_stage2_to_db(repo, result, track_ids=track_ids)
        result["committed"] = True
        result["commit_info"] = commit_info
    return result


def commit_stage2_to_db(
    repo: SrosRepository,
    stage2_payload: dict[str, Any],
    track_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Persist a Stage 2 batch result cleanly into SQLite documents, hlg_nodes, and hlg_relations."""
    tids = track_ids or ["ai", "studio", "ai4m"]
    docs = stage2_payload.get("documents") or []
    edges = (stage2_payload.get("merged_graph") or {}).get("edges") or []
    persisted_docs = 0
    persisted_rels: list[str] = []

    with repo.connect() as con:
        for d in docs:
            did = d.get("id") or f"S2-DOC-{uuid.uuid4().hex[:8]}"
            title = d.get("name") or did
            raw = d.get("raw_text") or d.get("text_preview") or title
            grade = d.get("evidence_grade") or "B-机构自报"
            con.execute(
                """
                INSERT OR REPLACE INTO documents
                (doc_id, entity_id, track_ids_json, title, source_url, storage_path, doc_format, content_hash, full_text, excerpt, evidence_grade, published_at)
                VALUES (?, NULL, ?, ?, '', '', 'md', ?, ?, ?, ?, ?)
                """,
                (did, jdump(tids), title, uuid.uuid4().hex[:16], raw[:20000], raw[:380], grade, datetime.now().strftime("%Y-%m-%d")),
            )
            try:
                con.execute("DELETE FROM documents_fts WHERE doc_id = ?", (did,))
                con.execute("INSERT INTO documents_fts (doc_id, title, excerpt, full_text) VALUES (?, ?, ?, ?)", (did, title, raw[:380], raw[:20000]))
            except Exception:
                pass
            persisted_docs += 1

        for e in edges:
            rid = f"S2-DB-{uuid.uuid4().hex[:8]}"
            src_key = e.get("source_key") or f"S2:{e.get('source_layer', 'T1')}:{e.get('source_cn', '')[:24]}"
            tgt_key = e.get("target_key") or f"S2:{e.get('target_layer', 'T2')}:{e.get('target_cn', '')[:24]}"
            rtype = e.get("relation_type") if e.get("relation_type") in VALID_REL_TYPES else "Signals"
            meta = REL_META.get(rtype, {})
            for ck, cn, lay in (
                (src_key, e.get("source_cn", "概念节点"), e.get("source_layer", "T1")),
                (tgt_key, e.get("target_cn", "议题锚点"), e.get("target_layer", "T2")),
            ):
                con.execute(
                    """
                    INSERT OR IGNORE INTO hlg_nodes (node_id, canonical_key, layer, label_cn, domain_ids_json, track_ids_json, degree)
                    VALUES (?, ?, ?, ?, ?, ?, 1)
                    """,
                    (f"N-{uuid.uuid4().hex[:8]}", ck, lay if lay in ("T1", "T2", "T3") else "T2", cn, jdump([str(e.get("domain_id") or "10")]), jdump(tids)),
                )
            con.execute(
                """
                INSERT INTO hlg_relations (
                    rel_id, doc_id, entity_id, domain_id, track_ids_json,
                    source_key, source_cn, source_layer, target_key, target_cn, target_layer,
                    relation_type, stance, is_high_signal, evidence_grade, confidence,
                    explanation_cn, quote_snippet, rationale_tau_json, status
                ) VALUES (?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')
                """,
                (
                    rid,
                    e.get("doc_id") or "",
                    str(e.get("domain_id") or "10"),
                    jdump(tids),
                    src_key,
                    e.get("source_cn", ""),
                    e.get("source_layer") if e.get("source_layer") in ("T1", "T2", "T3") else "T1",
                    tgt_key,
                    e.get("target_cn", ""),
                    e.get("target_layer") if e.get("target_layer") in ("T1", "T2", "T3") else "T2",
                    rtype,
                    meta.get("stance", "neutral"),
                    1 if meta.get("high_signal", True) else 0,
                    e.get("evidence_grade") or "B-机构自报",
                    float(e.get("confidence") or 0.82),
                    e.get("explanation_cn") or "",
                    e.get("quote_snippet") or "",
                    jdump(e.get("rationale_tau") or {}),
                ),
            )
            persisted_rels.append(rid)

    return {
        "ok": True,
        "persisted_docs": persisted_docs,
        "persisted_relations": len(persisted_rels),
        "rel_ids": persisted_rels,
    }


def query_stage2_graph(
    repo: SrosRepository,
    *,
    track_id: str | None = None,
    org_group: str | None = None,
    entity_id: str | None = None,
    domain_id: str | None = None,
    relation_types: list[str] | None = None,
    query: str | None = None,
    min_confidence: float = 0.0,
    max_per_layer: int = 16,
    mode: str = "clustered",
) -> dict[str, Any]:
    """Query full 9,290+ HLG graph for interactive Stage 2 Explorer with Raw vs Semantic-Clustered toggle."""
    where = ["r.status = 'active'"]
    params: list[Any] = []
    if track_id and track_id != "all":
        where.append("r.track_ids_json LIKE ?")
        params.append(f'%"{track_id}"%')
    if domain_id and domain_id != "all":
        where.append("r.domain_id = ?")
        params.append(str(domain_id))
    if entity_id and entity_id != "all":
        where.append("(r.entity_id = ? OR r.linked_entity_ids_json LIKE ?)")
        params.extend([entity_id, f'%"{entity_id}"%'])
    if org_group and org_group != "all":
        where.append("e.org_group = ?")
        params.append(org_group)
    if min_confidence and min_confidence > 0:
        where.append("r.confidence >= ?")
        params.append(float(min_confidence))
    if relation_types:
        valid_rts = [rt for rt in relation_types if rt in VALID_REL_TYPES]
        if valid_rts:
            ph = ",".join("?" for _ in valid_rts)
            where.append(f"r.relation_type IN ({ph})")
            params.extend(valid_rts)

    q_clean = (query or "").strip()
    if q_clean:
        like = f"%{q_clean}%"
        where.append("(r.source_cn LIKE ? OR r.target_cn LIKE ? OR r.explanation_cn LIKE ?)")
        params.extend([like, like, like])

    sql = f"""
        SELECT r.*, e.name AS entity_name, e.org_group AS entity_group
        FROM hlg_relations r
        LEFT JOIN organizations_and_players e ON e.entity_id = r.entity_id
        WHERE {' AND '.join(where)}
        ORDER BY r.is_high_signal DESC, r.confidence DESC
        LIMIT 1200
    """
    with repo.connect() as con:
        rows = con.execute(sql, params).fetchall()
        total_matched = con.execute(
            f"""
            SELECT COUNT(*) FROM hlg_relations r
            LEFT JOIN organizations_and_players e ON e.entity_id = r.entity_id
            WHERE {' AND '.join(where)}
            """,
            params,
        ).fetchone()[0]

    raw_rels = [repo._row_to_relation(r) for r in rows]

    # Build raw node stats
    node_stats: dict[str, dict[str, Any]] = {}
    for r in raw_rels:
        for k, cn, lay in (
            (r["source_key"], r["source_cn"], r["source_layer"]),
            (r["target_key"], r["target_cn"], r["target_layer"]),
        ):
            layer_norm = lay if lay in ("T3", "T2", "T1") else "T2"
            if k not in node_stats:
                node_stats[k] = {
                    "key": k,
                    "label": cn or k,
                    "layer": layer_norm,
                    "degree": 0,
                    "docs": set(),
                    "orgs": set(),
                    "support_cnt": 0,
                    "challenge_cnt": 0,
                    "cluster_members": [cn or k],
                }
            st = node_stats[k]
            st["degree"] += 1
            if r.get("doc_id"):
                st["docs"].add(r["doc_id"])
            if r.get("entity_name"):
                st["orgs"].add(r["entity_name"])
            if r["relation_type"] in ("Challenges", "Shifts-Constraint"):
                st["challenge_cnt"] += 1
            else:
                st["support_cnt"] += 1

    # Optional Semantic Clustering (Jaccard token/CJK-bigram medoid merge per layer)
    remap: dict[str, str] = {k: k for k in node_stats}
    final_nodes_map: dict[str, dict[str, Any]] = {}
    merged_cluster_count = 0

    if mode == "clustered" and len(node_stats) > 12:
        by_layer: dict[str, list[dict[str, Any]]] = {"T3": [], "T2": [], "T1": []}
        for st in node_stats.values():
            by_layer[st["layer"]].append(st)

        for lay, items in by_layer.items():
            # Highest-degree nodes become cluster medoids first
            items.sort(key=lambda x: (x["degree"], len(x["docs"])), reverse=True)
            clusters: list[dict[str, Any]] = []
            for it in items:
                toks = _tokenize_cn_en(it["label"])
                best_clu = None
                best_sim = 0.0
                if toks and lay != "T3":  # Keep T3 canonical domains distinct; cluster noisy T2/T1 variants
                    for clu in clusters:
                        ctoks = clu["_tokens"]
                        if not ctoks:
                            continue
                        inter = len(toks & ctoks)
                        if inter >= 2:
                            sim = inter / len(toks | ctoks)
                            if sim >= 0.42 and sim > best_sim:
                                best_sim = sim
                                best_clu = clu
                if best_clu is not None:
                    remap[it["key"]] = best_clu["key"]
                    best_clu["degree"] += it["degree"]
                    best_clu["docs"] |= it["docs"]
                    best_clu["orgs"] |= it["orgs"]
                    best_clu["support_cnt"] += it["support_cnt"]
                    best_clu["challenge_cnt"] += it["challenge_cnt"]
                    if it["label"] not in best_clu["cluster_members"]:
                        best_clu["cluster_members"].append(it["label"])
                    merged_cluster_count += 1
                else:
                    clu = dict(it)
                    clu["docs"] = set(it["docs"])
                    clu["orgs"] = set(it["orgs"])
                    clu["cluster_members"] = list(it["cluster_members"])
                    clu["_tokens"] = toks
                    clusters.append(clu)
            for clu in clusters:
                clu.pop("_tokens", None)
                final_nodes_map[clu["key"]] = clu
    else:
        final_nodes_map = node_stats

    # Connected Hub-First Selection: pick top T3 anchors, then T2 nodes most connected to T3, then T1 most connected to T2/T3!
    cap = max(4, min(int(max_per_layer or 16), 36))
    adj: dict[str, set[str]] = collections.defaultdict(set)
    for r in raw_rels:
        sk = remap.get(r["source_key"], r["source_key"])
        tk = remap.get(r["target_key"], r["target_key"])
        if sk != tk and sk in final_nodes_map and tk in final_nodes_map:
            adj[sk].add(tk)
            adj[tk].add(sk)

    t3_all = [n for n in final_nodes_map.values() if n["layer"] == "T3" and adj[n["key"]]]
    t3_all.sort(key=lambda x: (len(adj[x["key"]]), x["degree"]), reverse=True)
    sel_t3 = t3_all[:cap]
    sel_t3_keys = {n["key"] for n in sel_t3}

    t2_all = [n for n in final_nodes_map.values() if n["layer"] == "T2" and adj[n["key"]]]
    t2_all.sort(
        key=lambda x: (len(adj[x["key"]] & sel_t3_keys) * 6 + len(adj[x["key"]]), x["degree"]),
        reverse=True,
    )
    sel_t2 = t2_all[:cap]
    sel_t2_keys = {n["key"] for n in sel_t2}

    upper_keys = sel_t3_keys | sel_t2_keys
    t1_all = [n for n in final_nodes_map.values() if n["layer"] == "T1" and adj[n["key"]]]
    t1_all.sort(
        key=lambda x: (len(adj[x["key"]] & upper_keys) * 8 + len(adj[x["key"]]), x["degree"]),
        reverse=True,
    )
    sel_t1 = t1_all[:cap]

    candidate_nodes = sel_t3 + sel_t2 + sel_t1
    selected_keys: set[str] = {n["key"] for n in candidate_nodes}

    # Re-project edges onto selected (clustered or raw) nodes and deduplicate parallel same-type edges
    seen_edge_sig: set[tuple[str, str, str]] = set()
    selected_edges: list[dict[str, Any]] = []
    rel_dist: dict[str, int] = collections.Counter()
    connected_keys: set[str] = set()

    for r in raw_rels:
        sk = remap.get(r["source_key"], r["source_key"])
        tk = remap.get(r["target_key"], r["target_key"])
        if sk == tk or sk not in selected_keys or tk not in selected_keys:
            continue
        sig = (sk, tk, r["relation_type"])
        if mode == "clustered" and sig in seen_edge_sig:
            continue
        seen_edge_sig.add(sig)
        e_copy = dict(r)
        e_copy["source_key"] = sk
        e_copy["target_key"] = tk
        e_copy["source_cn"] = final_nodes_map[sk]["label"]
        e_copy["target_cn"] = final_nodes_map[tk]["label"]
        selected_edges.append(e_copy)
        connected_keys.add(sk)
        connected_keys.add(tk)
        rel_dist[r["relation_type"]] += 1
        if len(selected_edges) >= 140:
            break

    # Keep only nodes that participate in at least one visible edge (zero orphan clutter)
    selected_nodes: list[dict[str, Any]] = []
    for n in candidate_nodes:
        if connected_keys and n["key"] not in connected_keys:
            continue
        selected_nodes.append({
            "key": n["key"],
            "label": n["label"],
            "layer": n["layer"],
            "degree": n["degree"],
            "doc_count": len(n["docs"]),
            "orgs": sorted(list(n["orgs"]))[:6],
            "support_cnt": n["support_cnt"],
            "challenge_cnt": n["challenge_cnt"],
            "cluster_size": len(n["cluster_members"]),
            "cluster_members": n["cluster_members"][:10],
        })

    return {
        "mode": mode,
        "stats": {
            "total_matched_relations": total_matched,
            "sampled_relations": len(raw_rels),
            "visible_nodes": len(selected_nodes),
            "visible_edges": len(selected_edges),
            "merged_cluster_members": merged_cluster_count,
            "layer_counts": {
                "T3": sum(1 for n in selected_nodes if n["layer"] == "T3"),
                "T2": sum(1 for n in selected_nodes if n["layer"] == "T2"),
                "T1": sum(1 for n in selected_nodes if n["layer"] == "T1"),
            },
            "rel_dist": dict(rel_dist),
        },
        "nodes": selected_nodes,
        "edges": selected_edges,
    }

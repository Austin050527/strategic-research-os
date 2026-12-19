"""F-03 Perspective & Theoretical Framework Expander Agent."""

from __future__ import annotations

import uuid
from typing import Any

from backend.agents.llm_router import LLMRouter
from backend.db.repository import SrosRepository, jdump

# Curated high-rigor theoretical blindspot catalog grounded in economics, strategy & industrial org
FRAMEWORK_CATALOG = {
    "ai": [
        {
            "framework_name": "产业组织理论 · 价值链纵向整合与定价权转移",
            "title": "云厂商与模型巨头向下游垂直吞并的定价权边界",
            "blindspot_reason": "当前议题重点评估了企业内部自建 vs. 外采成本，尚未从产业组织视角系统检验上游模型/云巨头向下游应用层纵向整合时的利润挤压规律。",
            "proposed_questions": [
                "哪些垂直场景具备足以抵御基础模型厂商原生吞并的合规/责任护城河？",
                "API 推理价格战持续下探时，利润究竟留在算力层、数据层还是交付层？",
            ],
            "evidence_clues": ["结合 3.2 价值捕获侧与 AI4M 1.1 开源商品化跨议题对比", "建议补采云巨头近 4 季度 AI 商业化毛利拆解"],
            "decision_value": "直接决定「自建底座」投入是否会在 18 个月内被上游巨头免费原生功能击穿。",
        },
        {
            "framework_name": "委托代理与责任经济学 · 责任兜底与合规保险",
            "title": "高风险业务中 AI 幻觉的法律责任归属与保险定价",
            "blindspot_reason": "现有 2.2 商业进入关口指出了采购合规摩擦，但缺少从“责任兜底定价（谁为 AI 出错赔钱）”切入的商业模式分析。",
            "proposed_questions": [
                "当企业把 AI 从辅助工具升级为自动执行系统时，责任兜底成本占客单价的比例是多少？",
                "按结果收费（Outcome-based Pricing）在哪些行业因责任不可控而必然失败？",
            ],
            "evidence_clues": ["参考企业采购合规与医疗/金融/法务 AI 责任条款案例"],
            "decision_value": "决定应坚持“人机协同副驾”还是推进“端到端全自动交付”边界。",
        },
        {
            "framework_name": "动态能力与组织学习 · 遗留流程重构成本",
            "title": "旧组织 SOP 与激励机制对 AI 提效红利的隐性锁死",
            "blindspot_reason": "1.1 研发人力账关注技术适配人月，但尚未展开中层考核、部门墙与计件/工时制激励如何系统性抵消 AI 生产力。",
            "proposed_questions": [
                "在未改写绩效考核与岗位编制前，企业引入 AI 为何普遍停留在个人提效而无部门净降本？",
            ],
            "evidence_clues": ["建议结合组织经济学双元创新框架补采企业一线访谈"],
            "decision_value": "为公司内部 AI 落地明确“先改组织流程还是先买工具”的先后顺序。",
        },
    ],
    "studio": [
        {
            "framework_name": "双边市场与逆向选择 · 顶级创始人人才供给博弈",
            "title": "高占股结构下的创始人逆向选择与长期激励衰减",
            "blindspot_reason": "当前 1.2 节提到 30–50% 高占股摩擦，但尚未用机制设计/逆向选择模型定量评估不同类型创业者（科学家 vs. 连续创业者）的接受阈值。",
            "proposed_questions": [
                "对于有能力独立拿种子轮的顶级技术创始人，Studio 究竟用什么稀缺资产才能换取超过 25% 股权而不触发逆向选择？",
                "将初始固定占股改为“动态里程碑归属（Milestone Vesting）”能否同时守住回报与激励？",
            ],
            "evidence_clues": ["对比 Flagship / Atomic / High Alpha / 科研转化 Studio 股权结构条款"],
            "decision_value": "直接指导自建 Venture Studio 的标准股权条款与科学家合伙人招募方案。",
        },
        {
            "framework_name": "实物期权与组合管理 · 失败项目快速止损机制（Kill-Gate）",
            "title": "Studio 组合真实胜率的核心变量：前置否决率与沉没成本纪律",
            "blindspot_reason": "现有研究聚焦“提速到 A 轮”与“净 DPI 黑箱”，但对“决定净回报的另一半——如何低成本杀死 80% 伪命题”拆解不足。",
            "proposed_questions": [
                "成熟 Studio 在 G0–G2 阶段单案止损上限（现金与时间）如何设定才不拖垮中台现金流？",
            ],
            "evidence_clues": ["需补采 Flagship Exploration 与头部 Studio 内部 Kill-Gate 淘汰率一手访谈"],
            "decision_value": "建立可落地的项目孵化止损门禁，防止中台资源被僵尸项目吸干。",
        },
        {
            "framework_name": "产业生态协同 · 大企业战投共创（Corporate Venture Building）",
            "title": "产业龙头出首客与场景 vs. 独立财务 Studio 的风险收益对照",
            "blindspot_reason": "现有框架主要把 Studio 与传统 VC 对照，缺少与“产业龙头共创孵化（CVB）”的正交比较维度。",
            "proposed_questions": [
                "引入产业龙头作为联合发起方时，首客确定性红利是否会被排他条款与退出受限抵消？",
            ],
            "evidence_clues": ["可与 AI4M 的 CuspAI Foundry 模式交叉对照（xl-5）"],
            "decision_value": "明确合参 Venture Studio 应定位为独立孵化器还是产业生态联合共建方。",
        },
    ],
    "ai4m": [
        {
            "framework_name": "专利壁垒与标准竞争 · AI 生成分子/晶体的可专利性边界",
            "title": "AI 批量逆向生成材料结构后的专利侵权雷区与 FTO（自由实施）风险",
            "blindspot_reason": "现有 5 阶段覆盖了合成、放大、数据与估值，但尚未系统评估全球专利局对“AI 批量生成结构”的创造性审查标准与大厂专利丛林封锁。",
            "proposed_questions": [
                "开源模型批量生成的百万级候选晶体若被公开发表，是否反向摧毁初创公司的化合物核心专利新颖性？",
                "从“化合物专利”转向“配方工艺与表征参数商业秘密”对估值与并购的影响几何？",
            ],
            "evidence_clues": ["关注 USPTO / EPO 2025–2026 AI 辅助发明专利审查指南更新"],
            "decision_value": "避免投资或孵化出“技术指标领先但无法获批排他核心专利”的商业陷阱。",
        },
        {
            "framework_name": "供应链地缘与政策经济学 · 关键矿产与国产替代红利",
            "title": "稀土/高端特种材料出口管制对 AI4M 替代研发需求的加速效应",
            "blindspot_reason": "5.1 聚焦了算力散热墙与欧美 PFAS 禁令，尚未单独拆解地缘供应链脱钩（如半导体光刻胶/特种前驱体国产替代）带来的政府与链主硬预算。",
            "proposed_questions": [
                "在半导体与新能源关键辅材国产替代中，AI4M 能否把配方逆向拆解与替代验证周期压至 12 个月以内？",
            ],
            "evidence_clues": ["结合中国 AI4M 生态（深势/晶泰/鸿之微）国产替代大单案例补证"],
            "decision_value": "识别中国市场独有的政策+供应链双轮驱动高确定性切口。",
        },
        {
            "framework_name": "反事实因果评估（补齐诚实留空域 15）",
            "title": "剥离“AI 算法净贡献 vs. 高通量自动化硬件贡献”的尽调实验设计",
            "blindspot_reason": "核心域 15（效果与因果评估）当前诚实留空，急需一套可落地的尽调反事实核验清单，识破“拿高通量机器人包装成 AI 突破”的伪 AI4M 项目。",
            "proposed_questions": [
                "在真实尽调中，如何用 3 个低成本对照指标区分真算法泛化能力与纯硬件堆通量？",
            ],
            "evidence_clues": ["复用 1.2 A-Lab 复核争议与 2.1 SDL CapEx 实证边"],
            "decision_value": "直接形成合参看 AI4M 项目的独家尽调防踩坑工具。",
        },
    ],
}


class PerspectiveExpanderAgent:
    def __init__(self, repo: SrosRepository, llm: LLMRouter | None = None):
        self.repo = repo
        self.llm = llm or LLMRouter()

    def expand(self, track_id: str, stage_id: str = "") -> list[dict[str, Any]]:
        """Generate 3–5 orthogonal new theoretical/blindspot perspectives, excluding recently dismissed ones."""
        with self.repo.connect() as con:
            tr = con.execute("SELECT * FROM tracks WHERE track_id = ?", (track_id,)).fetchone()
            if not tr:
                raise ValueError("未找到目标议题")
            existing_titles = {
                r["title"] for r in con.execute("SELECT title FROM topics WHERE track_id = ?", (track_id,)).fetchall()
            }
            dismissed_titles = {
                r["title"]
                for r in con.execute(
                    "SELECT title FROM perspective_suggestions WHERE track_id = ? AND adoption_status = 'dismissed'",
                    (track_id,),
                ).fetchall()
            }
            pending_existing = [
                self.repo._row_to_perspective(r)
                for r in con.execute(
                    "SELECT * FROM perspective_suggestions WHERE track_id = ? AND adoption_status = 'pending' ORDER BY created_at DESC",
                    (track_id,),
                ).fetchall()
            ]

        # Try real LLM if configured
        candidates = self._try_llm(dict(tr), existing_titles, dismissed_titles)
        if not candidates:
            base_pool = FRAMEWORK_CATALOG.get(track_id) or FRAMEWORK_CATALOG["ai"]
            candidates = [c for c in base_pool if c["title"] not in existing_titles and c["title"] not in dismissed_titles]
            if not candidates:
                candidates = [
                    {
                        "framework_name": "跨周期博弈论 · 竞争对手动态响应",
                        "title": f"围绕「{tr['name']}」的头部在位者反击路径与价格战边界",
                        "blindspot_reason": "当前议题侧重静态结构拆解，尚未推演头部在位者在利益受损后的降价、捆绑或自建反击策略。",
                        "proposed_questions": [f"在「{tr['name']}」方向上，龙头在位者最可能用哪 2 种低成本手段封杀新进入者？"],
                        "evidence_clues": ["建议结合跨议题交叉验证与行业历史反例补证"],
                        "decision_value": "提前识别竞争壁垒在动态博弈下的脆弱点。",
                    }
                ]

        # Deduplicate against already pending suggestions
        pending_titles = {p["title"] for p in pending_existing}
        created: list[dict[str, Any]] = []
        with self.repo.connect() as con:
            for c in candidates[:4]:
                if c["title"] in pending_titles:
                    continue
                sid = f"persp-{uuid.uuid4().hex[:8]}"
                con.execute(
                    """
                    INSERT INTO perspective_suggestions
                    (suggestion_id, track_id, stage_id, framework_name, title, blindspot_reason,
                     proposed_questions_json, evidence_clues_json, decision_value, adoption_status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')
                    """,
                    (
                        sid,
                        track_id,
                        stage_id,
                        c["framework_name"],
                        c["title"],
                        c["blindspot_reason"],
                        jdump(c.get("proposed_questions", [])),
                        jdump(c.get("evidence_clues", [])),
                        c.get("decision_value", ""),
                    ),
                )
                row = con.execute("SELECT * FROM perspective_suggestions WHERE suggestion_id = ?", (sid,)).fetchone()
                created.append(self.repo._row_to_perspective(row))

        return created + [p for p in pending_existing if p["suggestion_id"] not in {x["suggestion_id"] for x in created}]

    def _try_llm(self, track: dict, existing_titles: set[str], dismissed_titles: set[str]) -> list[dict[str, Any]] | None:
        if not self.llm.configured:
            return None
        # Feed REAL 21-domain coverage gaps & conflicts from DB so DeepSeek targets actual blindspots
        with self.repo.connect() as con:
            dom_rows = con.execute(
                """
                SELECT d.domain_id, d.name,
                       (SELECT COUNT(*) FROM hlg_relations r WHERE r.domain_id = d.domain_id AND r.track_ids_json LIKE ?) AS cnt
                FROM domains d WHERE d.is_extended = 0
                """,
                (f'%"{track["track_id"]}"%',),
            ).fetchall()
            cfs = con.execute("SELECT conflict_id, title FROM conflicts WHERE track_id = ?", (track["track_id"],)).fetchall()
        weak_doms = [f"{r['domain_id']} {r['name']}({r['cnt']}边)" for r in dom_rows if (r["cnt"] or 0) <= 5][:8]
        cf_txt = "；".join(f"{c['conflict_id']} {c['title']}" for c in cfs[:6])
        sys_p = (
            "你是顶级产业经济与战略研究框架专家。请基于该议题在底库中的真实覆盖盲区（弱覆盖战略域与未解分歧），"
            "输出 3-4 条高价值、相互正交、不与现有子题重复的新研究视角（必须明确经济学/管理学/产业组织理论锚点与具体可验证追问，拒绝空话套话）。\n"
            "严格输出 JSON：{\"perspectives\":[{\"framework_name\":\"理论框架名称\",\"title\":\"<=24字新视角标题\","
            "\"blindspot_reason\":\"为何当前框架遗漏了它\",\"proposed_questions\":[\"可验证追问1\",\"可验证追问2\"],"
            "\"evidence_clues\":[\"补证方向或现有线索\"],\"decision_value\":\"补齐后可能改变哪项关键战略决策\"}]}"
        )
        usr_p = (
            f"议题：{track['name']}（核心追问：{track['question']}）\n"
            f"战略待决线：{track.get('decision_line', '')}\n"
            f"已有子问题（禁重叠）：{', '.join(existing_titles)}\n"
            f"用户已驳回（禁重复）：{', '.join(dismissed_titles) or '无'}\n"
            f"当前底库弱覆盖/留空核心域：{', '.join(weak_doms) or '已广覆盖'}\n"
            f"现有核心冲突：{cf_txt or '无'}"
        )
        res = self.llm.chat_json(sys_p, usr_p, tier="heavy", temperature=0.3)
        if res and isinstance(res.get("perspectives"), list) and len(res["perspectives"]) >= 1:
            return [p for p in res["perspectives"] if p.get("title") and p.get("framework_name")]
        return None

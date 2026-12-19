"""Agent 8: Decision Simulation & Dynamic Cascade Advisor + New Question Auto-Scaffolder."""

from __future__ import annotations

from typing import Any

from backend.agents.hybrid_retriever import HybridRetriever
from backend.agents.llm_router import LLMRouter
from backend.agents.subquestion_decomposer import _ensure_question_title
from backend.db.repository import SrosRepository


class DecisionAdvisorAgent:
    def __init__(self, repo: SrosRepository, llm: LLMRouter | None = None):
        self.repo = repo
        self.llm = llm or LLMRouter()
        self.retriever = HybridRetriever(repo)

    def simulate_decision(
        self,
        *,
        track_id: str,
        target_type: str,
        target_id: str,
        target_title: str,
        options: list[str] | None = None,
    ) -> dict[str, Any]:
        """Pre-decision Red-vs-Blue executive brief grounded in full 9,290-edge HLG before the user clicks Confirm."""
        anchors = self.retriever.retrieve_anchors(target_title, track_ids=[track_id], top_k=5)
        rels = anchors["relations"][:6]
        opts_txt = " / ".join(options or ["推进执行", "设条件继续观察", "暂缓或否决"])

        if self.llm.configured:
            rel_txt = "\n".join(
                f"- [{r['relation_type']}|{r.get('entity_name') or '研究源'}] {r['source_cn']} -> {r['target_cn']}: {r['explanation_cn'][:120]}"
                for r in rels
            )
            sys_p = (
                "你是 Strategic Research OS 的决策推演参谋（Decision Advisor）。"
                "在老板点击拍板按钮前，用极简清晰的大白话给出「推荐倾向 + 红蓝军推演 + 拍板后必须盯死的止损指标」。\n"
                "严格输出 JSON：\n"
                '{"recommended_option":"最推荐的拍板选项名","one_line_reason":"一句话核心理由（<=55字）",'
                '"upside_if_right":"押对后的核心收益","trap_if_wrong":"最容易踩的隐蔽大坑（红军警示）",'
                '"kill_criteria":"必须同时写下的可量化止损/复盘触发条件","cascade_hint":"此拍板将如何改变下游子问题优先级"}'
            )
            usr_p = f"待决策项：{target_title}（类型：{target_type}）\n可选方案：{opts_txt}\n\n【相关底库证据】\n{rel_txt or '无'}"
            res = self.llm.chat_json(sys_p, usr_p, tier="heavy", temperature=0.2, max_tokens=1200)
            if res and res.get("recommended_option"):
                return {"ok": True, "engine_mode": f"deepseek_live ({self.llm.last_model_used})", "simulation": res}

        sup = [r for r in rels if r["relation_type"] not in ("Challenges", "Shifts-Constraint")]
        chg = [r for r in rels if r["relation_type"] in ("Challenges", "Shifts-Constraint")]
        return {
            "ok": True,
            "engine_mode": "local_decision_advisor",
            "simulation": {
                "recommended_option": (options[0] if (options and len(sup) > len(chg)) else "设条件继续观察"),
                "one_line_reason": f"底库命中 {len(sup)} 条支撑证据与 {len(chg)} 条反证，建议先小步设条件验证再重注。",
                "upside_if_right": sup[0]["explanation_cn"][:110] if sup else "可率先卡住高壁垒细分生态位与先发客户通道。",
                "trap_if_wrong": chg[0]["explanation_cn"][:110] if chg else "警惕验证周期超预期与未核实的账面指标误导资源错配。",
                "kill_criteria": "设定 6–12 个月定量验证里程碑（真实付费订单 / 独立复测误差 / 扣非现金流），未达标即自动转向。",
                "cascade_hint": "拍板后系统将自动刷新当前问题状态，并在下游子问题与关联跨议题上标注联动提示。",
            },
        }

    def scaffold_new_question(self, *, name: str, question: str, short_verdict: str = "") -> dict[str, Any]:
        """Auto-scaffold initial 2 stages + 4 orthogonal L1 sub-questions when user creates a new strategic question on Home."""
        if self.llm.configured:
            sys_p = (
                "你是顶级战略研究架构师。用户刚刚在首页创建了一个全新的顶层战略研究问题。"
                "请用**完全没有看过的人 30 秒也能看懂**的清晰框架，把它拆成 2 个一级阶段（每阶段 2 个正交子问题，共 4 个子问题）以及 1 句战略待决线与 1 条止损条件。\n"
                "【铁律】每个子问题的 title 必须是明确具体的中文问句（以「？」结尾），绝不能写既不是问题也不是结论的名词短语；short_verdict 必须是直给判断的一句话结论。\n"
                "严格输出 JSON：\n"
                '{"short_verdict":"<=42字初始一句结论","decision_line":"战略待决：核心需要在哪几个选项之间拍板？",'
                '"stop_condition":"停止/转向条件：出现什么量化信号时立刻叫停？",'
                '"stages":[{"code":"01","label":"<=10字阶段名","question":"本阶段核心追问（以？结尾）","short_verdict":"本阶段一句话初步结论（直给判断，勿与split_rationale重复）","split_rationale":"为什么先看这一步（1句拆解逻辑）",'
                '"topics":[{"title":"<=26字明确问句且以？结尾","split_dimension":"<=12字拆解逻辑维度","short_verdict":"一句话初步结论","headline":"核心判断句","summary":"80-120字通俗说明","counter_headline":"主要反面风险","counter_summary":"什么情况下会错"}]}]}'
            )
            usr_p = f"新议题名称：{name}\n核心研究问题：{question}\n用户初始直觉：{short_verdict or '暂无，请帮我客观拆解'}"
            res = self.llm.chat_json(sys_p, usr_p, tier="heavy", temperature=0.3, max_tokens=2200)
            if res and isinstance(res.get("stages"), list) and len(res["stages"]) >= 1:
                for st in res["stages"]:
                    if isinstance(st, dict):
                        st["question"] = _ensure_question_title(st.get("question") or question)
                        if not st.get("short_verdict"):
                            st["short_verdict"] = "待结合下级子问题实证后形成阶段定论"
                        for tp in st.get("topics") or []:
                            if isinstance(tp, dict):
                                tp["title"] = _ensure_question_title(tp.get("title") or "")
                return {"ok": True, "engine_mode": f"deepseek_live ({self.llm.last_model_used})", "scaffold": res}

        return {
            "ok": True,
            "engine_mode": "local_framework_scaffold",
            "scaffold": {
                "short_verdict": short_verdict or f"围绕「{name}」已拆出需求/供给与商业化/风险两大核心检验面，待补齐一手数据验证",
                "decision_line": f"战略待决：关于「{name}」，当前应立即投入资源切入、小步验证关键前提，还是暂缓观望？",
                "stop_condition": "停止/转向条件：若核心付费前提或关键技术瓶颈在 6 个月内无法拿到真实客户/实验验证，则果断暂缓。",
                "stages": [
                    {
                        "code": "01",
                        "label": "真问题与核心瓶颈",
                        "question": f"「{name}」最核心的刚需与真实卡脖子环节在哪里？",
                        "short_verdict": "需同时核验下游付费刚需与上游不可替代壁垒，缺一不可",
                        "split_rationale": "按「需求侧刚需 × 供给侧壁垒」正交拆开，避免把伪需求或已商品化环节误判为机会。",
                        "topics": [
                            {
                                "title": f"「{name}」下游是否存在不得不买单的硬性刚需痛点？",
                                "split_dimension": "需求侧刚需验证",
                                "short_verdict": "需区分客户「口头感兴趣」与「真金白银签单」的预算边界，优先核验硬性痛点",
                                "headline": "优先核验客户是否面临不得不解决的硬性痛点（成本/合规/性能墙）。",
                                "summary": f"针对「{question}」，先拆解谁是最终买单人、现有替代方案是什么、切换成本有多高。",
                                "counter_headline": "警惕“听起来很酷但客户不愿付费”的伪需求",
                                "counter_summary": "若无明确付费预算归口或 ROI 回本周期超过 24 个月，落地将大幅低于预期。",
                            },
                            {
                                "title": f"「{name}」真正的供给卡脖子瓶颈在哪？哪些环节已商品化？",
                                "split_dimension": "供给侧壁垒验证",
                                "short_verdict": "识别真正卡住行业放量的核心短板，而非追捧已被开源拉平的浅层环节",
                                "headline": "判断价值最终留存在算法、数据、硬件还是渠道交付环节。",
                                "summary": "对照产业链上下游毛利率分布，找出议价能力最强且不易被大厂免费替代的生态位。",
                                "counter_headline": "上游巨头开源或纵向一体化可能迅速吞噬中间层利润",
                                "counter_summary": "必须提前检验该环节是否具备专有数据、工作流入口或工程认证壁垒。",
                            },
                        ],
                    },
                    {
                        "code": "02",
                        "label": "商业闭环与拍板行动",
                        "question": f"「{name}」怎么赚钱？什么条件下应该拍板推进或果断放弃？",
                        "short_verdict": "毛利与回本周期决定能否跑通现金流，投入前必须先写死量化止损红线",
                        "split_rationale": "按「单位经济变现账 × 红军反证止损线」正交拆分，直接服务最终拍板。",
                        "topics": [
                            {
                                "title": f"「{name}」最匹配的收费模式是什么？扣非毛利与现金流算得平吗？",
                                "split_dimension": "单位经济与变现",
                                "short_verdict": "定价模型必须服从下游行业真实毛利率与采购习惯，严防低毛利定制陷阱",
                                "headline": "拆解单客获取成本、交付毛利与回款周期，防范重定制陷阱。",
                                "summary": "对比软件订阅、硬件交付、项目制分成等不同收费路径的现金流拐点。",
                                "counter_headline": "账面合同额或高估值融资不等于健康净现金流",
                                "counter_summary": "若重资产折旧过高或非标定制占比过大，规模扩张反而放大亏损。",
                            },
                            {
                                "title": f"「{name}」在什么条件下会证伪？必须写死哪几条止损红线？",
                                "split_dimension": "风险控制与拍板",
                                "short_verdict": "写清最可能失败的 2–3 种情形与 6–12 个月量化观察信号，防范沉没成本",
                                "headline": "在投入重资源前，先定义清晰的小步验证里程碑与撤退阈值。",
                                "summary": "汇总国内外标杆成败案例对照，提炼可复用规律与不可照搬的差异边界。",
                                "counter_headline": "单一乐观叙事与幸存者偏误是战略误判的最大源头",
                                "counter_summary": "建议对核心假设强制执行一次「红军挑刺」，再做最终拍板。",
                            },
                        ],
                    },
                ],
            },
        }

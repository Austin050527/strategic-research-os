"""F-05 Dynamic Impact Analyzer Agent — 3-Stage Funnel, 5-Way Classification & Silent Noise Suppression."""

from __future__ import annotations

import re
import uuid
from typing import Any

from backend.agents.hybrid_retriever import HybridRetriever
from backend.agents.llm_router import LLMRouter
from backend.db.repository import SrosRepository, jdump

IMPACT_THRESHOLD = 0.65

REFUTE_PATTERNS = [
    r"反例|证伪|误判|失败|崩盘|归零|破产|低于|跌至|不及预期|推翻|撤回|造假|虚假|仅\s*0\.\d+x|滞后|亏损|高折旧|断层|暂停扩张|收紧采购|拒绝共享|锁死",
]
SUPPLEMENT_PATTERNS = [
    r"边界|前提|例外|压至|降至|突破|新规|禁令|死线|替代|双轨|合同条款|细分|适用|局限|补充|条件|多模态|联用",
]
EMERGE_PATTERNS = [
    r"新范式|新切口|新模式|首次出现|蓝海|新兴|尚未覆盖|全新品类|颠覆性|结构性缺口|新视角|新监管|新标准",
]
SUPPORT_PATTERNS = [
    r"证实|验证|再次印证|符合预期|同比增|提速|降本|首盈|量产交付|续约|复购|独立复核确认|审计证实",
]
NOISE_PATTERNS = [
    r"常规|微调|品牌焕新|转载|旧闻|峰会.*落幕|通稿|公关|发布会花絮|获奖|融资传闻未证实|日常维护|UI\s*更新|海报|宣传片",
]


class ImpactAnalyzerAgent:
    def __init__(self, repo: SrosRepository, llm: LLMRouter | None = None):
        self.repo = repo
        self.llm = llm or LLMRouter()
        self.retriever = HybridRetriever(repo)

    def analyze_intake(
        self,
        *,
        intake_id: str,
        doc_id: str,
        title: str,
        text: str,
        evidence_grade: str = "B-机构自报",
        track_ids: list[str] | None = None,
        persist_proposal: bool = True,
    ) -> dict[str, Any]:
        """Classify new material into supports/refutes/supplements/emerges/no_impact and create pending proposal only if material."""
        anchors = self.retriever.retrieve_anchors(f"{title}\n{text[:2500]}", track_ids=track_ids, top_k=6)
        top_block = anchors["blocks"][0] if anchors["blocks"] else None

        # Try real LLM first when configured
        llm_res = self._try_llm(title, text, evidence_grade, anchors)
        if llm_res:
            result = llm_res
        else:
            result = self._deterministic_analyze(title, text, evidence_grade, anchors)

        classification = result["classification"]
        score = float(result["impact_score"])
        hits_invalidation = bool(result.get("hits_invalidation_trigger"))

        # Enforce hard silent-noise threshold
        should_alert = (classification != "no_impact") and (score >= IMPACT_THRESHOLD or hits_invalidation or classification == "refutes")
        if classification == "supports" and score < 0.72 and evidence_grade not in ("A-已核实事实",):
            should_alert = False
            classification = "no_impact"
            result["classification"] = "no_impact"
            result["reason"] = "属于低优先级重复支持信号且非一级核实来源，已静默归档不打扰用户。"

        proposal = None
        if should_alert and persist_proposal and top_block:
            target_block = next((b for b in anchors["blocks"] if b["block_id"] == result.get("target_block_id")), top_block)
            priority = "high" if (classification == "refutes" or hits_invalidation or score >= 0.85) else "medium"
            affected_xls = [xl["link_id"] for xl in anchors["cross_links"][:3]]

            # Extract quote snippet directly from text
            quote = result.get("quote_snippet") or text.strip()[:220]
            # Create a traceable HLG relation for this new evidence
            rel_id = f"ING-REL-{uuid.uuid4().hex[:8]}"
            rel_type = {
                "refutes": "Challenges",
                "supplements": "Shifts-Constraint",
                "emerges": "Emerges-From",
                "supports": "Validates",
            }.get(classification, "Signals")
            with self.repo.connect() as con:
                con.execute(
                    """
                    INSERT INTO hlg_relations (
                        rel_id, doc_id, entity_id, domain_id, track_ids_json,
                        source_key, source_cn, source_layer, target_key, target_cn, target_layer,
                        relation_type, stance, is_high_signal, evidence_grade, confidence,
                        explanation_cn, quote_snippet, rationale_tau_json, status
                    ) VALUES (?, ?, NULL, '10', ?, ?, ?, 'T1', ?, ?, 'T2', ?, ?, 1, ?, ?, ?, ?, ?, 'active')
                    """,
                    (
                        rel_id,
                        doc_id,
                        jdump([target_block["track_id"]]),
                        f"INTAKE:{intake_id}",
                        title[:44],
                        f"BLK:{target_block['block_id']}",
                        target_block["headline"][:44],
                        rel_type,
                        "challenges" if classification == "refutes" else "supports",
                        evidence_grade,
                        min(max(score, 0.5), 0.98),
                        result["reason"][:280],
                        quote[:260],
                        jdump({
                            "mechanism": result["reason"][:180],
                            "preconditions": f"来源等级：{evidence_grade}；命中目标：{target_block['topic_title']}",
                            "invalidation_trigger": "若后续更大样本或独立审计复核证伪该新情报。",
                        }),
                    ),
                )

            proposal = self.repo.create_change_proposal({
                "intake_id": intake_id,
                "track_id": target_block["track_id"],
                "target_type": "conclusion_block",
                "target_id": target_block["block_id"],
                "impact_type": classification,
                "impact_score": round(score, 2),
                "priority": priority,
                "proposed_snapshot": {
                    "headline": result["proposed_headline"],
                    "summary": result["proposed_summary"],
                    "status": "challenged" if classification == "refutes" else target_block["status"],
                    "gap_note": target_block.get("gap_note", ""),
                },
                "reason_and_evidence": {
                    "reason": result["reason"],
                    "quote_snippet": quote,
                    "evidence_grade": evidence_grade,
                    "source_title": title,
                    "doc_id": doc_id,
                    "new_rel_ids": [rel_id],
                },
                "affected_cross_links": affected_xls,
            })

        # Update intake_items status
        new_status = "impact_analyzed" if should_alert else "silently_archived"
        with self.repo.connect() as con:
            con.execute(
                "UPDATE intake_items SET pipeline_status = ?, impact_summary_json = ? WHERE intake_id = ?",
                (new_status, jdump({"classification": classification, "impact_score": round(score, 2), "reason": result["reason"], "alerted": should_alert}), intake_id),
            )

        return {
            "intake_id": intake_id,
            "classification": classification,
            "impact_score": round(score, 2),
            "alerted": should_alert,
            "reason": result["reason"],
            "proposal": proposal,
            "affected_cross_links": [xl["link_id"] for xl in anchors["cross_links"][:3]],
        }

    def _try_llm(self, title: str, text: str, grade: str, anchors: dict[str, Any]) -> dict[str, Any] | None:
        if not self.llm.configured or not anchors["blocks"]:
            return None
        blk_ctx = "\n".join(
            f"- [{b['block_id']}] ({b['track_name']}·{b['topic_title']}·{b['slot_label']}) {b['headline']} | {b['summary'][:120]}"
            for b in anchors["blocks"][:5]
        )
        sys_p = (
            "你是战略研究智能体的动态影响分析器。请严格区分实质性新证据与无影响噪音，输出合法 JSON："
            '{"classification":"supports|refutes|supplements|emerges|no_impact","impact_score":0.0-1.0,'
            '"hits_invalidation_trigger":bool,"target_block_id":"...","reason":"...","quote_snippet":"原文关键句",'
            '"proposed_headline":"<=36字建议结论","proposed_summary":"1-2句建议论据"}。'
            "铁律：重复共识/公关水文一律标 no_impact 且 impact_score < 0.4；绝不把融资额混写为实收 DPI。"
        )
        usr_p = f"新资讯标题：{title}\n来源等级：{grade}\n正文摘录：{text[:2200]}\n\n最相关既有判断：\n{blk_ctx}"
        res = self.llm.chat_json(sys_p, usr_p, tier="light")
        if res and res.get("classification") in ("supports", "refutes", "supplements", "emerges", "no_impact"):
            return res
        return None

    def _deterministic_analyze(self, title: str, text: str, grade: str, anchors: dict[str, Any]) -> dict[str, Any]:
        combined = f"{title}\n{text}"
        top_b = anchors["blocks"][0] if anchors["blocks"] else None
        top_sim = top_b["similarity"] if top_b else 0.0

        noise_hit = any(re.search(p, combined, re.IGNORECASE) for p in NOISE_PATTERNS)
        refute_hits = sum(1 for p in REFUTE_PATTERNS if re.search(p, combined, re.IGNORECASE))
        supp_hits = sum(1 for p in SUPPLEMENT_PATTERNS if re.search(p, combined, re.IGNORECASE))
        emerge_hits = sum(1 for p in EMERGE_PATTERNS if re.search(p, combined, re.IGNORECASE))
        support_hits = sum(1 for p in SUPPORT_PATTERNS if re.search(p, combined, re.IGNORECASE))
        has_quant = bool(re.search(r"\d+(?:\.\d+)?%|\$\d+|\d+\s*(?:亿|倍|个月|年|x|W)", combined))

        # Check explicit noise or very weak domain relevance
        if noise_hit and refute_hits == 0 and not has_quant:
            return {
                "classification": "no_impact",
                "impact_score": 0.18,
                "hits_invalidation_trigger": False,
                "target_block_id": top_b["block_id"] if top_b else "",
                "reason": "命中公关通稿/重复旧闻特征且缺乏新实证数据，对现有判断无实质影响，已静默过滤不打扰。",
                "quote_snippet": text[:180],
                "proposed_headline": "",
                "proposed_summary": "",
            }

        if top_sim < 0.035 and refute_hits == 0 and emerge_hits == 0:
            return {
                "classification": "no_impact",
                "impact_score": 0.22,
                "hits_invalidation_trigger": False,
                "target_block_id": top_b["block_id"] if top_b else "",
                "reason": "与既有三大议题核心判断及成立前提关联极弱，未构成实质性影响，已静默归档。",
                "quote_snippet": text[:180],
                "proposed_headline": "",
                "proposed_summary": "",
            }

        # Check DPI/valuation conflation guard
        if re.search(r"融资|估值", combined) and re.search(r"Studio|孵化", combined, re.IGNORECASE) and not re.search(r"DPI|实收现金|审计", combined, re.IGNORECASE):
            if refute_hits == 0:
                return {
                    "classification": "no_impact",
                    "impact_score": 0.35,
                    "hits_invalidation_trigger": False,
                    "target_block_id": top_b["block_id"] if top_b else "",
                    "reason": "仅披露账面融资估值而缺实收现金（DPI）与失败样本，不构成推翻 Studio 净回报缺口的实质证据，已静默归档。",
                    "quote_snippet": text[:180],
                    "proposed_headline": "",
                    "proposed_summary": "",
                }

        # Rank signal direction
        base_score = min(0.55 + top_sim * 1.4 + (0.12 if has_quant else 0.0) + (0.08 if grade == "A-已核实事实" else 0.0), 0.96)
        if refute_hits > 0:
            cls = "refutes"
            score = max(base_score, 0.82)
            reason = f"新资讯提供直接反证或约束冲击信号，动摇「{top_b['topic_title']}」的既有前提，建议审阅并收紧判断边界。"
            prop_h = f"【新增反证预警】{top_b['headline'][:28]}"
            prop_s = f"{top_b['summary']} 最新依据提示：{title}——{text[:110].strip()}。"
        elif emerge_hits > 0:
            cls = "emerges"
            score = max(base_score, 0.76)
            reason = f"新资讯揭示当前议题树尚未充分展开的新现象/切口，建议纳入「{top_b['topic_title']}」作为新视角补充。"
            prop_h = top_b["headline"]
            prop_s = f"{top_b['summary']} 新增演进信号：{title}，提示需扩展对应子维度评估。"
        elif supp_hits > 0:
            cls = "supplements"
            score = max(base_score, 0.74)
            reason = f"新资讯补充了「{top_b['topic_title']}」的关键适用边界或量化条件，未推翻原结论但建议细化前提。"
            prop_h = top_b["headline"]
            prop_s = f"{top_b['summary']} 补充边界（{grade}）：{title}——{text[:100].strip()}。"
        elif support_hits > 0 and (has_quant or grade == "A-已核实事实"):
            cls = "supports"
            score = max(base_score, 0.74)
            reason = f"来自独立来源的新量化/实证数据进一步支撑「{top_b['topic_title']}」既有判断，建议一键挂载依据。"
            prop_h = top_b["headline"]
            prop_s = f"{top_b['summary']} 新增佐证：{title}。"
        else:
            cls = "no_impact"
            score = min(base_score * 0.55, 0.45)
            reason = "虽与议题领域相关，但未带来新的量化数据、反例或前提边界变化，已静默归档不打扰。"
            prop_h = ""
            prop_s = ""

        return {
            "classification": cls,
            "impact_score": round(score, 2),
            "hits_invalidation_trigger": cls == "refutes",
            "target_block_id": top_b["block_id"] if top_b else "",
            "reason": reason,
            "quote_snippet": text.strip()[:220],
            "proposed_headline": prop_h,
            "proposed_summary": prop_s,
        }

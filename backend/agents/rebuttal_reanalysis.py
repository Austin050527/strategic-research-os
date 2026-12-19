"""F-07 Rebuttal & Conflict Reanalysis Agent — Non-Sycophantic Re-evaluation + Pending Diff Proposal (Zero Overwrite)."""

from __future__ import annotations

import re
import uuid
from typing import Any

from backend.agents.hybrid_retriever import HybridRetriever
from backend.agents.llm_router import LLMRouter
from backend.db.repository import SrosRepository, jdump, jload

EVIDENCE_GROUNDING_HINTS = [
    r"\d+(?:\.\d+)?%|\$\d+|\d+\s*(?:亿|万|倍|个月|年|x|W)|审计|财报|论文|实验数据|对照实验|复核|合同|实测|披露|样本|访谈纪要",
]


class RebuttalReanalysisAgent:
    def __init__(self, repo: SrosRepository, llm: LLMRouter | None = None):
        self.repo = repo
        self.llm = llm or LLMRouter()
        self.retriever = HybridRetriever(repo)

    def run_rebuttal(
        self,
        *,
        track_id: str,
        target_type: str,
        target_id: str,
        rebuttal_type: str,
        user_argument: str,
        attached_text: str = "",
        attached_intake_id: str | None = None,
        actor: str = "战略负责人",
    ) -> dict[str, Any]:
        """Re-analyze a conclusion block / hypothesis / conflict against user rebuttal. NEVER overwrites confirmed record."""
        with self.repo.connect() as con:
            before_snap = self.repo._load_target_snapshot(con, target_type, target_id)
            if not before_snap:
                raise ValueError("未找到目标判断对象")

        query = f"{before_snap.get('headline') or before_snap.get('title', '')}\n{user_argument}\n{attached_text[:1000]}"
        anchors = self.retriever.retrieve_anchors(query, track_ids=[track_id], top_k=5)
        affected_xls = [xl["link_id"] for xl in anchors["cross_links"][:3]]

        llm_res = self._try_llm(before_snap, rebuttal_type, user_argument, attached_text, anchors)
        analysis = llm_res or self._deterministic_reanalyze(before_snap, target_type, target_id, rebuttal_type, user_argument, attached_text, anchors)

        rebuttal_id = f"reb-{uuid.uuid4().hex[:10]}"
        # Generate a pending_review change_proposal (strictly preserving confirmed original!)
        proposal = self.repo.create_change_proposal({
            "intake_id": attached_intake_id,
            "rebuttal_id": rebuttal_id,
            "track_id": track_id,
            "target_type": target_type,
            "target_id": target_id,
            "impact_type": "refutes" if analysis["substantive_revision"] else "supplements",
            "impact_score": 0.88 if analysis["substantive_revision"] else 0.72,
            "priority": "high" if analysis["substantive_revision"] else "medium",
            "before_snapshot": before_snap,
            "proposed_snapshot": analysis["proposed_snapshot"],
            "reason_and_evidence": {
                "reason": analysis["direct_response"],
                "rebuttal_type": rebuttal_type,
                "user_argument": user_argument,
                "stance_assessment": analysis["stance_assessment"],
                "unresolved_tension": analysis["unresolved_tension"],
                "evidence_grade": "D-内部观点" if not attached_text else "B-机构自报",
                "source_title": f"用户原位质疑重分析（{rebuttal_type}）",
            },
            "affected_cross_links": affected_xls,
        })

        messages = [
            {"role": "user", "rebuttal_type": rebuttal_type, "content": user_argument, "attached_snippet": attached_text[:300]},
            {"role": "assistant", "analysis": analysis, "proposal_id": proposal["proposal_id"]},
        ]
        with self.repo.connect() as con:
            con.execute(
                """
                INSERT INTO rebuttal_threads
                (rebuttal_id, track_id, target_type, target_id, rebuttal_type, user_argument,
                 attached_intake_id, messages_json, generated_proposal_id, created_by)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rebuttal_id,
                    track_id,
                    target_type,
                    target_id,
                    rebuttal_type,
                    user_argument,
                    attached_intake_id,
                    jdump(messages),
                    proposal["proposal_id"],
                    actor,
                ),
            )

        return {
            "rebuttal_id": rebuttal_id,
            "analysis": analysis,
            "proposal": proposal,
            "affected_cross_links": affected_xls,
            "supporting_relations": anchors["relations"][:6],
        }

    def follow_up(self, rebuttal_id: str, message: str, actor: str = "战略负责人") -> dict[str, Any]:
        """Support multi-turn follow-up on an existing rebuttal thread and emit an updated pending proposal."""
        with self.repo.connect() as con:
            row = con.execute("SELECT * FROM rebuttal_threads WHERE rebuttal_id = ?", (rebuttal_id,)).fetchone()
            if not row:
                raise ValueError("未找到该质疑重分析线程")
            prev_msgs = jload(row["messages_json"], [])
            combined_arg = f"{row['user_argument']}\n【追加质疑】：{message}"

        res = self.run_rebuttal(
            track_id=row["track_id"],
            target_type=row["target_type"],
            target_id=row["target_id"],
            rebuttal_type=f"{row['rebuttal_type']} · 追问",
            user_argument=combined_arg,
            actor=actor,
        )
        prev_msgs.append({"role": "user", "content": message})
        prev_msgs.append({"role": "assistant", "analysis": res["analysis"], "proposal_id": res["proposal"]["proposal_id"]})
        with self.repo.connect() as con:
            con.execute(
                "UPDATE rebuttal_threads SET messages_json = ?, generated_proposal_id = ? WHERE rebuttal_id = ?",
                (jdump(prev_msgs), res["proposal"]["proposal_id"], rebuttal_id),
            )
        return {**res, "parent_rebuttal_id": rebuttal_id, "messages": prev_msgs}

    def _try_llm(
        self,
        before_snap: dict[str, Any],
        rebuttal_type: str,
        user_argument: str,
        attached_text: str,
        anchors: dict[str, Any],
    ) -> dict[str, Any] | None:
        if not self.llm.configured:
            return None
        rel_ctx = "\n".join(
            f"- [{r['rel_id']}|{r['relation_type']}|{r['evidence_grade']}] {r['source_cn']} -> {r['target_cn']}: {r['explanation_cn'][:130]}"
            for r in anchors["relations"][:6]
        )
        sys_p = (
            "你是战略研究智能体的「分歧复核与反拍马屁重分析引擎」。\n"
            "【四条铁律】：\n"
            "1) 如果用户反驳提供了具体数据、案例或指出了真实逻辑漏洞，必须坦诚承认盲区并收紧判断边界；\n"
            "2) 如果用户反驳没有量化证据、纯属情绪判断或片面武断（例如“肯定完全错了/一定优于”），**绝不无脑顺从拍马屁**，必须客观引用下方真实 HLG 证据说明原判断在何种前提下仍成立，并将 stance_assessment 严格标为「证据不足·维持分歧」且 substantive_revision=false；\n"
            "3) 绝不把融资额/账面估值写成实收现金回报(DPI)；不强行选边，坦诚标出未决分歧与待补一手数据；\n"
            "4) 输出严格 JSON："
            '{"substantive_revision":bool,"stance_assessment":"采纳修订|部分采纳·细化边界|证据不足·维持分歧",'
            '"direct_response":"客观有依据的回应（引用具体机构/HLG边）","impact_scope":"受影响范围与跨议题传导",'
            '"unresolved_tension":"仍存分歧或待补一手数据",'
            '"proposed_snapshot":{"headline":"...","summary":"...","status":"contested|challenged|gap"}}'
        )
        usr_p = (
            f"原已确认内容：{jdump(before_snap)}\n质疑类型：{rebuttal_type}\n"
            f"用户反驳：{user_argument}\n附加资料：{attached_text[:1200]}\n相关 HLG 证据：\n{rel_ctx}"
        )
        res = self.llm.chat_json(sys_p, usr_p, tier="heavy")
        if res and isinstance(res.get("proposed_snapshot"), dict) and res.get("direct_response"):
            return res
        return None

    def _deterministic_reanalyze(
        self,
        before_snap: dict[str, Any],
        target_type: str,
        target_id: str,
        rebuttal_type: str,
        user_argument: str,
        attached_text: str,
        anchors: dict[str, Any],
    ) -> dict[str, Any]:
        combined = f"{user_argument} {attached_text}"
        has_grounding = bool(re.search(EVIDENCE_GROUNDING_HINTS[0], combined, re.IGNORECASE)) or len(attached_text.strip()) > 60
        is_sweeping_claim = bool(re.search(r"肯定|必然|完全错了|绝对|一定优于|随便|我觉得就行", user_argument)) and not has_grounding

        top_rels = anchors["relations"][:3]
        rel_summary = "；".join(f"[{r['relation_type']}] {r['source_cn']}→{r['target_cn']}" for r in top_rels) or "已核查当前锁定 HLG 边集"

        if is_sweeping_claim or not has_grounding:
            # Non-sycophantic response!
            stance = "证据不足·维持分歧"
            substantive = False
            direct = (
                f"已收到您关于「{rebuttal_type}」的反驳观点，但当前质疑尚未附带可核验的定量样本或独立来源。"
                f"对照底库既有 HLG 证据（{rel_summary}），原判断在既有前提下仍具实证基础，不宜直接推翻；"
                "建议将其作为「待验证分歧条件」补入边界说明，待补齐一手数据后再决定是否反转结论。"
            )
            tension = "用户直觉反驳（D-内部观点）与既有外部实证存在张力，需补齐一手对照样本方能裁决，系统不强行选边。"
        else:
            stance = "部分采纳·细化边界" if rebuttal_type in ("前提不成立", "证据口径有误") else "采纳修订"
            substantive = True
            direct = (
                f"您的「{rebuttal_type}」反驳点出了原判断的关键前提盲区，且提供了具体依据/案例线索。"
                f"反向核查底库 HLG（{rel_summary}）后，建议保留原事实底座的同时收紧结论表述与适用条件，并同步标红受影响的跨议题关联。"
            )
            tension = "原判断与新反驳依据在适用边界上仍存在条件性张力，建议保留双方证据链并持续跟踪验证。"

        if target_type == "hypothesis":
            proposed = {
                "title": before_snap.get("title", ""),
                "premise": f"{before_snap.get('premise', '')}【经质疑细化前提：{user_argument[:70]}】",
                "plan": f"{before_snap.get('plan', '')}；同步核验用户提出的反例口径。",
            }
        elif target_type == "conflict":
            proposed = {
                "title": before_snap.get("title", ""),
                "root_cause": f"{before_snap.get('root_cause', '')}【补充质疑维度：{user_argument[:70]}】",
                "verification_action": f"{before_snap.get('verification_action', '')}；纳入最新质疑条件复核。",
                "status": "contested",
            }
        else:
            old_h = before_snap.get("headline", "")
            old_s = before_snap.get("summary", "")
            proposed = {
                "headline": old_h if not substantive else f"{old_h.rstrip('。')}（需按新质疑前提限定边界）。",
                "summary": f"{old_s} 【质疑重分析补充（{stance}）】：{user_argument[:120]}。",
                "status": "contested" if before_snap.get("status") != "gap" else "gap",
                "gap_note": before_snap.get("gap_note", ""),
            }

        return {
            "substantive_revision": substantive,
            "stance_assessment": stance,
            "direct_response": direct,
            "impact_scope": f"直接影响目标 {target_id}，联动检查 {len(anchors['cross_links'])} 条跨议题验证链路。",
            "unresolved_tension": tension,
            "proposed_snapshot": proposed,
        }

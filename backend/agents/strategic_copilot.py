"""Strategic Copilot Agent — Free-Form Executive Q&A Grounded in ALL 9,290 HLG Edges, 8 Conflicts & 31 AI4M Companies."""

from __future__ import annotations

from typing import Any

from backend.agents.hybrid_retriever import HybridRetriever
from backend.agents.llm_router import LLMRouter
from backend.db.repository import SrosRepository, jload


class StrategicCopilotAgent:
    def __init__(self, repo: SrosRepository, llm: LLMRouter | None = None):
        self.repo = repo
        self.llm = llm or LLMRouter()
        self.retriever = HybridRetriever(repo)

    def ask(
        self,
        *,
        question: str,
        track_scope: str = "all",
        mode: str = "standard",  # standard | red_team
    ) -> dict[str, Any]:
        """Answer any strategic question with 4-part HLG-cited brief + clickable citations (supports Red-Team mode)."""
        track_ids = None if track_scope == "all" else [track_scope]
        anchors = self.retriever.retrieve_anchors(question, track_ids=track_ids, top_k=6)

        # Also pull matching companies/orgs from organizations_and_players
        entities_ctx = self._retrieve_entities(question)
        cited_rels = anchors["relations"][:8]
        cited_blocks = anchors["blocks"][:5]
        cited_conflicts = anchors["conflicts"][:3]

        llm_res = self._try_deepseek(question, mode, cited_blocks, cited_rels, cited_conflicts, entities_ctx, anchors["cross_links"])
        if llm_res:
            answer = llm_res
            engine_mode = f"deepseek_live ({self.llm.last_model_used})"
        else:
            answer = self._deterministic_answer(question, mode, cited_blocks, cited_rels, cited_conflicts, entities_ctx)
            engine_mode = "local_hlg_fallback"

        return {
            "ok": True,
            "mode": mode,
            "engine_mode": engine_mode,
            "latency_ms": self.llm.last_latency_ms if llm_res else 12,
            "answer": answer,
            "cited_relations": cited_rels[:6],
            "cited_blocks": [
                {
                    "block_id": b["block_id"],
                    "track_id": b["track_id"],
                    "stage_id": b["stage_id"],
                    "topic_id": b["topic_id"],
                    "track_name": b["track_name"],
                    "topic_title": b["topic_title"],
                    "headline": b["headline"],
                    "status": b["status"],
                }
                for b in cited_blocks[:4]
            ],
            "cited_entities": entities_ctx[:4],
        }

    def _retrieve_entities(self, question: str) -> list[dict[str, Any]]:
        import re
        import unicodedata

        def _norm(s: str) -> str:
            return "".join(c for c in unicodedata.normalize("NFKD", (s or "").lower()) if not unicodedata.combining(c))

        q = _norm(question.strip())
        q_tokens = [t for t in re.findall(r"[a-z0-9]{3,}|[\u4e00-\u9fff]{2,}", q) if t not in {"ai4m", "什么", "为什么", "对比", "模型", "公司", "材料", "如何", "哪个"}]
        with self.repo.connect() as con:
            rows = con.execute(
                "SELECT entity_id, name, en_name, entity_type, tier, profile_fact, pricing_ledger, gene_diff FROM organizations_and_players WHERE entity_type = 'company' OR relation_count >= 50"
            ).fetchall()
        scored = []
        for r in rows:
            d = dict(r)
            nm = _norm(d["name"])
            en = _norm(d["en_name"])
            en_words = [w for w in re.findall(r"[a-z0-9]{4,}", f"{nm} {en}") if w not in {"labs", "tech", "materials", "sciences", "research", "group", "ventures", "capital", "fund", "corp", "inc"}]
            sc = 0
            if nm and len(nm) >= 2 and nm in q:
                sc += 6
            if en and len(en) >= 3 and en in q:
                sc += 6
            for w in en_words:
                if w in q:
                    sc += 5
            for tk in q_tokens:
                if tk in nm or tk in en:
                    sc += 4
                elif tk in _norm(d["profile_fact"] + " " + d["pricing_ledger"]):
                    sc += 1
            if sc >= 4:
                scored.append((sc, d))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [d for _, d in scored[:5]]

    def _try_deepseek(
        self,
        question: str,
        mode: str,
        blocks: list[dict],
        rels: list[dict],
        conflicts: list[dict],
        entities: list[dict],
        xlinks: list[dict],
    ) -> dict[str, Any] | None:
        if not self.llm.configured:
            return None
        blk_txt = "\n".join(
            f"- [{b['track_name']}·{b['topic_title']}·{b['status']}] {b['headline']} | {b['summary'][:140]}"
            for b in blocks
        )
        rel_txt = "\n".join(
            f"- [#{r['rel_id']} | {r['relation_type']} | {r.get('entity_name') or '研究源'} | {r.get('evidence_grade')}] "
            f"{r['source_cn']} -> {r['target_cn']}: {r['explanation_cn'][:150]} "
            f"(前提:{r.get('rationale_tau', {}).get('preconditions', '')[:60]})"
            for r in rels
        )
        cf_txt = "\n".join(f"- [{c['conflict_id']}] {c['title']}（分水岭：{c['root_cause'][:100]}）" for c in conflicts)
        ent_txt = "\n".join(f"- {e['name']}（{e['tier']}）：{e['profile_fact'][:120]}｜收费：{e['pricing_ledger'][:80]}" for e in entities)
        xl_txt = "\n".join(f"- [{x['link_id']}·{x['kind_label']}] {x['title']}" for x in xlinks[:3])

        red_inst = (
            "你现在处于【红军挑刺模式（Red-Team）】：默认假设提问者的隐含倾向存在盲区，必须优先用反例、失效前提与幸存者偏误做建设性挑战，严禁拍马屁！"
            if mode == "red_team"
            else "你现在处于【首席战略参谋模式】：结论先行、客观中立、事实与判断严格分离、主动摊开反证与数据缺口。"
        )
        sys_p = (
            f"你是合参科技 Strategic Research OS 的首席战略参谋智能体。{red_inst}\n"
            "必须严格基于下方提供的真实 HLG 证据回答，禁止编造数据或把融资额混写为实收现金 DPI；若底库缺失一手数据，必须诚实标明「待补一手数据」。\n"
            "严格输出 JSON：\n"
            '{"headline":"1-2句直白核心判断（不超过60字）",'
            '"synthesis":"一段清晰、有理有据的深度分析（150-260字，自然引用具体机构/公司与 HLG 逻辑）",'
            '"evidence_points":["支撑点1（注明机构/依据）","支撑点2"],'
            '"counter_and_blindspots":["反证/红军挑刺/数据缺口1","反证/前提风险2"],'
            '"next_actions":["下一步可验证动作或停止条件1","动作2"],'
            '"honest_gap_note":"如有缺失一手数据则如实说明，否则为空字符串"}'
        )
        usr_p = (
            f"用户提问：{question}\n\n"
            f"【匹配研究结论】\n{blk_txt or '无直接命中'}\n\n"
            f"【匹配 HLG 逻辑边（含前提）】\n{rel_txt or '无'}\n\n"
            f"【相关显式冲突矩阵】\n{cf_txt or '无'}\n\n"
            f"【相关公司/机构档案】\n{ent_txt or '无'}\n\n"
            f"【相关跨议题交叉验证】\n{xl_txt or '无'}"
        )
        res = self.llm.chat_json(sys_p, usr_p, tier="heavy", temperature=0.25, max_tokens=2000)
        if res and res.get("headline") and res.get("synthesis"):
            return res
        return None

    @staticmethod
    def _deterministic_answer(
        question: str,
        mode: str,
        blocks: list[dict],
        rels: list[dict],
        conflicts: list[dict],
        entities: list[dict],
    ) -> dict[str, Any]:
        top_b = blocks[0] if blocks else None
        sup = [r for r in rels if r["relation_type"] not in ("Challenges", "Shifts-Constraint")]
        chg = [r for r in rels if r["relation_type"] in ("Challenges", "Shifts-Constraint")]
        return {
            "headline": (f"【红军视角】警惕单一乐观外推：{top_b['headline']}" if (mode == "red_team" and top_b) else (top_b["headline"] if top_b else "已检索全库 HLG，建议缩小议题范围或配置真 LLM 深度综合")),
            "synthesis": (top_b["summary"] if top_b else f"围绕「{question}」在全库检索到 {len(rels)} 条相关 HLG 逻辑边。"),
            "evidence_points": [f"[{r['rel_cn']}·{r.get('entity_name') or '研究源'}] {r['explanation_cn'][:110]}" for r in sup[:3]] or ["请点击下方锁定 HLG 依据卡片穿透原文。"],
            "counter_and_blindspots": [f"[{r['rel_cn']}·{r.get('entity_name') or '反证源'}] {r['explanation_cn'][:110]}" for r in chg[:3]] or ([f"存在显式分歧：{conflicts[0]['title']}"] if conflicts else ["底库中直接反例较少，需防确认偏误。"]),
            "next_actions": ["点击下方引用依据核对原文片段与成立前提。", "如对任一判断存疑，可进入对应议题点击「质疑 / 补充」发起重分析。"],
            "honest_gap_note": top_b.get("gap_note", "") if top_b else "",
        }

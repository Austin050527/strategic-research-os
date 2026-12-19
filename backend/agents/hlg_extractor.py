"""Pure DeepSeek HLG Extraction Agent — Replaces External Isophany API Dependency.

Extracts structured 3-layer (T3/T2/T1) HLG triples using the exact 8-class controlled schema + mandatory Rationale tau,
strictly enforces evidence grading (never upgrades self-reported claims to verified facts), and persists into hlg_relations.
"""

from __future__ import annotations

import uuid
from typing import Any

from backend.agents.llm_router import LLMRouter
from backend.db.repository import REL_META, SrosRepository, VALID_REL_TYPES, jdump

DOMAIN_BRIEF = (
    "01 战略目标澄清 | 02 环境变化与前瞻 | 03 产业吸引力与市场进入 | 04 客户问题与需求验证 | "
    "05 技术机会与可用性 | 06 生产力与成本结构 | 07 价值创造与价值捕获 | 08 竞争优势与可持续性 | "
    "09 生态系统与平台依赖 | 10 商业模式设计 | 11 创新路径与验证顺序 | 12 组织边界与协作方式 | "
    "13 投资与资源配置 | 14 战略风险与韧性 | 15 效果与因果评估 | 16 执行监测与战略更新"
)


class DeepSeekHLGExtractor:
    def __init__(self, repo: SrosRepository, llm: LLMRouter | None = None):
        self.repo = repo
        self.llm = llm or LLMRouter()

    def extract_and_persist(
        self,
        *,
        doc_id: str,
        title: str,
        text: str,
        track_ids: list[str] | None = None,
        evidence_grade: str = "B-机构自报",
        max_edges: int = 5,
    ) -> dict[str, Any]:
        """Extract 2-5 high-signal HLG relations via DeepSeek (or deterministic fallback) and persist to DB."""
        raw_edges = self._try_deepseek(title, text, evidence_grade, max_edges)
        mode = "deepseek_live" if raw_edges else "local_fallback"
        if not raw_edges:
            raw_edges = self._deterministic_extract(title, text, evidence_grade)

        validated = self.validate_edges(raw_edges, default_grade=evidence_grade)
        persisted_ids: list[str] = []
        tids = track_ids or ["ai", "studio", "ai4m"]

        with self.repo.connect() as con:
            for e in validated[:max_edges]:
                rid = f"DS-REL-{uuid.uuid4().hex[:8]}"
                src_key = f"DS:{e['source_cn'][:24]}"
                tgt_key = f"DS:{e['target_cn'][:24]}"
                for ck, cn, layer in ((src_key, e["source_cn"], e["source_layer"]), (tgt_key, e["target_cn"], e["target_layer"])):
                    con.execute(
                        """
                        INSERT OR IGNORE INTO hlg_nodes (node_id, canonical_key, layer, label_cn, domain_ids_json, track_ids_json, degree)
                        VALUES (?, ?, ?, ?, ?, ?, 1)
                        """,
                        (f"N-{uuid.uuid4().hex[:8]}", ck, layer, cn, jdump([e["domain_id"]]), jdump(tids)),
                    )
                meta = REL_META.get(e["relation_type"], {})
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
                        doc_id,
                        str(e["domain_id"]),
                        jdump(tids),
                        src_key,
                        e["source_cn"],
                        e["source_layer"],
                        tgt_key,
                        e["target_cn"],
                        e["target_layer"],
                        e["relation_type"],
                        meta.get("stance", "neutral"),
                        1 if meta.get("high_signal", True) else 0,
                        e["evidence_grade"],
                        float(e["confidence"]),
                        e["explanation_cn"],
                        e["quote_snippet"],
                        jdump(e["rationale_tau"]),
                    ),
                )
                persisted_ids.append(rid)

        return {
            "ok": True,
            "mode": mode,
            "extracted_count": len(persisted_ids),
            "rel_ids": persisted_ids,
            "edges": validated[:max_edges],
        }

    def _try_deepseek(self, title: str, text: str, default_grade: str, max_edges: int) -> list[dict[str, Any]] | None:
        if not self.llm.configured:
            return None
        sys_p = (
            "你是 Strategic Research OS 的层级逻辑图谱（HLG v3.0）抽取专家。"
            "请从用户提供的文章/案例/观点中，抽取最多 "
            f"{max_edges} 条高信息密度、可证伪的逻辑关系边，严格输出 JSON：\n"
            '{"edges":[{"source_cn":"<=22字自然中文概念","source_layer":"T1|T2|T3",'
            '"target_cn":"<=22字自然中文概念","target_layer":"T1|T2|T3",'
            '"relation_type":"Validates|Challenges|Shifts-Constraint|Operationalizes|Couples-With|Signals|Emerges-From|Anchors",'
            '"domain_id":"1-16数字字符串","evidence_grade":"A-已核实事实|B-机构自报|C-第三方估算|D-内部观点",'
            '"is_self_reported":bool,"confidence":0.6-0.98,"explanation_cn":"1-2句中文逻辑解释",'
            '"quote_snippet":"原文关键句或核心事实摘录",'
            '"rationale_tau":{"mechanism":"作用机制","preconditions":"成立前提","invalidation_trigger":"何时失效"}}]}\n'
            f"战略域参考：{DOMAIN_BRIEF}\n"
            "【铁律】：1) 只能使用上述 8 类受控关系名；2) 企业公关稿/自报数据 is_self_reported=true 且绝不能标为 A-已核实事实；"
            "3) 绝不把融资额/账面估值写成实收现金回报(DPI)；4) 每条边必须带完整三元组 rationale_tau。"
        )
        usr_p = f"默认来源等级：{default_grade}\n标题：{title}\n正文：\n{text[:3200]}"
        res = self.llm.chat_json(sys_p, usr_p, tier="light", temperature=0.15, max_tokens=2200)
        if res and isinstance(res.get("edges"), list) and len(res["edges"]) > 0:
            return res["edges"]
        return None

    @staticmethod
    def _deterministic_extract(title: str, text: str, default_grade: str) -> list[dict[str, Any]]:
        clean_title = (title or "新投入资料").strip()[:24]
        snippet = (text or title).strip()[:220]
        rtype = "Challenges" if any(k in (title + text) for k in ("反例", "失败", "误判", "崩盘", "低于", "受阻")) else "Signals"
        return [
            {
                "source_cn": clean_title,
                "source_layer": "T1",
                "target_cn": "核心战略前提与边界检验",
                "target_layer": "T2",
                "relation_type": rtype,
                "domain_id": "10",
                "evidence_grade": default_grade,
                "is_self_reported": default_grade == "B-机构自报",
                "confidence": 0.78,
                "explanation_cn": f"基于投入材料《{clean_title}》提取的结构化信号：{snippet[:120]}",
                "quote_snippet": snippet,
                "rationale_tau": {
                    "mechanism": f"该材料从一线事实层面提供与目标议题相关的 {rtype} 证据线索。",
                    "preconditions": f"证据等级为 {default_grade}，需结合具体行业与样本范围核验。",
                    "invalidation_trigger": "若更大样本独立实证或第三方审计数据推翻上述观察。",
                },
            }
        ]

    @staticmethod
    def validate_edges(raw_edges: list[dict[str, Any]], default_grade: str = "B-机构自报") -> list[dict[str, Any]]:
        """Deterministic HLG Quality Gate: 8 valid relation types + complete Rationale tau + strict grade protection."""
        valid = []
        for e in raw_edges or []:
            rtype = e.get("relation_type") or e.get("type") or "Signals"
            if rtype not in VALID_REL_TYPES:
                continue
            exp = (e.get("explanation_cn") or e.get("explanation") or "").strip()
            if not exp:
                continue
            grade = e.get("evidence_grade") or default_grade
            if grade == "A-已核实事实" and (e.get("is_self_reported") or default_grade == "D-内部观点"):
                grade = "D-内部观点" if default_grade == "D-内部观点" else "B-机构自报"
            tau = e.get("rationale_tau") or {}
            if not isinstance(tau, dict) or not tau.get("mechanism"):
                tau = {
                    "mechanism": exp[:140],
                    "preconditions": "需结合样本机构、时间窗口与统计口径核验成立前提。",
                    "invalidation_trigger": "若后续独立第三方反事实实证推翻该机制。",
                }
            tau.setdefault("preconditions", "当前技术、成本与组织边界条件维持现行趋势。")
            tau.setdefault("invalidation_trigger", "若核心约束或独立审计实证发生反转。")
            valid.append({
                "source_cn": (e.get("source_cn") or e.get("source") or "新情报信号").strip()[:32],
                "source_layer": e.get("source_layer") if e.get("source_layer") in ("T1", "T2", "T3") else "T1",
                "target_cn": (e.get("target_cn") or e.get("target") or "研究议题锚点").strip()[:32],
                "target_layer": e.get("target_layer") if e.get("target_layer") in ("T1", "T2", "T3") else "T2",
                "relation_type": rtype,
                "domain_id": str(e.get("domain_id") or "10"),
                "evidence_grade": grade,
                "confidence": min(max(float(e.get("confidence") or 0.82), 0.5), 0.98),
                "explanation_cn": exp[:320],
                "quote_snippet": (e.get("quote_snippet") or exp)[:260],
                "rationale_tau": tau,
            })
        return valid

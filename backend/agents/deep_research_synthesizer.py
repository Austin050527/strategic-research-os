"""Agent 9: Full-Pipeline Deep Research & Document-to-Track Synthesizer (SR-OS v5.5).

Transforms either:
  (A) a strategic research question (optionally with supporting documents),
  (B) one or more uploaded/pasted documents (automatically deriving the strategic research question), or
  (C) a pre-extracted HLG Stage 2 bundle / Intake document
into a quasi-AI4M high-density strategic research workspace via a 5-step traceable pipeline:
  Step 1: Deterministic pre-cleaning & intent / question framing
  Step 2: Stage 2 HLG extraction + full-corpus 9,290-edge recall & collision detection + gap-labeled synthesis (8-15 edges with full Rationale-tau)
  Step 3: 3-stage MECE question tree (6-8 Q+A sub-questions incl. >=1 L2 deep drill-down) + competing hypotheses (H_A vs H_B)
  Step 4: 4-block evidence anchoring per topic + 2-3 explicit structural conflicts + red-team & primary-data gap audit
  Step 5: 2 executable strategic action proposals + shock scenarios + quantitative stop conditions + permanent provenance trace
"""

from __future__ import annotations

import re
import time
import uuid
from datetime import datetime
from typing import Any, Callable

from backend.agents.hlg_extractor import DeepSeekHLGExtractor
from backend.agents.hybrid_retriever import HybridRetriever
from backend.agents.llm_router import LLMRouter
from backend.agents.subquestion_decomposer import _ensure_question_title
from backend.db.repository import REL_META, SrosRepository, VALID_REL_TYPES
from backend.services.hlg_stage2_engine import (
    _extract_stage2_edges_for_doc,
    detect_corpus_collisions,
    get_schema_by_id,
    preclean_document,
)

StepCallback = Callable[[dict[str, Any]], None]

_MOIC_TERMS = ("估值", "融资", "账面", "irr", "moic", "tvpi", "标称")
_DPI_TERMS = ("dpi", "实收现金", "现金分配", "已退出回款", "审计净现金")

# Bilingual strategic glossary: maps Chinese concepts to high-recall English + Chinese terms in the 997-doc HLG corpus
_BILINGUAL_GLOSSARY: list[tuple[tuple[str, ...], tuple[str, ...]]] = [
    (("算力", "推理", "芯片", "gpu", "训练", "token", "能耗"), ("compute", "inference", "gpu", "training", "capex", "energy", "算力", "推理")),
    (("成本", "毛利", "单位经济", "降本", "定价", "席位", "收费", "roi", "账本"), ("cost", "margin", "pricing", "unit economics", "productivity", "roi", "成本", "毛利", "定价")),
    (("代理", "智能体", "agent", "工作流", "编排", "自动化"), ("agent", "agentic", "workflow", "automation", "orchestration", "enterprise", "工作流", "代理")),
    (("数据", "隐私", "合规", "安全", "产权", "授权", "飞轮"), ("data", "privacy", "governance", "compliance", "rights", "co-generated", "security", "数据", "合规")),
    (("风投", "工作室", "孵化", "studio", "占股", "股权", "dpi", "irr", "基金", "共创"), ("venture studio", "studio", "equity", "incubator", "founder", "capital", "fund", "dpi", "irr", "工作室", "孵化")),
    (("开源", "壁垒", "护城河", "竞争", "商品化", "互补资产", "大厂", "捆绑"), ("open source", "moat", "complementary", "commoditization", "incumbent", "competition", "壁垒", "开源", "互补资产")),
    (("材料", "化学", "电池", "固态", "催化", "镀膜", "表征", "中试", "制造", "物理"), ("material", "chemistry", "battery", "catalyst", "manufacturing", "physics", "lab", "science", "材料", "制造")),
    (("医疗", "生物", "临床", "制药", "药物", "医院", "健康"), ("healthcare", "biotech", "clinical", "drug", "life sciences", "hospital", "pharma", "医疗", "临床")),
    (("机器人", "具身", "人形", "低空", "无人机", "自动驾驶", "硬件", "物流", "供应链"), ("robotics", "autonomous", "hardware", "supply chain", "logistics", "physical", "manufacturing", "机器人", "硬件")),
    (("研发", "创新", "科研", "科学家", "论文", "实验", "专利", "生产力"), ("r&d", "research", "innovation", "scientific", "experiment", "patent", "productivity", "研发", "创新")),
    (("劳动", "人力", "就业", "组织", "人才", "岗位", "管理", "决策"), ("labor", "workforce", "organization", "talent", "task reallocation", "management", "decision", "组织", "劳动力")),
    (("商业模式", "客户", "留存", "增长", "获客", "渠道", "saas", "软件", "企业", "b2b"), ("business model", "customer", "retention", "adoption", "enterprise", "saas", "software", "distribution", "商业模式", "客户")),
    (("编程", "代码", "开发", "软件工程", "copilot", "cursor"), ("coding", "code", "software engineering", "developer", "copilot", "programming", "编程", "代码")),
    (("法律", "金融", "银行", "保险", "投研", "客服", "销售", "营销"), ("legal", "finance", "banking", "customer support", "sales", "marketing", "法律", "金融")),
    (("并购", "退出", "ipo", "估值", "投资", "资本", "泡沫", "周期"), ("m&a", "exit", "ipo", "valuation", "investment", "capital", "bubble", "投资", "退出")),
    (("评测", "幻觉", "可靠", "验证", "基准", "风险", "监管", "伦理"), ("benchmark", "evaluation", "hallucination", "reliability", "risk", "regulation", "ethics", "评测", "风险")),
]


def _expand_bilingual_terms(blob: str) -> list[str]:
    """Expand Chinese + English query text into weighted bilingual search terms for the 997-doc HLG corpus."""
    low = (blob or "").lower()
    terms: list[str] = []
    seen: set[str] = set()

    def add(t: str):
        t = t.strip().lower()
        if len(t) >= 2 and t not in seen:
            seen.add(t)
            terms.append(t)

    # 1. Glossary bilingual expansion
    for cn_cues, bi_targets in _BILINGUAL_GLOSSARY:
        if any(c in low for c in cn_cues) or any(e in low for e in bi_targets[:3]):
            for t in bi_targets:
                add(t)

    # 2. Extract raw English words (>=3 chars) and Chinese 2-4 char chunks from input
    for en in re.findall(r"[a-zA-Z][a-zA-Z0-9\-]{2,20}", blob or ""):
        el = en.lower()
        if el not in ("the", "and", "for", "with", "that", "this", "from", "are", "how", "why", "what", "will", "can", "into", "http", "https"):
            add(el)
    for cn_seg in re.findall(r"[\u4e00-\u9fff]{2,12}", blob or ""):
        if len(cn_seg) <= 4:
            add(cn_seg)
        else:
            for i in range(0, min(len(cn_seg) - 1, 10), 2):
                add(cn_seg[i : i + 2])
    return terms[:36]


def _clean_stem(text: str, max_len: int = 18) -> str:
    s = re.sub(r"[？?。！!；;：:《》「」『』\"'\s]+", "", (text or "").strip())
    return s[:max_len] or "新战略议题"


def _strip_doc_ext(name: str) -> str:
    s = re.sub(r"\.(md|txt|pdf|docx|doc|json|csv)$", "", (name or "").strip(), flags=re.IGNORECASE)
    s = re.sub(r"^示例\d+\s*[·\-_：:\s]*", "", s).strip()
    return s


def _ensure_tau(tau: Any, fallback_mech: str, preconditions: str, invalidation: str) -> dict[str, str]:
    if isinstance(tau, dict) and tau.get("mechanism"):
        return {
            "mechanism": str(tau.get("mechanism") or fallback_mech).strip()[:220],
            "preconditions": str(tau.get("preconditions") or preconditions).strip()[:220],
            "invalidation_trigger": str(tau.get("invalidation_trigger") or invalidation).strip()[:220],
        }
    return {
        "mechanism": fallback_mech[:220],
        "preconditions": preconditions[:220],
        "invalidation_trigger": invalidation[:220],
    }


def _detect_domain_profile(blob: str) -> dict[str, str]:
    low = (blob or "").lower()
    if any(k in low for k in ("dpi", "studio", "占股", "三本账", "共创", "孵化", "g0", "venture")):
        return {
            "domain_id": "12",
            "t3_anchor": "组织边界、互补资产装配与净现金回报（DPI）架构",
            "t2_demand": "G0 形成门效率价值与非关联第二客户验证约束",
            "t2_supply": "母体共享中台服务费抽水与创始人激励留存边界",
            "t2_econ": "账面 MOIC/标称 IRR 与扣费后实收现金 DPI 剪刀差",
            "tag": "组织与资本深研",
        }
    if any(k in low for k in ("mlip", "dft", "pxrd", "材料", "表征", "ald", "ai4m", "中试", "配方", "电池", "固态", "催化剂")):
        return {
            "domain_id": "5",
            "t3_anchor": "科学物理建模壁垒与工业中试/认证商业闭环",
            "t2_demand": "短验证刚需切口与下游大客户配方保密红线",
            "t2_supply": "底层多尺度物理精度断层与自动表征保真瓶颈",
            "t2_econ": "轻软件订阅毛利 vs 重硬件/实体材料 CapEx 回本周期",
            "tag": "硬科技与材料深研",
        }
    if any(k in low for k in ("机器人", "具身", "人形", "工业", "产线", "自动驾驶", "低空", "无人机", "硬件", "芯片", "算力", "gpu")):
        return {
            "domain_id": "6",
            "t3_anchor": "硬科技工程泛化临界点与工业 ROI 替代经济学",
            "t2_demand": "结构化场景刚性替代需求与客户全生命周期 ROI 账本",
            "t2_supply": "长尾工况可靠性、数据闭环与核心供应链成本曲线",
            "t2_econ": "硬件 BOM/运维折旧约束与规模化交付现金流拐点",
            "tag": "硬科技产业深研",
        }
    return {
        "domain_id": "7",
        "t3_anchor": "技术变革下的价值创造、成本迁移与价值捕获终局",
        "t2_demand": "客户硬性付费痛点、工作流嵌入度与验收合规门槛",
        "t2_supply": "上游能力商品化去溢价与不可替代互补资产壁垒",
        "t2_econ": "端到端任务完整成本、扣非净毛利与现金流回收周期",
        "tag": "战略深研议题",
    }


def _emit(on_step: StepCallback | None, payload: dict[str, Any]):
    if on_step:
        on_step(payload)


class DeepResearchSynthesizerAgent:
    """Orchestrates end-to-end 5-step deep research synthesis and iterative track deepening."""

    def __init__(self, repo: SrosRepository, llm: LLMRouter | None = None):
        self.repo = repo
        self.llm = llm or LLMRouter()
        self.retriever = HybridRetriever(repo)
        self.hlg_extractor = DeepSeekHLGExtractor(repo, self.llm)

    # ------------------------------------------------------------------
    # Public API 1: Full-Pipeline New Deep Research Track
    # ------------------------------------------------------------------
    def synthesize_new_track(
        self,
        *,
        mode: str = "question",  # question | document | stage2_bundle | intake_doc
        hlg_source_mode: str = "corpus_997_primary",  # corpus_997_primary | corpus_997_only | doc_and_corpus_blend
        name: str = "",
        question: str = "",
        tag: str = "",
        short_verdict: str = "",
        decision_line: str = "",
        stop_condition: str = "",
        documents: list[dict[str, Any]] | None = None,
        stage2_result: dict[str, Any] | None = None,
        schema_id: str = "v22_strategic",
        actor: str = "Austin",
        on_step: StepCallback | None = None,
    ) -> dict[str, Any]:
        run_id = f"dr-{uuid.uuid4().hex[:10]}"
        t_start = time.time()
        steps_log: list[dict[str, Any]] = []
        used_live_llm = False
        schema = get_schema_by_id(schema_id)

        # Normalize incoming documents from either `documents` or `stage2_result`
        norm_docs: list[dict[str, Any]] = []
        if stage2_result and isinstance(stage2_result.get("documents"), list):
            for idx, sd in enumerate(stage2_result["documents"][:8], start=1):
                txt = (sd.get("raw_text") or sd.get("text") or sd.get("text_preview") or "").strip()
                if not txt:
                    continue
                norm_docs.append({
                    "id": sd.get("id") or f"DR-DOC-{uuid.uuid4().hex[:8]}",
                    "name": (sd.get("name") or f"阶段2文档_{idx}").strip(),
                    "text": txt[:20000],
                    "evidence_grade": sd.get("evidence_grade") or "B-机构自报",
                    "doc_format": sd.get("doc_format") or "md",
                    "preclean": sd.get("preclean"),
                })
        for idx, d in enumerate((documents or [])[:8], start=1):
            txt = (d.get("text") or "").strip()
            dname = (d.get("name") or d.get("title") or f"投入文档_{idx}").strip()
            if not txt:
                continue
            norm_docs.append({
                "id": d.get("id") or d.get("doc_id") or f"DR-DOC-{uuid.uuid4().hex[:8]}",
                "name": dname,
                "text": txt[:20000],
                "evidence_grade": d.get("evidence_grade") or "B-机构自报",
                "doc_format": d.get("doc_format") or "md",
                "preclean": d.get("preclean"),
            })

        has_docs = len(norm_docs) > 0 or bool(stage2_result and (stage2_result.get("merged_graph") or {}).get("edges"))
        if not name.strip() and not question.strip() and not has_docs:
            raise ValueError("请至少输入一个研究问题，或上传/粘贴至少一篇含有效正文内容的文档")

        # ==============================================================
        # STEP 1: Deterministic Pre-Cleaning & Intent / Question Framing
        # ==============================================================
        s1_t0 = time.time()
        _emit(on_step, {
            "stage": "step_start",
            "step": 1,
            "key": "preclean_frame",
            "label": "① 预清洗与意图/立题解析",
            "message": "正在执行零 LLM 确定性预清洗门禁（空话/分母/MOIC与DPI预警）并提炼顶层战略研究问题…",
        })

        all_flags: list[dict[str, Any]] = []
        preclean_reports: list[dict[str, Any]] = []
        for d in norm_docs:
            pc = d.get("preclean") or preclean_document(d["name"], d["text"], d.get("evidence_grade") or "B-机构自报")
            d["preclean"] = pc
            d["evidence_grade"] = pc["recommended_grade"]
            preclean_reports.append({
                "doc_name": d["name"],
                "quality_score": pc["quality_score"],
                "verdict": pc["verdict"],
                "recommended_grade": pc["recommended_grade"],
                "flags": pc["flags"],
            })
            for fl in pc.get("flags") or []:
                all_flags.append({**fl, "doc_name": d["name"]})

        if not norm_docs:
            q_pc = preclean_document(name, question, "D-内部观点")
            for fl in q_pc.get("flags") or []:
                if fl["code"] != "TEXT_TOO_SHORT":
                    all_flags.append({**fl, "doc_name": "用户立题输入"})

        moic_dpi_flagged = any(f["code"] == "MOIC_DPI_CONFLATION_RISK" for f in all_flags)
        self_report_capped = any(f["code"] == "SELF_REPORTED_CLAIM" for f in all_flags)

        combined_doc_text = "\n\n".join(f"【{d['name']}】\n{d['text'][:2400]}" for d in norm_docs[:4])
        profile = _detect_domain_profile(f"{name} {question} {combined_doc_text[:3000]}")

        # Auto-frame name & question if document-driven or missing
        framed = self._frame_question_and_intent(
            mode=mode,
            name=name.strip(),
            question=question.strip(),
            tag=tag.strip(),
            short_verdict=short_verdict.strip(),
            docs=norm_docs,
            stage2_result=stage2_result,
            profile=profile,
        )
        if framed.get("used_live"):
            used_live_llm = True

        final_name = framed["name"]
        final_question = _ensure_question_title(framed["question"])
        final_tag = tag.strip() or framed.get("tag") or ("文档自动立题" if has_docs and not question.strip() else profile["tag"])
        user_intuition = short_verdict.strip()

        s1_ms = int((time.time() - s1_t0) * 1000)
        s1_rec = {
            "step": 1,
            "key": "preclean_frame",
            "label": "① 预清洗与意图/立题解析",
            "status": "done",
            "duration_ms": s1_ms,
            "summary": (
                f"已锁定顶层研究问题「{final_name}」；"
                + (
                    f"完成 {len(norm_docs)} 篇文档确定性预清洗（命中 {len(all_flags)} 项口径预警）"
                    if norm_docs
                    else "纯研究问题模式：已抽取检索锚点并开启双源证据隔离"
                )
            ),
            "metrics": {
                "doc_count": len(norm_docs),
                "flag_count": len(all_flags),
                "moic_dpi_flagged": moic_dpi_flagged,
                "self_report_capped": self_report_capped,
                "auto_framed_from_doc": bool(has_docs and not question.strip()),
            },
        }
        steps_log.append(s1_rec)
        _emit(on_step, {"stage": "step_done", **s1_rec, "framed": {"name": final_name, "question": final_question, "tag": final_tag}})

        # ==============================================================
        # STEP 2: Direct 997-Doc / 17,833-Edge Backend HLG Extraction + Optional Doc Contrast
        # ==============================================================
        s2_t0 = time.time()
        eff_source_mode = hlg_source_mode if hlg_source_mode in ("corpus_997_primary", "corpus_997_only", "doc_and_corpus_blend") else "corpus_997_primary"
        if mode == "stage2_bundle" and hlg_source_mode == "corpus_997_primary":
            eff_source_mode = "doc_and_corpus_blend"

        with self.repo.connect() as _con:
            total_db_docs = _con.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
            total_db_rels = _con.execute("SELECT COUNT(*) FROM hlg_relations WHERE status = 'active'").fetchone()[0]

        _emit(on_step, {
            "stage": "step_start",
            "step": 2,
            "key": "hlg_extract_recall",
            "label": f"② 外接 {total_db_docs} 篇 / {total_db_rels:,} 边后端 HLG 库提取",
            "message": f"正在以中英双语锚点直接检索后端 {total_db_docs} 篇（含完整 997 篇全库）/ {total_db_rels:,} 条 HLG 边，均衡提取支撑、反例与约束迁移逻辑链…",
        })

        # 2A. PRIMARY: Bilingual Multi-Stance Extraction directly from the Full 997-Doc / 17,833-Edge Backend DB!
        query_blob = f"{final_name} {final_question} {user_intuition} {combined_doc_text[:1800]}"
        corpus_target = 13 if eff_source_mode == "corpus_997_only" else (11 if eff_source_mode == "corpus_997_primary" else 7)
        corpus_edges, bi_terms_used = self._extract_from_997_corpus(
            query_blob=query_blob,
            profile=profile,
            target_count=corpus_target,
        )

        # 2B. OPTIONAL: Contrast / Stage 2 edges from newly uploaded doc (skipped when corpus_997_only)
        doc_edges: list[dict[str, Any]] = []
        if eff_source_mode != "corpus_997_only":
            doc_cap = 3 if eff_source_mode == "corpus_997_primary" else 7
            if stage2_result and (stage2_result.get("merged_graph") or {}).get("edges"):
                raw_s2_edges = (stage2_result.get("merged_graph") or {}).get("edges") or []
                if stage2_result.get("mode") == "deepseek_live":
                    used_live_llm = True
                for idx, e in enumerate(raw_s2_edges[:doc_cap], start=1):
                    rtype = e.get("relation_type") if e.get("relation_type") in VALID_REL_TYPES else "Signals"
                    grade = e.get("evidence_grade") or "B-机构自报"
                    if self_report_capped and grade == "A-已核实事实":
                        grade = "B-机构自报"
                    tau = _ensure_tau(
                        e.get("rationale_tau"),
                        f"{e.get('source_cn', '机制')}对{e.get('target_cn', '议题')}产生{REL_META.get(rtype, {}).get('cn', rtype)}作用",
                        f"源于上传文档 Stage 2 对照抽取（等级上限 {grade}），需与 997 篇底库交叉核验。",
                        "若更大样本独立实证推翻原文结论。",
                    )
                    doc_edges.append({
                        "temp_id": f"DOC-{idx}",
                        "origin": "doc_stage2",
                        "doc_id": e.get("doc_id") or (norm_docs[0]["id"] if norm_docs else ""),
                        "doc_title": e.get("doc_title") or (norm_docs[0]["name"] if norm_docs else final_name),
                        "domain_id": str(e.get("domain_id") or profile["domain_id"]),
                        "source_cn": str(e.get("source_cn") or "文档关键机制")[:30],
                        "source_layer": e.get("source_layer") if e.get("source_layer") in ("T1", "T2", "T3") else "T1",
                        "target_cn": str(e.get("target_cn") or final_name)[:30],
                        "target_layer": e.get("target_layer") if e.get("target_layer") in ("T1", "T2", "T3") else "T2",
                        "relation_type": rtype,
                        "evidence_grade": grade,
                        "confidence": min(max(float(e.get("confidence") or 0.84), 0.55), 0.96),
                        "explanation_cn": str(e.get("explanation_cn") or "")[:300],
                        "quote_snippet": str(e.get("quote_snippet") or e.get("explanation_cn") or "")[:240],
                        "rationale_tau": tau,
                    })
            elif norm_docs:
                per_doc_cap = max(2, min(doc_cap, 3 if eff_source_mode == "corpus_997_primary" else 4))
                for d in norm_docs[:3]:
                    if len(doc_edges) >= doc_cap:
                        break
                    extracted, emode = _extract_stage2_edges_for_doc(
                        self.hlg_extractor,
                        title=d["name"],
                        text=d["text"],
                        schema=schema,
                        evidence_grade=d["evidence_grade"],
                        max_edges=per_doc_cap,
                    )
                    if emode == "deepseek_live":
                        used_live_llm = True
                    for e in extracted:
                        if len(doc_edges) >= doc_cap:
                            break
                        doc_edges.append({
                            "temp_id": f"DOC-{len(doc_edges) + 1}",
                            "origin": "doc_stage2",
                            "doc_id": d["id"],
                            "doc_title": d["name"],
                            "domain_id": str(e.get("domain_id") or profile["domain_id"]),
                            "source_cn": e["source_cn"],
                            "source_layer": e["source_layer"],
                            "target_cn": e["target_cn"],
                            "target_layer": e["target_layer"],
                            "relation_type": e["relation_type"],
                            "evidence_grade": e["evidence_grade"],
                            "confidence": e["confidence"],
                            "explanation_cn": e["explanation_cn"],
                            "quote_snippet": e["quote_snippet"],
                            "rationale_tau": e["rationale_tau"],
                        })

        recalled_docs_res = self.repo.search_documents(q=(bi_terms_used[0] if bi_terms_used else final_name[:10]), limit=6)
        recalled_docs = recalled_docs_res.get("items") or []
        collisions = detect_corpus_collisions(self.repo, corpus_edges or doc_edges, limit=6)

        # 2C. Only top up with explicitly gap-labeled Model-Inferred edges if 997-corpus + doc < 8 or < 2 Challenges!
        current_count = len(corpus_edges) + len(doc_edges)
        challenge_cnt = sum(
            1 for e in (corpus_edges + doc_edges) if e["relation_type"] in ("Challenges", "Shifts-Constraint")
        )
        need_inferred = max(0, 9 - current_count)
        if challenge_cnt < 2:
            need_inferred = max(need_inferred, 2 - challenge_cnt)
        max_allow_inferred = max(0, 15 - current_count)
        need_inferred = min(need_inferred, max_allow_inferred)

        inferred_edges: list[dict[str, Any]] = []
        if need_inferred > 0:
            syn_edges, syn_live = self._synthesize_inferred_hlg_edges(
                name=final_name,
                question=final_question,
                profile=profile,
                doc_edges=doc_edges,
                corpus_edges=corpus_edges,
                count=need_inferred,
                moic_dpi_flagged=moic_dpi_flagged,
            )
            if syn_live:
                used_live_llm = True
            inferred_edges = syn_edges

        # Assemble final 8-15 edge pool: 997-corpus edges FIRST in primary/only modes!
        if eff_source_mode == "doc_and_corpus_blend":
            all_hlg_pool = (doc_edges[:6] + corpus_edges[:8] + inferred_edges)[:15]
        elif eff_source_mode == "corpus_997_only":
            all_hlg_pool = (corpus_edges[:13] + inferred_edges)[:15]
        else:
            all_hlg_pool = (corpus_edges[:12] + doc_edges[:3] + inferred_edges)[:15]
        # Assign persistent IDs for newly created edges (doc_stage2 & model_inferred)
        tid = f"custom-{uuid.uuid4().hex[:8]}"
        for idx, e in enumerate(all_hlg_pool, start=1):
            if not e.get("existing"):
                e["rel_id"] = f"DR-REL-{tid[-6:]}-{idx:02d}"
                e["source_key"] = f"DR:{tid[-6:]}:{e['source_layer']}:{e['source_cn'][:20]}"
                e["target_key"] = f"DR:{tid[-6:]}:{e['target_layer']}:{e['target_cn'][:20]}"
            meta = REL_META.get(e["relation_type"], {})
            e["rel_cn"] = meta.get("cn", e["relation_type"])
            e["rel_color"] = meta.get("color", "#1c3d35")

        s2_ms = int((time.time() - s2_t0) * 1000)
        s2_rec = {
            "step": 2,
            "key": "hlg_extract_recall",
            "label": f"② 外接 {total_db_docs} 篇 / {total_db_rels:,} 边后端 HLG 库提取",
            "status": "done",
            "duration_ms": s2_ms,
            "summary": (
                f"从 {total_db_docs} 篇后端 HLG 大库直接提取 {len([e for e in all_hlg_pool if e['origin'] == 'corpus_recall'])} 条真实跨机构边"
                f"（双语锚点：{', '.join(bi_terms_used[:6])}）"
                f" · 上传文档对照边 {len([e for e in all_hlg_pool if e['origin'] == 'doc_stage2'])} 条"
                f" · 缺口模型推断 {len([e for e in all_hlg_pool if e['origin'] == 'model_inferred'])} 条；"
                f"共汇聚 {len(all_hlg_pool)} 条完整 Rationale-τ 边并碰撞既有研究 {len(collisions)} 处。"
            ),
            "metrics": {
                "hlg_source_mode": eff_source_mode,
                "backend_db_docs": total_db_docs,
                "backend_db_relations": total_db_rels,
                "bilingual_terms": bi_terms_used[:10],
                "total_hlg_edges": len(all_hlg_pool),
                "doc_stage2_count": len([e for e in all_hlg_pool if e["origin"] == "doc_stage2"]),
                "corpus_recall_count": len([e for e in all_hlg_pool if e["origin"] == "corpus_recall"]),
                "model_inferred_count": len([e for e in all_hlg_pool if e["origin"] == "model_inferred"]),
                "recalled_docs_count": len(recalled_docs),
                "collisions_count": len(collisions),
            },
        }
        steps_log.append(s2_rec)
        _emit(on_step, {"stage": "step_done", **s2_rec})

        # ==============================================================
        # STEP 3: 3-Stage Question Tree (6-8 Q+A incl. L2) & Hypotheses
        # ==============================================================
        s3_t0 = time.time()
        _emit(on_step, {
            "stage": "step_start",
            "step": 3,
            "key": "tree_hypotheses",
            "label": "③ 3 阶段问题树与正反假设拆解",
            "message": "正在按 MECE 正交逻辑拆解 3 阶段 × 7 个「问+结」子问题（含 L2 深度下钻示范）与正反竞争假设 H_A / H_B…",
        })

        blueprint, bp_live = self._synthesize_research_blueprint(
            name=final_name,
            question=final_question,
            user_intuition=user_intuition,
            decision_line=decision_line.strip(),
            stop_condition=stop_condition.strip(),
            profile=profile,
            hlg_pool=all_hlg_pool,
            docs=norm_docs,
            collisions=collisions,
            moic_dpi_flagged=moic_dpi_flagged,
        )
        if bp_live:
            used_live_llm = True

        # Ensure strict normalization of questions, conclusions, L2 drill, hypotheses
        blueprint = self._normalize_and_anchor_blueprint(
            blueprint=blueprint,
            name=final_name,
            question=final_question,
            hlg_pool=all_hlg_pool,
            has_docs=has_docs,
            moic_dpi_flagged=moic_dpi_flagged,
        )

        total_topics = sum(len(st.get("topics") or []) for st in blueprint["stages"])
        l2_count = sum(
            1 for st in blueprint["stages"] for tp in (st.get("topics") or []) if int(tp.get("depth") or 1) >= 2
        )
        hyp_pairs = sum(
            1 for st in blueprint["stages"] for tp in (st.get("topics") or []) if tp.get("h_a") and tp.get("h_b")
        )

        s3_ms = int((time.time() - s3_t0) * 1000)
        s3_rec = {
            "step": 3,
            "key": "tree_hypotheses",
            "label": "③ 3 阶段问题树与正反假设拆解",
            "status": "done",
            "duration_ms": s3_ms,
            "summary": f"已构建 {len(blueprint['stages'])} 个正交研究阶段、{total_topics} 个「问+结」子问题（含 {l2_count} 支 L2 深度下钻）与 {hyp_pairs} 组 H_A vs H_B 竞争假设。",
            "metrics": {
                "stage_count": len(blueprint["stages"]),
                "topic_count": total_topics,
                "l2_nested_count": l2_count,
                "hypothesis_pairs": hyp_pairs,
            },
        }
        steps_log.append(s3_rec)
        _emit(on_step, {"stage": "step_done", **s3_rec})

        # ==============================================================
        # STEP 4: 4-Block Evidence Anchoring & Explicit Conflicts / Red-Team
        # ==============================================================
        s4_t0 = time.time()
        _emit(on_step, {
            "stage": "step_start",
            "step": 4,
            "key": "evidence_conflicts",
            "label": "④ 证据锚定与显式分歧/红军挑刺",
            "message": "正在为每道子问题锚定四段式论据（核心结论/支撑机制/反面风险/边界缺口）并提炼 2–3 组显式结构性分歧…",
        })

        anchored_blocks_cnt = 0
        gap_notes: list[str] = []
        for st in blueprint["stages"]:
            for tp in st.get("topics") or []:
                for blk in tp.get("blocks") or []:
                    if blk.get("source_rel_ids"):
                        anchored_blocks_cnt += 1
                    if blk.get("gap_note"):
                        gap_notes.append(blk["gap_note"])

        conflicts_list = blueprint.get("conflicts") or []
        s4_ms = int((time.time() - s4_t0) * 1000)
        s4_rec = {
            "step": 4,
            "key": "evidence_conflicts",
            "label": "④ 证据锚定与显式分歧/红军挑刺",
            "status": "done",
            "duration_ms": s4_ms,
            "summary": f"已完成 {anchored_blocks_cnt} 个四段论据块的真实 HLG 边挂载，提炼 {len(conflicts_list)} 组可一键拍板的显式结构性分歧，并标注 {len(gap_notes)} 处待补一手数据缺口。",
            "metrics": {
                "anchored_blocks": anchored_blocks_cnt,
                "conflict_count": len(conflicts_list),
                "gap_count": len(gap_notes),
            },
        }
        steps_log.append(s4_rec)
        _emit(on_step, {"stage": "step_done", **s4_rec})

        # ==============================================================
        # STEP 5: Action Proposals, Stop Conditions & Atomic Persistence
        # ==============================================================
        s5_t0 = time.time()
        _emit(on_step, {
            "stage": "step_start",
            "step": 5,
            "key": "proposals_commit",
            "label": "⑤ 行动提案与止损线综合",
            "message": "正在综合 2 项可执行战略行动提案、外部冲击推演与量化止损线，并写入研究台与 HLG 溯源台账…",
        })

        grade_dist: dict[str, int] = {}
        for e in all_hlg_pool:
            g = e.get("evidence_grade") or "D-内部观点"
            grade_dist[g] = grade_dist.get(g, 0) + 1

        engine_mode = f"deepseek_live ({self.llm.last_model_used or self.llm.model_heavy})" if used_live_llm else "local_deep_research_engine"

        s5_ms_est = int((time.time() - s5_t0) * 1000)
        s5_rec = {
            "step": 5,
            "key": "proposals_commit",
            "label": "⑤ 行动提案与止损线综合",
            "status": "done",
            "duration_ms": s5_ms_est,
            "summary": (
                f"已生成 {len(blueprint.get('proposals') or [])} 项可拍板战略行动提案与 "
                f"{len(blueprint.get('shocks') or [])} 项外部冲击推演，全流程 HLG 与论证过程已永久落库留痕。"
            ),
            "metrics": {
                "proposal_count": len(blueprint.get("proposals") or []),
                "shock_count": len(blueprint.get("shocks") or []),
            },
        }
        steps_log.append(s5_rec)

        research_trace = {
            "run_id": run_id,
            "round": 1,
            "title": "初始全流程深度研究（5 步流水线）",
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "mode": mode,
            "engine_mode": engine_mode,
            "total_duration_ms": int((time.time() - t_start) * 1000),
            "input_summary": {
                "name": final_name,
                "question": final_question,
                "has_documents": has_docs,
                "doc_titles": [d["name"] for d in norm_docs],
                "preclean_reports": preclean_reports,
                "preclean_flags": all_flags,
            },
            "steps": steps_log,
            "evidence_breakdown": {
                "total_hlg_edges": len(all_hlg_pool),
                "doc_stage2_count": len([e for e in all_hlg_pool if e["origin"] == "doc_stage2"]),
                "corpus_recall_count": len([e for e in all_hlg_pool if e["origin"] == "corpus_recall"]),
                "model_inferred_count": len([e for e in all_hlg_pool if e["origin"] == "model_inferred"]),
                "grade_distribution": grade_dist,
            },
            "hlg_edges": [
                {
                    "rel_id": e["rel_id"],
                    "origin": e["origin"],
                    "doc_title": e.get("doc_title") or "",
                    "source_cn": e["source_cn"],
                    "source_layer": e["source_layer"],
                    "target_cn": e["target_cn"],
                    "target_layer": e["target_layer"],
                    "relation_type": e["relation_type"],
                    "rel_cn": e.get("rel_cn", e["relation_type"]),
                    "rel_color": e.get("rel_color", "#1c3d35"),
                    "evidence_grade": e["evidence_grade"],
                    "confidence": e["confidence"],
                    "explanation_cn": e["explanation_cn"],
                    "rationale_tau": e["rationale_tau"],
                }
                for e in all_hlg_pool
            ],
            "collisions": collisions,
            "epistemic_audit": {
                "self_report_capped": self_report_capped,
                "moic_dpi_guarded": True,
                "moic_dpi_risk_detected": moic_dpi_flagged,
                "inferred_explicitly_marked": True,
                "primary_data_gaps": list(dict.fromkeys(gap_notes))[:6],
            },
        }

        persisted = self.repo.create_deep_research_track(
            track_payload={
                "track_id": tid,
                "name": final_name,
                "tag": final_tag,
                "question": final_question,
                "short_verdict": user_intuition or blueprint["short_verdict"],
                "decision_line": decision_line.strip() or blueprint["decision_line"],
                "stop_condition": stop_condition.strip() or blueprint["stop_condition"],
                "review_trigger": blueprint.get("review_trigger") or "下次回溯节点：补齐关键待查一手数据或完成 6 个月验证里程碑后复审。",
                "actor": actor,
            },
            documents=norm_docs,
            hlg_edges=all_hlg_pool,
            blueprint=blueprint,
            research_trace=research_trace,
        )

        _emit(on_step, {
            "stage": "step_done",
            **s5_rec,
            "track_id": persisted["track_id"],
        })

        result = {
            "ok": True,
            **persisted,
            "engine_mode": engine_mode,
            "name": final_name,
            "question": final_question,
            "research_trace": research_trace,
        }
        _emit(on_step, {"stage": "done", "result": result})
        return result

    # ------------------------------------------------------------------
    # Public API 2: Continue Deepening Existing Track (Add Docs / Stage / Re-run)
    # ------------------------------------------------------------------
    def deepen_track(
        self,
        track_id: str,
        *,
        deepen_mode: str = "add_stage",  # add_docs | add_stage | rerun_reasoning
        focus_hint: str = "",
        documents: list[dict[str, Any]] | None = None,
        schema_id: str = "v22_strategic",
        actor: str = "Austin",
    ) -> dict[str, Any]:
        td = self.repo.get_track_detail(track_id)
        if not td:
            raise ValueError("未找到目标研究议题")
        tr = td["track"]
        existing_stages = td.get("stages") or []
        existing_traces = td.get("research_traces") or []
        round_no = len(existing_traces) + 1
        next_stage_num = len(existing_stages) + 1
        schema = get_schema_by_id(schema_id)
        used_live = False

        norm_docs: list[dict[str, Any]] = []
        all_flags: list[dict[str, Any]] = []
        for idx, d in enumerate((documents or [])[:5], start=1):
            txt = (d.get("text") or "").strip()
            dname = (d.get("name") or d.get("title") or f"深化补充文档_{idx}").strip()
            if not txt:
                continue
            pc = preclean_document(dname, txt, d.get("evidence_grade") or "B-机构自报")
            for fl in pc.get("flags") or []:
                all_flags.append({**fl, "doc_name": dname})
            norm_docs.append({
                "id": f"DR-DOC-{uuid.uuid4().hex[:8]}",
                "name": dname,
                "text": txt[:20000],
                "evidence_grade": pc["recommended_grade"],
                "doc_format": d.get("doc_format") or "md",
                "preclean": pc,
            })

        if deepen_mode == "add_docs" and not norm_docs and not focus_hint.strip():
            raise ValueError("补充文档深化模式请至少上传/粘贴 1 篇有效正文文档或填写深化焦点")

        # When rerun_reasoning is selected, explicitly surface unresolved gaps & conflicts for red-team audit
        effective_focus = focus_hint.strip()
        prior_gaps: list[str] = []
        for tr_item in existing_traces:
            prior_gaps.extend((tr_item.get("epistemic_audit") or {}).get("primary_data_gaps") or [])
        if deepen_mode == "rerun_reasoning":
            contested_cfs = [c.get("title", "") for c in (td.get("conflicts") or []) if c.get("status") != "supported"][:2]
            red_ctx = "；".join([x for x in [effective_focus, *contested_cfs[:1], *prior_gaps[:1]] if x])
            effective_focus = red_ctx[:120] or "红军盲区与反证边界复审"

        profile = _detect_domain_profile(f"{tr['name']} {tr['question']} {effective_focus} " + " ".join(d["text"][:800] for d in norm_docs))

        # Extract new HLG edges from added docs + corpus recall + gap-labeled synthesis
        new_edges: list[dict[str, Any]] = []
        for d in norm_docs:
            extracted, emode = _extract_stage2_edges_for_doc(
                self.hlg_extractor,
                title=d["name"],
                text=d["text"],
                schema=schema,
                evidence_grade=d["evidence_grade"],
                max_edges=4,
            )
            if emode == "deepseek_live":
                used_live = True
            for e in extracted:
                new_edges.append({
                    **e,
                    "origin": "doc_stage2",
                    "doc_id": d["id"],
                    "doc_title": d["name"],
                })

        # Recall corpus edges on effective_focus
        q_blob = f"{tr['name']} {tr['question']} {effective_focus} " + " ".join(d["name"] for d in norm_docs)
        anchors = self.retriever.retrieve_anchors(q_blob, track_ids=None, top_k=5)
        existing_rel_ids = set((td.get("relations_map") or {}).keys())
        for r in anchors.get("relations") or []:
            if float(r.get("similarity") or 0.0) >= 0.08 and r["rel_id"] not in existing_rel_ids:
                new_edges.append({
                    "rel_id": r["rel_id"],
                    "existing": True,
                    "origin": "corpus_recall",
                    "doc_id": r.get("doc_id") or "",
                    "doc_title": r.get("entity_name") or "全库既有文献",
                    "domain_id": str(r.get("domain_id") or profile["domain_id"]),
                    "source_cn": r["source_cn"],
                    "source_layer": r.get("source_layer") or "T1",
                    "target_cn": r["target_cn"],
                    "target_layer": r.get("target_layer") or "T2",
                    "relation_type": r["relation_type"],
                    "evidence_grade": r.get("evidence_grade") or "B-机构自报",
                    "confidence": float(r.get("confidence") or 0.84),
                    "explanation_cn": r.get("explanation_cn") or "",
                    "quote_snippet": r.get("quote_snippet") or "",
                    "rationale_tau": _ensure_tau(
                        r.get("rationale_tau"),
                        r.get("explanation_cn") or "",
                        "来自底库既有跨议题证据，迁移时需验证行业边界。",
                        "若目标议题底层经济结构与原行业不同。",
                    ),
                })
                if len([x for x in new_edges if x["origin"] == "corpus_recall"]) >= 2:
                    break

        if len(new_edges) < 4:
            syn, syn_live = self._synthesize_inferred_hlg_edges(
                name=f"{tr['name']}·{effective_focus[:10]}" if effective_focus else tr["name"],
                question=effective_focus or tr["question"],
                profile=profile,
                doc_edges=[e for e in new_edges if e["origin"] == "doc_stage2"],
                corpus_edges=[e for e in new_edges if e["origin"] == "corpus_recall"],
                count=max(2, 4 - len(new_edges)),
                moic_dpi_flagged=any(f["code"] == "MOIC_DPI_CONFLATION_RISK" for f in all_flags),
            )
            if syn_live:
                used_live = True
            new_edges.extend(syn)

        for idx, e in enumerate(new_edges, start=1):
            if not e.get("existing"):
                e["rel_id"] = f"DR-DP-{uuid.uuid4().hex[:6]}-{idx:02d}"
                e["source_key"] = f"DR:DP:{e.get('source_layer', 'T1')}:{e['source_cn'][:20]}"
                e["target_key"] = f"DR:DP:{e.get('target_layer', 'T2')}:{e['target_cn'][:20]}"
            meta = REL_META.get(e["relation_type"], {})
            e["rel_cn"] = meta.get("cn", e["relation_type"])
            e["rel_color"] = meta.get("color", "#1c3d35")

        sup_ids = [e["rel_id"] for e in new_edges if e["relation_type"] not in ("Challenges", "Shifts-Constraint")][:3]
        chg_ids = [e["rel_id"] for e in new_edges if e["relation_type"] in ("Challenges", "Shifts-Constraint")][:3]
        if not sup_ids:
            sup_ids = [new_edges[0]["rel_id"]]
        if not chg_ids:
            chg_ids = [new_edges[-1]["rel_id"]]

        default_focus_lbl = "红军盲区反证" if deepen_mode == "rerun_reasoning" else "深化专项验证"
        focus_label = (focus_hint.strip() or (norm_docs[0]["name"][:14] if norm_docs else default_focus_lbl))[:14]
        stem = _clean_stem(focus_hint or (effective_focus if deepen_mode == "rerun_reasoning" else tr["name"]), 14)

        stage_obj = self._build_deepen_stage(
            track_name=tr["name"],
            track_question=tr["question"],
            focus_hint=effective_focus,
            focus_label=focus_label,
            stem=stem,
            next_stage_num=next_stage_num,
            new_edges=new_edges,
            sup_ids=sup_ids,
            chg_ids=chg_ids,
            has_docs=bool(norm_docs),
            is_red_team=(deepen_mode == "rerun_reasoning"),
        )
        if stage_obj.pop("_used_live", False):
            used_live = True

        new_conflict = {
            "title": f"{'红军反证分歧' if deepen_mode == 'rerun_reasoning' else '深化分歧'}（第 {round_no} 轮）：围绕「{focus_label}」应激进切入还是先补关键前提？",
            "camp_a": {
                "label": "正方 · 窗口期抢位派",
                "thesis": f"基于本轮新增 {len(new_edges)} 条 HLG 证据（含 {len(norm_docs)} 篇补充材料），该方向具备可验证切口，延迟决策可能错失头部客户卡位。",
            },
            "camp_b": {
                "label": "反方 · 边界约束谨慎派",
                "thesis": f"本轮仍暴露未核验假设与约束迁移风险（{new_edges[-1]['source_cn']}），未拿到独立第三方定量复测前不宜重资产加码。",
            },
            "root_cause": "新增证据提升了机制清晰度，但核心变量在真实生产/商业化环境中的边界尚未完全收口。",
            "verification_action": "设定 90 天定向验证任务，按实付合同或盲测误差定胜负。",
            "linked_rel_ids": list(dict.fromkeys(sup_ids + chg_ids))[:4],
        }

        new_proposal = {
            "title": f"深化行动提案（第 {round_no} 轮）：针对「{focus_label}」启动 90 天小步实证与反证核查",
            "payload": {
                "verdict": "建议附带量化门槛推进，严守事实与模型推断分层纪律。",
                "summary": f"结合本轮新增 {len(norm_docs)} 篇文档与 {len(new_edges)} 条 HLG 逻辑边，优先核验最紧约束环并补齐待查一手数据。",
                "fatal_risk": "若直接把未审计自报数据或模型推断当作立项依据，可能放大资源错配。",
            },
            "linked_rel_ids": list(dict.fromkeys(sup_ids + chg_ids))[:4],
        }

        engine_mode = f"deepseek_live ({self.llm.last_model_used or self.llm.model_heavy})" if used_live else "local_deep_research_engine"
        round_mode_label = (
            "红军盲区重跑反证深化"
            if deepen_mode == "rerun_reasoning"
            else ("补充文档深化" if norm_docs else "追加阶段与重跑推演")
        )
        dp_moic_flag = any(f["code"] == "MOIC_DPI_CONFLATION_RISK" for f in all_flags)
        dp_self_cap = any(f["code"] == "SELF_REPORTED_CLAIM" for f in all_flags)
        deepen_trace = {
            "run_id": f"dp-{uuid.uuid4().hex[:8]}",
            "round": round_no,
            "title": f"第 {round_no} 轮继续深化（{round_mode_label}）",
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "mode": deepen_mode,
            "engine_mode": engine_mode,
            "input_summary": {
                "focus_hint": effective_focus,
                "doc_titles": [d["name"] for d in norm_docs],
                "preclean_flags": all_flags,
            },
            "steps": [
                {"step": 1, "label": "① 增量预清洗与深化聚焦", "status": "done", "summary": f"模式：{round_mode_label}；聚焦方向：{focus_label}；新增文档 {len(norm_docs)} 篇。"},
                {"step": 2, "label": "② 增量 HLG 抽取与全库补召回", "status": "done", "summary": f"新增挂载 {len(new_edges)} 条完整 Rationale-τ 逻辑边。"},
                {"step": 3, "label": "③ 追加研究阶段与四段论据", "status": "done", "summary": f"追加阶段 {stage_obj['code']}「{stage_obj['label']}」含 {len(stage_obj['topics'])} 道问+结子题、1 组新分歧与 1 项深化提案。"},
            ],
            "evidence_breakdown": {
                "total_hlg_edges": len(new_edges),
                "doc_stage2_count": len([e for e in new_edges if e["origin"] == "doc_stage2"]),
                "corpus_recall_count": len([e for e in new_edges if e["origin"] == "corpus_recall"]),
                "model_inferred_count": len([e for e in new_edges if e["origin"] == "model_inferred"]),
            },
            "hlg_edges": [
                {
                    "rel_id": e["rel_id"],
                    "origin": e["origin"],
                    "doc_title": e.get("doc_title") or "",
                    "source_cn": e["source_cn"],
                    "source_layer": e["source_layer"],
                    "target_cn": e["target_cn"],
                    "target_layer": e["target_layer"],
                    "relation_type": e["relation_type"],
                    "rel_cn": e.get("rel_cn", e["relation_type"]),
                    "rel_color": e.get("rel_color", "#1c3d35"),
                    "evidence_grade": e["evidence_grade"],
                    "confidence": e["confidence"],
                    "explanation_cn": e["explanation_cn"],
                    "rationale_tau": e["rationale_tau"],
                }
                for e in new_edges
            ],
            "collisions": detect_corpus_collisions(self.repo, new_edges, limit=4),
            "epistemic_audit": {
                "self_report_capped": dp_self_cap,
                "moic_dpi_guarded": True,
                "moic_dpi_risk_detected": dp_moic_flag,
                "inferred_explicitly_marked": True,
                "primary_data_gaps": prior_gaps[:4],
            },
        }

        res = self.repo.append_deepen_to_track(
            track_id=track_id,
            documents=norm_docs,
            hlg_edges=new_edges,
            new_stage=stage_obj,
            new_conflict=new_conflict,
            new_proposal=new_proposal,
            deepen_trace=deepen_trace,
            actor=actor,
        )
        return {"ok": True, "engine_mode": engine_mode, **res, "deepen_trace": deepen_trace}

    # ------------------------------------------------------------------
    # Internal Helpers (Live DeepSeek + Rich Deterministic Fallback)
    # ------------------------------------------------------------------
    def _frame_question_and_intent(
        self,
        *,
        mode: str,
        name: str,
        question: str,
        tag: str,
        short_verdict: str,
        docs: list[dict[str, Any]],
        stage2_result: dict[str, Any] | None,
        profile: dict[str, str],
    ) -> dict[str, Any]:
        if name and question:
            return {"name": name, "question": question, "tag": tag or profile["tag"], "used_live": False}

        doc_summary = "\n".join(f"- 《{d['name']}》: {d['text'][:900]}" for d in docs[:3])
        if not doc_summary and stage2_result:
            edges = (stage2_result.get("merged_graph") or {}).get("edges") or []
            doc_summary = "\n".join(f"- [{e.get('relation_type')}] {e.get('source_cn')} -> {e.get('target_cn')}: {e.get('explanation_cn', '')[:120]}" for e in edges[:6])

        if self.llm.configured and doc_summary:
            sys_p = (
                "你是顶级战略研究总编。请基于用户投入的文档材料，自动提炼一个高价值、可证伪的顶层战略研究议题。\n"
                "严格输出 JSON：{\"name\":\"<=14字简洁中文议题名\",\"question\":\"<=45字清晰战略追问（必须以？结尾）\",\"tag\":\"<=8字标签\"}"
            )
            usr_p = f"已有简称：{name or '待自动提炼'}\n已有追问：{question or '待自动提炼'}\n文档核心内容：\n{doc_summary[:2800]}"
            res = self.llm.chat_json(sys_p, usr_p, tier="light", temperature=0.2, max_tokens=400)
            if res and res.get("name") and res.get("question"):
                return {
                    "name": name or str(res["name"]).strip()[:18],
                    "question": question or _ensure_question_title(str(res["question"])),
                    "tag": tag or str(res.get("tag") or "文档自动立题")[:12],
                    "used_live": True,
                }

        # Deterministic doc-to-question framing
        if docs:
            base = _strip_doc_ext(docs[0]["name"])
            derived_name = name or (base[:16] if len(base) >= 4 else profile["t2_demand"][:14])
            if not question:
                derived_q = f"围绕「{derived_name}」，核心技术/商业约束在哪里？在何种条件下能跑通可持续现金流？"
            else:
                derived_q = question
            return {"name": derived_name, "question": derived_q, "tag": tag or "文档自动立题", "used_live": False}

        derived_name = name or _clean_stem(question, 14)
        derived_q = question or f"围绕「{derived_name}」，最关键的价值捕获壁垒与证伪边界在哪里？"
        return {"name": derived_name, "question": derived_q, "tag": tag or profile["tag"], "used_live": False}

    def _synthesize_inferred_hlg_edges(
        self,
        *,
        name: str,
        question: str,
        profile: dict[str, str],
        doc_edges: list[dict[str, Any]],
        corpus_edges: list[dict[str, Any]],
        count: int,
        moic_dpi_flagged: bool,
    ) -> tuple[list[dict[str, Any]], bool]:
        llm_out: list[dict[str, Any]] = []
        used_live = False
        if self.llm.configured and count > 0:
            existing_txt = "\n".join(
                f"- [{e['relation_type']}] {e['source_cn']} -> {e['target_cn']}"
                for e in (doc_edges + corpus_edges)[:8]
            )
            sys_p = (
                "你是 Strategic Research OS 的战略逻辑图谱（HLG）推理补全引擎。"
                f"请围绕研究问题，补全 {count} 条填补底库缺口的结构化推理逻辑边（须同时包含正面机制与反面挑战/约束迁移边）。\n"
                "【铁律】这些边属于模型结构化推断而非外部核实事实：evidence_grade 必须统一填「D-内部观点」，"
                "explanation_cn 必须以「【模型推断·待补一手数据】」开头，rationale_tau 必须完整且不得把融资/估值写成实收现金 DPI！\n"
                "严格输出 JSON：{\"edges\":[{\"source_cn\":\"<=20字\",\"source_layer\":\"T1|T2|T3\",\"target_cn\":\"<=20字\","
                "\"target_layer\":\"T1|T2|T3\",\"relation_type\":\"Anchors|Validates|Challenges|Shifts-Constraint|Operationalizes|Couples-With|Signals\","
                "\"domain_id\":\"1-16\",\"explanation_cn\":\"【模型推断·待补一手数据】...\",\"rationale_tau\":{\"mechanism\":\"...\",\"preconditions\":\"...\",\"invalidation_trigger\":\"...\"}}]}"
            )
            usr_p = f"研究议题：{name}\n核心追问：{question}\n已有 HLG 边：\n{existing_txt or '暂无'}"
            res = self.llm.chat_json(sys_p, usr_p, tier="light", temperature=0.25, max_tokens=2200)
            if res and isinstance(res.get("edges"), list) and len(res["edges"]) >= 1:
                for e in res["edges"][:count]:
                    rtype = e.get("relation_type") if e.get("relation_type") in VALID_REL_TYPES else "Signals"
                    exp = str(e.get("explanation_cn") or "").strip()
                    if not exp:
                        continue
                    if "模型推断" not in exp:
                        exp = f"【模型推断·待补一手数据】{exp}"
                    tau = _ensure_tau(
                        e.get("rationale_tau"),
                        exp[:140],
                        "模型结构化推断，尚未经独立第三方实证核验，需补齐一手数据。",
                        "若一线客户访谈、盲测或审计财务数据得出相反结果。",
                    )
                    llm_out.append({
                        "origin": "model_inferred",
                        "doc_id": "",
                        "doc_title": "模型结构化推断（待补一手数据）",
                        "domain_id": str(e.get("domain_id") or profile["domain_id"]),
                        "source_cn": str(e.get("source_cn") or "结构化机制假设")[:28],
                        "source_layer": e.get("source_layer") if e.get("source_layer") in ("T1", "T2", "T3") else "T1",
                        "target_cn": str(e.get("target_cn") or profile["t2_demand"])[:28],
                        "target_layer": e.get("target_layer") if e.get("target_layer") in ("T1", "T2", "T3") else "T2",
                        "relation_type": rtype,
                        "evidence_grade": "D-内部观点",
                        "confidence": 0.72,
                        "explanation_cn": exp[:300],
                        "quote_snippet": "模型结构化推理补边（无直接外部原文摘录，需补一手实证）。",
                        "rationale_tau": tau,
                    })
                if llm_out:
                    used_live = True
                    if len(llm_out) >= count:
                        return llm_out[:count], True

        # Deterministic domain-aware structured HLG inference bank (strictly marked D-内部观点 / 模型推断)
        stem = _clean_stem(name, 12)
        dom = profile["domain_id"]
        templates = [
            {
                "source_cn": profile["t3_anchor"][:24],
                "source_layer": "T3",
                "target_cn": f"{stem}核心付费刚需与壁垒",
                "target_layer": "T2",
                "relation_type": "Anchors",
                "explanation_cn": f"【模型推断·待补一手数据】将「{name}」锚定至宏观战略域「{profile['t3_anchor']}」，界定需求刚性与供给壁垒两条主检验轴。",
                "mech": "以顶层战略理论框架锁定该议题的可证伪结构维度，防止陷入表层叙事。",
                "pre": "模型结构化推断，需结合行业一手访谈与财务对标验证。",
                "inv": "若该赛道出现颠覆既有行业边界的新监管或底层物理突破。",
            },
            {
                "source_cn": f"{stem}硬痛点与预算归口",
                "source_layer": "T1",
                "target_cn": profile["t2_demand"][:24],
                "target_layer": "T2",
                "relation_type": "Validates",
                "explanation_cn": f"【模型推断·待补一手数据】只有当「{name}」直击客户刚性降本、强制合规或良率红线时，试点才可转化为可续费商业合同。",
                "mech": "客户预算归口与可量化 ROI 缩短采购决策链并支撑商业复购。",
                "pre": "模型结构化推断，待补齐至少 3 家目标客户真实采购合同与预算口径。",
                "inv": "若客户仅停留于免费 PoC 试用且次年续费率低于 60%。",
            },
            {
                "source_cn": f"{stem}伪需求与长验证拖累",
                "source_layer": "T1",
                "target_cn": profile["t2_demand"][:24],
                "target_layer": "T2",
                "relation_type": "Challenges",
                "explanation_cn": f"【模型推断·待补一手数据】若「{name}」切换成本高、验收标准模糊或认证周期超过 24 个月，客户口头兴趣将难以兑现为真实收入。",
                "mech": "隐性集成成本与组织验收摩擦抵消技术单点提效，导致转化漏斗大幅衰减。",
                "pre": "模型结构化推断，需核查行业平均导入周期与失败试点比例。",
                "inv": "若存在强制合规窗口或免认证短验证切口实现 6 个月内回款。",
            },
            {
                "source_cn": f"上游通用能力商品化挤压",
                "source_layer": "T1",
                "target_cn": profile["t2_supply"][:24],
                "target_layer": "T2",
                "relation_type": "Shifts-Constraint",
                "explanation_cn": f"【模型推断·待补一手数据】随着开源模型或上游标准件加速拉平浅层能力，「{name}」的价值瓶颈正向专有闭环数据、工程交付与合规认证迁移。",
                "mech": "上游边际成本下降会压缩浅层封装溢价，使最紧约束环向不可复制的互补资产转移。",
                "pre": "模型结构化推断，需盘点开源替代进度与头部大厂纵向整合动向。",
                "inv": "若底层算法或核心工艺在 3 年内保持不可绕过的专利/物理垄断。",
            },
            {
                "source_cn": f"{stem}扣非毛利与现金流底线",
                "source_layer": "T1",
                "target_cn": profile["t2_econ"][:24],
                "target_layer": "T2",
                "relation_type": "Operationalizes",
                "explanation_cn": (
                    f"【模型推断·待补一手数据】严禁把融资额、账面估值或标称 MOIC/IRR 混同为实收现金回报（DPI）；"
                    f"评估「{name}」必须穿透扣除非标定制与硬件转售后的可持续净毛利及现金回本周期。"
                ),
                "mech": "以扣非毛利率、回款账期与实收现金流作为硬性商业闭环标尺，剔除融资叙事水分。",
                "pre": "模型结构化推断，需补齐标杆企业审计财报或真实单位经济模型。",
                "inv": "若高毛利标准化产品占比快速抬升至 70% 以上并实现经营性现金流转正。",
            },
            {
                "source_cn": f"{stem}重资产定制与账期错配",
                "source_layer": "T1",
                "target_cn": profile["t2_econ"][:24],
                "target_layer": "T2",
                "relation_type": "Challenges",
                "explanation_cn": f"【模型推断·待补一手数据】若「{name}」高度依赖重 CapEx 投入或大客户非标定制，规模扩张期反而会放大现金流缺口与折旧压力。",
                "mech": "重资产折旧刚性与项目制人力投入随收入线性增长，锁死资本效率与估值倍数。",
                "pre": "模型结构化推断，需核验单位交付人天与设备利用率阈值。",
                "inv": "若通过模块化平台或设备轻资产合作实现边际交付成本递减。",
            },
            {
                "source_cn": profile["t2_demand"][:24],
                "source_layer": "T2",
                "target_cn": profile["t2_supply"][:24],
                "target_layer": "T2",
                "relation_type": "Couples-With",
                "explanation_cn": f"【模型推断·待补一手数据】「{name}」的商业化速度取决于需求侧验收门槛与供给侧真实泛化能力的双边耦合，单点技术领先不足以跨越鸿沟。",
                "mech": "供需两侧约束协同作用，任何一侧短板都会决定整体放量上限。",
                "pre": "模型结构化推断，待结合具体细分场景对照验证。",
                "inv": "若出现平台级标准接口彻底解耦上游供给与下游交付。",
            },
            {
                "source_cn": f"{stem}阶段性量化止损信号",
                "source_layer": "T1",
                "target_cn": f"{stem}立项与资源配置决策",
                "target_layer": "T2",
                "relation_type": "Signals",
                "explanation_cn": f"【模型推断·待补一手数据】在 6–12 个月窗口内，是否拿下非关联付费标杆客户与第三方独立复测通过，是判断「{name}」成立与否的领先信号。",
                "mech": "将抽象赛道判断前置拆解为可第三方观测的领先指标，防范沉没成本偏误。",
                "pre": "模型结构化推断，需由决策人根据自身资本久期设定具体数值阈值。",
                "inv": "若行业进入长周期政策补贴或并购套利逻辑而非市场化商业检验。",
            },
        ]
        # If MOIC/DPI flagged, prioritize the DPI guardrail edge early
        if moic_dpi_flagged:
            templates.insert(1, templates.pop(4))

        out = list(llm_out)
        seen_pairs = {(e["source_cn"], e["target_cn"]) for e in out}
        for t in templates:
            if len(out) >= count:
                break
            if (t["source_cn"], t["target_cn"]) in seen_pairs:
                continue
            seen_pairs.add((t["source_cn"], t["target_cn"]))
            out.append({
                "origin": "model_inferred",
                "doc_id": "",
                "doc_title": "模型结构化推断（待补一手数据）",
                "domain_id": dom,
                "source_cn": t["source_cn"],
                "source_layer": t["source_layer"],
                "target_cn": t["target_cn"],
                "target_layer": t["target_layer"],
                "relation_type": t["relation_type"],
                "evidence_grade": "D-内部观点",
                "confidence": 0.72,
                "explanation_cn": t["explanation_cn"],
                "quote_snippet": "模型结构化推理补边（非已核实外部事实，待补一手数据）。",
                "rationale_tau": {
                    "mechanism": t["mech"],
                    "preconditions": t["pre"],
                    "invalidation_trigger": t["inv"],
                },
            })
        return out[:count], used_live

    def _synthesize_research_blueprint(
        self,
        *,
        name: str,
        question: str,
        user_intuition: str,
        decision_line: str,
        stop_condition: str,
        profile: dict[str, str],
        hlg_pool: list[dict[str, Any]],
        docs: list[dict[str, Any]],
        collisions: list[dict[str, Any]],
        moic_dpi_flagged: bool,
    ) -> tuple[dict[str, Any], bool]:
        if self.llm.configured:
            hlg_lines = "\n".join(
                f"- [{e['rel_id']} | {e['origin']} | {e['evidence_grade']} | {e['relation_type']}] "
                f"{e['source_cn']} -> {e['target_cn']}: {e['explanation_cn'][:140]}"
                for e in hlg_pool
            )
            doc_ctx = "\n".join(f"- 《{d['name']}》({d['evidence_grade']}): {d['text'][:600]}" for d in docs[:2])
            sys_p = (
                "你是 Strategic Research OS 首席战略研究架构师。请基于给定的 HLG 逻辑边清单（严禁编造不存在的 rel_id！），"
                "一次性产出准 AI4M 高密度战略研究包。\n"
                "【绝对铁律】：\n"
                "1) 严格区分事实与推断：引用 `origin=model_inferred` 的结论必须显式标注「模型推断 / 待补一手数据」，绝不可冒充已核实事实；"
                "严禁把融资额/账面估值/MOIC 混写为实收现金回报(DPI)。\n"
                "2) 产出 3 个正交阶段（01/02/03），共 7 个子问题（每阶段 2 个 L1 子问题 + 第 1 阶段第 1 题下挂 1 个 depth=2 的 L2 深度下钻示范）。\n"
                "3) 每道子问题的 title 必须是以「？」结尾的清晰中文问句，short_verdict 是直给判断的一句话结论；阶段 short_verdict 不得与 split_rationale 重复。\n"
                "4) 每道子问题必须含完整四段论据（verdict/mechanism/counter/boundary）+ 正反竞争假设（h_a/h_b），且每段必须挂载真实 rel_id 列表。\n"
                "5) 产出 2–3 组显式结构性分歧（conflicts）+ 2 项可执行战略行动提案（proposals）+ 1 项外部冲击推演（shocks）。\n"
                "严格输出 JSON：\n"
                '{"short_verdict":"<=48字总判断","decision_line":"战略待决：...","stop_condition":"停止/转向条件：...",'
                '"stages":[{"code":"01","label":"<=10字阶段名","question":"阶段追问？","short_verdict":"阶段一句结论","split_rationale":"拆解逻辑","theory_name":"理论框架名","theory_rel_ids":["rel_id"],'
                '"topics":[{"code":"1.1","depth":1,"parent_code":"","title":"明确问句？","split_dimension":"<=12字拆解维度","short_verdict":"一句结论",'
                '"blocks":{"verdict":{"headline":"...","summary":"...","rel_ids":["rel_id"]},"mechanism":{"headline":"...","summary":"...","rel_ids":["rel_id"]},"counter":{"headline":"...","summary":"...","rel_ids":["rel_id"]},"boundary":{"headline":"...","summary":"...","gap_note":"待补一手数据清单","rel_ids":["rel_id"]}},'
                '"h_a":{"title":"正方假设","premise":"成立前提","plan":"验证计划","rel_ids":["rel_id"]},'
                '"h_b":{"title":"反方假设","premise":"证伪前提","plan":"验证计划","rel_ids":["rel_id"]}}]}],'
                '"conflicts":[{"title":"分歧标题","camp_a":{"label":"正方","thesis":"..."},"camp_b":{"label":"反方","thesis":"..."},"root_cause":"分歧根源","verification_action":"验证动作","rel_ids":["rel_id"]}],'
                '"proposals":[{"title":"行动提案标题","verdict":"核心建议","summary":"具体打法","fatal_risk":"致命风险","rel_ids":["rel_id"]}],'
                '"shocks":[{"title":"冲击场景","chain_reaction":"连锁传导","strategic_response":"应对方案","rel_ids":["rel_id"]}]}'
            )
            usr_p = (
                f"研究议题：{name}\n核心追问：{question}\n用户初始直觉：{user_intuition or '无'}\n"
                f"用户待决线：{decision_line or '自动提炼'}\n文档摘要：\n{doc_ctx or '无（纯研究问题模式）'}\n\n"
                f"可用 HLG 逻辑边（必须从中选取真实 rel_id 挂载）：\n{hlg_lines}"
            )
            res = self.llm.chat_json(sys_p, usr_p, tier="heavy", temperature=0.25, timeout_sec=65.0, max_tokens=4000)
            if res and isinstance(res.get("stages"), list) and len(res["stages"]) >= 2:
                return res, True

        return self._deterministic_blueprint(
            name=name,
            question=question,
            user_intuition=user_intuition,
            decision_line=decision_line,
            stop_condition=stop_condition,
            profile=profile,
            hlg_pool=hlg_pool,
            docs=docs,
            collisions=collisions,
            moic_dpi_flagged=moic_dpi_flagged,
        ), False

    def _deterministic_blueprint(
        self,
        *,
        name: str,
        question: str,
        user_intuition: str,
        decision_line: str,
        stop_condition: str,
        profile: dict[str, str],
        hlg_pool: list[dict[str, Any]],
        docs: list[dict[str, Any]],
        collisions: list[dict[str, Any]],
        moic_dpi_flagged: bool,
    ) -> dict[str, Any]:
        sup_edges = [e for e in hlg_pool if e["relation_type"] not in ("Challenges", "Shifts-Constraint")]
        chg_edges = [e for e in hlg_pool if e["relation_type"] in ("Challenges", "Shifts-Constraint")]
        doc_edges = [e for e in hlg_pool if e["origin"] == "doc_stage2"]
        cor_edges = [e for e in hlg_pool if e["origin"] == "corpus_recall"]

        def pick(pool: list[dict[str, Any]], idx: int, k: int = 2) -> list[dict[str, Any]]:
            src = pool if pool else hlg_pool
            if not src:
                return []
            out = []
            for i in range(k):
                cand = src[(idx + i) % len(src)]
                if cand["rel_id"] not in {x["rel_id"] for x in out}:
                    out.append(cand)
            return out

        def fmt_ev(edges: list[dict[str, Any]]) -> str:
            parts = []
            for e in edges[:2]:
                tag = "文档原文" if e["origin"] == "doc_stage2" else ("底库实证" if e["origin"] == "corpus_recall" else "模型推断·待补数据")
                rcn = e.get("rel_cn") or REL_META.get(e["relation_type"], {}).get("cn") or e["relation_type"]
                parts.append(f"[{tag}|{rcn}] {e['source_cn']}→{e['target_cn']}（{e['explanation_cn'][:72]}）")
            return "；".join(parts)

        stem = _clean_stem(name, 14)
        has_docs = len(docs) > 0
        src_desc = f"基于 {len(docs)} 篇投入文档（{len(doc_edges)} 条原文 HLG）与底库召回（{len(cor_edges)} 条）" if has_docs else f"基于底库 9,290 边召回（{len(cor_edges)} 条）与结构化模型推断"
        dpi_warn = "【口径红线】严禁将融资额、账面估值或标称 IRR/MOIC 混写为实收现金回报（DPI），须穿透扣非净现金流。" if moic_dpi_flagged else "需区分账面签约/融资热度与扣非实收净现金流（DPI/FCF），避免以融资进度替代商业闭环。"

        def make_topic(
            code: str,
            depth: int,
            parent_code: str,
            title: str,
            dim: str,
            verdict_short: str,
            v_hl: str,
            m_hl: str,
            c_hl: str,
            b_hl: str,
            gap_note: str,
            h_a_title: str,
            h_a_prem: str,
            h_b_title: str,
            h_b_prem: str,
            seed_i: int,
        ) -> dict[str, Any]:
            s_evs = pick(sup_edges, seed_i, 2)
            c_evs = pick(chg_edges, seed_i, 2)
            all_evs = list({e["rel_id"]: e for e in (s_evs + c_evs)}.values())
            inferred_only = all(e["origin"] == "model_inferred" for e in s_evs)
            v_prefix = "【模型推断·待补一手数据】" if inferred_only else ""
            return {
                "code": code,
                "depth": depth,
                "parent_code": parent_code,
                "title": _ensure_question_title(title),
                "split_dimension": dim,
                "short_verdict": verdict_short,
                "blocks": {
                    "verdict": {
                        "headline": f"{v_prefix}{v_hl}",
                        "summary": f"{src_desc}：{fmt_ev(s_evs)}。",
                        "rel_ids": [e["rel_id"] for e in s_evs],
                    },
                    "mechanism": {
                        "headline": m_hl,
                        "summary": f"作用机制拆解：{s_evs[0]['rationale_tau']['mechanism'] if s_evs else '需核验核心因果链'}。关键支撑边：{fmt_ev(s_evs)}。",
                        "rel_ids": [e["rel_id"] for e in s_evs],
                    },
                    "counter": {
                        "headline": c_hl,
                        "summary": f"红军反证与失效触发：{c_evs[0]['rationale_tau']['invalidation_trigger'] if c_evs else '前提击穿即失效'}。主要反证边：{fmt_ev(c_evs)}。",
                        "rel_ids": [e["rel_id"] for e in c_evs],
                    },
                    "boundary": {
                        "headline": b_hl,
                        "summary": f"成立前提：{all_evs[0]['rationale_tau']['preconditions'] if all_evs else '现行行业边界条件'}。{dpi_warn}",
                        "gap_note": gap_note,
                        "rel_ids": [e["rel_id"] for e in all_evs[:2]],
                    },
                },
                "h_a": {
                    "title": h_a_title,
                    "premise": h_a_prem,
                    "plan": "6 个月内验证非关联客户首单复购、独立第三方盲测或可审计现金流指标。",
                    "rel_ids": [e["rel_id"] for e in s_evs],
                },
                "h_b": {
                    "title": h_b_title,
                    "premise": h_b_prem,
                    "plan": "通过反例样本排查、失败试点复盘与最紧约束压力测试验证证伪阈值。",
                    "rel_ids": [e["rel_id"] for e in c_evs],
                },
            }

        s1_t1 = make_topic(
            "1.1", 1, "",
            f"「{stem}」的核心刚需痛点与真实买单人预算边界在哪里？",
            "需求侧刚需与买单验证",
            "必须区分口头试用兴趣与硬性预算签单，只有击穿降本/合规/良率刚性红线才能放量",
            f"「{stem}」的真实突破口在于客户无法回避的硬性痛点与明确预算归口。",
            "硬痛点带来可量化 ROI 与高切换壁垒，避免陷入长期免费 PoC 泥潭。",
            "警惕“技术演示惊艳但客户无独立采购预算”的伪需求陷阱。",
            "结论仅在存在清晰买单人与可量化验收标准的细分行业成立。",
            "待补一手数据：至少 3–5 家目标客户的年度预算归口、采购审批链与真实续费率实测。",
            f"H_A：细分场景已形成刚性预算切口，「{stem}」可于 6–12 个月内拿到可复制付费合同。",
            "目标客户存在强制合规、成本墙或产能瓶颈，且切换停线代价可控。",
            f"H_B：当前主要为探索性试点预算，「{stem}」因验收标准模糊与切换摩擦难以规模转化。",
            "客户更倾向内部观望或由既有供应商免费附赠替代方案。",
            0,
        )
        s1_t1_l2 = make_topic(
            "1.1.1", 2, "1.1",
            f"在「{stem}」首单切入阶段，哪类细分场景的验收周期最短且最易跨过非关联第二客户关口？",
            "L2 · 首客到非关联二客下钻",
            "优先锁定 6–12 个月短验证切口与可脱敏复用数据边界，严防被单一首客定制锁死",
            "短验证切口 + 非关联第二客户扩张能力，是检验首单是否具备平台复制性的试金石。",
            "若首单高度依赖关联方或独家排他条款，将直接阻断同业竞品采纳，必须前置脱敏权属设计。",
            "过度依赖单一标杆首客非标定制，易沦为低毛利项目外包而丧失复制性。",
            "适用于面向中大型企业/工业客户交付的场景，需核实合同数据衍生权与排他条款。",
            "待补一手数据：标杆样本的非关联第二客户签约耗时、定制人天占比与合同数据再训练条款。",
            "H_A：通过标准化模块与脱敏协议，18 个月内可跑通 ≥2 家非关联客户复购。",
            "核心痛点跨客户高度同构，且首客无排他性股权/数据封锁。",
            "H_B：行业碎片化与数据保密红线导致每进一家新客户都需重做定制，无法形成飞轮。",
            "下游甲方高度集中且掌握核心工艺/业务数据垄断权。",
            1,
        )
        s1_t2 = make_topic(
            "1.2", 1, "",
            f"「{stem}」真正的供给卡脖子壁垒在哪里？哪些浅层环节已被开源或巨头拉平？",
            "供给侧壁垒与约束迁移",
            "上游通用能力加速商品化，超额利润正加速向专有闭环数据、工程验证与合规入口迁移",
            "价值最终留存于最紧约束环，而非已被开源拉平的浅层功能封装。",
            "技术单点提效会触发约束迁移，把核心瓶颈推向下游验收、表征保真或本地交付。",
            "若停留在易被上游大模型/巨头原生功能覆盖的薄封装层，将面临估值与毛利双杀。",
            "需结合开源社区迭代速度与上游平台纵向整合边界动态重估。",
            "待补一手数据：开源替代方案在 OOD/真实工况下的独立盲测误差对比与切换成本。",
            "H_A：掌握不可替代的专有闭环数据/工程工艺底座，可抵御上游免费开源挤压。",
            "底层存在强物理/合规/数据护城河，上游通用模型难以直接端到端穿透。",
            "H_B：上游平台纵向一体化将在 12–24 个月内吞噬独立中间层利润池。",
            "客户更偏好既有平台捆绑，不愿为单点工具多付独立集成与安全审计成本。",
            2,
        )

        s2_t1 = make_topic(
            "2.1", 1, "",
            f"「{stem}」的端到端完整成本与收费模式如何匹配？扣非净毛利与现金流算得平吗？",
            "单位经济与收费账本",
            "定价必须服从下游真实净利率，剥离融资叙事与定制转售后核验可持续毛利与实收现金",
            "单位经济能否闭环取决于端到端任务完整成本（含重试/验收/定制）与回款账期。",
            "按交付结果或被验收任务分层计费、配合成本路由控制，是守住可持续净毛利的关键机制。",
            "严防把账面合同额/高估值融资/标称 MOIC 误当健康现金流，重定制与折旧会放大亏损。",
            "必须剔除一次性政府补贴、算力/硬件低毛利转售与关联方服务费回流后单独核算。",
            "待补一手数据：剥离非标定制与硬件转售后的纯产品毛利率、单客回本周期（CAC Payback）与经营净现金流。",
            "H_A：标准化交付占比 >65%，扣非毛利率与现金流可在 18–24 个月内打平。",
            "多模型路由/工程标准化能把边际交付成本持续压低至定价的 30% 以内。",
            "H_B：隐性人力定制、算力重试或重资产折旧使规模扩张伴随现金流恶化。",
            "客户验收门槛高导致返工成本吞噬前端效率红利。",
            3,
        )
        s2_t2 = make_topic(
            "2.2", 1, "",
            f"在「{stem}」落地过程中，组织交付、数据保密与合规责任会引发哪些隐性阻力？",
            "组织落地与合规红线",
            "决定商业放量速度的往往不是单点技术峰值，而是工作流嵌入度与本地合规/保密红线",
            "嵌入一线高频工作流并满足权限隔离/本地私有化红线，才能跨过企业采购委员会。",
            "高错误代价场景中，可审计追溯、权限边界与本地私有化交付构成真正切换成本。",
            "忽视甲方数据保密与合规审计要求，将直接导致项目卡死在信息安全评审门外。",
            "在强监管/核心工业配方场景下，远程纯云端共享模式面临刚性抵触。",
            "待补一手数据：目标行业采购委员会的必检安全清单、本地部署成本增量与交付运维人天。",
            "H_A：前置私有化/合规审计架构可将客户留存率推升至 >90%，构建高切换壁垒。",
            "客户愿为合规确定性与工作流深度集成支付溢价。",
            "H_B：私有化部署与定制合规显著拉长交付周期并拖累毛利率。",
            "每家客户 IT/安全架构差异过大导致产品难以统一升级维护。",
            4,
        )

        s3_t1 = make_topic(
            "3.1", 1, "",
            f"对照全库既有成败标杆与红军视角，「{stem}」最可能死在哪一步？",
            "红军事前验尸与反例对照",
            "最致命死因通常是验证周期耗干现金流、账面指标掩盖实收现金缺口或反事实净贡献不足",
            "引入失败反例分母与事前验尸机制，是避免幸存者偏误与战略重注踩坑的最高杠杆。",
            "对比全库跨议题同构规律：单押长周期重资产或无真实 DPI 闭环的叙事在周期收紧时最易证伪。",
            "仅凭机构自报演示或头部幸存者案例外推，极易系统性高估胜率并低估死亡之谷深度。",
            "反例迁移需核查资本周期、行业认证墙与客户集中度差异，避免机械类比。",
            "待补一手数据：同赛道至少 2–3 个失败/转型反例的真实停滞原因与资金消耗复盘。",
            "H_A：通过短验证切口 + 轻重资产解耦，可规避历史标杆的现金流错配陷阱。",
            "团队具备严明资本纪律，拒绝无里程碑兜底的重资产豪赌。",
            "H_B：赛道固有物理/认证/采购周期不可压缩，资本久期与商业化周期存在结构性错配。",
            "核心瓶颈受制于外部生态或漫长行业标准演进，非单家团队能短期突破。",
            5,
        )
        s3_t2 = make_topic(
            "3.2", 1, "",
            f"针对「{stem}」，当前应采取什么资源配置路径？必须写死哪几条量化止损红线？",
            "战略拍板与量化止损线",
            "采取「小步验证 + 双轨对照 + 量化止损闸门」策略，在 6–12 个月客观里程碑达标前不重注",
            "先以可控成本验证核心假设（真实付费首单 + 独立盲测 + 非关联二客），再决定重资投入。",
            "将战略分歧转化为可第三方观测的 3 项硬指标与时间闸门，使进退决策完全去情绪化。",
            "没有写死止损触发条件与复盘时间点的战略推进，最终都会滑向沉没成本陷阱。",
            "止损线必须锚定外部可审计指标，严禁依赖团队内部主观自评或账面估值涨幅。",
            "待补一手数据：拟定 6/12 个月里程碑的具体数值底线、负责拍板人及阶段预算上限。",
            "H_A：立即启动 90 天定向验证包，达标后按既定节奏追加投入抢占生态位。",
            "验证成本可控且窗口期竞争正在加速，小步快跑收益风险比最优。",
            "H_B：当前关键前提缺口过大，应先保持低成本观察，待行业标杆跑出首例真实闭环再切入。",
            "先行者教育成本极高且技术路线尚未收敛。",
            6,
        )

        # Build 3 explicit conflicts
        conflicts = [
            {
                "title": f"CF-1 · 「{stem}」当前是真刚需拐点，还是被叙事放大的试点泡沫？",
                "camp_a": {
                    "label": "正方 · 刚需拐点切入派",
                    "thesis": f"基于 {fmt_ev(pick(sup_edges, 0, 1))}，细分高痛点场景已具备明确 ROI 与切入窗口，抢先卡住工作流与数据入口将建立先发壁垒。",
                },
                "camp_b": {
                    "label": "反方 · 验证周期审慎派",
                    "thesis": f"基于 {fmt_ev(pick(chg_edges, 0, 1))}，验收摩擦、切换成本与长周期认证仍未解决，贸然重注极易卡死在免费 PoC 阶段。",
                },
                "root_cause": "正反双方对「技术单点可用」到「客户大规模真金白银复购」之间的摩擦损耗估计存在本质分歧。",
                "verification_action": "以 6 个月内非关联客户实付合同数与次年续费意愿作为核心裁决依据。",
                "topic_codes": ["1.1", "1.1.1"],
                "rel_ids": list(dict.fromkeys([e["rel_id"] for e in (pick(sup_edges, 0, 2) + pick(chg_edges, 0, 2))]))[:4],
            },
            {
                "title": f"CF-2 · 价值最终留在独立底座/平台，还是被下游工作流与物理交付吃掉？",
                "camp_a": {
                    "label": "正方 · 硬核底层壁垒派",
                    "thesis": f"攻克高门槛底层能力与不可替代技术深水区，具备跨行业溢价与高毛利杠杆。",
                },
                "camp_b": {
                    "label": "反方 · 场景入口与交付闭环派",
                    "thesis": f"上游通用能力持续通缩，唯有卡住下游高频工作流、私有化合规交付或关键装备底盘才能守住现金流。",
                },
                "root_cause": "产业链上下游议价权分布及开源替代速度尚未完全定型。",
                "verification_action": "穿透对标企业扣非毛利率结构与客户替换成本访谈。",
                "topic_codes": ["1.2", "2.2"],
                "rel_ids": list(dict.fromkeys([e["rel_id"] for e in (pick(sup_edges, 2, 2) + pick(chg_edges, 1, 2))]))[:4],
            },
            {
                "title": f"CF-3 · 财务核算口径之争：看账面增速/估值融资，还是严守扣非毛利与实收现金（DPI）？",
                "camp_a": {
                    "label": "正方 · 抢占规模与估值窗口派",
                    "thesis": "早期阶段通过战略标杆与融资扩张抢占生态位，待规模化后摊薄固定研发与交付成本。",
                },
                "camp_b": {
                    "label": "反方 · 现金流与 DPI 铁律派",
                    "thesis": "融资额与账面 MOIC 不等于实收现金回报（DPI）；若隐性定制与 CapEx 折旧失控，越扩张越失血。",
                },
                "root_cause": "资本市场账面估值叙事与底层经营净现金流兑现周期存在显著剪刀差。",
                "verification_action": "强制要求剥离转售/补贴后的纯产品毛利表及 18 个月现金流压力测试。",
                "topic_codes": ["2.1", "3.1", "3.2"],
                "rel_ids": list(dict.fromkeys([e["rel_id"] for e in (pick(sup_edges, 4, 2) + pick(chg_edges, 2, 2))]))[:4],
            },
        ]

        proposals = [
            {
                "title": f"提案 1 · 启动「{stem}」90 天小步实证包（先验短周期刚需与非关联二客）",
                "verdict": "建议附带量化门槛批准：先投小额验证预算跑通 1 个短验证切口 + 独立第三方复测，达标后再放行主投入。",
                "summary": f"聚焦「{s1_t1_l2['title']}」，在 90 天内完成 5 家目标客户付费意愿访谈、1 次核心指标盲测与单位经济压力测试。",
                "fatal_risk": "若跳过独立盲测或把单一关联首客定制当成普适需求，将导致后续扩张受阻。",
                "rel_ids": [e["rel_id"] for e in pick(sup_edges, 0, 3)],
            },
            {
                "title": f"提案 2 · 建立「{stem}」红军证伪账本与 6–12 个月量化止损闸门",
                "verdict": "强烈建议同步落盘：在拍板推进前写死 3 条不可妥协的退出/转向阈值，杜绝沉没成本惯性。",
                "summary": "明确锁定：① 扣非毛利底线；② 非关联第二客户落地时限；③ 账面估值与实收现金（DPI/FCF）双账隔离审计。",
                "fatal_risk": "若放任自报指标替代第三方客观验收，止损机制将在执行中形同虚设。",
                "rel_ids": [e["rel_id"] for e in pick(chg_edges, 0, 3)],
            },
        ]

        shocks = [
            {
                "title": f"冲击推演 1 · 上游核心能力免费开源或巨头原生捆绑切入「{stem}」",
                "chain_reaction": "浅层工具溢价迅速归零 → 客户续费谈判压价 40%+ → 缺乏私有闭环数据与工作流入口的纯软件方案被迫出清。",
                "strategic_response": "提前将壁垒锚定在客户高频工作流、本地合规交付与不可复制的专有验证数据资产上。",
                "rel_ids": [e["rel_id"] for e in pick(chg_edges, 0, 2)],
            },
            {
                "title": f"冲击推演 2 · 关键验证/认证周期延长 12 个月且资本环境收紧",
                "chain_reaction": "回款延后叠加重资产折旧与定制人力支出 → 账面估值无法兑现现金流 → 未设中期造血切口的重投入路径面临断流。",
                "strategic_response": "立刻收缩长周期豪赌，切向 6–12 个月短验证切口与轻资产协作交付。",
                "rel_ids": [e["rel_id"] for e in pick(chg_edges, 1, 2)],
            },
        ]

        return {
            "short_verdict": user_intuition or (
                f"围绕「{name}」已基于 {len(hlg_pool)} 条 HLG 逻辑边拆出需求刚性、供给壁垒与现金流闭环三条主线；"
                f"{'文档原文支撑核心机制，' if has_docs else '底库未覆盖缺口已标注模型推断，'}建议先小步验证短切口并写死量化止损线。"
            ),
            "decision_line": decision_line or f"战略待决：针对「{name}」，应以 90 天小步实证切入短验证生态位、双轨跟踪，还是在补齐一手数据前暂缓投入？",
            "stop_condition": stop_condition or "停止/转向条件：若 6–12 个月内无法拿到非关联客户真实付费合同、独立盲测达标或扣非净毛利算平，则果断转向。",
            "review_trigger": "下次回溯节点：完成 90 天定向验证包（一手访谈 + 盲测 + 单位经济核算）后召开投决复审。",
            "stages": [
                {
                    "code": "01",
                    "label": "真问题与供给壁垒",
                    "question": f"「{stem}」的硬性刚需痛点与真正不可替代的供给壁垒在哪里？",
                    "short_verdict": "需同时验证客户真实预算归口与最紧供给约束环，防止在伪需求或已商品化环节错配资源",
                    "split_rationale": "按「需求侧刚需 × 首客到二客复制（L2下钻） × 供给侧壁垒」MECE 正交拆解，先定真伪再谈放大。",
                    "theory_name": "需求验证 × 互补资产与约束迁移理论",
                    "theory_rel_ids": [e["rel_id"] for e in pick(hlg_pool, 0, 3)],
                    "topics": [s1_t1, s1_t1_l2, s1_t2],
                },
                {
                    "code": "02",
                    "label": "商业账本与落地阻力",
                    "question": f"「{stem}」如何定价才能算平扣非毛利？组织合规与交付红线怎么跨越？",
                    "short_verdict": "单位经济必须穿透隐性定制与账面估值水分，同时前置解决客户工作流嵌入与本地保密红线",
                    "split_rationale": "按「财务单位经济账本 × 组织交付与合规阻力」双轴拆解，直击从能用到赚钱的死亡之谷。",
                    "theory_name": "单位经济核算 × 组织采用与交易成本理论",
                    "theory_rel_ids": [e["rel_id"] for e in pick(hlg_pool, 3, 3)],
                    "topics": [s2_t1, s2_t2],
                },
                {
                    "code": "03",
                    "label": "红军证伪与拍板行动",
                    "question": f"「{stem}」最可能如何失败？当前应拍板哪套路径并写死哪些止损条件？",
                    "short_verdict": "引入跨议题反例对照与事前验尸，用 90 天小步验证 + 量化止损闸门替代情绪化豪赌",
                    "split_rationale": "按「红军事前验尸反证 × 阶段化资源配置与止损拍板」收口，直接输出可执行决策方案。",
                    "theory_name": "红军事前验尸 × 实物期权与止损纪律",
                    "theory_rel_ids": [e["rel_id"] for e in pick(chg_edges or hlg_pool, 0, 3)],
                    "topics": [s3_t1, s3_t2],
                },
            ],
            "conflicts": conflicts,
            "proposals": proposals,
            "shocks": shocks,
        }

    def _normalize_and_anchor_blueprint(
        self,
        *,
        blueprint: dict[str, Any],
        name: str,
        question: str,
        hlg_pool: list[dict[str, Any]],
        has_docs: bool,
        moic_dpi_flagged: bool,
    ) -> dict[str, Any]:
        """Guarantee strict schema compliance: 3 stages, 6-8 Q+A topics (>=1 L2), 4 blocks/topic, valid real rel_ids, H_A/H_B, >=2 conflicts, >=2 proposals."""
        valid_rids = {e["rel_id"] for e in hlg_pool}
        sup_rids = [e["rel_id"] for e in hlg_pool if e["relation_type"] not in ("Challenges", "Shifts-Constraint")] or [e["rel_id"] for e in hlg_pool]
        chg_rids = [e["rel_id"] for e in hlg_pool if e["relation_type"] in ("Challenges", "Shifts-Constraint")] or [e["rel_id"] for e in hlg_pool]
        edge_by_id = {e["rel_id"]: e for e in hlg_pool}

        def clean_rids(raw: Any, fallback: list[str], idx: int = 0) -> list[str]:
            got = [str(x) for x in (raw or []) if str(x) in valid_rids]
            if got:
                return list(dict.fromkeys(got))[:4]
            if not fallback:
                return []
            picks = [fallback[(idx + i) % len(fallback)] for i in range(min(2, len(fallback)))]
            return list(dict.fromkeys(picks))

        stages_in = list(blueprint.get("stages") or [])
        det_cache: dict[str, Any] | None = None

        def get_det() -> dict[str, Any]:
            nonlocal det_cache
            if det_cache is None:
                det_cache = self._deterministic_blueprint(
                    name=name, question=question, user_intuition="", decision_line="", stop_condition="",
                    profile=_detect_domain_profile(f"{name} {question}"),
                    hlg_pool=hlg_pool, docs=[], collisions=[], moic_dpi_flagged=moic_dpi_flagged,
                )
            return det_cache

        if len(stages_in) < 3:
            det = get_det()
            while len(stages_in) < 3:
                stages_in.append(det["stages"][len(stages_in)])

        norm_stages = []
        has_l2 = False
        topic_counter = 0
        for s_idx, st in enumerate(stages_in[:3], start=1):
            st_q = _ensure_question_title(st.get("question") or question)
            st_v = (st.get("short_verdict") or f"第 {s_idx} 阶段初步判断已成型，待结合下级子问题与一手数据复核").strip()
            st_r = (st.get("split_rationale") or f"围绕第 {s_idx} 阶段正交拆解为互不重叠的子问题。").strip()
            if st_v == st_r:
                st_r = f"拆解逻辑：{st_r}（严格区分阶段判断与拆解维度）"
            st_rids = clean_rids(st.get("theory_rel_ids"), sup_rids, s_idx)

            norm_topics = []
            raw_topics = list(st.get("topics") or [])
            # Guarantee every stage has at least 2 topics (pad from deterministic stage blueprint if LLM returned 0 or 1)
            if len(raw_topics) < 2:
                det_st_topics = get_det()["stages"][s_idx - 1]["topics"]
                det_l1s = [dt for dt in det_st_topics if int(dt.get("depth") or 1) == 1]
                existing_titles = {str(t.get("title") or "").strip() for t in raw_topics}
                for dt in det_l1s:
                    if len(raw_topics) >= 2:
                        break
                    if dt["title"] not in existing_titles:
                        raw_topics.append(dt)
                        existing_titles.add(dt["title"])

            stage_seen_codes: set[str] = set()
            for t_idx, tp in enumerate(raw_topics[:3], start=1):
                topic_counter += 1
                depth = int(tp.get("depth") or 1)
                parent_code = str(tp.get("parent_code") or "").strip()
                if depth >= 2 and parent_code and parent_code in stage_seen_codes:
                    has_l2 = True
                else:
                    depth = 1
                    parent_code = ""
                code = str(tp.get("code") or (f"{parent_code}.1" if depth == 2 else f"{s_idx}.{t_idx}"))
                if code in stage_seen_codes:
                    code = f"{s_idx}.{t_idx}"
                stage_seen_codes.add(code)
                title = _ensure_question_title(tp.get("title") or f"{name}核心子问题 {code}")
                sv = (tp.get("short_verdict") or "待结合正反 HLG 证据与一手实证进一步收口").strip()
                dim = (tp.get("split_dimension") or f"阶段 {s_idx} 拆解维度").strip()

                raw_blks = tp.get("blocks") or {}
                if isinstance(raw_blks, list):
                    blk_map = {b.get("slot_type"): b for b in raw_blks if isinstance(b, dict)}
                else:
                    blk_map = raw_blks if isinstance(raw_blks, dict) else {}

                slot_specs = [
                    ("verdict", "核心结论", sup_rids, "supported"),
                    ("mechanism", "支撑机制与实证依据", sup_rids, "supported"),
                    ("counter", "反面风险与证伪情景", chg_rids, "challenged"),
                    ("boundary", "适用边界与待补数据", sup_rids + chg_rids, "gap"),
                ]
                norm_blks = []
                for slot_type, slot_label, fb_pool, default_status in slot_specs:
                    b = blk_map.get(slot_type) or {}
                    rids = clean_rids(b.get("rel_ids") or b.get("source_rel_ids"), fb_pool, topic_counter)
                    # Determine epistemic status: if ALL attached edges are model_inferred, mark gap/contested honestly
                    all_inferred = bool(rids) and all(edge_by_id.get(rid, {}).get("origin") == "model_inferred" for rid in rids)
                    st_val = default_status
                    if slot_type in ("verdict", "mechanism") and all_inferred:
                        st_val = "contested"
                    hl = (b.get("headline") or (sv if slot_type == "verdict" else f"围绕「{title[:18]}」的{slot_label}")).strip()
                    if all_inferred and slot_type == "verdict" and "模型推断" not in hl:
                        hl = f"【模型推断·待补一手数据】{hl}"
                    sm = (b.get("summary") or f"已挂载 {len(rids)} 条 HLG 逻辑边支撑本段判断，可点击上方证据链穿透 Rationale-τ 与出处。").strip()
                    gn = str(b.get("gap_note") or "").strip()
                    if slot_type == "boundary" and not gn:
                        gn = (
                            "待补一手数据：需补齐独立第三方定量复测、客户真实付费合同及扣非现金流口径。"
                            if not has_docs
                            else "待补一手数据：当前以投入文档与全库召回为主，仍需第三方独立复核与样本分母校验。"
                        )
                    if moic_dpi_flagged and slot_type == "boundary" and "DPI" not in (sm + gn):
                        sm += " 【口径提醒】融资额/账面估值不等于实收现金回报（DPI）。"
                    norm_blks.append({
                        "slot_type": slot_type,
                        "slot_label": slot_label,
                        "status": st_val,
                        "headline": hl,
                        "summary": sm,
                        "gap_note": gn,
                        "source_rel_ids": rids,
                        "support_rel_ids": rids if slot_type != "counter" else [],
                        "challenge_rel_ids": rids if slot_type == "counter" else [],
                    })

                ha = tp.get("h_a") or {}
                hb = tp.get("h_b") or {}
                norm_ha = {
                    "code": "H_A",
                    "title": (ha.get("title") or f"正方假设：围绕「{title[:16]}」可形成正向商业与技术闭环").strip(),
                    "premise": (ha.get("premise") or "核心技术/付费刚需前提在 6–12 个月内获真实客户验证。").strip(),
                    "plan": (ha.get("plan") or "以非关联客户实付合同与盲测达标率作为核心验收指标。").strip(),
                    "source_rel_ids": clean_rids(ha.get("rel_ids") or ha.get("source_rel_ids"), sup_rids, topic_counter),
                }
                norm_hb = {
                    "code": "H_B",
                    "title": (hb.get("title") or f"反方假设：围绕「{title[:16]}」受制于隐性约束而难以规模兑现").strip(),
                    "premise": (hb.get("premise") or "切换成本、长验证周期或上游商品化挤压导致单位经济不成立。").strip(),
                    "plan": (hb.get("plan") or "排查行业失败反例与最紧约束压力测试，触发阈值即止损。").strip(),
                    "source_rel_ids": clean_rids(hb.get("rel_ids") or hb.get("source_rel_ids"), chg_rids, topic_counter),
                }
                norm_topics.append({
                    "code": code,
                    "depth": depth,
                    "parent_code": parent_code,
                    "title": title,
                    "split_dimension": dim,
                    "short_verdict": sv,
                    "status": "contested",
                    "blocks": norm_blks,
                    "h_a": norm_ha,
                    "h_b": norm_hb,
                })
            norm_stages.append({
                "code": st.get("code") or f"{s_idx:02d}",
                "label": (st.get("label") or f"阶段 {s_idx}")[:14],
                "question": st_q,
                "short_verdict": st_v,
                "split_rationale": st_r,
                "theory_name": (st.get("theory_name") or "MECE 战略框架 × HLG 因果拆解")[:36],
                "theory_rel_ids": st_rids,
                "topics": norm_topics,
            })

        # Ensure at least 1 L2 nested demonstration topic exists under Stage 1 Topic 1
        if not has_l2 and norm_stages and norm_stages[0]["topics"]:
            p_tp = norm_stages[0]["topics"][0]
            l2_title = _ensure_question_title(f"就「{p_tp['title'][:16]}」而言，最短验证切口与非关联第二客户门槛是什么")
            norm_stages[0]["topics"].insert(1, {
                "code": f"{p_tp['code']}.1",
                "depth": 2,
                "parent_code": p_tp["code"],
                "title": l2_title,
                "split_dimension": "L2 · 深度下钻验证切口",
                "short_verdict": "优先验证 6–12 个月短周期刚需与非关联二客可复制性，防止被单一首客定制锁死",
                "status": "contested",
                "blocks": [
                    {"slot_type": "verdict", "slot_label": "核心结论", "status": "contested", "headline": "短验证切口 + 非关联二客复制是检验商业成立的最快试金石。", "summary": "基于父题拆解出的关键执行下钻，用于决定首批资源落点。", "gap_note": "", "source_rel_ids": clean_rids([], sup_rids, 1), "support_rel_ids": clean_rids([], sup_rids, 1), "challenge_rel_ids": []},
                    {"slot_type": "mechanism", "slot_label": "支撑机制与实证依据", "status": "supported", "headline": "缩短首单验证周期可直接压缩现金消耗并加速产品标准化迭代。", "summary": "避免长认证周期锁死早期团队容错空间。", "gap_note": "", "source_rel_ids": clean_rids([], sup_rids, 2), "support_rel_ids": clean_rids([], sup_rids, 2), "challenge_rel_ids": []},
                    {"slot_type": "counter", "slot_label": "反面风险与证伪情景", "status": "challenged", "headline": "单一标杆首客的非标定制与排他条款会阻断跨客户复制。", "summary": "若第二客户需重写 60% 以上工程代码或工艺，则不具备规模效应。", "gap_note": "", "source_rel_ids": clean_rids([], chg_rids, 1), "support_rel_ids": [], "challenge_rel_ids": clean_rids([], chg_rids, 1)},
                    {"slot_type": "boundary", "slot_label": "适用边界与待补数据", "status": "gap", "headline": "需前置核验合同数据衍生权与客户采购周期。", "summary": "本 L2 子题可作为现场尽调与客户访谈的直接抓手。", "gap_note": "待补一手数据：首客到非关联二客的实际签约间隔与定制成本占比。", "source_rel_ids": clean_rids([], chg_rids, 2), "support_rel_ids": [], "challenge_rel_ids": []},
                ],
                "h_a": {"code": "H_A", "title": "正方：18 个月内可拿下 ≥2 家非关联客户复购", "premise": "核心痛点跨客户同构", "plan": "跟踪前 3 家试点客户的标准化交付比例", "source_rel_ids": clean_rids([], sup_rids, 1)},
                "h_b": {"code": "H_B", "title": "反方：高定制门槛导致陷入项目制泥潭", "premise": "客户数据与工况高度碎片化", "plan": "核算单客交付人天与毛利率下限", "source_rel_ids": clean_rids([], chg_rids, 1)},
            })

        # Strictly bound total topics to [6, 8] while keeping >=2 topics per stage and preserving L2 + its parent
        total_now = sum(len(st["topics"]) for st in norm_stages)
        if total_now > 8:
            for st in reversed(norm_stages):
                while total_now > 8 and len(st["topics"]) > 2:
                    # Drop last L1 topic that is not a parent of any L2 topic in this stage
                    parent_codes = {t.get("parent_code") for t in st["topics"] if int(t.get("depth") or 1) >= 2}
                    drop_idx = next(
                        (i for i in range(len(st["topics"]) - 1, -1, -1)
                         if int(st["topics"][i].get("depth") or 1) == 1 and st["topics"][i]["code"] not in parent_codes),
                        None,
                    )
                    if drop_idx is None:
                        break
                    st["topics"].pop(drop_idx)
                    total_now -= 1

        # Normalize Conflicts (ensure 2-3)
        raw_cfs = blueprint.get("conflicts") or []
        norm_cfs = []
        for idx, cf in enumerate(raw_cfs[:3], start=1):
            ca = cf.get("camp_a") or {}
            cb = cf.get("camp_b") or {}
            norm_cfs.append({
                "title": (cf.get("title") or f"CF-{idx} · 核心结构性分歧").strip(),
                "camp_a": {"label": ca.get("label") or "正方观点", "thesis": ca.get("thesis") or "主张在当前窗口抢先切入。"},
                "camp_b": {"label": cb.get("label") or "反方观点", "thesis": cb.get("thesis") or "提示关键前提与现金流约束尚未闭环。"},
                "root_cause": (cf.get("root_cause") or "正反双方对核心约束转化速度与单位经济边界的判断不同。").strip(),
                "verification_action": (cf.get("verification_action") or "以 6 个月独立盲测与非关联实付合同作为裁决依据。").strip(),
                "topic_codes": cf.get("topic_codes") or [f"{min(idx, 3)}.1"],
                "linked_rel_ids": clean_rids(cf.get("rel_ids") or cf.get("linked_rel_ids"), sup_rids + chg_rids, idx),
            })
        while len(norm_cfs) < 2:
            i = len(norm_cfs) + 1
            norm_cfs.append({
                "title": f"CF-{i} · 「{_clean_stem(name, 10)}」推进节奏与止损边界分歧",
                "camp_a": {"label": "正方 · 抢占窗口派", "thesis": "在关键细分场景率先切入以建立先发壁垒。"},
                "camp_b": {"label": "反方 · 实证优先派", "thesis": "未补齐扣非毛利与独立第三方复测前严控投入。"},
                "root_cause": "缺少足够大样本的实收现金与复购验证。",
                "verification_action": "设定 90 天小步验证包并按量化里程碑裁决。",
                "topic_codes": ["1.1", "3.2"],
                "linked_rel_ids": clean_rids([], sup_rids + chg_rids, i),
            })

        # Normalize Proposals (ensure >=2) & Shocks (>=1)
        raw_props = blueprint.get("proposals") or []
        norm_props = []
        for idx, pr in enumerate(raw_props[:3], start=1):
            norm_props.append({
                "title": (pr.get("title") or f"战略行动提案 {idx}").strip(),
                "payload": {
                    "verdict": (pr.get("verdict") or "建议附带量化门槛小步推进。").strip(),
                    "summary": (pr.get("summary") or pr.get("verdict") or "明确验证里程碑、负责人与预算上限。").strip(),
                    "fatal_risk": (pr.get("fatal_risk") or "警惕在缺乏第三方客观指标时盲目加码。").strip(),
                },
                "linked_rel_ids": clean_rids(pr.get("rel_ids") or pr.get("linked_rel_ids"), sup_rids if idx == 1 else chg_rids, idx),
            })
        while len(norm_props) < 2:
            i = len(norm_props) + 1
            norm_props.append({
                "title": f"提案 {i} · 「{_clean_stem(name, 10)}」{'小步实证切入' if i == 1 else '量化止损闸门'}方案",
                "payload": {
                    "verdict": "以可控成本先行验证最紧约束环，严守实收现金与独立复测纪律。",
                    "summary": "在 90 天内补齐客户付费、盲测误差与单位经济三项核心一手数据。",
                    "fatal_risk": "跳过实证直接重资投入可能造成沉没成本锁死。",
                },
                "linked_rel_ids": clean_rids([], sup_rids + chg_rids, i),
            })

        raw_shocks = blueprint.get("shocks") or []
        norm_shocks = []
        for idx, sh in enumerate(raw_shocks[:2], start=1):
            norm_shocks.append({
                "title": (sh.get("title") or f"外部冲击推演 {idx}").strip(),
                "payload": {
                    "chain_reaction": (sh.get("chain_reaction") or sh.get("impact") or "核心前提击穿导致商业化周期拉长与毛利受压。").strip(),
                    "strategic_response": (sh.get("strategic_response") or "提前锁定短验证切口并保留现金流安全垫。").strip(),
                },
                "linked_rel_ids": clean_rids(sh.get("rel_ids") or sh.get("linked_rel_ids"), chg_rids, idx),
            })
        if not norm_shocks:
            norm_shocks.append({
                "title": f"冲击推演 · 上游免费开源或认证延期冲击「{_clean_stem(name, 10)}」",
                "payload": {
                    "chain_reaction": "浅层能力商品化叠加上游压价，验证周期拖长考验现金流安全垫。",
                    "strategic_response": "聚焦专有数据/工作流入口并严格执行 6–12 个月量化止损线。",
                },
                "linked_rel_ids": clean_rids([], chg_rids, 0),
            })

        return {
            "short_verdict": (blueprint.get("short_verdict") or f"围绕「{name}」已构建 3 阶段完整论证框架并挂载 {len(hlg_pool)} 条 HLG 证据。").strip(),
            "decision_line": (blueprint.get("decision_line") or f"战略待决：针对「{name}」，应小步实证切入、双轨验证还是暂缓观察？").strip(),
            "stop_condition": (blueprint.get("stop_condition") or "停止/转向条件：6–12 个月内核心付费或盲测指标未达标即转向。").strip(),
            "review_trigger": (blueprint.get("review_trigger") or "下次回溯节点：完成首批一手实证包后复审。").strip(),
            "stages": norm_stages,
            "conflicts": norm_cfs,
            "proposals": norm_props,
            "shocks": norm_shocks,
        }

    def _build_deepen_stage(
        self,
        *,
        track_name: str,
        track_question: str,
        focus_hint: str,
        focus_label: str,
        stem: str,
        next_stage_num: int,
        new_edges: list[dict[str, Any]],
        sup_ids: list[str],
        chg_ids: list[str],
        has_docs: bool,
        is_red_team: bool = False,
    ) -> dict[str, Any]:
        used_live = False
        code = f"{next_stage_num:02d}"
        if self.llm.configured:
            el = "\n".join(f"- [{e['rel_id']}|{e['relation_type']}|{e['evidence_grade']}] {e['source_cn']}->{e['target_cn']}: {e['explanation_cn'][:110]}" for e in new_edges)
            role_desc = (
                "你是红军反证与盲区审计架构师，请专门围绕既有盲区、待补一手数据与致命失效边界进行反证深化。"
                if is_red_team
                else "你是战略研究深化架构师。请基于新增材料与深化方向，为既有研究议题追加 1 个新阶段（含 2 道清晰 问+结 子问题与四段论据）。"
            )
            sys_p = (
                f"{role_desc}\n"
                "严格输出 JSON：{\"label\":\"<=10字阶段名\",\"question\":\"阶段追问？\",\"short_verdict\":\"阶段一句结论\",\"split_rationale\":\"拆解逻辑\","
                "\"topics\":[{\"title\":\"问句？\",\"split_dimension\":\"维度\",\"short_verdict\":\"一句结论\",\"v_hl\":\"核心结论\",\"m_hl\":\"支撑机制\",\"c_hl\":\"反面风险\",\"b_hl\":\"适用边界\",\"gap_note\":\"待补一手数据\",\"ha\":\"正方假设\",\"hb\":\"反方假设\"}]}"
            )
            res = self.llm.chat_json(sys_p, f"原议题：{track_name}\n原追问：{track_question}\n深化方向：{focus_hint or '补充文档深化'}\n新增 HLG：\n{el}", tier="heavy", max_tokens=2200)
            if res and isinstance(res.get("topics"), list) and len(res["topics"]) >= 1:
                used_live = True
                topics = []
                for ti, t in enumerate(res["topics"][:2], start=1):
                    topics.append({
                        "code": f"{next_stage_num}.{ti}",
                        "depth": 1,
                        "parent_code": "",
                        "title": _ensure_question_title(t.get("title") or f"{focus_label}深化追问 {ti}"),
                        "split_dimension": (t.get("split_dimension") or ("红军盲区反证" if is_red_team else "深化补充维度"))[:16],
                        "short_verdict": (t.get("short_verdict") or "基于本轮新增 HLG 形成阶段判断").strip(),
                        "status": "contested",
                        "blocks": [
                            {"slot_type": "verdict", "slot_label": "核心结论", "status": "contested", "headline": t.get("v_hl") or t.get("short_verdict") or "本轮深化结论", "summary": f"结合本轮新增 {len(new_edges)} 条 HLG 逻辑边综合研判。", "gap_note": "", "source_rel_ids": sup_ids, "support_rel_ids": sup_ids, "challenge_rel_ids": []},
                            {"slot_type": "mechanism", "slot_label": "支撑机制与实证依据", "status": "supported", "headline": t.get("m_hl") or "核心支撑机制", "summary": new_edges[0]["explanation_cn"][:180], "gap_note": "", "source_rel_ids": sup_ids, "support_rel_ids": sup_ids, "challenge_rel_ids": []},
                            {"slot_type": "counter", "slot_label": "反面风险与证伪情景", "status": "challenged", "headline": t.get("c_hl") or "反面风险与约束", "summary": new_edges[-1]["explanation_cn"][:180], "gap_note": "", "source_rel_ids": chg_ids, "support_rel_ids": [], "challenge_rel_ids": chg_ids},
                            {"slot_type": "boundary", "slot_label": "适用边界与待补数据", "status": "gap", "headline": t.get("b_hl") or "适用边界与数据缺口", "summary": "严格区分文档/底库实证与模型推断，待补齐独立复核口径。", "gap_note": t.get("gap_note") or "待补一手数据：核验新增机制的样本量与独立复现率。", "source_rel_ids": list(dict.fromkeys(sup_ids + chg_ids))[:3], "support_rel_ids": [], "challenge_rel_ids": []},
                        ],
                        "h_a": {"code": "H_A", "title": t.get("ha") or f"正方：{focus_label}可加速闭环", "premise": "新增证据在目标场景可复现", "plan": "90 天内开展定向验证", "source_rel_ids": sup_ids},
                        "h_b": {"code": "H_B", "title": t.get("hb") or f"反方：{focus_label}仍受制于关键边界", "premise": "跨场景泛化或毛利不达预期", "plan": "核查反例与止损指标", "source_rel_ids": chg_ids},
                    })
                if len(topics) < 2:
                    e_alt = new_edges[-1]
                    topics.append({
                        "code": f"{next_stage_num}.2",
                        "depth": 1,
                        "parent_code": "",
                        "title": _ensure_question_title(f"围绕「{stem}」，新增约束与反证触发了哪些止损边界修正"),
                        "split_dimension": "红军 · 约束与止损修正" if is_red_team else "深化 · 约束与止损修正",
                        "short_verdict": f"紧盯「{e_alt['source_cn']}」引发的约束迁移，并在决策前写清量化止损门槛",
                        "status": "contested",
                        "blocks": [
                            {"slot_type": "verdict", "slot_label": "核心结论", "status": "contested", "headline": f"本轮识别出关键约束信号「{e_alt['source_cn']}」，需同步更新止损边界。", "summary": e_alt["explanation_cn"], "gap_note": "", "source_rel_ids": chg_ids, "support_rel_ids": [], "challenge_rel_ids": chg_ids},
                            {"slot_type": "mechanism", "slot_label": "支撑机制与实证依据", "status": "supported", "headline": "前置拆清约束边界可显著降低后续资源错配概率。", "summary": new_edges[0]["rationale_tau"]["mechanism"], "gap_note": "", "source_rel_ids": sup_ids, "support_rel_ids": sup_ids, "challenge_rel_ids": []},
                            {"slot_type": "counter", "slot_label": "反面风险与证伪情景", "status": "challenged", "headline": "若忽视本轮暴露的约束迁移，原有线性乐观推演将迅速失效。", "summary": e_alt["rationale_tau"]["invalidation_trigger"], "gap_note": "", "source_rel_ids": chg_ids, "support_rel_ids": [], "challenge_rel_ids": chg_ids},
                            {"slot_type": "boundary", "slot_label": "适用边界与待补数据", "status": "gap", "headline": "所有边界调整需经人工复核与客观里程碑确认。", "summary": "建议结合决策推演参谋重新审视受影响的既有假设。", "gap_note": "待补一手数据：反例样本复核与最坏情景现金流压力测试。", "source_rel_ids": list(dict.fromkeys(sup_ids + chg_ids))[:3], "support_rel_ids": [], "challenge_rel_ids": []},
                        ],
                        "h_a": {"code": "H_A", "title": "正方：通过合同/架构设计可化解本轮新增约束", "premise": "约束可通过工程或条款优化绕开", "plan": "设计双轨试点对照验证", "source_rel_ids": sup_ids},
                        "h_b": {"code": "H_B", "title": "反方：该约束属于行业硬瓶颈，应直接调低资源权重", "premise": "行业结构性阻力短期难以消除", "plan": "设置 6 个月硬止损观察期", "source_rel_ids": chg_ids},
                    })
                st_v = (res.get("short_verdict") or f"第 {next_stage_num} 阶段围绕「{focus_label}」完成增量证据深化").strip()
                st_r = (res.get("split_rationale") or f"基于本轮新增材料按正反检验维度追加第 {next_stage_num} 阶段。").strip()
                if st_v == st_r:
                    st_r = f"拆解逻辑：{st_r}"
                return {
                    "_used_live": used_live,
                    "code": code,
                    "label": (res.get("label") or focus_label)[:12],
                    "question": _ensure_question_title(res.get("question") or f"围绕「{focus_label}」，新增证据改变了哪些关键前提"),
                    "short_verdict": st_v,
                    "split_rationale": st_r,
                    "theory_name": "红军盲区重跑反证深化" if is_red_team else "增量 HLG 迭代深化",
                    "theory_rel_ids": list(dict.fromkeys(sup_ids + chg_ids))[:4],
                    "topics": topics,
                }

        # Deterministic deepening stage
        e_main = new_edges[0]
        e_alt = new_edges[-1]
        t1_title = _ensure_question_title(
            f"红军盲区复审下，「{stem}」哪些未核验前提最易导致误判"
            if is_red_team
            else f"新增证据下，「{stem}」的核心机制与增量机会如何重估"
        )
        t2_title = _ensure_question_title(f"围绕「{stem}」，新增约束与反证触发了哪些边界修正")
        return {
            "_used_live": False,
            "code": code,
            "label": focus_label[:12],
            "question": _ensure_question_title(f"针对「{focus_label}」，本轮新增证据如何修正原判断与执行路径"),
            "short_verdict": f"本轮新增 {len(new_edges)} 条 HLG 逻辑边，进一步收敛了「{focus_label}」的验证切口与反证边界",
            "split_rationale": "按「增量机制强化 × 增量反证与边界修正」正交追加深化阶段，避免与既有阶段重复。",
            "theory_name": "增量 HLG 迭代深化",
            "theory_rel_ids": list(dict.fromkeys(sup_ids + chg_ids))[:4],
            "topics": [
                {
                    "code": f"{next_stage_num}.1",
                    "depth": 1,
                    "parent_code": "",
                    "title": t1_title,
                    "split_dimension": "深化 · 增量机制验证",
                    "short_verdict": f"核心指向「{e_main['source_cn']}→{e_main['target_cn']}」，建议纳入本阶段主验证路径",
                    "status": "contested",
                    "blocks": [
                        {"slot_type": "verdict", "slot_label": "核心结论", "status": "contested", "headline": f"{'' if has_docs else '【模型推断·待补一手数据】'}本轮新增证据凸显「{e_main['source_cn']}」对「{e_main['target_cn']}」的关键作用。", "summary": e_main["explanation_cn"], "gap_note": "", "source_rel_ids": sup_ids, "support_rel_ids": sup_ids, "challenge_rel_ids": []},
                        {"slot_type": "mechanism", "slot_label": "支撑机制与实证依据", "status": "supported", "headline": f"作用机制：{e_main['rationale_tau']['mechanism'][:46]}", "summary": f"成立前提：{e_main['rationale_tau']['preconditions']}。", "gap_note": "", "source_rel_ids": sup_ids, "support_rel_ids": sup_ids, "challenge_rel_ids": []},
                        {"slot_type": "counter", "slot_label": "反面风险与证伪情景", "status": "challenged", "headline": f"失效触发：{e_main['rationale_tau']['invalidation_trigger'][:46]}", "summary": e_alt["explanation_cn"], "gap_note": "", "source_rel_ids": chg_ids, "support_rel_ids": [], "challenge_rel_ids": chg_ids},
                        {"slot_type": "boundary", "slot_label": "适用边界与待补数据", "status": "gap", "headline": "严格区分本轮文档/底库实证与模型推断边界。", "summary": "严禁将未审计自报指标或账面估值直接等同于实收现金流。", "gap_note": "待补一手数据：核实本轮深化切口的真实样本分母与独立第三方复测结果。", "source_rel_ids": list(dict.fromkeys(sup_ids + chg_ids))[:3], "support_rel_ids": [], "challenge_rel_ids": []},
                    ],
                    "h_a": {"code": "H_A", "title": f"正方：「{e_main['source_cn']}」可转化为可复制商业优势", "premise": e_main["rationale_tau"]["preconditions"], "plan": "90 天内验证目标客户付费与复测指标", "source_rel_ids": sup_ids},
                    "h_b": {"code": "H_B", "title": f"反方：「{e_alt['source_cn']}」将限制该机制外推边界", "premise": e_alt["rationale_tau"]["invalidation_trigger"], "plan": "针对最紧约束做压力测试", "source_rel_ids": chg_ids},
                },
                {
                    "code": f"{next_stage_num}.2",
                    "depth": 1,
                    "parent_code": "",
                    "title": t2_title,
                    "split_dimension": "深化 · 约束与止损修正",
                    "short_verdict": f"需紧盯「{e_alt['source_cn']}」引发的约束迁移，并在决策前写清量化止损门槛",
                    "status": "contested",
                    "blocks": [
                        {"slot_type": "verdict", "slot_label": "核心结论", "status": "contested", "headline": f"本轮深化识别出关键约束信号「{e_alt['source_cn']}」，需同步更新止损边界。", "summary": e_alt["explanation_cn"], "gap_note": "", "source_rel_ids": chg_ids, "support_rel_ids": [], "challenge_rel_ids": chg_ids},
                        {"slot_type": "mechanism", "slot_label": "支撑机制与实证依据", "status": "supported", "headline": "前置拆清约束边界可显著降低后续资源错配概率。", "summary": e_main["rationale_tau"]["mechanism"], "gap_note": "", "source_rel_ids": sup_ids, "support_rel_ids": sup_ids, "challenge_rel_ids": []},
                        {"slot_type": "counter", "slot_label": "反面风险与证伪情景", "status": "challenged", "headline": "若忽视本轮暴露的约束迁移，原有线性乐观推演将迅速失效。", "summary": e_alt["rationale_tau"]["invalidation_trigger"], "gap_note": "", "source_rel_ids": chg_ids, "support_rel_ids": [], "challenge_rel_ids": chg_ids},
                        {"slot_type": "boundary", "slot_label": "适用边界与待补数据", "status": "gap", "headline": "所有边界调整需经人工复核与客观里程碑确认。", "summary": "建议结合决策推演参谋重新审视受影响的既有假设。", "gap_note": "待补一手数据：反例样本复核与最坏情景现金流压力测试。", "source_rel_ids": list(dict.fromkeys(sup_ids + chg_ids))[:3], "support_rel_ids": [], "challenge_rel_ids": []},
                    ],
                    "h_a": {"code": "H_A", "title": "正方：通过针对性合同/架构设计可化解本轮新增约束", "premise": "约束可通过工程或条款优化绕开", "plan": "设计双轨试点对照验证", "source_rel_ids": sup_ids},
                    "h_b": {"code": "H_B", "title": "反方：该约束属于行业硬瓶颈，应直接调低资源权重", "premise": "行业结构性阻力短期难以消除", "plan": "设置 6 个月硬止损观察期", "source_rel_ids": chg_ids},
                },
            ],
        }

    # ------------------------------------------------------------------
    # Direct 997-Doc / 17,833-Edge Backend HLG Subgraph Extractor (v5.7)
    # ------------------------------------------------------------------
    def _extract_from_997_corpus(
        self,
        *,
        query_blob: str,
        profile: dict[str, str],
        target_count: int = 12,
    ) -> tuple[list[dict[str, Any]], list[str]]:
        """Extract a stance-balanced, org-diverse HLG subgraph directly from the full 1,032-doc / 17,833-edge DB."""
        terms = _expand_bilingual_terms(query_blob)
        if not terms:
            terms = ["ai", "innovation", "business model", "cost", "value"]

        # Fast SQLite pre-filter across ALL 17,833 active HLG edges using top bilingual terms
        top_sql_terms = terms[:16]
        like_clauses = []
        like_params: list[str] = []
        for t in top_sql_terms:
            like = f"%{t}%"
            like_clauses.append("(lower(r.source_cn) LIKE ? OR lower(r.target_cn) LIKE ? OR lower(r.explanation_cn) LIKE ?)")
            like_params.extend([like, like, like])

        with self.repo.connect() as con:
            sql = f"""
                SELECT r.rel_id, r.doc_id, r.entity_id, r.domain_id,
                       r.source_key, r.source_cn, r.source_layer,
                       r.target_key, r.target_cn, r.target_layer,
                       r.relation_type, r.stance, r.is_high_signal, r.evidence_grade,
                       r.confidence, r.explanation_cn, r.quote_snippet, r.rationale_tau_json,
                       e.name AS entity_name, d.title AS doc_title
                FROM hlg_relations r
                LEFT JOIN organizations_and_players e ON e.entity_id = r.entity_id
                LEFT JOIN documents d ON d.doc_id = r.doc_id
                WHERE r.status = 'active' AND ({' OR '.join(like_clauses)})
                ORDER BY r.is_high_signal DESC, r.confidence DESC
                LIMIT 7500
            """
            rows = con.execute(sql, like_params).fetchall()
            if len(rows) < 12:
                # Broaden to domain_id fallback if query is ultra-niche
                rows = con.execute(
                    """
                    SELECT r.rel_id, r.doc_id, r.entity_id, r.domain_id,
                           r.source_key, r.source_cn, r.source_layer,
                           r.target_key, r.target_cn, r.target_layer,
                           r.relation_type, r.stance, r.is_high_signal, r.evidence_grade,
                           r.confidence, r.explanation_cn, r.quote_snippet, r.rationale_tau_json,
                           e.name AS entity_name, d.title AS doc_title
                    FROM hlg_relations r
                    LEFT JOIN organizations_and_players e ON e.entity_id = r.entity_id
                    LEFT JOIN documents d ON d.doc_id = r.doc_id
                    WHERE r.status = 'active' AND r.domain_id = ?
                    ORDER BY r.is_high_signal DESC, r.confidence DESC
                    LIMIT 300
                    """,
                    (str(profile.get("domain_id") or "7"),),
                ).fetchall()

        # Score every candidate edge across bilingual terms + high-signal + confidence
        scored: list[tuple[float, dict[str, Any]]] = []
        seen_pair: set[tuple[str, str]] = set()
        for r in rows:
            src_l = (r["source_cn"] or "").lower()
            tgt_l = (r["target_cn"] or "").lower()
            exp_l = (r["explanation_cn"] or "").lower()
            hits = 0
            node_hits = 0
            for t in terms:
                in_node = (t in src_l) or (t in tgt_l)
                if in_node:
                    node_hits += 1
                    hits += 1
                elif t in exp_l:
                    hits += 1
            if hits == 0:
                continue
            pair = (src_l[:26], tgt_l[:26])
            if pair in seen_pair:
                continue
            seen_pair.add(pair)

            rt = r["relation_type"]
            sig_bonus = 0.45 if rt in ("Challenges", "Shifts-Constraint") else (0.3 if rt in ("Validates", "Operationalizes") else 0.12)
            all997_bonus = 0.08 if str(r["rel_id"]).startswith(("A997-", "H60-")) else 0.0
            score = hits * 1.0 + node_hits * 0.75 + sig_bonus + float(r["confidence"] or 0.8) * 0.4 + all997_bonus
            scored.append((score, dict(r)))

        scored.sort(key=lambda x: x[0], reverse=True)

        # Stance-balanced + org-diverse selection so every new track gets real support, challenges & constraints
        buckets = {
            "challenge": [],  # Challenges, Shifts-Constraint
            "support": [],    # Validates, Operationalizes
            "context": [],    # Couples-With, Signals, Anchors, Emerges-From
        }
        for sc, item in scored:
            rt = item["relation_type"]
            if rt in ("Challenges", "Shifts-Constraint"):
                buckets["challenge"].append((sc, item))
            elif rt in ("Validates", "Operationalizes"):
                buckets["support"].append((sc, item))
            else:
                buckets["context"].append((sc, item))

        selected: list[tuple[float, dict[str, Any]]] = []
        used_rids: set[str] = set()
        org_counts: dict[str, int] = {}

        def take_from(bkt: list[tuple[float, dict[str, Any]]], quota: int):
            taken = 0
            for sc, item in bkt:
                if taken >= quota or len(selected) >= target_count:
                    break
                rid = item["rel_id"]
                if rid in used_rids:
                    continue
                org_key = item.get("entity_name") or item.get("entity_id") or "other"
                if org_counts.get(org_key, 0) >= 3:
                    continue
                used_rids.add(rid)
                org_counts[org_key] = org_counts.get(org_key, 0) + 1
                selected.append((sc, item))
                taken += 1

        # Guarantee balanced mix: ~4 challenge/constraint + ~5 support/operationalize + ~3 macro/context
        take_from(buckets["challenge"], max(3, target_count // 3))
        take_from(buckets["support"], max(4, (target_count * 5) // 12))
        take_from(buckets["context"], max(2, target_count - len(selected)))
        # Fill remaining slots from highest overall score if any bucket was sparse
        if len(selected) < target_count:
            take_from(scored, target_count - len(selected))

        corpus_edges: list[dict[str, Any]] = []
        for sc, r in selected:
            raw_tau = {}
            if r.get("rationale_tau_json") and r["rationale_tau_json"] != "{}":
                try:
                    import json as _json
                    raw_tau = _json.loads(r["rationale_tau_json"])
                except Exception:
                    raw_tau = {}
            org_lbl = r.get("entity_name") or r.get("entity_id") or "997篇底库机构"
            doc_lbl = r.get("doc_title") or org_lbl
            rt = r["relation_type"]
            tau = _ensure_tau(
                raw_tau,
                r.get("explanation_cn") or f"{r['source_cn']} -> {r['target_cn']}",
                f"源自 997 篇后端数据库实证（{org_lbl} · 《{str(doc_lbl)[:32]}》），跨赛道迁移时需核验适用前提。",
                "若新议题在行业周期、毛利结构或合规约束上与原文献场景存在显著偏离。",
            )
            corpus_edges.append({
                "rel_id": r["rel_id"],
                "existing": True,
                "origin": "corpus_recall",
                "doc_id": r.get("doc_id") or "",
                "doc_title": f"{org_lbl} · {doc_lbl}",
                "domain_id": str(r.get("domain_id") or profile["domain_id"]),
                "source_cn": r["source_cn"],
                "source_layer": r.get("source_layer") or "T2",
                "target_cn": r["target_cn"],
                "target_layer": r.get("target_layer") or "T2",
                "relation_type": rt,
                "evidence_grade": r.get("evidence_grade") or "A-已核实事实",
                "confidence": float(r.get("confidence") or 0.85),
                "similarity": round(min(0.99, sc / 8.0), 3),
                "explanation_cn": r.get("explanation_cn") or "",
                "quote_snippet": r.get("quote_snippet") or r.get("explanation_cn") or "",
                "rationale_tau": tau,
            })

        return corpus_edges, terms

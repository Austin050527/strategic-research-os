#!/usr/bin/env python3
"""Strategic Research OS v4.0 FastAPI Server (REST + SSE + Static SPA + Scheduled Sourcing + Export)."""

from __future__ import annotations

import json
import os
import pathlib
import queue
import sys
import threading
from contextlib import asynccontextmanager
from datetime import date
from typing import Any, Literal

from fastapi import Body, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.agents.decision_advisor import DecisionAdvisorAgent
from backend.agents.deep_research_synthesizer import DeepResearchSynthesizerAgent
from backend.agents.hlg_extractor import DeepSeekHLGExtractor
from backend.agents.impact_analyzer import ImpactAnalyzerAgent
from backend.agents.latent_connection import LatentConnectionAgent
from backend.agents.llm_router import LLMRouter
from backend.agents.perspective_expander import PerspectiveExpanderAgent
from backend.agents.rebuttal_reanalysis import RebuttalReanalysisAgent
from backend.agents.strategic_copilot import StrategicCopilotAgent
from backend.agents.subquestion_decomposer import SubQuestionDecomposerAgent
from backend.db.repository import DEFAULT_DB_PATH, SrosRepository, resolve_runtime_db_path
from backend.services.agent_config import (
    bootstrap_local_env,
    get_agent_config_status,
    save_agent_config,
    test_agent_connection,
)
from backend.services.auth_gate import (
    COOKIE_NAME,
    PUBLIC_API_PATHS,
    check_access_code,
    is_auth_required,
    is_cloud_mode,
    make_session_token,
    verify_session_token,
)
from backend.services.exporter import export_offline_html, export_word_brief
from backend.services.hlg_stage2_engine import (
    STAGE1_SCHEMA_PRESETS,
    STAGE2_SAMPLE_DOCS,
    commit_stage2_to_db,
    preclean_document,
    query_stage2_graph,
    run_stage2_batch,
)
from backend.services.ingest import extract_text_from_upload, fetch_url_content, ingest_material
from backend.services.source_system import SourceSystem

bootstrap_local_env()

FRONTEND_DIR = ROOT / "frontend"


# ---- Top-Level Pydantic Request Models (module scope for Python 3.14 + FastAPI) ----
class CreateTrackReq(BaseModel):
    name: str = Field(..., min_length=1)
    tag: str = "新研究问题"
    question: str = Field(..., min_length=2)
    short_verdict: str = ""
    decision_line: str = ""
    stop_condition: str = ""
    stage_label: str = "核心问题与前提"
    topic_title: str = ""
    initial_headline: str = ""
    initial_summary: str = ""
    source_rel_ids: list[str] = Field(default_factory=list)
    auto_scaffold: bool = False
    deep_research: bool = False
    documents: list[dict[str, Any]] = Field(default_factory=list)
    actor: str = "Austin"


class DeepResearchTrackReq(BaseModel):
    mode: str = "question"  # question | document | stage2_bundle | intake_doc
    hlg_source_mode: str = "corpus_997_primary"  # corpus_997_primary | corpus_997_only | doc_and_corpus_blend
    name: str = ""
    tag: str = ""
    question: str = ""
    short_verdict: str = ""
    decision_line: str = ""
    stop_condition: str = ""
    documents: list[dict[str, Any]] = Field(default_factory=list)
    stage2_result: dict[str, Any] | None = None
    schema_id: str = "v22_strategic"
    actor: str = "Austin"


class DeepenTrackReq(BaseModel):
    deepen_mode: str = "add_stage"  # add_docs | add_stage | rerun_reasoning
    focus_hint: str = ""
    documents: list[dict[str, Any]] = Field(default_factory=list)
    schema_id: str = "v22_strategic"
    actor: str = "Austin"


class CreateSubTopicReq(BaseModel):
    title: str = Field(..., min_length=1)
    split_dimension: str = ""
    short_verdict: str = ""
    headline: str = ""
    summary: str = ""
    counter_headline: str = ""
    counter_summary: str = ""
    source_rel_ids: list[str] = Field(default_factory=list)
    actor: str = "Austin"


class StopDrillReq(BaseModel):
    stopped: bool = True
    stop_reason: str = ""


class DecomposeReq(BaseModel):
    lens: str = "auto"  # auto | causal | value_chain | economics | red_team | dd_checklist
    custom_hint: str = ""


class DecisionRecordReq(BaseModel):
    track_id: str
    target_type: str  # track | topic | hypothesis_pair | conflict | proposal
    target_id: str
    target_title: str = ""
    choice_key: str = "proceed"
    choice_label: str = Field(..., min_length=1)
    rationale: str = ""
    owner: str = "战略负责人"
    review_trigger: str = ""


class DecisionSimulateReq(BaseModel):
    track_id: str
    target_type: str
    target_id: str
    target_title: str
    options: list[str] = Field(default_factory=list)


class CreateTopicReq(BaseModel):
    stage_id: str
    title: str = Field(..., min_length=1)
    short_verdict: str = "待多源证据检验"
    split_dimension: str = "人工新增子维度"
    headline: str = ""
    summary: str = ""


class Stage2PrecleanReq(BaseModel):
    title: str = ""
    text: str = ""
    evidence_grade: str = "B-机构自报"


class Stage2RunReq(BaseModel):
    schema_id: str = "v22_strategic"
    custom_schema: dict[str, Any] | None = None
    documents: list[dict[str, Any]] = Field(default_factory=list)
    track_ids: list[str] = Field(default_factory=lambda: ["ai", "studio", "ai4m"])
    max_edges_per_doc: int = 5
    persist: bool = False


class Stage2CommitReq(BaseModel):
    stage2_result: dict[str, Any]
    track_ids: list[str] = Field(default_factory=lambda: ["ai", "studio", "ai4m"])
    source_rel_ids: list[str] = Field(default_factory=list)


class ManualEditReq(BaseModel):
    track_id: str
    target_type: str  # conclusion_block | hypothesis | conflict
    target_id: str
    proposed_snapshot: dict[str, Any]
    edit_reason: str = Field(..., min_length=2)
    actor: str = "Austin"


class DecisionReq(BaseModel):
    decision: str  # approve | edit_and_approve | reject | request_reanalysis
    actor: str = "战略负责人"
    review_note: str = ""
    edited_snapshot: dict[str, Any] | None = None


class PinEvidenceReq(BaseModel):
    doc_id: str
    stance: str = "supports"
    note: str = ""
    actor: str = "Austin"


class SourceReq(BaseModel):
    source_id: str | None = None
    name: str = Field(..., min_length=1)
    source_type: str = "rss"
    url_or_query: str = Field(..., min_length=2)
    tier: int = 1
    track_ids: list[str] = Field(default_factory=lambda: ["ai"])
    cron_expr: str = "0 8 * * *"
    daily_cap: int = 20
    enabled: bool = True
    group_key: str | None = None
    keywords: list[str] | None = None
    path_prefix: str | None = None
    region: str | None = None
    disclosure_until: str | None = None


class ManualSourceMaterialReq(BaseModel):
    source_id: str = Field(min_length=1,max_length=100)
    title: str = Field(min_length=1,max_length=500)
    url: str = Field(min_length=8,max_length=2500)
    text: str = Field(min_length=1,max_length=200_000)
    published_at: date | None = None
    level: Literal["body","metadata"] = "body"
    topic: int = Field(default=0,ge=0,le=16)


class SourceTopicReviewReq(BaseModel):
    topics: list[int] = Field(max_length=16)


class ExpandReq(BaseModel):
    stage_id: str = ""


class AdoptPerspectiveReq(BaseModel):
    stage_id: str | None = None


class DismissPerspectiveReq(BaseModel):
    reason: str = ""


class RebuttalReq(BaseModel):
    track_id: str
    target_type: str = "conclusion_block"
    target_id: str
    rebuttal_type: str = "前提不成立"
    user_argument: str = Field(..., min_length=3)
    attached_text: str = ""
    actor: str = "战略负责人"


class FollowUpReq(BaseModel):
    message: str = Field(..., min_length=2)
    actor: str = "战略负责人"


class VerifyRelationReq(BaseModel):
    verification_status: str = "verified"  # verified | flagged | unverified


class AgentConfigReq(BaseModel):
    llm_api_base: str | None = None
    llm_api_key: str | None = None
    llm_model_heavy: str | None = None
    llm_model_light: str | None = None
    llm_daily_limit: int | None = None
    feishu_webhook_url: str | None = None


class AgentTestReq(BaseModel):
    target: str = "llm"  # llm | feishu


class CopilotAskReq(BaseModel):
    question: str = Field(..., min_length=2)
    track_scope: str = "all"  # all | ai | studio | ai4m
    mode: str = "standard"  # standard | red_team


class AuthUnlockReq(BaseModel):
    code: str = Field(..., min_length=1)


def create_app(db_path: pathlib.Path | str = DEFAULT_DB_PATH, *, disable_live_llm: bool = False) -> FastAPI:
    resolved_db = resolve_runtime_db_path(db_path)
    repo = SrosRepository(resolved_db)
    if not resolved_db.exists():
        from backend.migrate_v4 import run_migration
        run_migration(resolved_db, force_rebuild=False)

    llm = LLMRouter(disable_live=disable_live_llm)
    hlg_extractor = DeepSeekHLGExtractor(repo, llm)
    copilot_agent = StrategicCopilotAgent(repo, llm)
    impact_agent = ImpactAnalyzerAgent(repo, llm)
    latent_agent = LatentConnectionAgent(repo, llm)
    persp_agent = PerspectiveExpanderAgent(repo, llm)
    rebuttal_agent = RebuttalReanalysisAgent(repo, llm)
    decomposer_agent = SubQuestionDecomposerAgent(repo, llm)
    decision_agent = DecisionAdvisorAgent(repo, llm)
    deep_research_agent = DeepResearchSynthesizerAgent(repo, llm)
    sourcing_svc = SourceSystem(repo, llm)
    sourcing_svc.setup()

    @asynccontextmanager
    async def lifespan(_app):
        if os.getenv("SROS_SOURCE_SCHEDULER", "0") == "1":
            sourcing_svc.start()
        try:
            yield
        finally:
            sourcing_svc.stop.set()

    app = FastAPI(title="Strategic Research OS v4.2", version="4.2.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def access_code_gate(request: Request, call_next):
        path = request.url.path
        if path.startswith("/api/v4/") and path not in PUBLIC_API_PATHS and is_auth_required():
            cookie_tok = request.cookies.get(COOKIE_NAME)
            header_tok = request.headers.get("X-SROS-Session", "")
            header_code = request.headers.get("X-SROS-Access-Code", "")
            if not (
                verify_session_token(cookie_tok)
                or verify_session_token(header_tok)
                or (header_code and check_access_code(header_code))
            ):
                return JSONResponse(
                    {"detail": "需要输入团队访问口令后使用", "auth_required": True},
                    status_code=401,
                )
        return await call_next(request)

    # ---- Health, Auth Gate & Runtime Capabilities ----
    @app.get("/api/v4/health")
    def health():
        return {
            "ok": True,
            "version": "4.2.0-deepseek",
            "llm_live": llm.configured,
            "model_heavy": llm.model_heavy,
            "model_light": llm.model_light,
            "cloud_mode": is_cloud_mode(),
            "auth_required": is_auth_required(),
        }

    @app.get("/api/v4/auth/status")
    def api_auth_status(request: Request):
        req = is_auth_required()
        authed = (
            (not req)
            or verify_session_token(request.cookies.get(COOKIE_NAME))
            or verify_session_token(request.headers.get("X-SROS-Session", ""))
        )
        return {"auth_required": req, "authenticated": authed, "cloud_mode": is_cloud_mode()}

    @app.post("/api/v4/auth/unlock")
    def api_auth_unlock(payload: AuthUnlockReq, response: Response):
        if not check_access_code(payload.code):
            raise HTTPException(status_code=401, detail="访问口令不正确，请重试")
        tok = make_session_token()
        response.set_cookie(
            key=COOKIE_NAME,
            value=tok,
            httponly=True,
            samesite="lax",
            max_age=7 * 86400,
        )
        return {"ok": True, "authenticated": True, "session_token": tok}

    @app.post("/api/v4/auth/logout")
    def api_auth_logout(response: Response):
        response.delete_cookie(COOKIE_NAME)
        return {"ok": True, "authenticated": False}

    # ---- Overview, Tracks & Multi-Hop Evidence ----
    @app.get("/api/v4/overview")
    def api_overview():
        return repo.get_overview()

    @app.get("/api/v4/tracks/{track_id}")
    def api_track_detail(track_id: str):
        data = repo.get_track_detail(track_id)
        if not data:
            raise HTTPException(status_code=404, detail="未找到该研究议题")
        return data

    @app.get("/api/v4/relations/expand")
    def api_expand_relations(ids: str = Query(""), limit: int = Query(16, ge=1, le=40)):
        id_list = [x.strip() for x in ids.split(",") if x.strip()]
        return repo.expand_relations_one_hop(id_list, limit=limit)

    @app.get("/api/v4/relations/{rel_id}")
    def api_relation(rel_id: str):
        data = repo.get_relation_detail(rel_id)
        if not data:
            raise HTTPException(status_code=404, detail="未找到该逻辑关系边")
        return data

    @app.post("/api/v4/relations/{rel_id}/verify")
    def api_verify_relation(rel_id: str, req: VerifyRelationReq):
        try:
            return repo.verify_relation(rel_id, req.verification_status)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.get("/api/v4/orgs/compare")
    def api_compare_orgs(a: str = Query(...), b: str = Query(...)):
        try:
            return repo.compare_orgs(a, b)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.get("/api/v4/corpus/full")
    def api_corpus_full(
        q: str = Query(""),
        domain_id: str = Query(""),
        org_group: str = Query(""),
        relation_type: str = Query(""),
        high_signal_only: bool = Query(False),
        track_id: str = Query(""),
        limit: int = Query(30, ge=1, le=100),
    ):
        return repo.explore_corpus_full(
            q=q,
            domain_id=domain_id,
            org_group=org_group,
            relation_type=relation_type,
            high_signal_only=high_signal_only,
            track_id=track_id,
            limit=limit,
        )

    @app.get("/api/v4/agent-config")
    def api_get_agent_config():
        cfg = get_agent_config_status(llm)
        cfg["cloud_mode"] = is_cloud_mode()
        cfg["auth_required"] = is_auth_required()
        return cfg

    @app.post("/api/v4/agent-config")
    def api_save_agent_config(req: AgentConfigReq):
        if is_cloud_mode():
            raise HTTPException(
                status_code=403,
                detail="云端公网模式下已锁定网页端改写密钥；请在云平台环境变量中管理 LLM_API_KEY。",
            )
        return {"ok": True, "config": save_agent_config(req.model_dump(), llm)}

    @app.post("/api/v4/agent-config/test")
    def api_test_agent_config(req: AgentTestReq):
        return test_agent_connection(req.target, llm)

    @app.post("/api/v4/copilot/ask")
    def api_copilot_ask(req: CopilotAskReq):
        return copilot_agent.ask(question=req.question, track_scope=req.track_scope, mode=req.mode)

    @app.get("/api/v4/nodes/{node_key:path}")
    def api_node(node_key: str):
        return repo.get_node_relations(node_key)

    @app.get("/api/v4/documents")
    def api_search_docs(
        q: str = Query(""),
        track_id: str = Query(""),
        entity_id: str = Query(""),
        limit: int = Query(50, ge=1, le=200),
        offset: int = Query(0, ge=0),
    ):
        return repo.search_documents(q=q, track_id=track_id, entity_id=entity_id, limit=limit, offset=offset)

    @app.get("/api/v4/documents/{doc_id}/fulltext")
    def api_doc_fulltext(doc_id: str):
        data = repo.get_document_fulltext(doc_id)
        if not data:
            raise HTTPException(status_code=404, detail="未找到该原始文献")
        return data

    @app.get("/api/v4/entities/{entity_id}")
    def api_entity(entity_id: str):
        data = repo.get_entity_detail(entity_id)
        if not data:
            raise HTTPException(status_code=404, detail="未找到该机构或公司档案")
        return data

    @app.get("/api/v4/corpus")
    def api_corpus(
        q: str = Query(""),
        domain_id: str = Query(""),
        relation_type: str = Query(""),
        evidence_grade: str = Query(""),
        track_id: str = Query(""),
        limit: int = Query(40, ge=1, le=120),
    ):
        return repo.explore_corpus(
            q=q,
            domain_id=domain_id,
            relation_type=relation_type,
            evidence_grade=evidence_grade,
            track_id=track_id,
            limit=limit,
        )

    @app.get("/api/v4/search")
    def api_global_search(q: str = Query("")):
        return repo.global_search(q)

    # ---- Controlled Editing, Infinite Nesting, Dynamic Decisions, Gate 2 Approval & Rollback ----
    @app.post("/api/v4/tracks")
    def api_create_track(req: CreateTrackReq):
        data = req.model_dump()
        if req.deep_research:
            try:
                return deep_research_agent.synthesize_new_track(
                    mode="document" if (req.documents and not req.question.strip()) else "question",
                    name=req.name,
                    question=req.question,
                    tag=req.tag,
                    short_verdict=req.short_verdict,
                    decision_line=req.decision_line,
                    stop_condition=req.stop_condition,
                    documents=req.documents,
                    actor=req.actor,
                )
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
        if req.auto_scaffold:
            scaf = decision_agent.scaffold_new_question(
                name=req.name, question=req.question, short_verdict=req.short_verdict
            )
            res = repo.create_track_from_scaffold(data, scaf["scaffold"])
            res["engine_mode"] = scaf["engine_mode"]
            return res
        if not data.get("short_verdict"):
            data["short_verdict"] = "初始判断已立项，待补齐多源证据验证"
        if not data.get("decision_line"):
            data["decision_line"] = "战略待决：明确该议题的核心资源配置选项与边界。"
        if not data.get("stop_condition"):
            data["stop_condition"] = "停止/转向条件：待立项闸门补充可量化止损阈值。"
        return repo.create_track(data)

    @app.post("/api/v4/tracks/deep-research")
    def api_deep_research_track(req: DeepResearchTrackReq):
        try:
            return deep_research_agent.synthesize_new_track(
                mode=req.mode,
                hlg_source_mode=req.hlg_source_mode,
                name=req.name,
                question=req.question,
                tag=req.tag,
                short_verdict=req.short_verdict,
                decision_line=req.decision_line,
                stop_condition=req.stop_condition,
                documents=req.documents,
                stage2_result=req.stage2_result,
                schema_id=req.schema_id,
                actor=req.actor,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/v4/tracks/deep-research/stream")
    def api_deep_research_track_stream(req: DeepResearchTrackReq):
        ev_queue: queue.Queue[dict[str, Any] | None] = queue.Queue()

        def worker():
            try:
                deep_research_agent.synthesize_new_track(
                    mode=req.mode,
                    hlg_source_mode=req.hlg_source_mode,
                    name=req.name,
                    question=req.question,
                    tag=req.tag,
                    short_verdict=req.short_verdict,
                    decision_line=req.decision_line,
                    stop_condition=req.stop_condition,
                    documents=req.documents,
                    stage2_result=req.stage2_result,
                    schema_id=req.schema_id,
                    actor=req.actor,
                    on_step=lambda ev: ev_queue.put(ev),
                )
            except Exception as exc:
                ev_queue.put({"stage": "error", "message": str(exc)})
            finally:
                ev_queue.put(None)

        threading.Thread(target=worker, daemon=True).start()

        def gen():
            while True:
                item = ev_queue.get()
                if item is None:
                    break
                yield f"data: {json.dumps(item, ensure_ascii=False)}\n\n"

        return StreamingResponse(gen(), media_type="text/event-stream")

    @app.post("/api/v4/tracks/{track_id}/deepen")
    def api_deepen_track(track_id: str, req: DeepenTrackReq):
        try:
            return deep_research_agent.deepen_track(
                track_id,
                deepen_mode=req.deepen_mode,
                focus_hint=req.focus_hint,
                documents=req.documents,
                schema_id=req.schema_id,
                actor=req.actor,
            )
        except ValueError as exc:
            code = 404 if "未找到" in str(exc) else 400
            raise HTTPException(status_code=code, detail=str(exc))

    @app.post("/api/v4/topics/{parent_topic_id}/subtopics")
    def api_create_subtopic(parent_topic_id: str, req: CreateSubTopicReq):
        try:
            return repo.create_subtopic(parent_topic_id, req.model_dump())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/v4/topics/{topic_id}/decompose")
    def api_decompose_topic(topic_id: str, req: DecomposeReq | None = Body(default=None)):
        try:
            lens = req.lens if req else "auto"
            custom_hint = req.custom_hint if req else ""
            return decomposer_agent.decompose(topic_id, lens=lens, custom_hint=custom_hint)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/api/v4/topics/{topic_id}/stop-drill")
    def api_stop_drill(topic_id: str, req: StopDrillReq):
        try:
            return repo.set_topic_drill_stop(topic_id, req.stopped, req.stop_reason)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.delete("/api/v4/tracks/{track_id}")
    def api_delete_custom_track(track_id: str):
        try:
            return repo.delete_custom_track(track_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.delete("/api/v4/topics/{topic_id}")
    def api_delete_custom_topic(topic_id: str):
        try:
            return repo.delete_custom_topic(topic_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.get("/api/v4/decisions")
    def api_list_decisions(track_id: str = Query(""), include_reverted: bool = Query(False)):
        return {"items": repo.list_decisions(track_id=track_id, include_reverted=include_reverted)}

    @app.post("/api/v4/decisions")
    def api_record_decision(req: DecisionRecordReq):
        return repo.record_decision(req.model_dump())

    @app.post("/api/v4/decisions/{decision_id}/revert")
    def api_revert_decision(decision_id: str):
        try:
            return repo.revert_decision(decision_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/api/v4/decisions/simulate")
    def api_simulate_decision(req: DecisionSimulateReq):
        return decision_agent.simulate_decision(
            track_id=req.track_id,
            target_type=req.target_type,
            target_id=req.target_id,
            target_title=req.target_title,
            options=req.options,
        )

    @app.post("/api/v4/tracks/{track_id}/topics")
    def api_create_topic(track_id: str, req: CreateTopicReq):
        try:
            return repo.create_topic(track_id, req.stage_id, req.model_dump())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/v4/proposals/manual-edit")
    def api_manual_edit(req: ManualEditReq):
        prop = repo.create_change_proposal({
            "track_id": req.track_id,
            "target_type": req.target_type,
            "target_id": req.target_id,
            "impact_type": "manual_edit",
            "impact_score": 0.85,
            "priority": "medium",
            "proposed_snapshot": req.proposed_snapshot,
            "reason_and_evidence": {
                "reason": req.edit_reason,
                "source_title": f"手工修订提交（{req.actor}）",
                "evidence_grade": "D-内部观点",
            },
        })
        return {"ok": True, "proposal": prop}

    @app.post("/api/v4/blocks/{block_id}/pin-evidence")
    def api_pin_evidence(block_id: str, req: PinEvidenceReq):
        try:
            return repo.pin_evidence_to_block(block_id, req.doc_id, req.stance, req.note, req.actor)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.get("/api/v4/inbox/changes")
    def api_inbox(status: str = Query("pending_review"), track_id: str = Query("")):
        return {"items": repo.get_inbox_changes(status=status, track_id=track_id)}

    @app.get("/api/v4/inbox/silent-logs")
    def api_silent_logs():
        return {"items": repo.get_silent_logs(limit=60)}

    @app.post("/api/v4/proposals/{proposal_id}/decision")
    def api_decide(proposal_id: str, req: DecisionReq):
        try:
            return repo.decide_proposal(
                proposal_id,
                req.decision,
                actor=req.actor,
                review_note=req.review_note,
                edited_snapshot=req.edited_snapshot,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.get("/api/v4/history/{target_type}/{target_id}")
    def api_history(target_type: str, target_id: str):
        return {"items": repo.get_history(target_type, target_id)}

    @app.post("/api/v4/history/{rev_id}/rollback")
    def api_rollback(rev_id: str):
        try:
            return repo.rollback_revision(rev_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    # ---- F-03 Perspective Expansion ----
    @app.post("/api/v4/tracks/{track_id}/expand-perspectives")
    def api_expand_perspectives(track_id: str, req: ExpandReq):
        try:
            items = persp_agent.expand(track_id, req.stage_id)
            return {"ok": True, "items": items}
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/api/v4/perspectives/{suggestion_id}/adopt")
    def api_adopt_perspective(suggestion_id: str, req: AdoptPerspectiveReq):
        try:
            return repo.adopt_perspective(suggestion_id, req.stage_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/api/v4/perspectives/{suggestion_id}/dismiss")
    def api_dismiss_perspective(suggestion_id: str, req: DismissPerspectiveReq):
        return repo.dismiss_perspective(suggestion_id, req.reason)

    # ---- F-04 / F-05 / F-06 Manual Intake + Impact Analysis + Latent Connection ----
    @app.post("/api/v4/intake")
    async def api_intake(
        channel: str = Form("manual_text"),
        title: str = Form(""),
        text: str = Form(""),
        source_url: str = Form(""),
        track_scope: str = Form("all"),  # all | ai | studio | ai4m
        run_latent: bool = Form(True),
        file: UploadFile | None = File(None),
    ):
        warning = ""
        raw_bytes = None
        filename = ""
        doc_format = "txt"

        if file is not None and file.filename:
            raw_bytes = await file.read()
            if len(raw_bytes) > 30 * 1024 * 1024:
                raise HTTPException(status_code=413, detail="文件超过 30 MB 上限")
            filename = file.filename
            ext_text, doc_format, warning = extract_text_from_upload(filename, raw_bytes)
            text = ext_text or text
            title = title.strip() or pathlib.Path(filename).stem
            channel = "manual_file"
        elif channel == "manual_url" and source_url.strip():
            fetched_title, fetched_text, warning = fetch_url_content(source_url.strip())
            title = title.strip() or fetched_title
            text = text.strip() or fetched_text
            doc_format = "url"
        elif channel == "personal_note":
            title = title.strip() or f"个人观点：{text.strip()[:28]}"
            doc_format = "note"

        if not (title.strip() or text.strip()):
            raise HTTPException(status_code=400, detail=warning or "请提供文件、有效链接、文本内容或个人观点")

        track_ids = None if track_scope == "all" else [track_scope]
        ing = ingest_material(
            repo,
            channel=channel,
            title=title,
            text=text,
            source_url=source_url,
            doc_format=doc_format,
            track_ids=track_ids or ["ai", "studio", "ai4m"],
            raw_bytes=raw_bytes,
            filename=filename,
        )

        extracted_hlg = None
        impact_res = None
        latent_res = None
        if ing["passed_prefilter"]:
            # Step 1: DeepSeek native HLG extraction (grows live HLG graph with every material!)
            extracted_hlg = hlg_extractor.extract_and_persist(
                doc_id=ing["doc_id"],
                title=title,
                text=text,
                track_ids=track_ids or ["ai", "studio", "ai4m"],
                evidence_grade=ing["evidence_grade"],
            )
            # Step 2: Dynamic impact analysis & silent noise suppression
            impact_res = impact_agent.analyze_intake(
                intake_id=ing["intake_id"],
                doc_id=ing["doc_id"],
                title=title,
                text=text,
                evidence_grade=ing["evidence_grade"],
                track_ids=track_ids,
            )
            # Step 3: Cross-domain latent connection + 3 anti-hallucination gates
            if run_latent:
                latent_res = latent_agent.discover(
                    intake_id=ing["intake_id"],
                    title=title,
                    text=text,
                )

        return {
            "ok": True,
            "warning": warning,
            "intake": ing,
            "extracted_hlg": extracted_hlg,
            "impact": impact_res,
            "latent_connection": latent_res,
        }

    # ---- F-07 Rebuttal & Conflict Reanalysis (REST + SSE) ----
    @app.post("/api/v4/rebuttals")
    def api_rebuttal(req: RebuttalReq):
        try:
            return rebuttal_agent.run_rebuttal(
                track_id=req.track_id,
                target_type=req.target_type,
                target_id=req.target_id,
                rebuttal_type=req.rebuttal_type,
                user_argument=req.user_argument,
                attached_text=req.attached_text,
                actor=req.actor,
            )
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/api/v4/rebuttals/stream")
    def api_rebuttal_stream(req: RebuttalReq):
        def gen():
            yield f"data: {json.dumps({'stage': 'retrieving', 'message': '正在反向检索底库 HLG 正反证据与受影响前提…'}, ensure_ascii=False)}\n\n"
            try:
                res = rebuttal_agent.run_rebuttal(
                    track_id=req.track_id,
                    target_type=req.target_type,
                    target_id=req.target_id,
                    rebuttal_type=req.rebuttal_type,
                    user_argument=req.user_argument,
                    attached_text=req.attached_text,
                    actor=req.actor,
                )
                yield f"data: {json.dumps({'stage': 'done', 'result': res}, ensure_ascii=False)}\n\n"
            except Exception as exc:
                yield f"data: {json.dumps({'stage': 'error', 'message': str(exc)}, ensure_ascii=False)}\n\n"

        return StreamingResponse(gen(), media_type="text/event-stream")

    @app.post("/api/v4/rebuttals/{rebuttal_id}/follow-up")
    def api_rebuttal_followup(rebuttal_id: str, req: FollowUpReq):
        try:
            return rebuttal_agent.follow_up(rebuttal_id, req.message, actor=req.actor)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    # ---- Sources & Alerts ----
    @app.get("/api/v4/sources")
    def api_list_sources():
        return sourcing_svc.dashboard()

    @app.get("/api/v4/source-coverage")
    def api_source_coverage():
        return sourcing_svc.coverage()

    @app.post("/api/v4/sources")
    def api_upsert_source(req: SourceReq):
        try:
            return {"ok": True, "source": sourcing_svc.save_settings(req.model_dump())}
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.delete("/api/v4/sources/{source_id}")
    def api_delete_source(source_id: str):
        try:
            settings = sourcing_svc.get_source(source_id)
            settings["track_ids"] = json.loads(settings["track_ids_json"])
            settings["enabled"] = False
            sourcing_svc.save_settings(settings)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"ok": True}

    @app.post("/api/v4/sources/{source_id}/run-now")
    def api_run_source(source_id: str):
        try:
            return sourcing_svc.run(source_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/api/v4/sources/{source_id}/probe")
    def api_probe_source(source_id: str):
        try:
            return sourcing_svc.run(source_id, trigger="probe")
        except ValueError as exc:
            raise HTTPException(404, str(exc)) from exc

    @app.post("/api/v4/sources/{source_id}/manual-review")
    def api_source_manual_review(source_id: str):
        try:
            return sourcing_svc.record_manual_review(source_id)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get("/api/v4/source-library")
    def api_source_library(q: str = "", group: str = "", role: str = "", topic: int = 0, state: str = "",
                           asset: str = "", phase: str = "", region: str = "", start: str = "", end: str = "",
                           limit: int = Query(30, ge=1, le=100), offset: int = Query(0, ge=0)):
        return sourcing_svc.documents(q=q,group=group,role=role,topic=topic,state=state,asset=asset,phase=phase,
                                      region=region,start=start,end=end,limit=limit,offset=offset)

    @app.post("/api/v4/source-library/intake")
    def api_source_manual_intake(req: ManualSourceMaterialReq):
        try:
            return sourcing_svc.add_manual_material(**req.model_dump(mode="json"))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get("/api/v4/source-library/export")
    def api_source_library_export(q: str = "", group: str = "", role: str = "", topic: int = 0, state: str = "",
                                  asset: str = "", phase: str = "", region: str = "", start: str = "", end: str = ""):
        try:
            export = sourcing_svc.export(dict(q=q,group=group,role=role,topic=topic,state=state,asset=asset,phase=phase,
                                             region=region,start=start,end=end))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

        def read_export():
            with export:
                while chunk := export.read(1024 * 1024):
                    yield chunk
        return StreamingResponse(read_export(),media_type="application/zip",
                                 headers={"Content-Disposition":"attachment; filename=sros-materials.zip"})

    @app.get("/api/v4/source-library/{version_id}")
    def api_source_document(version_id: str):
        try:
            return sourcing_svc.document(version_id)
        except ValueError as exc:
            raise HTTPException(404, str(exc)) from exc

    @app.get("/api/v4/source-library/{version_id}/compare")
    def api_source_document_compare(version_id: str, previous: str = ""):
        try:
            return sourcing_svc.compare_versions(version_id,previous)
        except ValueError as exc:
            raise HTTPException(422,str(exc)) from exc

    @app.post("/api/v4/source-library/{version_id}/topics")
    def api_source_review_topics(version_id: str, req: SourceTopicReviewReq):
        try:
            return sourcing_svc.review_topics(version_id,req.topics)
        except ValueError as exc:
            raise HTTPException(422,str(exc)) from exc

    @app.get("/api/v4/source-library/{version_id}/original")
    def api_source_original(version_id: str):
        try:
            document = sourcing_svc.document(version_id)
            path = sourcing_svc.asset_path(document["raw_sha"])
        except ValueError as exc:
            raise HTTPException(404, str(exc)) from exc
        return FileResponse(path, filename=f'{version_id}.{document["format"]}',media_type="application/octet-stream",
                            headers={"X-Content-Type-Options":"nosniff"})

    @app.get("/api/v4/source-review")
    def api_source_reviews():
        return {"items": sourcing_svc.reviews()}

    @app.get("/api/v4/source-review/anchors")
    def api_source_review_anchors():
        return {"items": sourcing_svc.anchors()}

    @app.get("/api/v4/source-review/{review_id}/history")
    def api_source_review_history(review_id: str):
        return {"items": sourcing_svc.review_history(review_id)}

    @app.post("/api/v4/source-review/{review_id}/{action}")
    def api_source_review_action(review_id: str, action: str, payload: dict = Body(default_factory=dict)):
        try:
            if action == "analyze":
                return sourcing_svc.analyze(review_id)
            if action == "draft":
                return sourcing_svc.save_draft(review_id,payload)
            return sourcing_svc.review(review_id,action,str(payload.get("note") or ""))
        except (ValueError,TypeError) as exc:
            raise HTTPException(422, str(exc)) from exc

    # ---- HLG Stage 2 Embedded Studio (v5.4: Presets / Pre-Clean / Single-Batch Build / Commit / Clustered Explorer) ----
    @app.get("/api/v4/hlg/stage2/presets")
    def api_stage2_presets():
        return {
            "presets": STAGE1_SCHEMA_PRESETS,
            "sample_docs": STAGE2_SAMPLE_DOCS,
        }

    @app.post("/api/v4/hlg/stage2/preclean")
    def api_stage2_preclean(req: Stage2PrecleanReq):
        return preclean_document(req.title, req.text, req.evidence_grade)

    @app.post("/api/v4/hlg/stage2/parse-file")
    async def api_stage2_parse_file(file: UploadFile = File(...)):
        raw_bytes = await file.read()
        if len(raw_bytes) > 20 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="单文件超过 20 MB 上限")
        ext_text, doc_format, warning = extract_text_from_upload(file.filename or "upload.txt", raw_bytes)
        return {
            "ok": True,
            "name": file.filename or "upload.txt",
            "doc_format": doc_format,
            "text": ext_text[:12000],
            "warning": warning,
            "preclean": preclean_document(file.filename or "", ext_text, "B-机构自报"),
        }

    @app.post("/api/v4/hlg/stage2/run")
    def api_stage2_run(req: Stage2RunReq):
        if not req.documents:
            raise HTTPException(status_code=400, detail="请至少投入 1 篇文档或加载示例样文")
        return run_stage2_batch(
            repo,
            documents=req.documents,
            schema_id=req.schema_id,
            custom_schema=req.custom_schema,
            track_ids=req.track_ids,
            max_edges_per_doc=req.max_edges_per_doc,
            persist=req.persist,
        )

    @app.post("/api/v4/hlg/stage2/commit")
    def api_stage2_commit(req: Stage2CommitReq):
        return commit_stage2_to_db(repo, req.stage2_result, track_ids=req.track_ids)

    @app.get("/api/v4/hlg/stage2/graph")
    def api_stage2_graph(
        track_id: str = Query("all"),
        org_group: str = Query("all"),
        entity_id: str = Query("all"),
        domain_id: str = Query("all"),
        relation_types: str = Query(""),
        q: str = Query(""),
        min_confidence: float = Query(0.0),
        max_per_layer: int = Query(14),
        mode: str = Query("clustered"),
    ):
        rts = [x.strip() for x in relation_types.split(",") if x.strip()] if relation_types else None
        return query_stage2_graph(
            repo,
            track_id=track_id,
            org_group=org_group,
            entity_id=entity_id,
            domain_id=domain_id,
            relation_types=rts,
            query=q,
            min_confidence=min_confidence,
            max_per_layer=max_per_layer,
            mode="raw" if mode == "raw" else "clustered",
        )

    # ---- One-Click Export (Offline HTML Snapshot & Word Brief) ----
    @app.post("/api/v4/export/html_snapshot")
    def api_export_html():
        out = export_offline_html(repo)
        return {
            "ok": True,
            "filename": out.name,
            "path": str(out),
            "size_bytes": out.stat().st_size,
            "download_url": "/api/v4/export/download/html_snapshot",
        }

    @app.post("/api/v4/export/docx_brief")
    def api_export_docx():
        out = export_word_brief(repo)
        return {
            "ok": True,
            "filename": out.name,
            "path": str(out),
            "size_bytes": out.stat().st_size,
            "download_url": "/api/v4/export/download/docx_brief",
        }

    @app.get("/api/v4/export/download/{kind}")
    def api_download_export(kind: str):
        if kind == "html_snapshot":
            p = export_offline_html(repo)
            return FileResponse(str(p), filename=p.name, media_type="text/html")
        if kind == "docx_brief":
            p = export_word_brief(repo)
            return FileResponse(
                str(p),
                filename=p.name,
                media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        raise HTTPException(status_code=404, detail="不支持的导出类型")

    # ---- Static Frontend SPA ----
    if FRONTEND_DIR.exists():
        app.mount("/styles", StaticFiles(directory=str(FRONTEND_DIR / "styles")), name="styles")
        app.mount("/js", StaticFiles(directory=str(FRONTEND_DIR / "js")), name="js")

    @app.get("/favicon.ico")
    def serve_favicon():
        svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="7" fill="#1c3d35"/><text x="16" y="21" text-anchor="middle" fill="#faf7f2" font-family="Georgia,serif" font-size="14" font-weight="700">SR</text></svg>'
        return Response(content=svg, media_type="image/svg+xml")

    @app.get("/")
    def serve_index():
        idx = FRONTEND_DIR / "index.html"
        if not idx.exists():
            return JSONResponse({"status": "frontend_not_built_yet"})
        return FileResponse(str(idx))

    @app.get("/source-center")
    def serve_source_center():
        return FileResponse(str(FRONTEND_DIR / "source-center.html"))

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT") or os.getenv("SROS_V4_PORT") or "8799")
    default_host = "0.0.0.0" if (os.getenv("PORT") or is_cloud_mode()) else "127.0.0.1"
    host = os.getenv("SROS_V4_HOST", default_host)
    print(f"Strategic Research OS v4.2 listening on http://{host}:{port}/")
    uvicorn.run(app, host=host, port=port, log_level="warning")

"""Comprehensive Backend & Epistemic Guardrail Pytest Suite for SR-OS v4.0."""

from __future__ import annotations

import pathlib
import shutil
import sys

import pytest
from fastapi.testclient import TestClient

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.app import create_app
from backend.db.repository import DEFAULT_DB_PATH


@pytest.fixture()
def client(tmp_path: pathlib.Path):
    test_db = tmp_path / "test_sros_v4.db"
    shutil.copy2(DEFAULT_DB_PATH, test_db)
    app = create_app(db_path=test_db, disable_live_llm=True)
    return TestClient(app)


def test_overview_three_tracks_and_six_cross_links(client: TestClient):
    r = client.get("/api/v4/overview")
    assert r.status_code == 200
    data = r.json()
    assert len(data["tracks"]) == 4
    assert {t["track_id"] for t in data["tracks"]} == {"ai", "studio", "ai4m", "outlook"}
    assert len(data["cross_links"]) >= 6
    assert data["meta"]["total_pending_changes"] == 2
    assert data["meta"]["silent_filtered_count"] >= 3


def test_outlook_track_integrity_and_evidence_discipline(client: TestClient):
    r = client.get("/api/v4/tracks/outlook")
    assert r.status_code == 200
    td = r.json()
    assert td["track"]["track_id"] == "outlook"
    assert len(td["stages"]) == 4
    assert len(td["topics"]) == 12
    assert len(td["conflicts"]) == 6
    assert len(td["scenarios_and_proposals"]) == 13
    assert len(td["players"]) >= 20
    assert td["decisions"] == []
    mo_rels = [v for k, v in td["relations_map"].items() if k.startswith("MO-REL-")]
    assert len(mo_rels) >= 50
    for rel in mo_rels:
        assert (rel.get("quote_snippet") or "").strip()
        if "2027 预测" in (rel.get("explanation_cn") or ""):
            assert rel["evidence_grade"] == "B-机构自报"


def test_ai4m_track_integrity_and_5d_companies(client: TestClient):
    r = client.get("/api/v4/tracks/ai4m")
    assert r.status_code == 200
    td = r.json()
    assert len(td["stages"]) == 4
    assert len(td["topics"]) == 12  # 10 L1 + nested L2/L3 seeds
    assert len(td["conflicts"]) == 6
    assert len(td["players"]) >= 36  # enriched Dec 8 AI4M companies including Forge Nano, 鸿之微, 清析智研
    assert len(td["scenarios_and_proposals"]) == 13
    # Verify Rationale tau 100% present on AI4M locked edges
    ai4m_rels = [v for k, v in td["relations_map"].items() if k.startswith("AI4M-REL-")]
    assert len(ai4m_rels) >= 40
    assert all(r["rationale_tau"].get("mechanism") for r in ai4m_rels)


def test_bug01_and_bug05_hypothesis_and_block_zero_silent_overwrite_with_rollback(client: TestClient):
    # Fetch initial hypothesis
    td_before = client.get("/api/v4/tracks/ai4m").json()
    hyp = td_before["topics"][0]["hypotheses"]["h_a"]
    orig_title = hyp["title"]

    # Submit manual edit to hypothesis
    ed = client.post("/api/v4/proposals/manual-edit", json={
        "track_id": "ai4m",
        "target_type": "hypothesis",
        "target_id": hyp["hyp_id"],
        "proposed_snapshot": {"title": "测试修订新假设", "premise": "新前提", "plan": "新验证计划"},
        "edit_reason": "测试防静默覆盖红线",
    })
    assert ed.status_code == 200
    pid = ed.json()["proposal"]["proposal_id"]

    # Confirmed hypothesis MUST remain untouched!
    td_mid = client.get("/api/v4/tracks/ai4m").json()
    hyp_mid = td_mid["topics"][0]["hypotheses"]["h_a"]
    assert hyp_mid["title"] == orig_title
    assert any(p["proposal_id"] == pid for p in hyp_mid["pending_proposals"])

    # Approve via Gate 2
    dec = client.post(f"/api/v4/proposals/{pid}/decision", json={"decision": "approve"})
    assert dec.status_code == 200
    rev_id = dec.json()["rev_id"]

    td_after = client.get("/api/v4/tracks/ai4m").json()
    assert td_after["topics"][0]["hypotheses"]["h_a"]["title"] == "测试修订新假设"
    assert td_after["topics"][0]["hypotheses"]["h_a"]["version_no"] == 2

    # Rollback restores original cleanly
    rb = client.post(f"/api/v4/history/{rev_id}/rollback")
    assert rb.status_code == 200
    td_rb = client.get("/api/v4/tracks/ai4m").json()
    assert td_rb["topics"][0]["hypotheses"]["h_a"]["title"] == orig_title


def test_bug02_full_corpus_document_search_covers_studio(client: TestClient):
    r = client.get("/api/v4/documents", params={"q": "Studio"})
    assert r.status_code == 200
    data = r.json()
    assert data["total"] >= 14
    assert len(data["items"]) >= 14


def test_bug03_pdf_and_md_fulltext_no_crash(client: TestClient):
    docs = client.get("/api/v4/documents", params={"limit": 200}).json()["items"]
    pdf_doc = next((d for d in docs if d["doc_format"] == "pdf"), None)
    assert pdf_doc is not None
    r = client.get(f"/api/v4/documents/{pdf_doc['doc_id']}/fulltext")
    assert r.status_code == 200
    assert len(r.json()["text"]) > 100


def test_bug04_new_track_never_binds_unrelated_default_relation(client: TestClient):
    r = client.post("/api/v4/tracks", json={
        "name": "具身智能测试议题",
        "question": "人形机器人何时跨越泛化与成本临界点？",
        "short_verdict": "工业先行，家庭待验证",
    })
    assert r.status_code == 200
    tid = r.json()["track_id"]
    assert r.json()["source_rel_ids"] == []
    td = client.get(f"/api/v4/tracks/{tid}").json()
    assert td["topics"][0]["blocks"][0]["source_rel_ids"] == []
    assert td["topics"][0]["blocks"][0]["status"] == "gap"


def test_at02_latent_connection_and_honest_rejection(client: TestClient):
    # Case 1: Cross-industry isomorphic mechanism (precision manufacturing pilot scale-up)
    r1 = client.post("/api/v4/intake", data={
        "channel": "manual_text",
        "title": "传统精密制造企业通过共建中试平台锁定汽车 OEM 客户案例",
        "text": "该企业发现单靠图纸设计难以切入车规供应链，于是主动共担中试成本与工艺放大验证，将良率与产线认证深度绑定下游 OEM，形成极高切换壁垒。",
        "track_scope": "all",
        "run_latent": "true",
    })
    assert r1.status_code == 200
    lat1 = r1.json()["latent_connection"]
    assert lat1["connected"] is True
    assert lat1["target_track"] == "ai4m"
    assert lat1["difference_boundary"]

    # Case 2: Completely unrelated milk-tea franchise ad -> MUST honestly reject!
    r2 = client.post("/api/v4/intake", data={
        "channel": "manual_text",
        "title": "2026 网红奶茶餐饮加盟品牌限时特惠招商手册",
        "text": "选址商场一楼人流量大，总部提供奶茶配方培训与招牌设计，诚邀全国餐饮加盟商共享饮品红利。",
        "track_scope": "all",
        "run_latent": "true",
    })
    assert r2.status_code == 200
    lat2 = r2.json()["latent_connection"]
    assert lat2["connected"] is False
    assert "无深层联系" in lat2["rejection_reason"] or "诚实" in lat2["rejection_reason"]


def test_at03_rebuttal_non_sycophantic_and_zero_overwrite(client: TestClient):
    before = client.get("/api/v4/tracks/studio").json()["topics"][-1]["blocks"][0]
    r = client.post("/api/v4/rebuttals", json={
        "track_id": "studio",
        "target_type": "conclusion_block",
        "target_id": before["block_id"],
        "rebuttal_type": "前提不成立",
        "user_argument": "我觉得 Studio 肯定一定优于 VC，原结论完全错了。",
    })
    assert r.status_code == 200
    an = r.json()["analysis"]
    assert an["stance_assessment"] == "证据不足·维持分歧"
    # Verify confirmed block STILL unchanged
    after = client.get("/api/v4/tracks/studio").json()["topics"][-1]["blocks"][0]
    assert after["headline"] == before["headline"]


def test_perspective_expansion_and_adopt(client: TestClient):
    r = client.post("/api/v4/tracks/ai4m/expand-perspectives", json={"stage_id": "AI4M-S1"})
    assert r.status_code == 200
    items = r.json()["items"]
    assert len(items) >= 3
    sid = items[0]["suggestion_id"]
    ad = client.post(f"/api/v4/perspectives/{sid}/adopt", json={"stage_id": "AI4M-S1"})
    assert ad.status_code == 200
    assert ad.json()["adopted_topic"]["topic_id"]


def test_export_html_snapshot_and_word_brief(client: TestClient):
    r1 = client.post("/api/v4/export/html_snapshot")
    assert r1.status_code == 200
    assert r1.json()["size_bytes"] > 100000
    r2 = client.post("/api/v4/export/docx_brief")
    assert r2.status_code == 200
    assert r2.json()["size_bytes"] > 20000


def test_v41_full_corpus_explorer_expand_verify_and_compare(client: TestClient):
    # Full 26-domain / 17,833-edge explorer (all 997 + canonical docs merged in v5.7)
    r = client.get("/api/v4/corpus/full")
    assert r.status_code == 200
    data = r.json()
    assert data["stats"]["relation_count"] >= 17000
    assert data["stats"]["doc_count"] >= 1000
    assert data["stats"]["org_count"] >= 100
    assert len(data["domains"]) >= 21
    assert len(data["graph_relations"]) >= 6
    assert len(data["debate_clusters"]) >= 3

    # +1 Hop expansion
    seed_id = data["relations"][0]["rel_id"]
    exp = client.get("/api/v4/relations/expand", params={"ids": seed_id})
    assert exp.status_code == 200
    assert "expanded_relations" in exp.json()

    # Single-edge verification persistence
    vr = client.post(f"/api/v4/relations/{seed_id}/verify", json={"verification_status": "verified"})
    assert vr.status_code == 200
    assert vr.json()["verification_status"] == "verified"

    # Dual-org comparison
    ents = data["entities"]
    cmp = client.get("/api/v4/orgs/compare", params={"a": ents[0]["entity_id"], "b": ents[1]["entity_id"]})
    assert cmp.status_code == 200
    assert cmp.json()["left"]["total_relations"] > 0


def test_v41_agent_config_masked_and_zero_secret_in_offline_html(client: TestClient):
    r = client.get("/api/v4/agent-config")
    assert r.status_code == 200
    cfg = r.json()
    assert len(cfg["agents"]) == 8
    assert "isophany" not in cfg
    assert len(cfg["presets"]) >= 6
    # Verify any configured key is strictly masked
    masked = cfg["llm"].get("api_key_masked", "")
    if masked:
        assert "****" in masked

    # Export full 9,290-edge offline HTML and verify zero secret leakage & full relation count
    ex = client.post("/api/v4/export/html_snapshot")
    assert ex.status_code == 200
    html_path = pathlib.Path(ex.json()["path"])
    html_txt = html_path.read_text(encoding="utf-8")
    assert "compact_rels" in html_txt
    assert "ISOPHANY_API_KEY=" not in html_txt
    assert "LLM_API_KEY=" not in html_txt
    assert "sk-48" not in html_txt


def test_v42_deepseek_hlg_extractor_and_strategic_copilot(client: TestClient):
    # Intake must return extracted_hlg and persist new HLG edges into DB
    r1 = client.post("/api/v4/intake", data={
        "channel": "manual_text",
        "title": "某特种材料中试放大良率突破案例",
        "text": "通过共担中试放大验证与产线认证周期压缩，该材料团队成功切入头部新能源 OEM 供应链。",
        "track_scope": "ai4m",
        "run_latent": "true",
    })
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["extracted_hlg"]["ok"] is True
    assert d1["extracted_hlg"]["extracted_count"] >= 1
    assert len(d1["extracted_hlg"]["rel_ids"]) >= 1

    # Strategic Copilot standard + red_team
    for mode in ("standard", "red_team"):
        rc = client.post("/api/v4/copilot/ask", json={
            "question": "为什么 AI4M 不能直接照搬 AI 制药的管线估值逻辑？",
            "track_scope": "ai4m",
            "mode": mode,
        })
        assert rc.status_code == 200
        dc = rc.json()
        assert dc["ok"] is True
        assert dc["mode"] == mode
        assert dc["answer"]["headline"]
        assert dc["answer"]["synthesis"]
        assert len(dc["cited_relations"]) >= 1


def test_v42_cloud_access_passcode_gate_and_readonly_lock(tmp_path: pathlib.Path, monkeypatch):
    test_db = tmp_path / "test_cloud.db"
    shutil.copy2(DEFAULT_DB_PATH, test_db)
    monkeypatch.setenv("SROS_ACCESS_CODE", "palm-test-2026")
    monkeypatch.setenv("SROS_CLOUD_MODE", "1")
    app = create_app(db_path=test_db, disable_live_llm=True)
    c = TestClient(app)

    # Public health & favicon stay accessible
    h = c.get("/api/v4/health")
    assert h.status_code == 200
    assert h.json()["auth_required"] is True
    assert h.json()["cloud_mode"] is True
    assert c.get("/favicon.ico").status_code == 200

    # Protected endpoints must reject unauthenticated requests
    assert c.get("/api/v4/overview").status_code == 401
    assert c.post("/api/v4/copilot/ask", json={"question": "AI4M 中试瓶颈"}).status_code == 401

    # Wrong code rejected
    assert c.post("/api/v4/auth/unlock", json={"code": "wrong-pass"}).status_code == 401

    # Correct code unlocks via HttpOnly session cookie
    ok = c.post("/api/v4/auth/unlock", json={"code": "palm-test-2026"})
    assert ok.status_code == 200
    assert c.get("/api/v4/overview").status_code == 200

    # Cloud mode forbids browser-side .env overwrites
    save_res = c.post("/api/v4/agent-config", json={"llm_api_base": "https://evil.example/v1"})
    assert save_res.status_code == 403

    # Logout re-locks immediately
    assert c.post("/api/v4/auth/logout").status_code == 200
    assert c.get("/api/v4/overview").status_code == 401


def test_v50_infinite_nesting_human_stop_dynamic_decision_and_home_scaffold(client: TestClient):
    # 1. Verify Dec 8 latest AI4M dual-moat verdict & seeded L2/L3 hierarchy
    td = client.get("/api/v4/tracks/ai4m").json()
    assert "双轨" in td["track"]["short_verdict"]
    l3_leaf = next(t for t in td["topics"] if t["topic_id"] == "ai4m-1-1-1-1")
    assert l3_leaf["depth"] == 3
    assert l3_leaf["drill_stopped"] is True
    assert len(l3_leaf["ancestor_path"]) == 2

    # 2. Infinite nesting L1 -> L2 -> L3 -> L4 + Human Stop Guardrail
    c2 = client.post("/api/v4/topics/ai4m-4-2-1/subtopics", json={"title": "Forge Nano 产线良率与毛利拆解"})
    assert c2.status_code == 200
    assert c2.json()["depth"] == 3
    l3_id = c2.json()["topic_id"]

    c4 = client.post(f"/api/v4/topics/{l3_id}/subtopics", json={"title": "单台流化床 ALD 设备回收期测算"})
    assert c4.status_code == 200
    assert c4.json()["depth"] == 4
    l4_id = c4.json()["topic_id"]

    # Human stops drilling at L4 -> further child creation must be blocked until reopened!
    st = client.post(f"/api/v4/topics/{l4_id}/stop-drill", json={"stopped": True, "stop_reason": "已到可执行终点"})
    assert st.status_code == 200 and st.json()["drill_stopped"] is True
    blocked = client.post(f"/api/v4/topics/{l4_id}/subtopics", json={"title": "尝试继续下钻应被拦截"})
    assert blocked.status_code == 400

    # Reopen drilling succeeds
    reop = client.post(f"/api/v4/topics/{l4_id}/stop-drill", json={"stopped": False})
    assert reop.status_code == 200 and reop.json()["drill_stopped"] is False

    # 3. AI Sub-Question Decomposer (Agent 7) & Decision Simulator (Agent 8)
    dec_ai = client.post("/api/v4/topics/ai4m-2-2-1/decompose")
    assert dec_ai.status_code == 200 and len(dec_ai.json()["candidates"]) >= 2

    sim = client.post("/api/v4/decisions/simulate", json={
        "track_id": "ai4m", "target_type": "topic", "target_id": "ai4m-2-2-1",
        "target_title": "短验证刚需切口拆解", "options": ["优先无 PFAS 液冷", "优先美妆活性物"],
    })
    assert sim.status_code == 200 and sim.json()["simulation"]["recommended_option"]

    # 4. Dynamic Decision Recording + Cascade to Child + Revert
    dr = client.post("/api/v4/decisions", json={
        "track_id": "ai4m", "target_type": "topic", "target_id": "ai4m-1-1",
        "target_title": "开源 MLIP vs 底层硬核物理深水区", "choice_key": "proceed",
        "choice_label": "只投底层硬核物理或国产替代底座", "rationale": "拒绝浅层开源封装",
    })
    assert dr.status_code == 200
    dec_id = dr.json()["decision"]["decision_id"]
    td_after = client.get("/api/v4/tracks/ai4m").json()
    child_after = next(t for t in td_after["topics"] if t["topic_id"] == "ai4m-1-1-1")
    assert child_after["upstream_decision"]["choice_label"] == "只投底层硬核物理或国产替代底座"
    assert client.post(f"/api/v4/decisions/{dec_id}/revert").status_code == 200

    # 5. Home Create New Question with AI Auto-Scaffold
    nt = client.post("/api/v4/tracks", json={
        "name": "具身智能工厂落地",
        "question": "人形机器人何时在工业结构化场景算平 ROI？",
        "auto_scaffold": True,
    })
    assert nt.status_code == 200
    nt_detail = client.get(f"/api/v4/tracks/{nt.json()['track_id']}").json()
    assert len(nt_detail["stages"]) == 2
    assert len(nt_detail["topics"]) >= 3


def test_v51_safe_custom_delete_and_decision_word_export(client: TestClient):
    # Built-in core tracks must be protected against deletion
    assert client.delete("/api/v4/tracks/ai4m").status_code == 400
    assert client.delete("/api/v4/topics/ai4m-1-1").status_code == 400

    # Custom track + custom subtopic can be safely created and cleaned up
    nt = client.post("/api/v4/tracks", json={"name": "临时试错议题", "question": "试错删除测试", "auto_scaffold": True})
    tid = nt.json()["track_id"]
    assert client.delete(f"/api/v4/tracks/{tid}").status_code == 200

    sub = client.post("/api/v4/topics/ai4m-4-2-1/subtopics", json={"title": "临时试错子题"})
    sub_id = sub.json()["topic_id"]
    assert client.delete(f"/api/v4/topics/{sub_id}").status_code == 200

    # Record a decision & verify Word brief export includes the decision ledger cleanly
    client.post("/api/v4/decisions", json={
        "track_id": "ai4m", "target_type": "track", "target_id": "ai4m",
        "target_title": "AI4M 终局生态位选择", "choice_key": "proceed",
        "choice_label": "优先布局 AI 原生表征仪器与短验证闭环", "rationale": "现金流与毛利最稳健",
    })
    wb = client.post("/api/v4/export/docx_brief")
    assert wb.status_code == 200 and wb.json()["size_bytes"] > 20000



def test_v52_question_conclusion_clarity_and_six_mece_lenses(client: TestClient):
    # 1. Every single built-in topic across all 3 tracks MUST have:
    #    - a clear Question title ending with '？'
    #    - a non-empty Conclusion short_verdict
    #    - a non-empty decomposition dimension split_dimension
    for tid in ("ai", "studio", "ai4m"):
        td = client.get(f"/api/v4/tracks/{tid}").json()
        assert len(td["topics"]) >= 5
        for tp in td["topics"]:
            assert tp["title"].endswith("？"), f"Topic {tp['topic_id']} title not a question: {tp['title']}"
            assert len((tp["short_verdict"] or "").strip()) >= 8, f"Topic {tp['topic_id']} missing clear conclusion"
            assert len((tp["split_dimension"] or "").strip()) >= 3, f"Topic {tp['topic_id']} missing decomposition logic"

    # 2. All 6 MECE lenses + custom_hint produce Question-format titles & explicit decomposition_logic
    seen_first_titles = set()
    for lens in ("auto", "causal", "value_chain", "economics", "red_team", "dd_checklist"):
        r = client.post(
            "/api/v4/topics/ai4m-1-1/decompose",
            json={"lens": lens, "custom_hint": "按中美市场对比"},
        )
        assert r.status_code == 200
        d = r.json()
        assert d["lens"] == lens
        assert d["decomposition_logic"]
        assert len(d["candidates"]) == 3
        for cand in d["candidates"]:
            assert cand["title"].endswith("？"), f"Lens {lens} candidate not a question: {cand['title']}"
            assert len(cand["short_verdict"]) >= 8
            assert "按中美市场对比"[:6] in cand["split_dimension"]
        seen_first_titles.add(d["candidates"][0]["title"])
    assert len(seen_first_titles) == 6

    # 3. Empty-body POST backward compatibility still succeeds
    r_empty = client.post("/api/v4/topics/ai4m-1-1/decompose")
    assert r_empty.status_code == 200
    assert r_empty.json()["lens"] == "auto"

    # 4. New track auto-scaffold produces Question-format titles & distinct stage verdict vs split_rationale
    nt = client.post("/api/v4/tracks", json={
        "name": "固态电池量产拐点",
        "question": "全固态电池何时跨越成本与界面阻抗临界点？",
        "auto_scaffold": True,
    })
    assert nt.status_code == 200
    nt_td = client.get(f"/api/v4/tracks/{nt.json()['track_id']}").json()
    for st in nt_td["stages"]:
        assert st["short_verdict"] and st["split_rationale"]
        assert st["short_verdict"] != st["split_rationale"], "Stage verdict must not duplicate split_rationale"
    for tp in nt_td["topics"]:
        assert tp["title"].endswith("？"), f"Scaffolded topic not a question: {tp['title']}"

    # 5. Plain track (auto_scaffold=False) also uses question-format L1 topic title
    nt_plain = client.post("/api/v4/tracks", json={
        "name": "低空经济",
        "question": "低空经济何时在物流与文旅场景跑通正现金流？",
        "auto_scaffold": False,
    })
    assert nt_plain.status_code == 200
    nt_plain_td = client.get(f"/api/v4/tracks/{nt_plain.json()['track_id']}").json()
    assert nt_plain_td["topics"][0]["title"].endswith("？")

    # 6. Stage-level L1 create_topic counts only L1 siblings (AI4M-S1 has 1.1 & 1.2 + nested 1.1.1/1.1.1.1 -> next L1 MUST be 1.3)
    c_l1 = client.post("/api/v4/tracks/ai4m/topics", json={
        "stage_id": "AI4M-S1",
        "title": "国产算力芯片与物理模拟软件的生态适配壁垒有多高？",
        "short_verdict": "需核验 CUDA 迁移成本与国产求解器精度一致性",
        "split_dimension": "算力硬件适配侧",
    })
    assert c_l1.status_code == 200
    assert c_l1.json()["code"] == "1.3", f"Expected L1 code 1.3, got {c_l1.json()['code']}"
    assert client.delete(f"/api/v4/topics/{c_l1.json()['topic_id']}").status_code == 200

    # 7. Venture Studio nested L2 code matches parent code (2.2 -> 2.2.1, not 5.2.1)
    st_td = client.get("/api/v4/tracks/studio").json()
    s52 = next(t for t in st_td["topics"] if t["topic_id"] == "s5-2")
    s521 = next(t for t in st_td["topics"] if t["topic_id"] == "s5-2-1")
    assert s521["code"].startswith(s52["code"] + "."), f"Code mismatch: parent={s52['code']}, child={s521['code']}"

    # 8. Adopted perspective produces question-format title
    exp = client.post("/api/v4/tracks/ai/expand-perspectives", json={"stage_id": "S1"})
    assert exp.status_code == 200 and exp.json()["items"]
    ad = client.post(f"/api/v4/perspectives/{exp.json()['items'][0]['suggestion_id']}/adopt", json={"stage_id": "S1"})
    assert ad.status_code == 200
    ai_after = client.get("/api/v4/tracks/ai").json()
    adopted_tp = next(t for t in ai_after["topics"] if t["topic_id"] == ad.json()["adopted_topic"]["topic_id"])
    assert adopted_tp["title"].endswith("？"), f"Adopted perspective title not a question: {adopted_tp['title']}"


def test_v53_ai_and_studio_deepening_parity(client):
    """v5.3: AI 与价值创造 and Venture Studio achieve full structural & evidence parity with AI4M."""
    for tid, expected_players in (("ai", 18), ("studio", 24), ("ai4m", 37)):
        r = client.get(f"/api/v4/tracks/{tid}")
        assert r.status_code == 200
        d = r.json()
        assert len(d["stages"]) == 5, f"{tid} should have 5 stages"
        assert len(d["topics"]) >= 14, f"{tid} should have >=14 topics"
        assert len(d["conflicts"]) == 6, f"{tid} should have 6 conflicts"

        kinds = {}
        for sp in d["scenarios_and_proposals"]:
            kinds[sp["kind"]] = kinds.get(sp["kind"], 0) + 1
        assert kinds.get("proposal_audit", 0) == 4, f"{tid} proposal_audit count mismatch: {kinds}"
        assert kinds.get("shock_scenario", 0) == 4, f"{tid} shock_scenario count mismatch: {kinds}"
        assert kinds.get("pk_pair", 0) == 5, f"{tid} pk_pair count mismatch: {kinds}"

        assert len(d["players"]) == expected_players, f"{tid} players count mismatch: {len(d['players'])}"
        # Verify at least one L3 human-stopped executable leaf per track
        l3_stopped = [t for t in d["topics"] if t.get("depth", 1) >= 3 and t.get("drill_stopped")]
        assert len(l3_stopped) >= 1, f"{tid} missing L3 human-stopped leaf"

        for tp in d["topics"]:
            assert tp["title"].strip().endswith(("？", "?")), f"{tid}:{tp['code']} non-question: {tp['title']}"
            assert tp["short_verdict"].strip(), f"{tid}:{tp['code']} missing short_verdict"

    # Verify 5D entity drawers for deepened AI and Studio players
    for eid, expected_scope in (("AI-CO-L01", "ai"), ("ST-CO-HEXA", "studio"), ("ST-FORM-05", "studio")):
        er = client.get(f"/api/v4/entities/{eid}")
        assert er.status_code == 200
        ed = er.json()
        assert ed["entity"]["enriched"].get("track_scope") == expected_scope
        assert ed["entity"]["enriched"].get("dna_name")
        assert len(ed["relations"]) >= 3, f"{eid} should have real linked HLG relations"
    # Verify Hexa reconciled Start terms (33.33% current vs 25% historical)
    hexa = client.get("/api/v4/entities/ST-CO-HEXA").json()["entity"]
    assert "33.33%" in hexa["pricing_ledger"] and "25%" in hexa["pricing_ledger"]


def test_v54_hlg_stage2_engine_preclean_batch_cluster_and_commit(client):
    """v5.4: Embedded HLG Stage 2 presets, deterministic pre-clean gate, batch build, collisions, clustering & DB commit."""
    # 1. Presets & built-in playable sample docs
    pr = client.get("/api/v4/hlg/stage2/presets")
    assert pr.status_code == 200
    pd = pr.json()
    assert len(pd["presets"]) >= 3 and len(pd["sample_docs"]) >= 3

    # 2. Zero-LLM deterministic pre-cleaning gate detects fluff, missing denominator, MOIC/DPI risk & self-report grade cap
    pc = client.post("/api/v4/hlg/stage2/preclean", json={
        "title": "某机构路演材料",
        "text": "公司称我们的颠覆性范式重构产品实现全面赋能，营收暴涨 180%，估值 50 亿美元且标称 IRR 高达 60%。",
        "evidence_grade": "A-已核实事实",
    })
    assert pc.status_code == 200
    pcd = pc.json()
    codes = {f["code"] for f in pcd["flags"]}
    assert "NORMATIVE_FLUFF_HEAVY" in codes
    assert "MOIC_DPI_CONFLATION_RISK" in codes
    assert "SELF_REPORTED_CLAIM" in codes
    assert pcd["recommended_grade"] == "B-机构自报", "Self-reported PR must be capped at B-机构自报"

    # 3. Single/Batch Stage 2 run (preview without commit) + Cross-corpus collision detection
    run = client.post("/api/v4/hlg/stage2/run", json={
        "schema_id": "v22_strategic",
        "documents": pd["sample_docs"][:2],
        "track_ids": ["ai", "studio"],
        "max_edges_per_doc": 4,
        "persist": False,
    })
    assert run.status_code == 200
    rd = run.json()
    assert rd["type"] == "stage2" and rd["status"] == "succeeded"
    assert rd["progress"]["done"] == 2
    assert len(rd["merged_graph"]["nodes"]) >= 4
    assert len(rd["merged_graph"]["edges"]) >= 4
    for e in rd["merged_graph"]["edges"]:
        assert e["rationale_tau"].get("mechanism") and e["rationale_tau"].get("invalidation_trigger")
    assert len(rd["collisions"]) >= 1, "Stage 2 batch should detect collisions with existing conflicts/topics"

    # 4. Commit Stage 2 batch into SQLite
    cm = client.post("/api/v4/hlg/stage2/commit", json={
        "stage2_result": rd,
        "track_ids": ["ai", "studio"],
    })
    assert cm.status_code == 200
    assert cm.json()["ok"] is True and cm.json()["persisted_relations"] >= 4

    # 5. Full-corpus Stage 2 Explorer graph query in both clustered & raw modes
    g_clu = client.get("/api/v4/hlg/stage2/graph?track_id=all&mode=clustered&max_per_layer=12")
    g_raw = client.get("/api/v4/hlg/stage2/graph?track_id=all&mode=raw&max_per_layer=12")
    assert g_clu.status_code == 200 and g_raw.status_code == 200
    assert g_clu.json()["stats"]["visible_nodes"] >= 6
    assert g_clu.json()["stats"]["visible_edges"] >= 6
    assert g_raw.json()["mode"] == "raw"


def test_v55_deep_research_question_mode_and_epistemic_boundaries(client: TestClient):
    """v5.5: Pure new research question triggers full 5-step deep research with 8-15 HLG edges, 3 stages x 6-8 Q&A (incl. L2), 4 blocks/topic, H_A/H_B, conflicts, proposals & strict epistemic guardrails."""
    # Empty input must fail cleanly with 400
    bad = client.post("/api/v4/tracks/deep-research", json={"mode": "question", "name": "", "question": ""})
    assert bad.status_code == 400

    res = client.post("/api/v4/tracks/deep-research", json={
        "mode": "question",
        "name": "具身智能工业落地",
        "question": "具身智能在工厂结构化场景中，何时能真正算平 ROI 替代人工？",
        "short_verdict": "",
    })
    assert res.status_code == 200
    d = res.json()
    tid = d["track_id"]
    assert 8 <= d["hlg_count"] <= 15, f"Expected 8-15 HLG edges, got {d['hlg_count']}"
    assert d["stage_count"] == 3
    assert 6 <= d["topic_count"] <= 8
    assert 2 <= d["conflict_count"] <= 3
    assert d["proposal_count"] >= 2

    td = client.get(f"/api/v4/tracks/{tid}").json()
    assert len(td["stages"]) == 3
    for st in td["stages"]:
        assert st["question"].endswith("？")
        assert st["short_verdict"] and st["split_rationale"]
        assert st["short_verdict"] != st["split_rationale"]
        assert len(st["theory_rel_ids"]) >= 1

    assert 6 <= len(td["topics"]) <= 8
    l2_topics = [t for t in td["topics"] if int(t.get("depth") or 1) >= 2 and t.get("parent_topic_id")]
    assert len(l2_topics) >= 1, "Must include at least 1 L2 nested deep-drill topic"

    rel_map = td["relations_map"]
    assert len(rel_map) >= 8
    for tp in td["topics"]:
        assert tp["title"].endswith("？"), f"Topic not question: {tp['title']}"
        assert len((tp["short_verdict"] or "").strip()) >= 8
        slots = {b["slot_type"]: b for b in tp["blocks"]}
        assert set(slots.keys()) == {"verdict", "mechanism", "counter", "boundary"}
        for slot_name, blk in slots.items():
            assert len(blk["source_rel_ids"]) >= 1, f"{tp['code']}:{slot_name} missing real HLG rel_ids"
            for rid in blk["source_rel_ids"]:
                assert rid in rel_map, f"Dangling rel_id {rid}"
        assert slots["boundary"]["gap_note"], f"{tp['code']}:boundary missing gap_note"
        assert "h_a" in tp["hypotheses"] and "h_b" in tp["hypotheses"]
        assert len(tp["hypotheses"]["h_a"]["source_rel_ids"]) >= 1
        assert len(tp["hypotheses"]["h_b"]["source_rel_ids"]) >= 1

    assert 2 <= len(td["conflicts"]) <= 3
    for cf in td["conflicts"]:
        assert cf["camp_a"].get("thesis") and cf["camp_b"].get("thesis")
        assert len(cf["linked_rel_ids"]) >= 1

    props = [s for s in td["scenarios_and_proposals"] if s["kind"] == "proposal_audit"]
    shocks = [s for s in td["scenarios_and_proposals"] if s["kind"] == "shock_scenario"]
    assert len(props) >= 2 and len(shocks) >= 1

    # Permanent Research Trace & Epistemic Boundary Verification
    traces = td["research_traces"]
    assert len(traces) == 1
    tr1 = traces[0]
    assert len(tr1["steps"]) == 5
    assert 8 <= len(tr1["hlg_edges"]) <= 15
    for e in tr1["hlg_edges"]:
        tau = e["rationale_tau"]
        assert tau.get("mechanism") and tau.get("preconditions") and tau.get("invalidation_trigger")
        if e["origin"] == "model_inferred":
            assert e["evidence_grade"] == "D-内部观点", "Inferred edge must NEVER masquerade as verified fact"
            assert "模型推断" in e["explanation_cn"]

    # Clean delete removes custom track & its exclusive HLG edges
    del_r = client.delete(f"/api/v4/tracks/{tid}")
    assert del_r.status_code == 200
    assert client.get(f"/api/v4/tracks/{tid}").status_code == 404


def test_v55_document_driven_auto_question_stage2_bundle_sse_and_deepen(client: TestClient):
    """v5.5: Document-only auto-question (with MOIC/DPI & self-report guardrails), Stage 2 bundle SSE stream, and iterative track deepening."""
    # 1. Pure document mode (empty name & question) with PR/MOIC risk doc
    doc_payload = {
        "mode": "document",
        "name": "",
        "question": "",
        "documents": [
            {
                "name": "某欧美VentureStudio路演纪要.md",
                "evidence_grade": "A-已核实事实",
                "text": (
                    "某 Venture Studio 路演材料宣称其组合平均 25 个月达 A 轮、标称账面 IRR 高达 53%，累计融资逾 3 亿美元。\n"
                    "尽调穿透其三本账后发现：名义注资 70 万欧元换取 33.33% 股权，其中 40 万欧元以共享服务费回流母体，仅 30 万欧元留存新公司；"
                    "且缺乏完整 vintage 扣费后实收现金审计披露，账面 MOIC 与现金回报存在剪刀差。\n"
                    "同时产业龙头 25% 持股与 3 年收购选择权令竞品顾虑数据泄露，导致新公司卡死在非关联第二客户扩张关口。"
                ),
            }
        ],
    }
    r1 = client.post("/api/v4/tracks/deep-research", json=doc_payload)
    assert r1.status_code == 200
    d1 = r1.json()
    tid1 = d1["track_id"]
    assert d1["name"] and d1["question"].endswith("？")
    tr1 = d1["research_trace"]
    assert tr1["evidence_breakdown"]["doc_stage2_count"] >= 3
    assert tr1["epistemic_audit"]["self_report_capped"] is True
    for e in tr1["hlg_edges"]:
        if e["origin"] == "doc_stage2":
            assert e["evidence_grade"] != "A-已核实事实", "Self-reported pitch doc must be capped at B-机构自报"
    # Verify persisted doc fulltext is accessible
    td1 = client.get(f"/api/v4/tracks/{tid1}").json()
    doc_rel = next((r for r in td1["relations_map"].values() if r.get("doc_id") and str(r["rel_id"]).startswith("DR-REL-")), None)
    assert doc_rel is not None
    ft = client.get(f"/api/v4/documents/{doc_rel['doc_id']}/fulltext")
    assert ft.status_code == 200 and "三本账" in ft.json()["text"]

    # 2. Stage 2 Studio bundle -> SSE streaming 5-step deep research synthesis
    presets = client.get("/api/v4/hlg/stage2/presets").json()
    s2_run = client.post("/api/v4/hlg/stage2/run", json={
        "schema_id": "v22_strategic",
        "documents": presets["sample_docs"][:1],
        "persist": False,
    }).json()
    sse_resp = client.post("/api/v4/tracks/deep-research/stream", json={
        "mode": "stage2_bundle",
        "stage2_result": s2_run,
    })
    assert sse_resp.status_code == 200
    events = []
    for line in sse_resp.text.splitlines():
        if line.startswith("data:"):
            import json as _json
            events.append(_json.loads(line[5:].strip()))
    done_steps = {ev["step"] for ev in events if ev.get("stage") == "step_done"}
    assert done_steps == {1, 2, 3, 4, 5}, f"Expected all 5 SSE steps done, got {done_steps}"
    done_ev = next((ev for ev in events if ev.get("stage") == "done"), None)
    assert done_ev is not None and done_ev["result"]["track_id"].startswith("custom-")
    tid2 = done_ev["result"]["track_id"]

    # 3. Continue Deepening (add doc + new stage + Round 2 trace)
    before_td = client.get(f"/api/v4/tracks/{tid2}").json()
    dp = client.post(f"/api/v4/tracks/{tid2}/deepen", json={
        "deepen_mode": "add_docs",
        "focus_hint": "企业级多模型路由对推理毛利的真实改善幅度",
        "documents": [
            {
                "name": "多模型路由实测补充纪要.md",
                "evidence_grade": "A-已核实事实",
                "text": "通过对 38 家 B2B 软件客户实测发现，引入轻量模型初筛 + 重模型精修的分级路由后，单任务推理成本下降 41%，且首次验收率维持在 86% 以上。",
            }
        ],
    })
    assert dp.status_code == 200
    dpd = dp.json()
    assert dpd["added_hlg_count"] >= 3
    after_td = client.get(f"/api/v4/tracks/{tid2}").json()
    assert len(after_td["stages"]) == len(before_td["stages"]) + 1
    assert len(after_td["topics"]) == len(before_td["topics"]) + 2
    assert len(after_td["conflicts"]) == len(before_td["conflicts"]) + 1
    assert len(after_td["research_traces"]) == 2
    assert after_td["research_traces"][1]["round"] == 2

    # Clean up both custom tracks
    assert client.delete(f"/api/v4/tracks/{tid1}").status_code == 200
    assert client.delete(f"/api/v4/tracks/{tid2}").status_code == 200


def test_v55_edge_cases_fk_delete_partial_llm_docx_upload_and_rerun_deepen(
    client: TestClient, tmp_path: pathlib.Path, monkeypatch
):
    """v5.5 hardening: empty-text doc rejection, partial LLM HLG/blueprint bounds, binary DOCX parse, rerun_reasoning deepen, FK-safe delete after approved edit, and auth-gated SSE."""
    import io
    from docx import Document as DocxDocument
    from backend.agents.deep_research_synthesizer import DeepResearchSynthesizerAgent
    from backend.db.repository import SrosRepository

    # 1. Whitespace-only document text must be rejected (HTTP 400)
    r_blank = client.post("/api/v4/tracks/deep-research", json={
        "mode": "document", "name": "", "question": "",
        "documents": [{"name": "blank.md", "text": "    \n  "}],
    })
    assert r_blank.status_code == 400

    # 2. Binary DOCX upload through Stage 2 parse-file & Intake extracts real paragraphs + table cells
    doc = DocxDocument()
    doc.add_paragraph("固态电池硫化物电解质中试良率当前仅 62%，空气水分敏感度导致产线封装成本高企。")
    tbl = doc.add_table(rows=1, cols=2)
    tbl.rows[0].cells[0].text = "关键指标"
    tbl.rows[0].cells[1].text = "界面阻抗 180 Ohm·cm2"
    buf = io.BytesIO()
    doc.save(buf)
    docx_bytes = buf.getvalue()

    up = client.post(
        "/api/v4/hlg/stage2/parse-file",
        files={"file": ("solid_state_pilot.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert up.status_code == 200
    upd = up.json()
    assert upd["doc_format"] == "docx"
    assert "硫化物电解质" in upd["text"] and "界面阻抗" in upd["text"]

    # 3. Partial LLM HLG replenishment & blueprint min/max [6, 8] topic bounds
    test_db = tmp_path / "partial_llm.db"
    shutil.copy2(DEFAULT_DB_PATH, test_db)
    repo = SrosRepository(test_db)
    agent = DeepResearchSynthesizerAgent(repo)
    fake_pool = [
        {
            "rel_id": f"DR-MOCK-{i}", "origin": "model_inferred",
            "relation_type": "Challenges" if i % 2 else "Validates",
            "evidence_grade": "D-内部观点", "source_cn": f"源{i}", "target_cn": f"目{i}",
            "explanation_cn": "【模型推断·待补一手数据】测试",
            "rationale_tau": {"mechanism": "m", "preconditions": "p", "invalidation_trigger": "i"},
        }
        for i in range(10)
    ]
    # 3A: Undersized LLM blueprint [1, 0, 1] -> padded cleanly to 6-8 topics, >=2/stage, >=1 L2
    small_bp = {
        "stages": [
            {"code": "01", "label": "S1", "question": "Q1？", "topics": [{"code": "1.1", "depth": 1, "title": "T1？"}]},
            {"code": "02", "label": "S2", "question": "Q2？", "topics": []},
            {"code": "03", "label": "S3", "question": "Q3？", "topics": [{"code": "3.1", "depth": 1, "title": "T3？"}]},
        ]
    }
    norm_small = agent._normalize_and_anchor_blueprint(
        blueprint=small_bp, name="固态电池", question="固态电池何时量产？",
        hlg_pool=fake_pool, has_docs=False, moic_dpi_flagged=False,
    )
    tot_small = sum(len(s["topics"]) for s in norm_small["stages"])
    assert 6 <= tot_small <= 8, f"Expected 6-8 topics, got {tot_small}"
    assert all(len(s["topics"]) >= 2 for s in norm_small["stages"])
    assert any(int(t.get("depth") or 1) >= 2 for s in norm_small["stages"] for t in s["topics"])

    # 3B: Oversized LLM blueprint [3, 3, 3] without L2 -> capped cleanly to <=8 with L2 preserved
    big_bp = {
        "stages": [
            {"code": f"0{si}", "label": f"S{si}", "question": f"Q{si}？", "topics": [
                {"code": f"{si}.{ti}", "depth": 1, "title": f"T{si}-{ti}？"} for ti in range(1, 4)
            ]}
            for si in range(1, 4)
        ]
    }
    norm_big = agent._normalize_and_anchor_blueprint(
        blueprint=big_bp, name="固态电池", question="固态电池何时量产？",
        hlg_pool=fake_pool, has_docs=False, moic_dpi_flagged=False,
    )
    tot_big = sum(len(s["topics"]) for s in norm_big["stages"])
    assert 6 <= tot_big <= 8, f"Expected <=8 topics, got {tot_big}"
    assert any(int(t.get("depth") or 1) >= 2 for s in norm_big["stages"] for t in s["topics"])

    # 3C: Partial LLM inferred HLG (returns 2 when 10 requested) -> topped up to 10 (or template max >=8)
    agent.llm.api_key = "mock-key"
    agent.llm._disable_live = False
    monkeypatch.setattr(agent.llm, "chat_json", lambda *a, **kw: {
        "edges": [
            {"source_cn": "固态电解质良率", "source_layer": "T1", "target_cn": "量产成本", "target_layer": "T2", "relation_type": "Challenges", "explanation_cn": "良率偏低推高成本"},
            {"source_cn": "干法电极工艺", "source_layer": "T1", "target_cn": "产线成本", "target_layer": "T2", "relation_type": "Validates", "explanation_cn": "干法工艺降能耗"},
        ]
    })
    inf_edges, inf_live = agent._synthesize_inferred_hlg_edges(
        name="固态电池", question="固态电池何时量产？",
        profile={"domain_id": "5", "t3_anchor": "物理", "t2_demand": "需求", "t2_supply": "供给", "t2_econ": "经济"},
        doc_edges=[], corpus_edges=[], count=9, moic_dpi_flagged=False,
    )
    assert inf_live is True
    assert len(inf_edges) == 9, f"Expected topped-up 9 inferred edges, got {len(inf_edges)}"
    assert all(e["evidence_grade"] == "D-内部观点" and "模型推断" in e["explanation_cn"] for e in inf_edges)

    # 4. Deepen validation (empty add_docs -> 400) + rerun_reasoning red-team deepen + FK-safe delete after approved manual edit
    nt = client.post("/api/v4/tracks/deep-research", json={
        "mode": "document", "documents": [{"name": upd["name"], "text": upd["text"], "evidence_grade": "B-机构自报"}],
    })
    assert nt.status_code == 200
    tid = nt.json()["track_id"]

    assert client.post(f"/api/v4/tracks/{tid}/deepen", json={"deepen_mode": "add_docs", "focus_hint": "", "documents": []}).status_code == 400

    rr = client.post(f"/api/v4/tracks/{tid}/deepen", json={"deepen_mode": "rerun_reasoning", "focus_hint": ""})
    assert rr.status_code == 200
    rrd = rr.json()
    assert "红军盲区重跑反证深化" in rrd["deepen_trace"]["title"]
    assert rrd["deepen_trace"]["epistemic_audit"]["inferred_explicitly_marked"] is True

    # Approve a manual edit on this custom track (inserts revision_history referencing change_proposals)
    td = client.get(f"/api/v4/tracks/{tid}").json()
    bid = td["topics"][0]["blocks"][0]["block_id"]
    prop = client.post("/api/v4/proposals/manual-edit", json={
        "track_id": tid, "target_type": "conclusion_block", "target_id": bid,
        "proposed_snapshot": {"headline": "修订验证结论", "summary": "验证 FK 安全删除"},
        "edit_reason": "测试 revision_history 外键级联清理",
    }).json()["proposal"]
    assert client.post(f"/api/v4/proposals/{prop['proposal_id']}/decision", json={"decision": "approve"}).status_code == 200

    # Deleting the custom track MUST succeed cleanly without SQLite IntegrityError
    assert client.delete(f"/api/v4/tracks/{tid}").status_code == 200
    assert client.get(f"/api/v4/tracks/{tid}").status_code == 404

    # 5. Auth-gated SSE streaming rejects unauthenticated and accepts X-SROS-Session header
    auth_db = tmp_path / "auth_sse.db"
    shutil.copy2(DEFAULT_DB_PATH, auth_db)
    monkeypatch.setenv("SROS_ACCESS_CODE", "sros-sse-secret")
    auth_app = create_app(db_path=auth_db, disable_live_llm=True)
    ac = TestClient(auth_app)
    assert ac.post("/api/v4/tracks/deep-research/stream", json={"mode": "question", "name": "无权", "question": "无权？"}).status_code == 401
    tok = ac.post("/api/v4/auth/unlock", json={"code": "sros-sse-secret"}).json()["session_token"]
    ac.cookies.clear()
    ok_sse = ac.post(
        "/api/v4/tracks/deep-research/stream",
        headers={"X-SROS-Session": tok},
        json={"mode": "question", "name": "鉴权流式测试", "question": "鉴权流式是否正常？"},
    )
    assert ok_sse.status_code == 200 and '"stage": "done"' in ok_sse.text


def test_v57_full_997_corpus_primary_bilingual_hlg_extraction(client: TestClient):
    # 1. Verify full 997-doc backend HLG database is merged (1,032+ docs, 17,833+ relations)
    corpus = client.get("/api/v4/corpus/full").json()
    assert corpus["stats"]["doc_count"] >= 1000
    assert corpus["stats"]["relation_count"] >= 17000

    # 2. Pure Chinese question in default corpus_997_primary mode must extract >= 8 real cross-org corpus edges
    r1 = client.post("/api/v4/tracks/deep-research", json={
        "mode": "question",
        "name": "多步智能体商业毛利",
        "question": "多步 AI 智能体在企业工作流落地时，何时能克服复利误差并算平净毛利与 ROI？",
        "hlg_source_mode": "corpus_997_primary",
    })
    assert r1.status_code == 200
    d1 = r1.json()
    tid1 = d1["track_id"]
    td1 = client.get(f"/api/v4/tracks/{tid1}").json()
    rt1 = td1["research_traces"][0]
    s2m1 = next(s["metrics"] for s in rt1["steps"] if s["key"] == "hlg_extract_recall")
    assert s2m1["hlg_source_mode"] == "corpus_997_primary"
    assert s2m1["backend_db_docs"] >= 1000
    assert s2m1["backend_db_relations"] >= 17000
    assert s2m1["corpus_recall_count"] >= 8
    assert s2m1["doc_stage2_count"] == 0
    corpus_edges_1 = [e for e in rt1["hlg_edges"] if e.get("origin") == "corpus_recall"]
    assert any(e.get("relation_type") in ("Challenges", "Shifts-Constraint") for e in corpus_edges_1)
    assert client.delete(f"/api/v4/tracks/{tid1}").status_code == 200

    # 3. Uploading a doc with corpus_997_only uses doc purely as query probe (0 doc edges, >=8 997-corpus edges)
    r2 = client.post("/api/v4/tracks/deep-research", json={
        "mode": "document",
        "hlg_source_mode": "corpus_997_only",
        "documents": [{
            "name": "Venture_Studio_商业模式探针.md",
            "text": "探讨 Venture Studio 拿 30% 初始股权 vs 传统 VC 基金在长期现金回报 DPI、孵化成功率与资本效率上的本质差异。",
            "evidence_grade": "B-机构自报",
        }],
    })
    assert r2.status_code == 200
    d2 = r2.json()
    tid2 = d2["track_id"]
    td2 = client.get(f"/api/v4/tracks/{tid2}").json()
    rt2 = td2["research_traces"][0]
    s2m2 = next(s["metrics"] for s in rt2["steps"] if s["key"] == "hlg_extract_recall")
    assert s2m2["hlg_source_mode"] == "corpus_997_only"
    assert s2m2["doc_stage2_count"] == 0
    assert s2m2["corpus_recall_count"] >= 8
    assert client.delete(f"/api/v4/tracks/{tid2}").status_code == 200




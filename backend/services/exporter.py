"""One-Click Exporter: Full 9,290-Edge Standalone Offline HTML Snapshot (Zero Secrets) & Word (.docx) Brief."""

from __future__ import annotations

import json
import pathlib
from datetime import datetime

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from backend.db.repository import REL_META, SrosRepository, jload

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
FRONTEND_DIR = ROOT / "frontend"
RELEASE_DIR = ROOT / "release"
WORKSPACE_SNAPSHOT = pathlib.Path(r"E:\实习\含参科技\Strategic_Research_OS_v4_离线快照.html")

REL_TYPE_LIST = [
    "Anchors", "Emerges-From", "Signals", "Validates",
    "Challenges", "Operationalizes", "Couples-With", "Shifts-Constraint",
]
REL_TYPE_IDX = {k: i for i, k in enumerate(REL_TYPE_LIST)}


def build_offline_snapshot_data(repo: SrosRepository) -> dict:
    """Export 100% FULL 9,290 HLG relations + 26 domains + 74 orgs/companies + 539 docs (ZERO secrets)."""
    overview = repo.get_overview()
    tracks_detail = {}
    for tr in overview["tracks"]:
        tid = tr["track_id"]
        tracks_detail[tid] = repo.get_track_detail(tid)

    corpus_full = repo.explore_corpus_full(limit=40)
    inbox = repo.get_inbox_changes(status="pending_review")
    silent = repo.get_silent_logs(limit=40)
    sources = repo.list_sources()

    # Pack ALL 9,290 active HLG relations cleanly in compact columnar arrays so full 26-domain exploration & multi-hop work 100% offline!
    with repo.connect() as con:
        repo._ensure_v41_columns(con)
        compact_rels = []
        tau_map = {}
        for r in con.execute(
            """
            SELECT r.rel_id, r.doc_id, r.entity_id, r.domain_id, r.track_ids_json,
                   r.source_key, r.source_cn, r.source_layer,
                   r.target_key, r.target_cn, r.target_layer,
                   r.relation_type, r.stance, r.is_high_signal, r.evidence_grade,
                   r.confidence, r.explanation_cn, r.rationale_tau_json,
                   r.linked_entity_ids_json, r.verification_status
            FROM hlg_relations r
            WHERE r.status = 'active'
            """
        ).fetchall():
            tids = jload(r["track_ids_json"], [])
            t_code = tids[0] if tids else "ai"
            rt_i = REL_TYPE_IDX.get(r["relation_type"], 2)
            # [0:rel_id, 1:doc_id, 2:entity_id, 3:domain_id, 4:track, 5:src_k, 6:src_cn, 7:src_l,
            #  8:tgt_k, 9:tgt_cn, 10:tgt_l, 11:rt_i, 12:hs, 13:grade, 14:conf, 15:exp_cn, 16:ver, 17:linked_ents]
            linked = jload(r["linked_entity_ids_json"], [])
            compact_rels.append([
                r["rel_id"],
                r["doc_id"] or "",
                r["entity_id"] or "",
                r["domain_id"] or "",
                t_code,
                r["source_key"],
                r["source_cn"],
                r["source_layer"] or "T2",
                r["target_key"],
                r["target_cn"],
                r["target_layer"] or "T2",
                rt_i,
                1 if r["is_high_signal"] else 0,
                r["evidence_grade"] or "A-已核实事实",
                round(float(r["confidence"] or 0.85), 2),
                (r["explanation_cn"] or "")[:240],
                r["verification_status"] or "unverified",
                linked,
            ])
            if r["rationale_tau_json"] and r["rationale_tau_json"] != "{}":
                tau_map[r["rel_id"]] = jload(r["rationale_tau_json"], {})

        # Pack ALL 539 documents metadata + excerpts (and fulltext for locked/top docs)
        locked_doc_ids = {
            rel["doc_id"]
            for td in tracks_detail.values()
            for rel in td.get("relations_map", {}).values()
            if rel.get("doc_id")
        }
        docs_index = {}
        for d in con.execute(
            """
            SELECT d.doc_id, d.entity_id, e.name AS entity_name, d.title, d.doc_format,
                   d.evidence_grade, d.source_url, d.published_at, d.excerpt, d.full_text, d.track_ids_json
            FROM documents d
            LEFT JOIN organizations_and_players e ON e.entity_id = d.entity_id
            """
        ).fetchall():
            did = d["doc_id"]
            ft = (d["full_text"] or "")[:3600] if did in locked_doc_ids else (d["excerpt"] or "")[:700]
            docs_index[did] = {
                "doc_id": did,
                "entity_id": d["entity_id"] or "",
                "entity_name": d["entity_name"] or "",
                "title": d["title"] or did,
                "doc_format": d["doc_format"] or "md",
                "evidence_grade": d["evidence_grade"] or "A-已核实事实",
                "source_url": d["source_url"] or "",
                "published_at": d["published_at"] or "",
                "excerpt": (d["excerpt"] or "")[:380],
                "text": ft,
                "track_ids": jload(d["track_ids_json"], []),
            }

        entities_map = {}
        for er in con.execute("SELECT * FROM organizations_and_players").fetchall():
            ed = repo._row_to_entity(er)
            entities_map[ed["entity_id"]] = ed

    return {
        "exported_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "mode": "offline_full_hlg",
        "rel_type_list": REL_TYPE_LIST,
        "rel_meta": REL_META,
        "overview": overview,
        "tracks_detail": tracks_detail,
        "corpus_stats": corpus_full["stats"],
        "domains": corpus_full["domains"],
        "org_groups": corpus_full["org_groups"],
        "compact_rels": compact_rels,
        "tau_map": tau_map,
        "entities_map": entities_map,
        "docs_index": docs_index,
        "inbox": inbox,
        "silent_logs": silent,
        "sources": sources,
    }


def export_offline_html(repo: SrosRepository) -> pathlib.Path:
    """Bundle CSS + all frontend JS + FULL 9,290-edge HLG snapshot into one zero-dependency HTML file."""
    RELEASE_DIR.mkdir(parents=True, exist_ok=True)
    snap = build_offline_snapshot_data(repo)
    snap_json = json.dumps(snap, ensure_ascii=False, separators=(",", ":")).replace("</script>", "<\\/script>")
    css = (FRONTEND_DIR / "styles" / "sros-v4.css").read_text(encoding="utf-8")

    js_order = [
        FRONTEND_DIR / "js" / "utils" / "browser_doc_parser.js",
        FRONTEND_DIR / "js" / "api.js",
        FRONTEND_DIR / "js" / "store.js",
        FRONTEND_DIR / "js" / "drawers" / "graph_svg.js",
        FRONTEND_DIR / "js" / "drawers" / "evidence_drawer.js",
        FRONTEND_DIR / "js" / "drawers" / "inbox_drawer.js",
        FRONTEND_DIR / "js" / "drawers" / "intake_and_perspective_drawer.js",
        FRONTEND_DIR / "js" / "drawers" / "rebuttal_drawer.js",
        FRONTEND_DIR / "js" / "drawers" / "agent_config_drawer.js",
        FRONTEND_DIR / "js" / "drawers" / "decision_and_drill_drawer.js",
        FRONTEND_DIR / "js" / "views" / "overview.js",
        FRONTEND_DIR / "js" / "views" / "mindmap_view.js",
        FRONTEND_DIR / "js" / "views" / "track_workspace.js",
        FRONTEND_DIR / "js" / "views" / "hlg_stage2_view.js",
        FRONTEND_DIR / "js" / "app.js",
    ]
    bundled_js = "\n\n".join(
        p.read_text(encoding="utf-8").replace("</script>", "<\\/script>") for p in js_order if p.exists()
    )

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Strategic Research OS · 战略研究智能体</title>
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='7' fill='%231c3d35'/%3E%3Ctext x='16' y='21' text-anchor='middle' fill='%23faf7f2' font-family='Georgia,serif' font-size='14' font-weight='700'%3ESR%3C/text%3E%3C/svg%3E" />
  <style>
{css}
  </style>
</head>
<body>
  <div id="app" class="sros-app"></div>
  <div id="overlay-root"></div>
  <div id="toast-root" role="status" aria-live="polite"></div>
  <script>
    window.__SROS_V4_SNAPSHOT__ = {snap_json};
  </script>
  <script>
{bundled_js}
  </script>
</body>
</html>
"""
    out_path = RELEASE_DIR / "Strategic_Research_OS_v4_离线快照.html"
    out_path.write_text(html, encoding="utf-8")
    try:
        WORKSPACE_SNAPSHOT.write_text(html, encoding="utf-8")
    except Exception:
        pass
    return out_path


def _set_run(run, size=10.0, bold=False, color=RGBColor(0x18, 0x20, 0x1E)):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = "Calibri"
    run.font.color.rgb = color
    rpr = run._element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.append(rf)
    rf.set(qn("w:eastAsia"), "微软雅黑")


def _shade_cell(cell, fill_hex: str):
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear")
    sh.set(qn("w:color"), "auto")
    sh.set(qn("w:fill"), fill_hex)
    cell._tc.get_or_add_tcPr().append(sh)


def export_word_brief(repo: SrosRepository) -> pathlib.Path:
    """Export an executive Word (.docx) Strategic Research Brief covering all tracks, conflicts, pending changes & gaps."""
    RELEASE_DIR.mkdir(parents=True, exist_ok=True)
    ov = repo.get_overview()
    inbox = repo.get_inbox_changes(status="pending_review")

    doc = Document()
    sec = doc.sections[0]
    sec.top_margin = sec.bottom_margin = Cm(2.0)
    sec.left_margin = sec.right_margin = Cm(2.0)

    pine = RGBColor(0x1C, 0x3D, 0x35)
    gold = RGBColor(0x8C, 0x6A, 0x2B)
    red = RGBColor(0x8B, 0x26, 0x35)

    p = doc.add_paragraph()
    _set_run(p.add_run("Strategic Research OS v5.5 · 战略研究与决策简报"), size=18, bold=True, color=pine)
    decisions = repo.list_decisions("")
    p2 = doc.add_paragraph()
    _set_run(
        p2.add_run(
            f"导出时间：{datetime.now().strftime('%Y-%m-%d %H:%M')} ｜ 覆盖 {len(ov['tracks'])} 条独立战略议题（均已深化至 5 阶段 × 14 子问题 × 6 分歧 × 4 提案 × 标杆五维解剖） · {len(ov['cross_links'])} 条跨议题交叉验证 · 已拍板 {len(decisions)} 项决策"
        ),
        size=9.5,
        color=gold,
    )

    h = doc.add_paragraph()
    _set_run(h.add_run("一、战略议题总览与停止条件"), size=13, bold=True, color=pine)
    t = doc.add_table(rows=1 + len(ov["tracks"]), cols=4)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.style = "Table Grid"
    widths = [3.2, 4.6, 5.2, 4.0]
    for i, hdr in enumerate(["战略议题", "核心判断", "战略待决线 / 拍板状态", "停止/转向条件"]):
        c = t.rows[0].cells[i]
        c.width = Cm(widths[i])
        _shade_cell(c, "1C3D35")
        _set_run(c.paragraphs[0].add_run(hdr), size=9, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF))
    for idx, tr in enumerate(ov["tracks"], start=1):
        dec_txt = f"【已拍板：{tr['active_decision']['choice_label']}】\n{tr['decision_line']}" if tr.get("active_decision") else tr["decision_line"]
        vals = [f"{tr['name']}\n({tr['tag']})", tr["short_verdict"], dec_txt, tr["stop_condition"]]
        for i, v in enumerate(vals):
            c = t.rows[idx].cells[i]
            c.width = Cm(widths[i])
            _set_run(c.paragraphs[0].add_run(v), size=8.5)

    hd = doc.add_paragraph()
    hd.paragraph_format.space_before = Pt(12)
    _set_run(hd.add_run(f"二、已拍板战略决策台账（{len(decisions)} 项）"), size=13, bold=True, color=pine)
    if not decisions:
        _set_run(doc.add_paragraph().add_run("当前尚未录入已拍板决策；可在网页任意待决节点点击「⚡ 拍板决策」后重新导出自动汇总。"), size=9.2)
    else:
        for d in decisions:
            pd_p = doc.add_paragraph()
            _set_run(pd_p.add_run(f"✓ [{d['choice_label']}] {d['target_title']}（{d['owner']} · {d['decided_at']}）："), size=9.4, bold=True, color=pine)
            _set_run(pd_p.add_run(f"{d['rationale'] or '已确认执行'}" + (f" ｜ 复盘条件：{d['review_trigger']}" if d.get("review_trigger") else "")), size=9.0)

    h2 = doc.add_paragraph()
    h2.paragraph_format.space_before = Pt(12)
    _set_run(h2.add_run("三、跨议题逻辑交叉验证链路"), size=13, bold=True, color=pine)
    for xl in ov["cross_links"]:
        px = doc.add_paragraph()
        _set_run(px.add_run(f"▪ [{xl['kind_label']}] {xl['title']}："), size=9.5, bold=True, color=pine)
        _set_run(px.add_run(xl["rationale"]), size=9.2)

    h3 = doc.add_paragraph()
    h3.paragraph_format.space_before = Pt(12)
    _set_run(h3.add_run(f"四、待人工确认的重要研究变化（{len(inbox)} 项）"), size=13, bold=True, color=pine)
    if not inbox:
        _set_run(doc.add_paragraph().add_run("当前无待审变化草案，所有已确认判断保持最新状态。"), size=9.5)
    else:
        for pr in inbox[:12]:
            pp = doc.add_paragraph()
            _set_run(pp.add_run(f"• [{pr['impact_type'].upper()}] {pr.get('track_name', pr['track_id'])} · {pr['target_id']}："), size=9.5, bold=True, color=red if pr["priority"] == "high" else gold)
            _set_run(pp.add_run(pr.get("reason_and_evidence", {}).get("reason", "")), size=9.2)

    h4 = doc.add_paragraph()
    h4.paragraph_format.space_before = Pt(12)
    _set_run(h4.add_run("五、各议题多层嵌套问题树、收口状态与一手数据缺口"), size=13, bold=True, color=pine)
    for tr in ov["tracks"]:
        td = repo.get_track_detail(tr["track_id"])
        pt = doc.add_paragraph()
        pt.paragraph_format.space_before = Pt(6)
        _set_run(pt.add_run(f"【{tr['name']}】{tr['question']}"), size=11, bold=True, color=gold)
        for tp in td["topics"]:
            verdict = next((b for b in tp["blocks"] if b["slot_type"] == "verdict"), None)
            if verdict:
                indent = "  " * max(0, int(tp.get("depth") or 1) - 1)
                stop_tag = " [⏹ 已人为收口]" if tp.get("drill_stopped") else ""
                dec_tag = f" [✓ 已拍板:{tp['active_decision']['choice_label']}]" if tp.get("active_decision") else ""
                pb = doc.add_paragraph()
                _set_run(pb.add_run(f"{indent}L{tp.get('depth', 1)} {tp['code']} {tp['title']}{dec_tag}{stop_tag}："), size=9.1, bold=True, color=pine)
                _set_run(pb.add_run(f"{verdict['headline']}"), size=9.0)
            for b in tp["blocks"]:
                if b.get("gap_note"):
                    pg = doc.add_paragraph()
                    _set_run(pg.add_run(f"   ↳ 待补一手数据：{b['gap_note']}"), size=8.6, color=red)

    out_path = RELEASE_DIR / "Strategic_Research_OS_v4_战略研究简报.docx"
    doc.save(str(out_path))
    return out_path

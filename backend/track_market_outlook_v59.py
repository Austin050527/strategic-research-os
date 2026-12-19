"""SR-OS v5.9 — 新增第 4 条核心议题「市场对 2026 的总结与 2027 的预测」(track_id = outlook)。

数据来源：backend/track_market_outlook_v59_data.json（由 outputs/2026-12-18-sros-market-outlook/build_spec.py 生成，
内容为机构原文采集 + 交叉核对 + 人工合成的议题结构）。

设计约束：
  1. 幂等：可重复执行。每次先清除本议题自有的结构与证据（MO- 前缀），再按数据文件重写；
  2. 不碰其它议题：只删除 track_id='outlook' 的结构行，以及 MO- 前缀的文献 / 证据边 / 节点 / 机构；
  3. 保留人工治理痕迹：decisions、change_proposals、revision_history、rebuttal_threads 不删除；
  4. 证据纪律：机构预测一律 B-机构自报；只有带一手来源的事实才是 A-已核实事实（由生成脚本保证，此处再做一次校验）。

用法：
    python -m backend.track_market_outlook_v59            # 写入默认库 backend/db/sros_v4.db
    python -m backend.track_market_outlook_v59 --db PATH  # 写入指定库
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sqlite3
from typing import Any

TRACK_ID = "outlook"
PREFIX = "MO-"
HERE = pathlib.Path(__file__).resolve().parent
DATA_FILE = HERE / "track_market_outlook_v59_data.json"
DEFAULT_DB = HERE / "db" / "sros_v4.db"

ALLOWED_REL_TYPES = {
    "Anchors", "Emerges-From", "Signals", "Validates",
    "Challenges", "Operationalizes", "Couples-With", "Shifts-Constraint",
}
ALLOWED_GRADES = {"A-已核实事实", "B-机构自报", "C-第三方估算"}
ALLOWED_SLOTS = {"verdict", "mechanism", "counter", "boundary"}


def _j(v: Any) -> str:
    return json.dumps(v if v is not None else [], ensure_ascii=False)


def _validate(spec: dict[str, Any]) -> None:
    rel_ids = {r["rel_id"] for r in spec["relations"]}
    doc_ids = {d["doc_id"] for d in spec["documents"]}
    errors: list[str] = []
    for r in spec["relations"]:
        if not r["rel_id"].startswith(PREFIX):
            errors.append(f"relation id without prefix: {r['rel_id']}")
        if r["relation_type"] not in ALLOWED_REL_TYPES:
            errors.append(f"{r['rel_id']}: illegal relation_type {r['relation_type']}")
        if r["evidence_grade"] not in ALLOWED_GRADES:
            errors.append(f"{r['rel_id']}: illegal grade {r['evidence_grade']}")
        if r.get("doc_id") and r["doc_id"] not in doc_ids:
            errors.append(f"{r['rel_id']}: unknown doc {r['doc_id']}")
        if not (r.get("quote_snippet") or "").strip():
            errors.append(f"{r['rel_id']}: empty quote_snippet")
    for d in spec["documents"]:
        if not d["doc_id"].startswith(PREFIX):
            errors.append(f"document id without prefix: {d['doc_id']}")

    def _check_refs(owner: str, ids: list[str]) -> None:
        for x in ids or []:
            if x not in rel_ids:
                errors.append(f"{owner}: dangling rel id {x}")

    topic_ids = {t["topic_id"] for t in spec["topics"]}
    stage_ids = {s["stage_id"] for s in spec["stages"]}
    for s in spec["stages"]:
        _check_refs(s["stage_id"], s.get("theory_rel_ids"))
    for t in spec["topics"]:
        if t["stage_id"] not in stage_ids:
            errors.append(f"{t['topic_id']}: unknown stage {t['stage_id']}")
        if t.get("parent_topic_id") and t["parent_topic_id"] not in topic_ids:
            errors.append(f"{t['topic_id']}: unknown parent {t['parent_topic_id']}")
        for b in t.get("blocks", []):
            if b["slot_type"] not in ALLOWED_SLOTS:
                errors.append(f"{t['topic_id']}: illegal slot {b['slot_type']}")
            _check_refs(f"{t['topic_id']}:{b['slot_type']}", b.get("source_rel_ids"))
            _check_refs(f"{t['topic_id']}:{b['slot_type']}", b.get("support_rel_ids"))
            _check_refs(f"{t['topic_id']}:{b['slot_type']}", b.get("challenge_rel_ids"))
        for h in t.get("hypotheses", []):
            _check_refs(f"{t['topic_id']}:{h['side']}", h.get("source_rel_ids"))
    for c in spec["conflicts"]:
        _check_refs(c["conflict_id"], c.get("linked_rel_ids"))
        _check_refs(c["conflict_id"] + ":A", c["camp_a"].get("rel_ids"))
        _check_refs(c["conflict_id"] + ":B", c["camp_b"].get("rel_ids"))
        for tid in c.get("topic_ids", []):
            if tid not in topic_ids:
                errors.append(f"{c['conflict_id']}: unknown topic {tid}")
    for sc in spec["scenarios"]:
        _check_refs(sc["item_id"], sc.get("linked_rel_ids"))
    if errors:
        raise ValueError("spec validation failed:\n  " + "\n  ".join(errors[:60]))


def _purge(con: sqlite3.Connection) -> None:
    topic_ids = [r[0] for r in con.execute("SELECT topic_id FROM topics WHERE track_id = ?", (TRACK_ID,))]
    if topic_ids:
        qs = ",".join("?" * len(topic_ids))
        con.execute(f"DELETE FROM conclusion_blocks WHERE topic_id IN ({qs})", topic_ids)
        con.execute(f"DELETE FROM hypotheses WHERE topic_id IN ({qs})", topic_ids)
    con.execute("DELETE FROM topics WHERE track_id = ?", (TRACK_ID,))
    con.execute("DELETE FROM stages WHERE track_id = ?", (TRACK_ID,))
    con.execute("DELETE FROM conflicts WHERE track_id = ?", (TRACK_ID,))
    con.execute("DELETE FROM scenarios_and_proposals WHERE track_id = ?", (TRACK_ID,))
    con.execute("DELETE FROM cross_links WHERE link_id LIKE 'xl-mo-%'")
    con.execute("DELETE FROM hlg_relations WHERE rel_id LIKE 'MO-%'")
    con.execute("DELETE FROM hlg_nodes WHERE node_id LIKE 'N-MO-%'")
    con.execute("DELETE FROM documents_fts WHERE doc_id LIKE 'MO-%'")
    con.execute("DELETE FROM documents WHERE doc_id LIKE 'MO-%'")
    con.execute("DELETE FROM organizations_and_players WHERE entity_id LIKE 'MO-%'")
    con.execute("DELETE FROM tracks WHERE track_id = ?", (TRACK_ID,))


def apply_market_outlook_v59(con: sqlite3.Connection, spec: dict[str, Any] | None = None) -> dict[str, int]:
    if spec is None:
        spec = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    _validate(spec)
    con.execute("PRAGMA foreign_keys = OFF")
    _purge(con)

    tr = spec["track"]
    max_sort = con.execute("SELECT COALESCE(MAX(sort_order), 0) FROM tracks WHERE track_id != ?", (TRACK_ID,)).fetchone()[0]
    con.execute(
        """INSERT INTO tracks (track_id, name, tag, question, short_verdict, status, decision_line,
                               stop_condition, review_trigger, sort_order, is_active)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
        (TRACK_ID, tr["name"], tr["tag"], tr["question"], tr["short_verdict"], tr.get("status", "contested"),
         tr["decision_line"], tr["stop_condition"], tr["review_trigger"], max(max_sort, 3) + 1),
    )

    for i, s in enumerate(spec["stages"], start=1):
        con.execute(
            """INSERT INTO stages (stage_id, track_id, code, label, question, short_verdict, theory_name,
                                   split_rationale, theory_rel_ids_json, status, sort_order)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (s["stage_id"], TRACK_ID, s["code"], s["label"], s["question"], s["short_verdict"], s["theory_name"],
             s["split_rationale"], _j(s.get("theory_rel_ids")), s.get("status", "contested"), i),
        )

    for t in spec["topics"]:
        con.execute(
            """INSERT INTO topics (topic_id, track_id, stage_id, parent_topic_id, depth, drill_stopped, stop_reason,
                                   code, title, short_verdict, split_dimension, status, sort_order)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (t["topic_id"], TRACK_ID, t["stage_id"], t.get("parent_topic_id"), int(t.get("depth", 1)),
             1 if t.get("drill_stopped") else 0, t.get("stop_reason", ""), t["code"], t["title"],
             t.get("short_verdict", ""), t.get("split_dimension", ""), t.get("status", "contested"),
             int(t.get("sort_order", 99))),
        )
        for b in t.get("blocks", []):
            con.execute(
                """INSERT INTO conclusion_blocks (block_id, topic_id, slot_type, slot_label, version_no, status,
                                                  headline, summary, gap_note, source_rel_ids_json,
                                                  support_rel_ids_json, challenge_rel_ids_json, updated_by)
                   VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (f"{t['topic_id']}:{b['slot_type']}", t["topic_id"], b["slot_type"], b["slot_label"],
                 b.get("status", t.get("status", "contested")), b["headline"], b["summary"], b.get("gap_note", ""),
                 _j(b.get("source_rel_ids")), _j(b.get("support_rel_ids")), _j(b.get("challenge_rel_ids")),
                 "SR-OS v5.9 市场展望议题"),
            )
        for h in t.get("hypotheses", []):
            con.execute(
                """INSERT INTO hypotheses (hyp_id, topic_id, side, code, version_no, title, premise, plan,
                                           source_rel_ids_json, updated_by)
                   VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, ?)""",
                (f"{t['topic_id']}:{h['side']}", t["topic_id"], h["side"], h["code"], h["title"], h["premise"],
                 h["plan"], _j(h.get("source_rel_ids")), "SR-OS v5.9 市场展望议题"),
            )

    for c in spec["conflicts"]:
        con.execute(
            """INSERT INTO conflicts (conflict_id, track_id, topic_ids_json, title, camp_a_json, camp_b_json,
                                      root_cause, verification_action, linked_rel_ids_json, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (c["conflict_id"], TRACK_ID, _j(c["topic_ids"]), c["title"],
             json.dumps(c["camp_a"], ensure_ascii=False), json.dumps(c["camp_b"], ensure_ascii=False),
             c["root_cause"], c["verification_action"], _j(c.get("linked_rel_ids")), c.get("status", "contested")),
        )

    for sc in spec["scenarios"]:
        con.execute(
            """INSERT INTO scenarios_and_proposals (item_id, track_id, kind, title, payload_json, linked_rel_ids_json)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (sc["item_id"], TRACK_ID, sc["kind"], sc["title"], json.dumps(sc["payload"], ensure_ascii=False),
             _j(sc.get("linked_rel_ids"))),
        )

    for o in spec["organizations"]:
        con.execute(
            """INSERT INTO organizations_and_players (entity_id, name, en_name, entity_type, region, tier, org_group,
                                                      org_group_label, profile_fact, tech_scenario, pricing_ledger,
                                                      gene_diff, enriched_json, linked_rel_ids_json, doc_count,
                                                      relation_count)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (o["entity_id"], o["name"], o.get("en_name", ""), o.get("entity_type", "company"), o.get("region", ""),
             o.get("tier", ""), "outlook_institution", "2027 展望机构样本库", o.get("profile_fact", ""),
             o.get("tech_scenario", ""), o.get("pricing_ledger", ""), o.get("gene_diff", ""),
             json.dumps(o.get("enriched", {}), ensure_ascii=False), _j(o.get("linked_rel_ids")),
             int(o.get("doc_count", 0)), int(o.get("relation_count", 0))),
        )

    for d in spec["documents"]:
        full_text = d.get("full_text") or d.get("excerpt") or d["title"]
        content_hash = hashlib.sha256(full_text.encode("utf-8")).hexdigest()[:16]
        con.execute(
            """INSERT INTO documents (doc_id, entity_id, track_ids_json, title, source_url, storage_path, doc_format,
                                      content_hash, full_text, excerpt, evidence_grade, published_at, embedding_json)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '[]')""",
            (d["doc_id"], d.get("entity_id"), _j([TRACK_ID]), d["title"], d.get("source_url", ""),
             d.get("storage_path", ""), d.get("doc_format", "html"), content_hash, full_text, d.get("excerpt", ""),
             d.get("evidence_grade", "B-机构自报"), d.get("published_at", "")),
        )
        con.execute(
            "INSERT INTO documents_fts (doc_id, title, excerpt, full_text) VALUES (?, ?, ?, ?)",
            (d["doc_id"], d["title"], d.get("excerpt", ""), full_text),
        )

    node_degree: dict[str, int] = {}
    node_meta: dict[str, tuple[str, str]] = {}
    for r in spec["relations"]:
        con.execute(
            """INSERT INTO hlg_relations (rel_id, doc_id, entity_id, domain_id, track_ids_json, source_key, source_cn,
                                          source_layer, target_key, target_cn, target_layer, relation_type, stance,
                                          is_high_signal, evidence_grade, confidence, explanation_cn, quote_snippet,
                                          rationale_tau_json, linked_entity_ids_json, status, verification_status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?)""",
            (r["rel_id"], r.get("doc_id"), r.get("entity_id"), str(r.get("domain_id", "2")), _j([TRACK_ID]),
             r["source_key"], r["source_cn"], r["source_layer"], r["target_key"], r["target_cn"], r["target_layer"],
             r["relation_type"], r.get("stance", "neutral"), 1 if r.get("is_high_signal") else 0,
             r["evidence_grade"], float(r.get("confidence", 0.8)), r["explanation_cn"], r["quote_snippet"],
             json.dumps(r.get("rationale_tau") or {}, ensure_ascii=False), _j(r.get("linked_entity_ids")),
             r.get("verification_status", "unverified")),
        )
        for k, cn, layer in ((r["source_key"], r["source_cn"], r["source_layer"]),
                             (r["target_key"], r["target_cn"], r["target_layer"])):
            node_degree[k] = node_degree.get(k, 0) + 1
            node_meta[k] = (cn, layer)

    for i, (k, deg) in enumerate(sorted(node_degree.items()), start=1):
        cn, layer = node_meta[k]
        exists = con.execute("SELECT 1 FROM hlg_nodes WHERE canonical_key = ?", (k,)).fetchone()
        if exists:
            continue
        con.execute(
            """INSERT INTO hlg_nodes (node_id, canonical_key, layer, label_cn, label_en, domain_ids_json,
                                      track_ids_json, degree, embedding_json)
               VALUES (?, ?, ?, ?, '', '[]', ?, ?, '[]')""",
            (f"N-MO-{i:05d}", k, layer, cn, _j([TRACK_ID]), deg),
        )

    for xl in spec.get("cross_links", []):
        con.execute(
            """INSERT INTO cross_links (link_id, kind, kind_label, from_track, from_stage, from_topic, to_track,
                                        to_stage, to_topic, title, rationale, bridge_rel_ids_json)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (xl["link_id"], xl["kind"], xl["kind_label"], xl["from_track"], xl["from_stage"], xl["from_topic"],
             xl["to_track"], xl["to_stage"], xl["to_topic"], xl["title"], xl["rationale"],
             _j(xl.get("bridge_rel_ids"))),
        )

    return {
        "stages": len(spec["stages"]),
        "topics": len(spec["topics"]),
        "blocks": sum(len(t.get("blocks", [])) for t in spec["topics"]),
        "hypotheses": sum(len(t.get("hypotheses", [])) for t in spec["topics"]),
        "conflicts": len(spec["conflicts"]),
        "scenarios": len(spec["scenarios"]),
        "documents": len(spec["documents"]),
        "relations": len(spec["relations"]),
        "organizations": len(spec["organizations"]),
        "cross_links": len(spec.get("cross_links", [])),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(DEFAULT_DB))
    args = ap.parse_args()
    con = sqlite3.connect(args.db)
    try:
        with con:
            stats = apply_market_outlook_v59(con)
        print(json.dumps(stats, ensure_ascii=False))
    finally:
        con.close()


if __name__ == "__main__":
    main()

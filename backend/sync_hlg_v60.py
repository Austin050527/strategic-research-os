"""SR-OS v6.0 — Deep Sync of Expanded HLG Intelligence Database (1,676 docs / 25,820 evidences / 199 sources).

Design guarantees:
  1. Zero duplication of base_997 (already in sros_v4.db): ingests only net-new expansion batches
     (exp_2026_12_17_numbered, exp_2026_12_16_b2, exp_2026_12_16_b1, srw04_vs) AND deduplicates by
     SHA256 / normalized title / relation signature.
  2. Real full_text from prepared_snippets/*.txt + FTS5 documents_fts rebuild so "看原文" & full-text
     search work across all newly ingested documents.
  3. Exact numeric SR-OS domain_id ('1'..'16') resolved from each evidence's T3 cluster or document
     anchor so the 21-domain heatmap reflects all new edges.
  4. Proper org_group_label (including newly added G/S/P groups), track_ids_json routing (srw04_vs ->
     ['studio']), evidence_grade discipline, and structured Rationale-τ on high-signal edges.
  5. Enriches Venture Studio topics with verified high-signal SRW04_VS edges (closing the v5.8 gap).
  6. 100% idempotent: re-running cleanly refreshes H60-* records without touching existing tracks,
     decisions, change_proposals, revision_history, MO-*, AI4M-*, V22-*, or A997-* rows.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import shutil
import sqlite3
import sys
from datetime import datetime
from typing import Any

SRC_HLG_DIR = pathlib.Path(r"E:\实习\含参科技\HLG_战略信号情报产品")
SRC_HLG_DB = SRC_HLG_DIR / "data" / "hlg_intelligence.db"
SRC_SNIPPETS_DIR = SRC_HLG_DIR / "data" / "prepared_snippets"
SRC_SOURCES_199 = SRC_HLG_DIR / "data" / "sources_199.json"
DEFAULT_SROS_DB = pathlib.Path(__file__).resolve().parent / "db" / "sros_v4.db"

GROUP_LABELS = {
    "A": "A·学术与理论实证",
    "C": "C·科技与AI公司",
    "D": "D·数据与评测机构",
    "F": "F·投资与共创平台",
    "G": "G·政府与政策机构",
    "P": "P·买方与公共采购",
    "R": "R·核心指定精读",
    "S": "S·标准与专利机构",
}

STANCE_MAP = {
    "Challenges": "challenges",
    "Shifts-Constraint": "challenges",
    "Validates": "supports",
    "Operationalizes": "supports",
    "Signals": "neutral",
    "Couples-With": "neutral",
    "Anchors": "neutral",
    "Emerges-From": "neutral",
}

# Verified high-signal SRW04_VS (doc_title_substr, raw_source_substr) -> Venture Studio topics (immune to evidence_id renumbering)
STUDIO_SRW04_ENRICHMENT: dict[str, dict[str, list[tuple[str, str]]]] = {
    "st-3-1": {
        "support": [("F18_SRW04_28", "Business Model Design"), ("D12_SRW04_05", "Permanent capital structure")],
        "challenge": [],
    },
    "s4-1": {
        "support": [("D09_SRW04_01", "Impact of studio networks"), ("D12_SRW04_25", "Agentic-AI venture tool")],
        "challenge": [("A13_SRW04_10", "Standardized venture production"), ("D10_SRW04_02", "Operational resource provisioning")],
    },
    "s4-2": {
        "support": [("D09_SRW04_01", "Challenges in equity structures"), ("A13_SRW04_09", "Founder equity motivation"), ("F18_SRW04_16", "Studio equity stake structures")],
        "challenge": [],
    },
    "st-4-2": {
        "support": [("F16_SRW04_13", "Investor reluctance"), ("D12_SRW04_05", "Permanent capital structure")],
        "challenge": [],
    },
    "s5-1": {
        "support": [("D12_SRW04_04", "Venture Studio Index Database"), ("D12_SRW04_05", "Accuracy of GSSN IRR"), ("A05_SRW04_08", "Attribution bias")],
        "challenge": [],
    },
}


def _jl(s: str | None) -> list:
    try:
        v = json.loads(s or "[]")
        return v if isinstance(v, list) else []
    except Exception:
        return []


def _jd(v: Any) -> str:
    return json.dumps(v, ensure_ascii=False)


def _infer_tracks(batch_name: str, title: str, snippet: str) -> list[str]:
    if batch_name == "srw04_vs":
        return ["studio"]
    blob = f"{title} {snippet[:800]}".lower()
    tracks: list[str] = []
    if any(k in blob for k in ("venture studio", "startup studio", "company builder", "venture builder")):
        tracks.append("studio")
    if any(k in blob for k in ("materials science", "catalyst", "battery", "solid-state", "dft ", "crystal", "polymer", "alloy", "材料", "电池", "催化剂")):
        tracks.append("ai4m")
    if not tracks or "ai" not in tracks:
        tracks.append("ai")
    return list(dict.fromkeys(tracks))


def _evidence_grade_for_group(group_code: str) -> str:
    if group_code in ("C", "F"):
        return "B-机构自报"
    if group_code in ("A", "D", "G", "P", "S", "R"):
        return "A-已核实事实"
    return "B-机构自报"


def _synthesize_tau(rel_type: str, src_cn: str, tgt_cn: str, exp_cn: str, grade: str) -> dict[str, str]:
    if rel_type in ("Challenges", "Shifts-Constraint"):
        return {
            "mechanism": exp_cn[:260] or f"{src_cn}对{tgt_cn}形成反例证伪或约束迁移。",
            "preconditions": f"源于扩充 HLG v2.2 底库实证（{grade}），适用边界需结合样本与行业阶段核验。",
            "invalidation_trigger": f"若后续独立大样本实证证明「{src_cn[:40]}」所述摩擦已被低成本消除。",
        }
    if rel_type in ("Validates", "Operationalizes"):
        return {
            "mechanism": exp_cn[:260] or f"{src_cn}从实证或实践层面对{tgt_cn}提供支撑。",
            "preconditions": f"源于扩充 HLG v2.2 底库实证（{grade}），外推至其他细分赛道前需复核边界条件。",
            "invalidation_trigger": f"若「{src_cn[:40]}」所依赖的关键假设或单位经济不再成立。",
        }
    return {
        "mechanism": exp_cn[:260] or f"{src_cn}与{tgt_cn}之间存在结构性逻辑关联（{rel_type}）。",
        "preconditions": f"源于扩充 HLG v2.2 底库（{grade}）。",
        "invalidation_trigger": "若底层技术、监管或商业结构发生根本切换。",
    }


def _extract_domain_num(label_cn: str) -> str:
    m = re.match(r"^(\d{2})\s", (label_cn or "").strip())
    if m:
        num = int(m.group(1))
        if 1 <= num <= 16:
            return str(num)
    return ""


def sync_expanded_hlg(
    target_db: pathlib.Path = DEFAULT_SROS_DB,
    source_db: pathlib.Path = SRC_HLG_DB,
    create_backup: bool = True,
) -> dict[str, Any]:
    if not source_db.is_file():
        return {"skipped": True, "reason": f"source db not found: {source_db}"}
    if not target_db.is_file():
        raise FileNotFoundError(f"target db not found: {target_db}")

    if create_backup:
        bak = target_db.with_name(f"{target_db.stem}.pre_v60_hlg_sync.bak.db")
        if not bak.exists():
            shutil.copy2(target_db, bak)

    src = sqlite3.connect(str(source_db))
    src.row_factory = sqlite3.Row
    con = sqlite3.connect(str(target_db), timeout=30)
    con.row_factory = sqlite3.Row

    # 1. Build cluster_id -> numeric SR-OS domain_id ('1'..'16') map
    cluster_domain: dict[str, str] = {}
    cluster_labels: dict[str, tuple[str, str]] = {}
    for cl in src.execute("SELECT cluster_id, layer, label_cn, label_en FROM clusters").fetchall():
        cid = cl["cluster_id"]
        cluster_labels[cid] = (cl["label_cn"] or cl["label_en"] or cid, cl["label_en"] or "")
        if int(cl["layer"] or 0) == 3:
            dnum = _extract_domain_num(cl["label_cn"] or "")
            if dnum:
                cluster_domain[cid] = dnum

    # Infer primary domain_id per document from its T3 anchor evidences
    doc_primary_domain: dict[str, str] = {}
    for row in src.execute("SELECT doc_id, source_cluster_id, target_cluster_id FROM evidences WHERE source_layer=3 OR target_layer=3").fetchall():
        did = row["doc_id"]
        if did in doc_primary_domain:
            continue
        dnum = cluster_domain.get(row["source_cluster_id"] or "") or cluster_domain.get(row["target_cluster_id"] or "")
        if dnum:
            doc_primary_domain[did] = dnum

    # 2. Load existing dedup sets (excluding prior H60-* AND raw sros_sync.py duplicate rows so re-run is 100% clean)
    existing_org_by_name: dict[str, str] = {}
    for r in con.execute("SELECT entity_id, name, en_name FROM organizations_and_players WHERE entity_id NOT LIKE 'H60-%' AND entity_id NOT LIKE 'org_%'").fetchall():
        if r["name"]:
            existing_org_by_name[r["name"].strip().lower()] = r["entity_id"]
        if r["en_name"]:
            existing_org_by_name[r["en_name"].strip().lower()] = r["entity_id"]

    existing_doc_hashes = {
        r[0] for r in con.execute("SELECT content_hash FROM documents WHERE content_hash != '' AND doc_id NOT LIKE 'H60-%' AND doc_id NOT GLOB 'doc_[0-9]*'").fetchall()
    }
    existing_doc_titles = {
        (r[0] or "").strip().lower() for r in con.execute("SELECT title FROM documents WHERE doc_id NOT LIKE 'H60-%' AND doc_id NOT GLOB 'doc_[0-9]*'").fetchall()
    }
    existing_rel_sigs = {
        ((r[0] or "").strip().lower()[:60], (r[1] or "").strip().lower()[:60], r[2])
        for r in con.execute("SELECT source_cn, target_cn, relation_type FROM hlg_relations WHERE rel_id NOT LIKE 'H60-%' AND rel_id NOT LIKE 'hlg22_%'").fetchall()
    }
    existing_node_keys = {
        r[0] for r in con.execute("SELECT canonical_key FROM hlg_nodes WHERE node_id NOT LIKE 'H60-%' AND node_id NOT GLOB 'C[123]_*'").fetchall()
    }

    stats = {
        "orgs_added": 0,
        "docs_added": 0,
        "docs_skipped_dup": 0,
        "nodes_added": 0,
        "rels_added": 0,
        "rels_skipped_dup": 0,
        "sources_upserted": 0,
        "studio_blocks_enriched": 0,
        "raw_sync_dups_cleaned": 0,
    }

    with con:
        # Clean previous H60-* records AND any raw sros_sync.py duplicate rows for strict zero-dup idempotency
        c1 = con.execute("DELETE FROM hlg_relations WHERE rel_id LIKE 'H60-%' OR rel_id LIKE 'hlg22_%'").rowcount
        c2 = con.execute("DELETE FROM hlg_nodes WHERE node_id LIKE 'H60-%' OR node_id GLOB 'C[123]_*'").rowcount
        c3 = con.execute("DELETE FROM documents WHERE doc_id LIKE 'H60-%' OR doc_id GLOB 'doc_[0-9]*'").rowcount
        c4 = con.execute("DELETE FROM organizations_and_players WHERE entity_id LIKE 'H60-%' OR entity_id LIKE 'org_%'").rowcount
        c5 = con.execute("DELETE FROM info_sources WHERE last_status = 'catalog_199_synced'").rowcount
        stats["raw_sync_dups_cleaned"] = c1 + c2 + c3 + c4 + c5

        # 3. Sync organizations (reusing existing entity_id when name matches)
        src_org_to_sros: dict[str, str] = {}
        for o in src.execute("SELECT * FROM organizations").fetchall():
            oid = o["org_id"]
            name = (o["org_name"] or "").strip()
            grp = (o["group_code"] or "F").strip()
            matched = existing_org_by_name.get(name.lower())
            if matched:
                src_org_to_sros[oid] = matched
            else:
                new_eid = f"H60-ORG-{oid}"
                src_org_to_sros[oid] = new_eid
                con.execute(
                    """
                    INSERT OR IGNORE INTO organizations_and_players
                    (entity_id, name, en_name, entity_type, org_group, org_group_label, doc_count, relation_count)
                    VALUES (?, ?, ?, 'org', ?, ?, ?, ?)
                    """,
                    (
                        new_eid,
                        name or oid,
                        name or oid,
                        grp,
                        GROUP_LABELS.get(grp, f"{grp}·扩展机构"),
                        int(o["doc_count"] or 0),
                        int(o["edge_count"] or 0),
                    ),
                )
                stats["orgs_added"] += 1

        # 4. Sync net-new expansion documents (all batches except base_997, + SHA256/title dedup)
        ingested_doc_map: dict[str, tuple[str, list[str], str]] = {}  # src_doc_id -> (sros_doc_id, tracks, grade)
        for d in src.execute("SELECT * FROM documents WHERE batch_name != 'base_997' ORDER BY doc_id").fetchall():
            did = d["doc_id"]
            title = (d["title"] or did).strip()
            sha = (d["sha256"] or "").strip()
            if (sha and sha in existing_doc_hashes) or (title.lower() in existing_doc_titles):
                stats["docs_skipped_dup"] += 1
                continue

            snip_file = SRC_SNIPPETS_DIR / f"{did}.txt"
            full_text = ""
            if snip_file.is_file():
                try:
                    full_text = snip_file.read_text(encoding="utf-8", errors="ignore").strip()[:8000]
                except Exception:
                    full_text = ""
            excerpt = full_text[:420].replace("\n", " ").strip() if full_text else f"[{d['batch_name']}] {title}"
            tracks = _infer_tracks(d["batch_name"] or "", title, full_text)
            grp = (d["group_code"] or "F").strip()
            grade = _evidence_grade_for_group(grp)
            sros_did = f"H60-DOC-{did}"
            sros_eid = src_org_to_sros.get(d["org_id"] or "", "")

            con.execute(
                """
                INSERT OR IGNORE INTO documents
                (doc_id, entity_id, track_ids_json, title, source_url, storage_path, doc_format,
                 content_hash, full_text, excerpt, evidence_grade, published_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sros_did,
                    sros_eid,
                    _jd(tracks),
                    title,
                    d["source_url"] or "",
                    d["local_path"] or "",
                    (d["doc_format"] or "pdf").lstrip(".") or "pdf",
                    sha or hashlib.sha256(title.encode("utf-8")).hexdigest()[:16],
                    full_text,
                    excerpt,
                    grade,
                    d["pub_date"] or d["created_at"] or "2026-12",
                ),
            )
            ingested_doc_map[did] = (sros_did, tracks, grade, title)
            existing_doc_titles.add(title.lower())
            if sha:
                existing_doc_hashes.add(sha)
            stats["docs_added"] += 1

        # 5. Sync net-new evidences as hlg_relations (+ missing hlg_nodes)
        node_batch: list[tuple] = []
        rel_batch: list[tuple] = []
        seen_new_node_keys: set[str] = set()
        srw04_rel_index: list[tuple[str, str, str]] = []  # (doc_title, raw_source, rel_id)

        for ev in src.execute("SELECT * FROM evidences ORDER BY evidence_id").fetchall():
            src_did = ev["doc_id"]
            if src_did not in ingested_doc_map:
                continue
            sros_did, tracks, grade, doc_title = ingested_doc_map[src_did]
            rel_type = (ev["relation"] or "Signals").strip()
            src_layer_i = int(ev["source_layer"] or 2)
            tgt_layer_i = int(ev["target_layer"] or 2)
            src_layer = f"T{src_layer_i}" if src_layer_i in (1, 2, 3) else "T2"
            tgt_layer = f"T{tgt_layer_i}" if tgt_layer_i in (1, 2, 3) else "T2"

            sc_id = ev["source_cluster_id"] or ""
            tc_id = ev["target_cluster_id"] or ""
            src_cn = (cluster_labels.get(sc_id, ("", ""))[0] if src_layer == "T3" else "") or (ev["raw_source"] or "").strip()
            tgt_cn = (cluster_labels.get(tc_id, ("", ""))[0] if tgt_layer == "T3" else "") or (ev["raw_target"] or "").strip()
            if not src_cn or not tgt_cn:
                continue

            sig = (src_cn.lower()[:60], tgt_cn.lower()[:60], rel_type)
            if sig in existing_rel_sigs:
                stats["rels_skipped_dup"] += 1
                continue
            existing_rel_sigs.add(sig)

            src_key = f"{src_layer}::{(ev['raw_source'] or src_cn).strip().lower()[:90]}"
            tgt_key = f"{tgt_layer}::{(ev['raw_target'] or tgt_cn).strip().lower()[:90]}"

            domain_id = (
                cluster_domain.get(sc_id)
                or cluster_domain.get(tc_id)
                or doc_primary_domain.get(src_did)
                or "5"
            )

            for k, lyr, lbl, raw_lbl in (
                (src_key, src_layer, src_cn, ev["raw_source"] or src_cn),
                (tgt_key, tgt_layer, tgt_cn, ev["raw_target"] or tgt_cn),
            ):
                if k not in existing_node_keys and k not in seen_new_node_keys:
                    seen_new_node_keys.add(k)
                    nid = "H60-NODE-" + hashlib.md5(k.encode("utf-8")).hexdigest()[:12]
                    node_batch.append((nid, k, lyr, lbl[:120], (raw_lbl or lbl)[:120], _jd([domain_id]), _jd(tracks), 1))

            eid_num = int(ev["evidence_id"])
            rid = f"H60-REL-{eid_num:06d}"
            if "SRW04" in doc_title:
                srw04_rel_index.append((doc_title, (ev["raw_source"] or "").strip(), rid))
            sros_eid = src_org_to_sros.get(ev["org_id"] or "", "")
            org_name = (ev["org_name"] or "扩充研究源").strip()
            raw_exp = (ev["explanation"] or "").strip()
            exp_cn = f"【{org_name} · {rel_type}】{raw_exp}" if raw_exp else f"【{org_name}】{src_cn} -> {tgt_cn}"
            hs = 1 if int(ev["is_high_signal"] or 0) == 1 else 0
            conf = round(min(max(float(ev["confidence"] or 8.0) / 10.0, 0.5), 0.99), 2)
            tau = _synthesize_tau(rel_type, src_cn, tgt_cn, raw_exp, grade) if (hs or rel_type in ("Challenges", "Shifts-Constraint")) else {}

            rel_batch.append((
                rid,
                sros_did,
                sros_eid,
                domain_id,
                _jd(tracks),
                src_key,
                src_cn[:160],
                src_layer,
                tgt_key,
                tgt_cn[:160],
                tgt_layer,
                rel_type,
                STANCE_MAP.get(rel_type, "neutral"),
                hs,
                grade,
                conf,
                exp_cn[:420],
                raw_exp[:260],
                _jd(tau) if tau else "{}",
                _jd([sros_eid] if sros_eid else []),
                "active",
                "unverified",
            ))

        if node_batch:
            con.executemany(
                """
                INSERT OR IGNORE INTO hlg_nodes
                (node_id, canonical_key, layer, label_cn, label_en, domain_ids_json, track_ids_json, degree)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                node_batch,
            )
            stats["nodes_added"] = len(node_batch)

        if rel_batch:
            con.executemany(
                """
                INSERT OR IGNORE INTO hlg_relations
                (rel_id, doc_id, entity_id, domain_id, track_ids_json,
                 source_key, source_cn, source_layer, target_key, target_cn, target_layer,
                 relation_type, stance, is_high_signal, evidence_grade, confidence,
                 explanation_cn, quote_snippet, rationale_tau_json, linked_entity_ids_json,
                 status, verification_status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rel_batch,
            )
            stats["rels_added"] = len(rel_batch)

        # 6. Enrich Venture Studio conclusion blocks with verified high-signal SRW04_VS edges
        def _match_srw04(pairs: list[tuple[str, str]]) -> list[str]:
            found: list[str] = []
            for d_sub, s_sub in pairs:
                for dt, rs, rid in srw04_rel_index:
                    if d_sub.lower() in dt.lower() and s_sub.lower() in rs.lower():
                        if rid not in found:
                            found.append(rid)
                        break
            return found

        for topic_id, spec in STUDIO_SRW04_ENRICHMENT.items():
            sup = _match_srw04(spec.get("support", []))
            chg = _match_srw04(spec.get("challenge", []))
            if not (sup or chg):
                continue
            blocks = {r["slot_type"]: r for r in con.execute("SELECT * FROM conclusion_blocks WHERE topic_id=?", (topic_id,)).fetchall()}
            for slot, src_add, sup_add, chg_add in (
                ("verdict", sup + chg, sup, chg),
                ("mechanism", sup, sup, []),
                ("counter", chg, [], chg),
            ):
                b = blocks.get(slot)
                if not b or not (src_add or sup_add or chg_add):
                    continue
                old_src = [x for x in _jl(b["source_rel_ids_json"]) if not str(x).startswith("H60-")]
                old_sup = [x for x in _jl(b["support_rel_ids_json"]) if not str(x).startswith("H60-")]
                old_chg = [x for x in _jl(b["challenge_rel_ids_json"]) if not str(x).startswith("H60-")]
                con.execute(
                    "UPDATE conclusion_blocks SET source_rel_ids_json=?, support_rel_ids_json=?, challenge_rel_ids_json=? WHERE block_id=?",
                    (
                        _jd(list(dict.fromkeys(old_src + src_add))),
                        _jd(list(dict.fromkeys(old_sup + sup_add))),
                        _jd(list(dict.fromkeys(old_chg + chg_add))),
                        b["block_id"],
                    ),
                )
                stats["studio_blocks_enriched"] += 1

        # 7. Upsert 199 curated info_sources (keeping existing /source-center entries untouched)
        if SRC_SOURCES_199.is_file():
            sources_199 = json.loads(SRC_SOURCES_199.read_text(encoding="utf-8"))
            for s in sources_199:
                sid = f"H60-SRC-{s['source_id']}"
                grp = (s.get("group_code") or "").strip()
                tids = ["studio", "ai"] if grp == "F" else ["ai"]
                con.execute(
                    """
                    INSERT INTO info_sources (source_id, name, source_type, url_or_query, tier, track_ids_json, enabled, last_status)
                    VALUES (?, ?, 'url', ?, ?, ?, 0, 'hlg_199_catalog_synced')
                    ON CONFLICT(source_id) DO UPDATE SET name=excluded.name, url_or_query=excluded.url_or_query, tier=excluded.tier
                    """,
                    (
                        sid,
                        f"[{s['source_id']}] {s.get('name', s['source_id'])}",
                        s.get("url") or "",
                        1 if s.get("is_core") else 2,
                        _jd(tids),
                    ),
                )
                stats["sources_upserted"] += 1

        # 8. Refresh org counts and rebuild FTS5 documents_fts index
        con.execute(
            """
            UPDATE organizations_and_players
            SET doc_count = MAX(doc_count, (SELECT COUNT(*) FROM documents d WHERE d.entity_id = organizations_and_players.entity_id)),
                relation_count = MAX(relation_count, (SELECT COUNT(*) FROM hlg_relations r WHERE r.entity_id = organizations_and_players.entity_id AND r.status='active'))
            """
        )
        fts_exists = con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='documents_fts'").fetchone()
        if fts_exists:
            con.execute("DELETE FROM documents_fts")
            con.execute(
                """
                INSERT INTO documents_fts (doc_id, title, excerpt, full_text)
                SELECT doc_id, COALESCE(title,''), COALESCE(excerpt,''), COALESCE(full_text,'') FROM documents
                """
            )

    con.execute("VACUUM")
    after = {
        t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        for t in ("tracks", "stages", "topics", "organizations_and_players", "documents", "hlg_nodes", "hlg_relations", "info_sources")
    }
    after["db_size_mb"] = round(target_db.stat().st_size / 1048576, 2)
    src.close()
    con.close()
    return {"stats": stats, "after": after}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Deep-sync expanded HLG Intelligence DB into SR-OS sros_v4.db")
    ap.add_argument("--target", type=pathlib.Path, default=DEFAULT_SROS_DB)
    ap.add_argument("--source", type=pathlib.Path, default=SRC_HLG_DB)
    ap.add_argument("--no-backup", action="store_true")
    args = ap.parse_args()
    res = sync_expanded_hlg(target_db=args.target, source_db=args.source, create_backup=not args.no_backup)
    print(json.dumps(res, ensure_ascii=False, indent=2))

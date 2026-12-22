"""Transaction-safe HLG v3.0 Storage Repository (SQLite + FTS5 local engine; PG-isomorphic contracts)."""

from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any

DB_DIR = pathlib.Path(__file__).resolve().parent
DEFAULT_DB_PATH = DB_DIR / "sros_v4.db"
SCHEMA_SQLITE_PATH = DB_DIR / "schema_sqlite.sql"


_SYNCED_VOLUME_TARGETS: set[str] = set()


def _is_valid_sqlite_file(path: pathlib.Path) -> bool:
    try:
        if not path.is_file() or path.stat().st_size < 1024:
            return False
        with path.open("rb") as f:
            return f.read(16) == b"SQLite format 3\x00"
    except Exception:
        return False


def _auto_sync_bundled_db_into_volume(bundled: pathlib.Path, target: pathlib.Path) -> None:
    """Incrementally merge newer bundled HLG corpus/tracks into a persistent volume DB without losing online decisions."""
    key = str(target.resolve())
    if key in _SYNCED_VOLUME_TARGETS:
        return
    _SYNCED_VOLUME_TARGETS.add(key)

    if not _is_valid_sqlite_file(bundled):
        print(f"[SR-OS] WARNING: bundled DB {bundled} is missing or a Git LFS pointer; skipping volume auto-sync. Ensure `git lfs pull` ran during build.")
        return
    if not _is_valid_sqlite_file(target):
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(bundled, target)
        print(f"[SR-OS] Seeded persistent volume DB from {bundled} -> {target}")
        return

    con = sqlite3.connect(str(target), timeout=30)
    try:
        con.execute("ATTACH DATABASE ? AS src_bundle", (str(bundled),))
        dst_rels = con.execute("SELECT COUNT(*) FROM main.hlg_relations").fetchone()[0]
        src_rels = con.execute("SELECT COUNT(*) FROM src_bundle.hlg_relations").fetchone()[0]
        dst_docs = con.execute("SELECT COUNT(*) FROM main.documents").fetchone()[0]
        src_docs = con.execute("SELECT COUNT(*) FROM src_bundle.documents").fetchone()[0]
        dst_tracks = con.execute("SELECT COUNT(*) FROM main.tracks").fetchone()[0]
        src_tracks = con.execute("SELECT COUNT(*) FROM src_bundle.tracks").fetchone()[0]

        if src_rels <= dst_rels and src_docs <= dst_docs and src_tracks <= dst_tracks:
            return

        print(f"[SR-OS] Auto-syncing newer bundled DB ({src_docs} docs / {src_rels} rels) into persistent volume ({dst_docs} docs / {dst_rels} rels)...")
        with con:
            for tbl in (
                "domains",
                "tracks",
                "stages",
                "topics",
                "hypotheses",
                "conflicts",
                "cross_links",
                "scenarios_and_proposals",
                "organizations_and_players",
                "documents",
                "hlg_nodes",
                "hlg_relations",
                "info_sources",
            ):
                dst_cols = {r[1] for r in con.execute(f"PRAGMA main.table_info({tbl})").fetchall()}
                src_cols = [r[1] for r in con.execute(f"PRAGMA src_bundle.table_info({tbl})").fetchall()]
                common = [c for c in src_cols if c in dst_cols]
                if not common:
                    continue
                col_list = ", ".join(common)
                con.execute(f"INSERT OR IGNORE INTO main.{tbl} ({col_list}) SELECT {col_list} FROM src_bundle.{tbl}")

            # Refresh conclusion_blocks evidence links for newly enriched H60- / A997- edges without overwriting manual edits (version_no > 1)
            dst_cb_cols = {r[1] for r in con.execute("PRAGMA main.table_info(conclusion_blocks)").fetchall()}
            src_cb_cols = [r[1] for r in con.execute("PRAGMA src_bundle.table_info(conclusion_blocks)").fetchall()]
            cb_common = [c for c in src_cb_cols if c in dst_cb_cols]
            if cb_common:
                cb_list = ", ".join(cb_common)
                con.execute(f"INSERT OR IGNORE INTO main.conclusion_blocks ({cb_list}) SELECT {cb_list} FROM src_bundle.conclusion_blocks")
            con.execute(
                """
                UPDATE main.conclusion_blocks
                SET source_rel_ids_json = (SELECT s.source_rel_ids_json FROM src_bundle.conclusion_blocks s WHERE s.block_id = main.conclusion_blocks.block_id),
                    support_rel_ids_json = (SELECT s.support_rel_ids_json FROM src_bundle.conclusion_blocks s WHERE s.block_id = main.conclusion_blocks.block_id),
                    challenge_rel_ids_json = (SELECT s.challenge_rel_ids_json FROM src_bundle.conclusion_blocks s WHERE s.block_id = main.conclusion_blocks.block_id)
                WHERE version_no = 1
                  AND EXISTS (SELECT 1 FROM src_bundle.conclusion_blocks s WHERE s.block_id = main.conclusion_blocks.block_id)
                """
            )
            con.execute(
                """
                UPDATE main.organizations_and_players
                SET doc_count = MAX(doc_count, (SELECT COUNT(*) FROM main.documents d WHERE d.entity_id = main.organizations_and_players.entity_id)),
                    relation_count = MAX(relation_count, (SELECT COUNT(*) FROM main.hlg_relations r WHERE r.entity_id = main.organizations_and_players.entity_id AND r.status='active'))
                """
            )
            if con.execute("SELECT 1 FROM main.sqlite_master WHERE type='table' AND name='documents_fts'").fetchone():
                con.execute("DELETE FROM main.documents_fts")
                con.execute(
                    "INSERT INTO main.documents_fts (doc_id, title, excerpt, full_text) SELECT doc_id, COALESCE(title,''), COALESCE(excerpt,''), COALESCE(full_text,'') FROM main.documents"
                )
        new_docs = con.execute("SELECT COUNT(*) FROM main.documents").fetchone()[0]
        new_rels = con.execute("SELECT COUNT(*) FROM main.hlg_relations").fetchone()[0]
        print(f"[SR-OS] Volume auto-sync complete: {new_docs} docs / {new_rels} rels (online decisions preserved).")
    except Exception as exc:
        print(f"[SR-OS] WARNING: volume auto-sync failed (continuing with existing volume DB): {exc}")
    finally:
        try:
            con.execute("DETACH DATABASE src_bundle")
        except Exception:
            pass
        con.close()


def resolve_runtime_db_path(explicit_path: pathlib.Path | str | None = None) -> pathlib.Path:
    """Resolve DB path; seed fresh cloud persistent volume and auto-sync newer bundled HLG corpus into existing volume."""
    if explicit_path is not None and pathlib.Path(explicit_path) != DEFAULT_DB_PATH:
        return pathlib.Path(explicit_path)
    env_path = (os.getenv("SROS_DB_PATH") or "").strip()
    if env_path:
        target = pathlib.Path(env_path)
        if not target.exists():
            if _is_valid_sqlite_file(DEFAULT_DB_PATH):
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(DEFAULT_DB_PATH, target)
        elif target.resolve() != DEFAULT_DB_PATH.resolve():
            _auto_sync_bundled_db_into_volume(DEFAULT_DB_PATH, target)
        return target
    return DEFAULT_DB_PATH

VALID_REL_TYPES = {
    "Anchors",
    "Emerges-From",
    "Signals",
    "Validates",
    "Challenges",
    "Operationalizes",
    "Couples-With",
    "Shifts-Constraint",
}

REL_META = {
    "Anchors": {"cn": "框架锚定", "color": "#5b6be1", "stance": "framing", "high_signal": False},
    "Emerges-From": {"cn": "议题涌现", "color": "#7c3aed", "stance": "signal", "high_signal": True},
    "Signals": {"cn": "前置信号", "color": "#0284c7", "stance": "signal", "high_signal": True},
    "Validates": {"cn": "实证支撑", "color": "#1c5d48", "stance": "supports", "high_signal": True},
    "Challenges": {"cn": "反例证伪", "color": "#8b2635", "stance": "challenges", "high_signal": True},
    "Operationalizes": {"cn": "实践落地", "color": "#8c6a2b", "stance": "mechanism", "high_signal": False},
    "Couples-With": {"cn": "机制耦合", "color": "#0f766e", "stance": "coupling", "high_signal": False},
    "Shifts-Constraint": {"cn": "约束迁移", "color": "#b45309", "stance": "challenges", "high_signal": True},
}


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def jload(val: Any, default: Any = None):
    if val is None or val == "":
        return default if default is not None else {}
    if isinstance(val, (dict, list)):
        return val
    try:
        return json.loads(val)
    except Exception:
        return default if default is not None else {}


def jdump(val: Any) -> str:
    return json.dumps(val, ensure_ascii=False)


class SrosRepository:
    def __init__(self, db_path: pathlib.Path | str = DEFAULT_DB_PATH):
        self.db_path = pathlib.Path(db_path)

    def init_schema(self):
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        sql = SCHEMA_SQLITE_PATH.read_text(encoding="utf-8")
        with self.connect() as con:
            con.executescript(sql)
            self._ensure_v41_columns(con)

    def _ensure_v41_columns(self, con: sqlite3.Connection):
        cols = {r[1] for r in con.execute("PRAGMA table_info(hlg_relations)").fetchall()}
        if "verification_status" not in cols:
            con.execute("ALTER TABLE hlg_relations ADD COLUMN verification_status TEXT NOT NULL DEFAULT 'unverified'")
        tcols = {r[1] for r in con.execute("PRAGMA table_info(topics)").fetchall()}
        if "parent_topic_id" not in tcols:
            con.execute("ALTER TABLE topics ADD COLUMN parent_topic_id TEXT DEFAULT NULL")
        if "depth" not in tcols:
            con.execute("ALTER TABLE topics ADD COLUMN depth INTEGER NOT NULL DEFAULT 1")
        if "drill_stopped" not in tcols:
            con.execute("ALTER TABLE topics ADD COLUMN drill_stopped INTEGER NOT NULL DEFAULT 0")
        if "stop_reason" not in tcols:
            con.execute("ALTER TABLE topics ADD COLUMN stop_reason TEXT NOT NULL DEFAULT ''")
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS decisions (
                decision_id TEXT PRIMARY KEY,
                track_id TEXT NOT NULL,
                target_type TEXT NOT NULL,
                target_id TEXT NOT NULL,
                target_title TEXT NOT NULL DEFAULT '',
                choice_key TEXT NOT NULL,
                choice_label TEXT NOT NULL,
                rationale TEXT NOT NULL DEFAULT '',
                owner TEXT NOT NULL DEFAULT '战略负责人',
                review_trigger TEXT NOT NULL DEFAULT '',
                cascade_summary TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'active',
                decided_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
            """
        )

    @contextmanager
    def connect(self):
        con = sqlite3.connect(str(self.db_path), timeout=20.0)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys = ON")
        try:
            yield con
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()

    # ------------------------------------------------------------------
    # Overview & Track Detail Reads
    # ------------------------------------------------------------------
    def get_overview(self) -> dict[str, Any]:
        with self.connect() as con:
            self._ensure_v41_columns(con)
            tracks_rows = con.execute(
                "SELECT * FROM tracks WHERE is_active = 1 ORDER BY sort_order, created_at"
            ).fetchall()
            stages_rows = con.execute("SELECT * FROM stages ORDER BY sort_order").fetchall()
            topics_rows = con.execute("SELECT * FROM topics ORDER BY depth, sort_order").fetchall()
            xlinks_rows = con.execute("SELECT * FROM cross_links ORDER BY link_id").fetchall()
            active_decs = [
                dict(r)
                for r in con.execute(
                    "SELECT * FROM decisions WHERE status = 'active' ORDER BY decided_at DESC"
                ).fetchall()
            ]
            dec_by_key = {f"{d['target_type']}:{d['target_id']}": d for d in active_decs}
            dec_count_by_track: dict[str, int] = {}
            for d in active_decs:
                dec_count_by_track[d["track_id"]] = dec_count_by_track.get(d["track_id"], 0) + 1
            pending_counts = {
                r["track_id"]: r["cnt"]
                for r in con.execute(
                    "SELECT track_id, COUNT(*) AS cnt FROM change_proposals WHERE review_status = 'pending_review' GROUP BY track_id"
                ).fetchall()
            }
            high_pending = con.execute(
                "SELECT COUNT(*) FROM change_proposals WHERE review_status = 'pending_review' AND priority = 'high'"
            ).fetchone()[0]
            total_pending = sum(pending_counts.values())
            silent_count = con.execute(
                "SELECT COUNT(*) FROM intake_items WHERE pipeline_status IN ('silently_archived', 'prefilter_rejected')"
            ).fetchone()[0]

            topics_by_stage: dict[str, list[dict]] = {}
            nested_count_by_track: dict[str, int] = {}
            for t in topics_rows:
                td_row = dict(t)
                topics_by_stage.setdefault(t["stage_id"], []).append(td_row)
                if (td_row.get("depth") or 1) > 1:
                    nested_count_by_track[t["track_id"]] = nested_count_by_track.get(t["track_id"], 0) + 1

            stages_by_track: dict[str, list[dict]] = {}
            for s in stages_rows:
                sd = dict(s)
                stage_tops = topics_by_stage.get(s["stage_id"], [])
                l1_tops = [x for x in stage_tops if not x.get("parent_topic_id")]
                sd["topic_count"] = len(stage_tops)
                sd["l1_count"] = len(l1_tops)
                sd["topics_preview"] = [
                    {"topic_id": x["topic_id"], "code": x["code"], "title": x["title"], "status": x["status"], "depth": x.get("depth", 1)}
                    for x in l1_tops
                ]
                stages_by_track.setdefault(s["track_id"], []).append(sd)

            tracks = []
            for tr in tracks_rows:
                td = dict(tr)
                st_list = stages_by_track.get(tr["track_id"], [])
                td["stages"] = st_list
                td["stage_count"] = len(st_list)
                td["topic_count"] = sum(s["topic_count"] for s in st_list)
                td["nested_count"] = nested_count_by_track.get(tr["track_id"], 0)
                td["pending_changes"] = pending_counts.get(tr["track_id"], 0)
                td["conflict_count"] = con.execute(
                    "SELECT COUNT(*) FROM conflicts WHERE track_id = ?", (tr["track_id"],)
                ).fetchone()[0]
                td["active_decision"] = dec_by_key.get(f"track:{tr['track_id']}")
                td["decided_count"] = dec_count_by_track.get(tr["track_id"], 0)
                td["decision_points_count"] = 1 + td["topic_count"] + td["conflict_count"]
                tracks.append(td)

            cross_links = []
            for xl in xlinks_rows:
                xd = dict(xl)
                xd["bridge_rel_ids"] = jload(xd.pop("bridge_rel_ids_json"), [])
                cross_links.append(xd)

            return {
                "meta": {
                    "version": "v5.0-infinite-decision-os",
                    "total_pending_changes": total_pending,
                    "high_priority_changes": high_pending,
                    "silent_filtered_count": silent_count,
                    "total_decisions": len(active_decs),
                },
                "tracks": tracks,
                "cross_links": cross_links,
                "decisions": active_decs,
                "rel_meta": REL_META,
            }

    def get_track_detail(self, track_id: str) -> dict[str, Any] | None:
        with self.connect() as con:
            tr = con.execute("SELECT * FROM tracks WHERE track_id = ?", (track_id,)).fetchone()
            if not tr:
                return None
            track = dict(tr)

            stages = []
            for s in con.execute(
                "SELECT * FROM stages WHERE track_id = ? ORDER BY sort_order", (track_id,)
            ).fetchall():
                sd = dict(s)
                sd["theory_rel_ids"] = jload(sd.pop("theory_rel_ids_json"), [])
                stages.append(sd)

            pending_rows = con.execute(
                """
                SELECT * FROM change_proposals
                WHERE track_id = ? AND review_status = 'pending_review'
                ORDER BY CASE priority WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END, created_at DESC
                """,
                (track_id,),
            ).fetchall()
            pending_by_target: dict[str, list[dict]] = {}
            for pr in pending_rows:
                pd = self._row_to_proposal(pr)
                pending_by_target.setdefault(f"{pd['target_type']}:{pd['target_id']}", []).append(pd)

            topics = []
            all_needed_rel_ids: set[str] = set()
            for s in stages:
                all_needed_rel_ids.update(s["theory_rel_ids"])

            for t in con.execute(
                "SELECT * FROM topics WHERE track_id = ? ORDER BY sort_order", (track_id,)
            ).fetchall():
                td = dict(t)
                blocks = []
                for b in con.execute(
                    """
                    SELECT * FROM conclusion_blocks WHERE topic_id = ?
                    ORDER BY CASE slot_type WHEN 'verdict' THEN 1 WHEN 'mechanism' THEN 2 WHEN 'counter' THEN 3 ELSE 4 END
                    """,
                    (t["topic_id"],),
                ).fetchall():
                    bd = dict(b)
                    bd["source_rel_ids"] = jload(bd.pop("source_rel_ids_json"), [])
                    bd["support_rel_ids"] = jload(bd.pop("support_rel_ids_json"), [])
                    bd["challenge_rel_ids"] = jload(bd.pop("challenge_rel_ids_json"), [])
                    bd["pending_proposals"] = pending_by_target.get(f"conclusion_block:{bd['block_id']}", [])
                    all_needed_rel_ids.update(bd["source_rel_ids"])
                    blocks.append(bd)
                td["blocks"] = blocks

                hyps = {}
                for h in con.execute(
                    "SELECT * FROM hypotheses WHERE topic_id = ? ORDER BY side", (t["topic_id"],)
                ).fetchall():
                    hd = dict(h)
                    hd["source_rel_ids"] = jload(hd.pop("source_rel_ids_json"), [])
                    hd["pending_proposals"] = pending_by_target.get(f"hypothesis:{hd['hyp_id']}", [])
                    all_needed_rel_ids.update(hd["source_rel_ids"])
                    hyps[hd["side"]] = hd
                td["hypotheses"] = hyps
                topics.append(td)

            conflicts = []
            for cf in con.execute(
                "SELECT * FROM conflicts WHERE track_id = ? ORDER BY conflict_id", (track_id,)
            ).fetchall():
                cd = dict(cf)
                cd["topic_ids"] = jload(cd.pop("topic_ids_json"), [])
                cd["camp_a"] = jload(cd.pop("camp_a_json"), {})
                cd["camp_b"] = jload(cd.pop("camp_b_json"), {})
                cd["linked_rel_ids"] = jload(cd.pop("linked_rel_ids_json"), [])
                cd["pending_proposals"] = pending_by_target.get(f"conflict:{cd['conflict_id']}", [])
                all_needed_rel_ids.update(cd["linked_rel_ids"])
                conflicts.append(cd)

            xlinks = []
            for xl in con.execute(
                "SELECT * FROM cross_links WHERE from_track = ? OR to_track = ? ORDER BY link_id",
                (track_id, track_id),
            ).fetchall():
                xd = dict(xl)
                xd["bridge_rel_ids"] = jload(xd.pop("bridge_rel_ids_json"), [])
                all_needed_rel_ids.update(xd["bridge_rel_ids"])
                xlinks.append(xd)

            scenarios = []
            research_traces = []
            for sc in con.execute(
                "SELECT * FROM scenarios_and_proposals WHERE track_id = ? ORDER BY kind, item_id", (track_id,)
            ).fetchall():
                sd = dict(sc)
                sd["payload"] = jload(sd.pop("payload_json"), {})
                sd["linked_rel_ids"] = jload(sd.pop("linked_rel_ids_json"), [])
                all_needed_rel_ids.update(sd["linked_rel_ids"])
                if sd["kind"] == "research_trace":
                    research_traces.append(sd["payload"])
                else:
                    scenarios.append(sd)
            research_traces.sort(key=lambda x: int(x.get("round") or 1))

            # Companies / players relevant to this track (scoped by org_group across all 3 core tracks)
            players = []
            if track_id == "ai4m":
                for p in con.execute(
                    """
                    SELECT * FROM organizations_and_players
                    WHERE entity_type = 'company' AND org_group IN ('AI4M', 'ai4m_company')
                    ORDER BY CASE WHEN enriched_json != '{}' THEN 0 ELSE 1 END, name
                    """
                ).fetchall():
                    players.append(self._row_to_entity(p))
            elif track_id == "ai":
                for p in con.execute(
                    """
                    SELECT * FROM organizations_and_players
                    WHERE entity_type = 'company' AND org_group = 'ai_company'
                    ORDER BY entity_id
                    """
                ).fetchall():
                    players.append(self._row_to_entity(p))
            elif track_id == "studio":
                for p in con.execute(
                    """
                    SELECT * FROM organizations_and_players
                    WHERE entity_type = 'company' AND org_group = 'studio_company'
                    ORDER BY CASE WHEN entity_id LIKE 'ST-CO-%' THEN 0 ELSE 1 END, entity_id
                    """
                ).fetchall():
                    players.append(self._row_to_entity(p))
            elif track_id == "outlook":
                for p in con.execute(
                    """
                    SELECT * FROM organizations_and_players
                    WHERE org_group = 'outlook_institution'
                    ORDER BY entity_id
                    """
                ).fetchall():
                    players.append(self._row_to_entity(p))

            # Hydrate locked relations map for fast client rendering
            relations_map = self._fetch_relations_map(con, list(all_needed_rel_ids))

            # Perspectives waiting for adoption
            perspectives = []
            for ps in con.execute(
                "SELECT * FROM perspective_suggestions WHERE track_id = ? AND adoption_status = 'pending' ORDER BY created_at DESC",
                (track_id,),
            ).fetchall():
                perspectives.append(self._row_to_perspective(ps))

            # Active Decisions & Recursive Hierarchy Enrichment (parent/children/ancestor_path/upstream_decision)
            self._ensure_v41_columns(con)
            dec_rows = [
                dict(r)
                for r in con.execute(
                    "SELECT * FROM decisions WHERE track_id = ? AND status = 'active' ORDER BY decided_at DESC",
                    (track_id,),
                ).fetchall()
            ]
            decisions_map = {f"{d['target_type']}:{d['target_id']}": d for d in dec_rows}
            track["active_decision"] = decisions_map.get(f"track:{track_id}")

            topic_by_id = {t["topic_id"]: t for t in topics}
            children_map: dict[str, list[str]] = {}
            for t in topics:
                t["parent_topic_id"] = t.get("parent_topic_id") or None
                t["depth"] = int(t.get("depth") or 1)
                t["drill_stopped"] = bool(t.get("drill_stopped"))
                t["stop_reason"] = t.get("stop_reason") or ""
                if t["parent_topic_id"]:
                    children_map.setdefault(t["parent_topic_id"], []).append(t["topic_id"])
            for t in topics:
                t["children_ids"] = children_map.get(t["topic_id"], [])
                # Build ancestor breadcrumb chain (root -> ... -> parent)
                chain = []
                cur_pid = t["parent_topic_id"]
                guard = 0
                upstream_dec = None
                while cur_pid and cur_pid in topic_by_id and guard < 20:
                    anc = topic_by_id[cur_pid]
                    chain.append({"topic_id": anc["topic_id"], "code": anc["code"], "title": anc["title"], "depth": anc["depth"]})
                    if not upstream_dec and f"topic:{anc['topic_id']}" in decisions_map:
                        upstream_dec = decisions_map[f"topic:{anc['topic_id']}"]
                    cur_pid = anc.get("parent_topic_id")
                    guard += 1
                if not upstream_dec and track.get("active_decision"):
                    upstream_dec = track["active_decision"]
                chain.reverse()
                t["ancestor_path"] = chain
                t["active_decision"] = decisions_map.get(f"topic:{t['topic_id']}")
                t["hypothesis_decision"] = decisions_map.get(f"hypothesis_pair:{t['topic_id']}")
                t["upstream_decision"] = upstream_dec
            for cf in conflicts:
                cf["active_decision"] = decisions_map.get(f"conflict:{cf['conflict_id']}")
            for sc in scenarios:
                sc["active_decision"] = decisions_map.get(f"proposal:{sc['item_id']}")

            return {
                "track": track,
                "stages": stages,
                "topics": topics,
                "conflicts": conflicts,
                "cross_links": xlinks,
                "scenarios_and_proposals": scenarios,
                "research_traces": research_traces,
                "players": players,
                "perspectives": perspectives,
                "decisions": dec_rows,
                "decisions_map": decisions_map,
                "relations_map": relations_map,
                "rel_meta": REL_META,
            }

    def _fetch_relations_map(self, con: sqlite3.Connection, rel_ids: list[str]) -> dict[str, dict]:
        if not rel_ids:
            return {}
        self._ensure_v41_columns(con)
        out: dict[str, dict] = {}
        chunk = 400
        for i in range(0, len(rel_ids), chunk):
            sub = rel_ids[i : i + chunk]
            qmarks = ",".join("?" for _ in sub)
            rows = con.execute(
                f"""
                SELECT r.*, e.name AS entity_name, e.org_group AS org_group, e.org_group_label AS org_group_label, d.title AS doc_title
                FROM hlg_relations r
                LEFT JOIN organizations_and_players e ON e.entity_id = r.entity_id
                LEFT JOIN documents d ON d.doc_id = r.doc_id
                WHERE r.rel_id IN ({qmarks})
                """,
                sub,
            ).fetchall()
            for r in rows:
                out[r["rel_id"]] = self._row_to_relation(r)
        return out

    def _row_to_relation(self, r: sqlite3.Row) -> dict[str, Any]:
        d = dict(r)
        d["track_ids"] = jload(d.pop("track_ids_json", "[]"), [])
        d["rationale_tau"] = jload(d.pop("rationale_tau_json", "{}"), {})
        d["linked_entity_ids"] = jload(d.pop("linked_entity_ids_json", "[]"), [])
        d["is_high_signal"] = bool(d.get("is_high_signal"))
        d["rel_cn"] = REL_META.get(d["relation_type"], {}).get("cn", d["relation_type"])
        d["rel_color"] = REL_META.get(d["relation_type"], {}).get("color", "#1c3d35")
        return d

    def _row_to_entity(self, r: sqlite3.Row) -> dict[str, Any]:
        d = dict(r)
        d["enriched"] = jload(d.pop("enriched_json", "{}"), {})
        d["linked_rel_ids"] = jload(d.pop("linked_rel_ids_json", "[]"), [])
        return d

    def _row_to_proposal(self, r: sqlite3.Row) -> dict[str, Any]:
        d = dict(r)
        d["before_snapshot"] = jload(d.pop("before_snapshot_json", "{}"), {})
        d["proposed_snapshot"] = jload(d.pop("proposed_snapshot_json", "{}"), {})
        d["reason_and_evidence"] = jload(d.pop("reason_and_evidence_json", "{}"), {})
        d["affected_cross_links"] = jload(d.pop("affected_cross_links_json", "[]"), [])
        return d

    def _row_to_perspective(self, r: sqlite3.Row) -> dict[str, Any]:
        d = dict(r)
        d["proposed_questions"] = jload(d.pop("proposed_questions_json", "[]"), [])
        d["evidence_clues"] = jload(d.pop("evidence_clues_json", "[]"), [])
        return d

    # ------------------------------------------------------------------
    # Multi-Hop Evidence, Fulltext, Entities & Full Corpus Explorer
    # ------------------------------------------------------------------
    def get_relation_detail(self, rel_id: str) -> dict[str, Any] | None:
        with self.connect() as con:
            row = con.execute(
                """
                SELECT r.*, e.name AS entity_name, d.title AS doc_title
                FROM hlg_relations r
                LEFT JOIN organizations_and_players e ON e.entity_id = r.entity_id
                LEFT JOIN documents d ON d.doc_id = r.doc_id
                WHERE r.rel_id = ?
                """,
                (rel_id,),
            ).fetchone()
            if not row:
                return None
            rel = self._row_to_relation(row)
            # Neighbor relations sharing source_key or target_key (1-Hop)
            neighbors = [
                self._row_to_relation(x)
                for x in con.execute(
                    """
                    SELECT r.*, e.name AS entity_name, d.title AS doc_title
                    FROM hlg_relations r
                    LEFT JOIN organizations_and_players e ON e.entity_id = r.entity_id
                    LEFT JOIN documents d ON d.doc_id = r.doc_id
                    WHERE r.rel_id != ? AND (r.source_key IN (?, ?) OR r.target_key IN (?, ?))
                    LIMIT 24
                    """,
                    (rel_id, rel["source_key"], rel["target_key"], rel["source_key"], rel["target_key"]),
                ).fetchall()
            ]
            # Linked entities
            linked_entities = []
            eids = list(rel.get("linked_entity_ids", []))
            if rel.get("entity_id") and rel["entity_id"] not in eids:
                eids.insert(0, rel["entity_id"])
            if eids:
                qm = ",".join("?" for _ in eids)
                for er in con.execute(f"SELECT * FROM organizations_and_players WHERE entity_id IN ({qm})", eids).fetchall():
                    linked_entities.append(self._row_to_entity(er))
            return {"relation": rel, "neighbors": neighbors, "linked_entities": linked_entities}

    def get_node_relations(self, node_key: str, limit: int = 36) -> dict[str, Any]:
        with self.connect() as con:
            node = con.execute("SELECT * FROM hlg_nodes WHERE canonical_key = ?", (node_key,)).fetchone()
            rels = [
                self._row_to_relation(r)
                for r in con.execute(
                    """
                    SELECT r.*, e.name AS entity_name, d.title AS doc_title
                    FROM hlg_relations r
                    LEFT JOIN organizations_and_players e ON e.entity_id = r.entity_id
                    LEFT JOIN documents d ON d.doc_id = r.doc_id
                    WHERE r.source_key = ? OR r.target_key = ?
                    ORDER BY r.is_high_signal DESC, r.confidence DESC
                    LIMIT ?
                    """,
                    (node_key, node_key, limit),
                ).fetchall()
            ]
            node_dict = dict(node) if node else {"canonical_key": node_key, "label_cn": rels[0]["source_cn"] if rels else node_key, "layer": "T2"}
            if "domain_ids_json" in node_dict:
                node_dict["domain_ids"] = jload(node_dict.pop("domain_ids_json"), [])
                node_dict["track_ids"] = jload(node_dict.pop("track_ids_json"), [])
            return {"node": node_dict, "relations": rels}

    def get_document_fulltext(self, doc_id: str) -> dict[str, Any] | None:
        with self.connect() as con:
            row = con.execute(
                """
                SELECT d.*, e.name AS entity_name
                FROM documents d
                LEFT JOIN organizations_and_players e ON e.entity_id = d.entity_id
                WHERE d.doc_id = ?
                """,
                (doc_id,),
            ).fetchone()
            if not row:
                return None
            doc = dict(row)
            text = doc.get("full_text") or ""
            warning = ""
            if not text and doc.get("storage_path"):
                p = pathlib.Path(doc["storage_path"])
                if p.exists():
                    if p.suffix.lower() in (".md", ".txt", ".json"):
                        text = p.read_text(encoding="utf-8", errors="ignore")[:24000]
                    elif p.suffix.lower() == ".pdf":
                        try:
                            from pypdf import PdfReader
                            reader = PdfReader(str(p))
                            pages = []
                            for idx, pg in enumerate(reader.pages[:18]):
                                pt = (pg.extract_text() or "").strip()
                                if pt:
                                    pages.append(f"[第 {idx + 1} 页]\n{pt}")
                            text = "\n\n".join(pages)[:24000]
                        except Exception as exc:
                            warning = f"PDF 正文解析受限（{exc}），已回退展示摘要。"
                else:
                    warning = "原始磁盘文件未找到，已展示入库摘要。"
            if not text:
                text = doc.get("excerpt") or "暂无全文内容。"
                if not warning:
                    warning = "当前仅存文献摘要。"
            rels = [
                self._row_to_relation(r)
                for r in con.execute(
                    """
                    SELECT r.*, e.name AS entity_name, d.title AS doc_title
                    FROM hlg_relations r
                    LEFT JOIN organizations_and_players e ON e.entity_id = r.entity_id
                    LEFT JOIN documents d ON d.doc_id = r.doc_id
                    WHERE r.doc_id = ?
                    ORDER BY r.is_high_signal DESC, r.confidence DESC
                    LIMIT 30
                    """,
                    (doc_id,),
                ).fetchall()
            ]
            return {
                "doc_id": doc["doc_id"],
                "title": doc["title"],
                "entity_id": doc["entity_id"],
                "entity_name": doc.get("entity_name") or "",
                "doc_format": doc["doc_format"],
                "evidence_grade": doc["evidence_grade"],
                "source_url": doc["source_url"],
                "published_at": doc["published_at"],
                "text": text,
                "excerpt": doc["excerpt"],
                "warning": warning,
                "relations": rels,
            }

    def get_entity_detail(self, entity_id: str) -> dict[str, Any] | None:
        with self.connect() as con:
            row = con.execute(
                "SELECT * FROM organizations_and_players WHERE entity_id = ?", (entity_id,)
            ).fetchone()
            if not row:
                return None
            ent = self._row_to_entity(row)
            docs = [
                dict(d)
                for d in con.execute(
                    "SELECT doc_id, title, doc_format, evidence_grade, published_at, excerpt FROM documents WHERE entity_id = ? ORDER BY doc_id LIMIT 40",
                    (entity_id,),
                ).fetchall()
            ]
            # Relations by direct entity_id OR linked_entity_ids OR explicit entity.linked_rel_ids
            rel_rows = con.execute(
                """
                SELECT r.*, e.name AS entity_name, d.title AS doc_title
                FROM hlg_relations r
                LEFT JOIN organizations_and_players e ON e.entity_id = r.entity_id
                LEFT JOIN documents d ON d.doc_id = r.doc_id
                WHERE r.entity_id = ? OR r.linked_entity_ids_json LIKE ?
                ORDER BY r.is_high_signal DESC, r.confidence DESC
                LIMIT 40
                """,
                (entity_id, f'%"{entity_id}"%'),
            ).fetchall()
            rels = [self._row_to_relation(r) for r in rel_rows]
            seen_rids = {r["rel_id"] for r in rels}
            ent_linked = [str(x) for x in (ent.get("linked_rel_ids") or []) if str(x) not in seen_rids]
            if ent_linked:
                qm = ",".join("?" for _ in ent_linked[:24])
                extra_rows = con.execute(
                    f"""
                    SELECT r.*, e.name AS entity_name, d.title AS doc_title
                    FROM hlg_relations r
                    LEFT JOIN organizations_and_players e ON e.entity_id = r.entity_id
                    LEFT JOIN documents d ON d.doc_id = r.doc_id
                    WHERE r.rel_id IN ({qm})
                    ORDER BY r.is_high_signal DESC, r.confidence DESC
                    """,
                    ent_linked[:24],
                ).fetchall()
                rels.extend(self._row_to_relation(r) for r in extra_rows)
            return {"entity": ent, "documents": docs, "relations": rels}

    def search_documents(
        self,
        q: str = "",
        track_id: str = "",
        entity_id: str = "",
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Full corpus document search — completely fixes BUG-02 (no 60-doc truncation)."""
        with self.connect() as con:
            wheres = ["1=1"]
            params: list[Any] = []
            if q.strip():
                like = f"%{q.strip()}%"
                wheres.append("(d.title LIKE ? OR d.excerpt LIKE ? OR e.name LIKE ? OR d.doc_id LIKE ?)")
                params.extend([like, like, like, like])
            if track_id.strip():
                wheres.append("d.track_ids_json LIKE ?")
                params.append(f'%"{track_id.strip()}"%')
            if entity_id.strip():
                wheres.append("d.entity_id = ?")
                params.append(entity_id.strip())
            where_sql = " AND ".join(wheres)
            total = con.execute(
                f"SELECT COUNT(*) FROM documents d LEFT JOIN organizations_and_players e ON e.entity_id = d.entity_id WHERE {where_sql}",
                params,
            ).fetchone()[0]
            rows = con.execute(
                f"""
                SELECT d.doc_id, d.title, d.entity_id, e.name AS entity_name, d.doc_format,
                       d.evidence_grade, d.published_at, d.excerpt, d.track_ids_json
                FROM documents d
                LEFT JOIN organizations_and_players e ON e.entity_id = d.entity_id
                WHERE {where_sql}
                ORDER BY d.ingested_at DESC, d.doc_id
                LIMIT ? OFFSET ?
                """,
                [*params, limit, offset],
            ).fetchall()
            items = []
            for r in rows:
                d = dict(r)
                d["track_ids"] = jload(d.pop("track_ids_json"), [])
                items.append(d)
            return {"total": total, "items": items}

    def explore_corpus(
        self,
        q: str = "",
        domain_id: str = "",
        relation_type: str = "",
        evidence_grade: str = "",
        track_id: str = "",
        limit: int = 40,
    ) -> dict[str, Any]:
        with self.connect() as con:
            domains = [dict(r) for r in con.execute("SELECT * FROM domains ORDER BY is_extended, CAST(domain_id AS INTEGER), domain_id").fetchall()]
            entities = [
                self._row_to_entity(r)
                for r in con.execute(
                    "SELECT * FROM organizations_and_players ORDER BY entity_type, relation_count DESC, name LIMIT 80"
                ).fetchall()
            ]
            wheres = ["r.status = 'active'"]
            params: list[Any] = []
            if q.strip():
                like = f"%{q.strip()}%"
                wheres.append("(r.source_cn LIKE ? OR r.target_cn LIKE ? OR r.explanation_cn LIKE ? OR e.name LIKE ?)")
                params.extend([like, like, like, like])
            if domain_id.strip():
                wheres.append("r.domain_id = ?")
                params.append(domain_id.strip())
            if relation_type.strip():
                wheres.append("r.relation_type = ?")
                params.append(relation_type.strip())
            if evidence_grade.strip():
                wheres.append("r.evidence_grade LIKE ?")
                params.append(f"{evidence_grade.strip()}%")
            if track_id.strip():
                wheres.append("r.track_ids_json LIKE ?")
                params.append(f'%"{track_id.strip()}"%')
            where_sql = " AND ".join(wheres)
            total_rels = con.execute(
                f"SELECT COUNT(*) FROM hlg_relations r LEFT JOIN organizations_and_players e ON e.entity_id = r.entity_id WHERE {where_sql}",
                params,
            ).fetchone()[0]
            rels = [
                self._row_to_relation(r)
                for r in con.execute(
                    f"""
                    SELECT r.*, e.name AS entity_name, d.title AS doc_title
                    FROM hlg_relations r
                    LEFT JOIN organizations_and_players e ON e.entity_id = r.entity_id
                    LEFT JOIN documents d ON d.doc_id = r.doc_id
                    WHERE {where_sql}
                    ORDER BY r.is_high_signal DESC, r.confidence DESC
                    LIMIT ?
                    """,
                    [*params, limit],
                ).fetchall()
            ]
            # Domain counts
            dom_counts = {
                r["domain_id"]: r["cnt"]
                for r in con.execute("SELECT domain_id, COUNT(*) AS cnt FROM hlg_relations WHERE status = 'active' GROUP BY domain_id").fetchall()
            }
            for dm in domains:
                dm["relation_count"] = dom_counts.get(dm["domain_id"], 0)
            return {
                "domains": domains,
                "entities": entities,
                "total_relations": total_rels,
                "relations": rels,
                "rel_meta": REL_META,
            }

    def explore_corpus_full(
        self,
        q: str = "",
        domain_id: str = "",
        org_group: str = "",
        relation_type: str = "",
        high_signal_only: bool = False,
        track_id: str = "",
        limit: int = 30,
    ) -> dict[str, Any]:
        """Full v3.2+AI4M HLG Explorer: 4 KPI stats, 26-domain heatmap, org-group & 8-rel counts, 3-tier subgraph & debate clusters."""
        with self.connect() as con:
            self._ensure_v41_columns(con)
            doc_cnt = con.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
            org_cnt = con.execute("SELECT COUNT(*) FROM organizations_and_players").fetchone()[0]
            rel_cnt = con.execute("SELECT COUNT(*) FROM hlg_relations WHERE status = 'active'").fetchone()[0]
            domains = [
                dict(r)
                for r in con.execute(
                    "SELECT * FROM domains ORDER BY is_extended, CASE WHEN domain_id GLOB '[0-9]*' THEN CAST(domain_id AS INTEGER) ELSE 999 END, domain_id"
                ).fetchall()
            ]
            # Per-domain full stats (doc_count, rel_count, challenge_count, support_count)
            d_stats: dict[str, dict[str, int]] = {}
            for r in con.execute(
                """
                SELECT domain_id,
                       COUNT(*) AS rel_count,
                       COUNT(DISTINCT doc_id) AS doc_count,
                       SUM(CASE WHEN relation_type IN ('Challenges', 'Shifts-Constraint') THEN 1 ELSE 0 END) AS challenge_count,
                       SUM(CASE WHEN is_high_signal = 1 THEN 1 ELSE 0 END) AS signal_count
                FROM hlg_relations
                WHERE status = 'active'
                GROUP BY domain_id
                """
            ).fetchall():
                d_stats[str(r["domain_id"])] = {
                    "rel_count": r["rel_count"] or 0,
                    "doc_count": r["doc_count"] or 0,
                    "challenge_count": r["challenge_count"] or 0,
                    "signal_count": r["signal_count"] or 0,
                }
            core_covered = 0
            for dm in domains:
                st = d_stats.get(str(dm["domain_id"]), {"rel_count": 0, "doc_count": 0, "challenge_count": 0, "signal_count": 0})
                dm.update(st)
                if not dm["is_extended"] and st["rel_count"] > 0:
                    core_covered += 1

            # Base filter (domain + org_group + track_id + q) to compute exact 8-rel type counts
            base_w = ["r.status = 'active'"]
            base_p: list[Any] = []
            if domain_id.strip():
                base_w.append("r.domain_id = ?")
                base_p.append(domain_id.strip())
            if org_group.strip():
                base_w.append("e.org_group = ?")
                base_p.append(org_group.strip())
            if track_id.strip():
                base_w.append("r.track_ids_json LIKE ?")
                base_p.append(f'%"{track_id.strip()}"%')
            if q.strip():
                like = f"%{q.strip()}%"
                base_w.append("(r.source_cn LIKE ? OR r.target_cn LIKE ? OR r.explanation_cn LIKE ? OR e.name LIKE ?)")
                base_p.extend([like, like, like, like])
            base_sql = " AND ".join(base_w)

            rel_type_counts = {"all": 0, "high_signal": 0}
            for rt in VALID_REL_TYPES:
                rel_type_counts[rt] = 0
            for rr in con.execute(
                f"""
                SELECT r.relation_type, COUNT(*) AS cnt, SUM(CASE WHEN r.is_high_signal = 1 THEN 1 ELSE 0 END) AS hs
                FROM hlg_relations r
                LEFT JOIN organizations_and_players e ON e.entity_id = r.entity_id
                WHERE {base_sql}
                GROUP BY r.relation_type
                """,
                base_p,
            ).fetchall():
                rel_type_counts[rr["relation_type"]] = rr["cnt"]
                rel_type_counts["all"] += rr["cnt"]
                rel_type_counts["high_signal"] += rr["hs"] or 0

            # Org groups summary
            org_groups = [
                dict(r)
                for r in con.execute(
                    """
                    SELECT COALESCE(NULLIF(e.org_group, ''), 'OTHER') AS org_group,
                           COALESCE(NULLIF(e.org_group_label, ''), '其它机构') AS label,
                           COUNT(*) AS rel_count
                    FROM hlg_relations r
                    LEFT JOIN organizations_and_players e ON e.entity_id = r.entity_id
                    WHERE r.status = 'active'
                    GROUP BY COALESCE(NULLIF(e.org_group, ''), 'OTHER')
                    ORDER BY rel_count DESC
                    """
                ).fetchall()
            ]

            # Apply relation_type / high_signal_only filter for final list & 3-tier connected subgraph
            full_w = list(base_w)
            full_p = list(base_p)
            if relation_type.strip():
                full_w.append("r.relation_type = ?")
                full_p.append(relation_type.strip())
            if high_signal_only:
                full_w.append("r.is_high_signal = 1")
            full_sql = " AND ".join(full_w)

            filtered_total = con.execute(
                f"SELECT COUNT(*) FROM hlg_relations r LEFT JOIN organizations_and_players e ON e.entity_id = r.entity_id WHERE {full_sql}",
                full_p,
            ).fetchone()[0]

            # Top 6 debate clusters by target_key in current filter
            clusters = [
                dict(r)
                for r in con.execute(
                    f"""
                    SELECT r.target_key, r.target_cn,
                           COUNT(*) AS edge_count,
                           SUM(CASE WHEN r.relation_type IN ('Challenges', 'Shifts-Constraint') THEN 1 ELSE 0 END) AS challenge_count,
                           COUNT(DISTINCT r.entity_id) AS org_count
                    FROM hlg_relations r
                    LEFT JOIN organizations_and_players e ON e.entity_id = r.entity_id
                    WHERE {full_sql}
                    GROUP BY r.target_key
                    ORDER BY challenge_count DESC, edge_count DESC
                    LIMIT 6
                    """,
                    full_p,
                ).fetchall()
            ]

            # Fetch diverse 3-tier graph relations (prioritize T3->T2 & T2->T1 connected chains with challenges + validates)
            raw_pool = [
                self._row_to_relation(r)
                for r in con.execute(
                    f"""
                    SELECT r.*, e.name AS entity_name, e.org_group AS org_group, e.org_group_label AS org_group_label, d.title AS doc_title
                    FROM hlg_relations r
                    LEFT JOIN organizations_and_players e ON e.entity_id = r.entity_id
                    LEFT JOIN documents d ON d.doc_id = r.doc_id
                    WHERE {full_sql}
                    ORDER BY
                        CASE WHEN r.rationale_tau_json != '{{}}' THEN 0 ELSE 1 END,
                        r.is_high_signal DESC,
                        CASE WHEN r.relation_type IN ('Challenges', 'Shifts-Constraint', 'Validates') THEN 0 ELSE 1 END,
                        r.confidence DESC
                    LIMIT 80
                    """,
                    full_p,
                ).fetchall()
            ]
            # Pick balanced 3-tier subgraph (<= 14 edges) so T3, T2, T1 lanes are rich and legible
            graph_rels = []
            seen_pairs = set()
            for want_layer in ("T3", "T1", "T2"):
                for rr in raw_pool:
                    if len(graph_rels) >= 14:
                        break
                    pair = (rr["source_key"], rr["target_key"], rr["relation_type"])
                    if pair in seen_pairs:
                        continue
                    if rr["source_layer"] == want_layer or rr["target_layer"] == want_layer:
                        seen_pairs.add(pair)
                        graph_rels.append(rr)
                        if len([x for x in graph_rels if x["source_layer"] == want_layer or x["target_layer"] == want_layer]) >= 5:
                            break
            for rr in raw_pool:
                if len(graph_rels) >= 14:
                    break
                pair = (rr["source_key"], rr["target_key"], rr["relation_type"])
                if pair not in seen_pairs:
                    seen_pairs.add(pair)
                    graph_rels.append(rr)

            entities = [
                self._row_to_entity(r)
                for r in con.execute(
                    "SELECT * FROM organizations_and_players ORDER BY relation_count DESC, entity_type, name LIMIT 100"
                ).fetchall()
            ]

            return {
                "stats": {
                    "doc_count": doc_cnt,
                    "org_count": org_cnt,
                    "relation_count": rel_cnt,
                    "domain_count": len(domains),
                    "core_covered": core_covered,
                },
                "domains": domains,
                "org_groups": org_groups,
                "rel_type_counts": rel_type_counts,
                "filtered_total": filtered_total,
                "debate_clusters": clusters,
                "graph_relations": graph_rels,
                "relations": raw_pool[:limit],
                "entities": entities,
                "rel_meta": REL_META,
            }

    def expand_relations_one_hop(self, seed_rel_ids: list[str], limit: int = 16) -> dict[str, Any]:
        """+1 Hop dynamic graph extension from locked conclusion edges (v3.2 crown jewel)."""
        seed_rel_ids = [str(x).strip() for x in seed_rel_ids if str(x).strip()]
        if not seed_rel_ids:
            return {"expanded_relations": [], "added_count": 0}
        with self.connect() as con:
            self._ensure_v41_columns(con)
            qm = ",".join("?" for _ in seed_rel_ids)
            seeds = con.execute(
                f"SELECT rel_id, source_key, target_key FROM hlg_relations WHERE rel_id IN ({qm})",
                seed_rel_ids,
            ).fetchall()
            node_keys = list({k for s in seeds for k in (s["source_key"], s["target_key"]) if k})
            if not node_keys:
                return {"expanded_relations": [], "added_count": 0}
            nk_qm = ",".join("?" for _ in node_keys)
            rows = con.execute(
                f"""
                SELECT r.*, e.name AS entity_name, e.org_group AS org_group, e.org_group_label AS org_group_label, d.title AS doc_title
                FROM hlg_relations r
                LEFT JOIN organizations_and_players e ON e.entity_id = r.entity_id
                LEFT JOIN documents d ON d.doc_id = r.doc_id
                WHERE r.status = 'active'
                  AND r.rel_id NOT IN ({qm})
                  AND (r.source_key IN ({nk_qm}) OR r.target_key IN ({nk_qm}))
                ORDER BY r.is_high_signal DESC, CASE WHEN r.relation_type IN ('Challenges', 'Shifts-Constraint', 'Validates') THEN 0 ELSE 1 END, r.confidence DESC
                LIMIT ?
                """,
                [*seed_rel_ids, *node_keys, *node_keys, limit],
            ).fetchall()
            rels = [self._row_to_relation(r) for r in rows]
            return {"expanded_relations": rels, "added_count": len(rels)}

    def verify_relation(self, rel_id: str, verification_status: str) -> dict[str, Any]:
        if verification_status not in ("verified", "flagged", "unverified"):
            raise ValueError("无效的复核状态")
        with self.connect() as con:
            self._ensure_v41_columns(con)
            cur = con.execute(
                "UPDATE hlg_relations SET verification_status = ? WHERE rel_id = ?",
                (verification_status, rel_id),
            )
            if cur.rowcount == 0:
                raise ValueError("未找到该逻辑关系边")
        return {"rel_id": rel_id, "verification_status": verification_status}

    def compare_orgs(self, entity_a: str, entity_b: str) -> dict[str, Any]:
        """Dual-Org Side-by-Side Comparison Matrix (v3.2 Explorer tab 2)."""
        da = self.get_entity_detail(entity_a)
        db = self.get_entity_detail(entity_b)
        if not da or not db:
            raise ValueError("未找到所选对标机构或公司")
        doms_a = {r["domain_id"] for r in da["relations"] if r.get("domain_id")}
        doms_b = {r["domain_id"] for r in db["relations"] if r.get("domain_id")}
        shared_domains = sorted(doms_a & doms_b)
        keys_a = {k for r in da["relations"] for k in (r["source_cn"], r["target_cn"])}
        keys_b = {k for r in db["relations"] for k in (r["source_cn"], r["target_cn"])}
        shared_concepts = sorted(keys_a & keys_b)[:10]

        def _pack(d: dict) -> dict:
            rels = d["relations"]
            sup = [r for r in rels if r["relation_type"] in ("Validates", "Operationalizes", "Signals", "Emerges-From")]
            chg = [r for r in rels if r["relation_type"] in ("Challenges", "Shifts-Constraint")]
            return {
                "entity": d["entity"],
                "total_relations": len(rels),
                "support_count": len(sup),
                "challenge_count": len(chg),
                "supports": sup[:10],
                "challenges": chg[:10],
            }

        return {
            "left": _pack(da),
            "right": _pack(db),
            "shared_domains": shared_domains,
            "shared_concepts": shared_concepts,
        }

    def global_search(self, q: str) -> dict[str, Any]:
        q = q.strip()
        if not q:
            return {"blocks": [], "relations": [], "documents": [], "entities": []}
        like = f"%{q}%"
        with self.connect() as con:
            blocks = [
                dict(r)
                for r in con.execute(
                    """
                    SELECT b.block_id, b.topic_id, b.slot_label, b.headline, b.summary, b.status,
                           t.track_id, t.stage_id, t.title AS topic_title, tr.name AS track_name
                    FROM conclusion_blocks b
                    JOIN topics t ON t.topic_id = b.topic_id
                    JOIN tracks tr ON tr.track_id = t.track_id
                    WHERE b.headline LIKE ? OR b.summary LIKE ? OR t.title LIKE ?
                    LIMIT 16
                    """,
                    (like, like, like),
                ).fetchall()
            ]
            relations = [
                self._row_to_relation(r)
                for r in con.execute(
                    """
                    SELECT r.*, e.name AS entity_name, d.title AS doc_title
                    FROM hlg_relations r
                    LEFT JOIN organizations_and_players e ON e.entity_id = r.entity_id
                    LEFT JOIN documents d ON d.doc_id = r.doc_id
                    WHERE r.source_cn LIKE ? OR r.target_cn LIKE ? OR r.explanation_cn LIKE ?
                    ORDER BY r.is_high_signal DESC, r.confidence DESC
                    LIMIT 16
                    """,
                    (like, like, like),
                ).fetchall()
            ]
            documents = [
                dict(r)
                for r in con.execute(
                    """
                    SELECT d.doc_id, d.title, d.evidence_grade, d.doc_format, e.name AS entity_name
                    FROM documents d
                    LEFT JOIN organizations_and_players e ON e.entity_id = d.entity_id
                    WHERE d.title LIKE ? OR d.excerpt LIKE ?
                    LIMIT 12
                    """,
                    (like, like),
                ).fetchall()
            ]
            entities = [
                self._row_to_entity(r)
                for r in con.execute(
                    "SELECT * FROM organizations_and_players WHERE name LIKE ? OR en_name LIKE ? OR profile_fact LIKE ? LIMIT 10",
                    (like, like, like),
                ).fetchall()
            ]
            return {"blocks": blocks, "relations": relations, "documents": documents, "entities": entities}

    # ------------------------------------------------------------------
    # Controlled Editing, Gate 2 Approval & Immutable Version History
    # ------------------------------------------------------------------
    def create_track(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Create a new independent track. NEVER silently binds doc_relations[0] (fixes BUG-04)."""
        tid = payload.get("track_id") or f"custom-{uuid.uuid4().hex[:8]}"
        stage_id = f"{tid}-s1"
        topic_id = f"{tid}-1-1"
        selected_rels = [str(r) for r in (payload.get("source_rel_ids") or []) if str(r).strip()]
        init_status = "contested" if selected_rels else "gap"
        gap_note = "" if selected_rels else "新建研究议题尚未挂载一手依据，待补采或通过「投入资料」自动关联。"
        with self.connect() as con:
            max_sort = con.execute("SELECT COALESCE(MAX(sort_order), 0) FROM tracks").fetchone()[0]
            con.execute(
                """
                INSERT INTO tracks (track_id, name, tag, question, short_verdict, status, decision_line, stop_condition, review_trigger, sort_order)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tid,
                    payload["name"].strip(),
                    payload.get("tag", "新战略议题").strip(),
                    payload["question"].strip(),
                    payload.get("short_verdict", "初始判断已立项，待补齐多源证据验证").strip(),
                    init_status,
                    payload.get("decision_line", "战略待决：明确该议题的核心资源配置选项与边界。").strip(),
                    payload.get("stop_condition", "停止/转向条件：待立项闸门补充可量化止损阈值。").strip(),
                    payload.get("review_trigger", "下次回溯节点：完成首批多源情报采集后复审。").strip(),
                    max_sort + 1,
                ),
            )
            con.execute(
                """
                INSERT INTO stages (stage_id, track_id, code, label, question, short_verdict, theory_name, split_rationale, theory_rel_ids_json, status, sort_order)
                VALUES (?, ?, '01', ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    stage_id,
                    tid,
                    payload.get("stage_label", "核心问题与前提").strip(),
                    payload["question"].strip(),
                    payload.get("short_verdict", "初始研究判断").strip(),
                    payload.get("theory_name", "待通过「拓展研究视角」补全理论拆解依据").strip(),
                    payload.get("split_rationale", "初始立项阶段，建议触发视角拓展拆解正交子问题。").strip(),
                    jdump(selected_rels),
                    init_status,
                ),
            )
            raw_topic_title = (payload.get("topic_title") or payload["question"] or payload["name"]).strip()
            if raw_topic_title.endswith("?"):
                raw_topic_title = raw_topic_title[:-1] + "？"
            elif raw_topic_title and not raw_topic_title.endswith("？"):
                raw_topic_title = f"{raw_topic_title}？"
            con.execute(
                """
                INSERT INTO topics (topic_id, track_id, stage_id, code, title, short_verdict, split_dimension, status, sort_order)
                VALUES (?, ?, ?, '1.1', ?, ?, '初始核心子题', ?, 1)
                """,
                (
                    topic_id,
                    tid,
                    stage_id,
                    raw_topic_title,
                    payload.get("short_verdict", "初始研究判断").strip(),
                    init_status,
                ),
            )
            con.execute(
                """
                INSERT INTO conclusion_blocks (block_id, topic_id, slot_type, slot_label, version_no, status, headline, summary, gap_note, source_rel_ids_json, updated_by)
                VALUES (?, ?, 'verdict', '核心结论', 1, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"{topic_id}:verdict",
                    topic_id,
                    init_status,
                    payload.get("initial_headline") or payload.get("short_verdict") or "初始立项判断（待补充多源证据）",
                    payload.get("initial_summary") or "该议题由人工立项创建，建议通过「拓展研究视角」或「投入资料」补全正反证据。",
                    gap_note,
                    jdump(selected_rels),
                    payload.get("actor", "Austin"),
                ),
            )
        return {"track_id": tid, "stage_id": stage_id, "topic_id": topic_id, "source_rel_ids": selected_rels}

    def create_track_from_scaffold(self, payload: dict[str, Any], scaffold: dict[str, Any]) -> dict[str, Any]:
        """Create a brand-new strategic question track with AI/framework scaffolded stages & L1 sub-questions (still zero fake relations!)."""
        tid = payload.get("track_id") or f"custom-{uuid.uuid4().hex[:8]}"
        first_stage_id = ""
        first_topic_id = ""
        stages_in = scaffold.get("stages") or []
        if not stages_in:
            return self.create_track(payload)
        with self.connect() as con:
            self._ensure_v41_columns(con)
            max_sort = con.execute("SELECT COALESCE(MAX(sort_order), 0) FROM tracks").fetchone()[0]
            con.execute(
                """
                INSERT INTO tracks (track_id, name, tag, question, short_verdict, status, decision_line, stop_condition, review_trigger, sort_order)
                VALUES (?, ?, ?, ?, ?, 'gap', ?, ?, ?, ?)
                """,
                (
                    tid,
                    payload["name"].strip(),
                    (payload.get("tag") or "新研究问题").strip(),
                    payload["question"].strip(),
                    (payload.get("short_verdict") or scaffold.get("short_verdict") or "初始框架已拆解，待补一手证据").strip(),
                    (payload.get("decision_line") or scaffold.get("decision_line") or "战略待决：明确该问题的核心切入选项与验证门槛。").strip(),
                    (payload.get("stop_condition") or scaffold.get("stop_condition") or "停止/转向条件：待立项补充定量止损阈值。").strip(),
                    "下次回溯节点：完成首批一手证据采集与关键子问题验证后复审。",
                    max_sort + 1,
                ),
            )
            for s_idx, st in enumerate(stages_in, start=1):
                sid = f"{tid}-s{s_idx}"
                if not first_stage_id:
                    first_stage_id = sid
                con.execute(
                    """
                    INSERT INTO stages (stage_id, track_id, code, label, question, short_verdict, theory_name, split_rationale, theory_rel_ids_json, status, sort_order)
                    VALUES (?, ?, ?, ?, ?, ?, 'MECE 战略框架拆解', ?, '[]', 'gap', ?)
                    """,
                    (
                        sid,
                        tid,
                        st.get("code") or f"{s_idx:02d}",
                        st.get("label") or f"阶段 {s_idx}",
                        st.get("question") or payload["question"],
                        st.get("short_verdict") or "待结合下级子问题实证后形成阶段定论",
                        st.get("split_rationale") or "结构化拆解为互不重叠的子问题。",
                        s_idx,
                    ),
                )
                for t_idx, tp in enumerate(st.get("topics") or [], start=1):
                    tpid = f"{tid}-{s_idx}-{t_idx}"
                    if not first_topic_id:
                        first_topic_id = tpid
                    con.execute(
                        """
                        INSERT INTO topics (topic_id, track_id, stage_id, parent_topic_id, depth, drill_stopped, stop_reason, code, title, short_verdict, split_dimension, status, sort_order)
                        VALUES (?, ?, ?, NULL, 1, 0, '', ?, ?, ?, ?, 'gap', ?)
                        """,
                        (
                            tpid,
                            tid,
                            sid,
                            f"{s_idx}.{t_idx}",
                            tp.get("title") or f"子问题 {s_idx}.{t_idx}",
                            tp.get("short_verdict") or "",
                            tp.get("split_dimension") or "核心追问",
                            (s_idx - 1) * 10 + t_idx,
                        ),
                    )
                    con.execute(
                        """
                        INSERT INTO conclusion_blocks (block_id, topic_id, slot_type, slot_label, version_no, status, headline, summary, gap_note, source_rel_ids_json, updated_by)
                        VALUES (?, ?, 'verdict', '核心结论', 1, 'gap', ?, ?, '新建研究问题尚未挂载外部核实文献，可通过「投入资料」或「问战略参谋」补全证据。', '[]', ?)
                        """,
                        (
                            f"{tpid}:verdict",
                            tpid,
                            tp.get("headline") or tp.get("title") or "初始待验证判断",
                            tp.get("summary") or "待补充多源证据。",
                            payload.get("actor", "Austin"),
                        ),
                    )
                    if tp.get("counter_headline") or tp.get("counter_summary"):
                        con.execute(
                            """
                            INSERT INTO conclusion_blocks (block_id, topic_id, slot_type, slot_label, version_no, status, headline, summary, gap_note, source_rel_ids_json, updated_by)
                            VALUES (?, ?, 'counter', '反面风险与边界', 1, 'challenged', ?, ?, '', '[]', ?)
                            """,
                            (
                                f"{tpid}:counter",
                                tpid,
                                tp.get("counter_headline") or "需检验的反向假设",
                                tp.get("counter_summary") or "在拿到实证前保留谨慎边界。",
                                payload.get("actor", "Austin"),
                            ),
                        )
        return {"track_id": tid, "stage_id": first_stage_id, "topic_id": first_topic_id, "source_rel_ids": []}

    def _persist_deep_docs_and_edges(
        self,
        con: sqlite3.Connection,
        track_id: str,
        documents: list[dict[str, Any]],
        hlg_edges: list[dict[str, Any]],
    ) -> list[str]:
        """Persist uploaded/pasted docs & newly extracted/synthesized HLG edges into SQLite."""
        persisted_rel_ids: list[str] = []
        valid_doc_ids: set[str] = set()
        doc_id_remap: dict[str, str] = {}
        for d in documents or []:
            raw_did = d.get("id") or f"DR-DOC-{uuid.uuid4().hex[:8]}"
            # Always scope custom track docs so shared sample/intake IDs never overwrite another track's doc row
            did = f"{track_id[-8:]}-{raw_did}" if not str(raw_did).startswith(track_id[-8:]) else str(raw_did)
            doc_id_remap[str(raw_did)] = did
            title = (d.get("name") or d.get("title") or did).strip()
            raw = (d.get("text") or d.get("raw_text") or title).strip()
            grade = d.get("evidence_grade") or "B-机构自报"
            fmt = d.get("doc_format") or "md"
            con.execute(
                """
                INSERT OR REPLACE INTO documents
                (doc_id, entity_id, track_ids_json, title, source_url, storage_path, doc_format, content_hash, full_text, excerpt, evidence_grade, published_at)
                VALUES (?, NULL, ?, ?, '', '', ?, ?, ?, ?, ?, date('now'))
                """,
                (did, jdump([track_id]), title, fmt, uuid.uuid4().hex[:16], raw[:24000], raw[:400], grade),
            )
            try:
                con.execute("DELETE FROM documents_fts WHERE doc_id = ?", (did,))
                con.execute(
                    "INSERT INTO documents_fts (doc_id, title, excerpt, full_text) VALUES (?, ?, ?, ?)",
                    (did, title, raw[:400], raw[:16000]),
                )
            except Exception:
                pass
            valid_doc_ids.add(did)

        for e in hlg_edges or []:
            rid = e["rel_id"]
            persisted_rel_ids.append(rid)
            if e.get("existing"):
                continue
            src_key = e.get("source_key") or f"DR:{track_id[-6:]}:{e.get('source_layer', 'T1')}:{e.get('source_cn', '')[:20]}"
            tgt_key = e.get("target_key") or f"DR:{track_id[-6:]}:{e.get('target_layer', 'T2')}:{e.get('target_cn', '')[:20]}"
            rtype = e.get("relation_type") if e.get("relation_type") in VALID_REL_TYPES else "Signals"
            meta = REL_META.get(rtype, {})
            dom_id = str(e.get("domain_id") or "10")
            for ck, cn, lay in (
                (src_key, e.get("source_cn", "概念节点"), e.get("source_layer", "T1")),
                (tgt_key, e.get("target_cn", "议题锚点"), e.get("target_layer", "T2")),
            ):
                con.execute(
                    """
                    INSERT OR IGNORE INTO hlg_nodes (node_id, canonical_key, layer, label_cn, domain_ids_json, track_ids_json, degree)
                    VALUES (?, ?, ?, ?, ?, ?, 1)
                    """,
                    (f"N-{uuid.uuid4().hex[:8]}", ck, lay if lay in ("T1", "T2", "T3") else "T2", cn, jdump([dom_id]), jdump([track_id])),
                )
            raw_edge_doc_id = e.get("doc_id") or None
            doc_id = doc_id_remap.get(str(raw_edge_doc_id), raw_edge_doc_id) if raw_edge_doc_id else None
            if doc_id and doc_id not in valid_doc_ids:
                exists = con.execute("SELECT 1 FROM documents WHERE doc_id = ?", (doc_id,)).fetchone()
                if not exists:
                    doc_id = None
            con.execute(
                """
                INSERT OR REPLACE INTO hlg_relations (
                    rel_id, doc_id, entity_id, domain_id, track_ids_json,
                    source_key, source_cn, source_layer, target_key, target_cn, target_layer,
                    relation_type, stance, is_high_signal, evidence_grade, confidence,
                    explanation_cn, quote_snippet, rationale_tau_json, status
                ) VALUES (?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')
                """,
                (
                    rid,
                    doc_id,
                    dom_id,
                    jdump([track_id]),
                    src_key,
                    e.get("source_cn", ""),
                    e.get("source_layer", "T1"),
                    tgt_key,
                    e.get("target_cn", ""),
                    e.get("target_layer", "T2"),
                    rtype,
                    meta.get("stance", "neutral"),
                    1 if meta.get("high_signal", True) else 0,
                    e.get("evidence_grade") or "D-内部观点",
                    float(e.get("confidence") or 0.80),
                    e.get("explanation_cn", ""),
                    e.get("quote_snippet", ""),
                    jdump(e.get("rationale_tau") or {}),
                ),
            )
        return persisted_rel_ids

    def create_deep_research_track(
        self,
        *,
        track_payload: dict[str, Any],
        documents: list[dict[str, Any]],
        hlg_edges: list[dict[str, Any]],
        blueprint: dict[str, Any],
        research_trace: dict[str, Any],
    ) -> dict[str, Any]:
        """Atomically persist a full v5.5 Deep Research Track: docs + 8-15 HLG edges + 3 stages + 6-8 Q&A topics (incl. L2) + 4 blocks/topic + H_A/H_B + conflicts + proposals + trace."""
        tid = track_payload.get("track_id") or f"custom-{uuid.uuid4().hex[:8]}"
        actor = track_payload.get("actor") or "Austin"
        first_stage_id = ""
        first_topic_id = ""
        code_to_topic_id: dict[str, str] = {}

        with self.connect() as con:
            self._ensure_v41_columns(con)
            max_sort = con.execute("SELECT COALESCE(MAX(sort_order), 0) FROM tracks").fetchone()[0]
            con.execute(
                """
                INSERT INTO tracks (track_id, name, tag, question, short_verdict, status, decision_line, stop_condition, review_trigger, sort_order)
                VALUES (?, ?, ?, ?, ?, 'contested', ?, ?, ?, ?)
                """,
                (
                    tid,
                    track_payload["name"].strip(),
                    (track_payload.get("tag") or "深研新议题").strip(),
                    track_payload["question"].strip(),
                    track_payload.get("short_verdict", "").strip(),
                    track_payload.get("decision_line", "").strip(),
                    track_payload.get("stop_condition", "").strip(),
                    track_payload.get("review_trigger", "").strip(),
                    max_sort + 1,
                ),
            )

            persisted_rids = self._persist_deep_docs_and_edges(con, tid, documents, hlg_edges)

            # Persist stages, topics (L1 + L2), 4 conclusion blocks & competing hypotheses
            sort_cursor = 0
            for s_idx, st in enumerate(blueprint.get("stages") or [], start=1):
                sid = f"{tid}-s{s_idx}"
                if not first_stage_id:
                    first_stage_id = sid
                con.execute(
                    """
                    INSERT INTO stages (stage_id, track_id, code, label, question, short_verdict, theory_name, split_rationale, theory_rel_ids_json, status, sort_order)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'contested', ?)
                    """,
                    (
                        sid,
                        tid,
                        st.get("code") or f"{s_idx:02d}",
                        st.get("label") or f"阶段 {s_idx}",
                        st.get("question") or track_payload["question"],
                        st.get("short_verdict") or "",
                        st.get("theory_name") or "MECE 战略框架 × HLG 因果拆解",
                        st.get("split_rationale") or "",
                        jdump(st.get("theory_rel_ids") or persisted_rids[:3]),
                        s_idx,
                    ),
                )
                for tp in st.get("topics") or []:
                    sort_cursor += 1
                    t_code = str(tp.get("code") or f"{s_idx}.{sort_cursor}")
                    depth = int(tp.get("depth") or 1)
                    parent_code = str(tp.get("parent_code") or "").strip()
                    parent_tid = code_to_topic_id.get(parent_code) if (depth >= 2 and parent_code) else None
                    if not parent_tid:
                        depth = 1
                    safe_code = re.sub(r"[^0-9a-zA-Z]+", "-", t_code).strip("-") or str(sort_cursor)
                    tpid = f"{tid}-{safe_code}"
                    if tpid in set(code_to_topic_id.values()):
                        tpid = f"{tpid}-{sort_cursor}"
                    code_to_topic_id[t_code] = tpid
                    if not first_topic_id:
                        first_topic_id = tpid

                    con.execute(
                        """
                        INSERT INTO topics (topic_id, track_id, stage_id, parent_topic_id, depth, drill_stopped, stop_reason, code, title, short_verdict, split_dimension, status, sort_order)
                        VALUES (?, ?, ?, ?, ?, 0, '', ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            tpid,
                            tid,
                            sid,
                            parent_tid,
                            depth,
                            t_code,
                            tp["title"],
                            tp.get("short_verdict") or "",
                            tp.get("split_dimension") or "核心追问",
                            tp.get("status") or "contested",
                            sort_cursor,
                        ),
                    )
                    for blk in tp.get("blocks") or []:
                        slot_type = blk["slot_type"]
                        con.execute(
                            """
                            INSERT INTO conclusion_blocks (
                                block_id, topic_id, slot_type, slot_label, version_no, status,
                                headline, summary, gap_note, source_rel_ids_json, support_rel_ids_json, challenge_rel_ids_json, updated_by
                            ) VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                f"{tpid}:{slot_type}",
                                tpid,
                                slot_type,
                                blk.get("slot_label") or slot_type,
                                blk.get("status") or "contested",
                                blk.get("headline") or "",
                                blk.get("summary") or "",
                                blk.get("gap_note") or "",
                                jdump(blk.get("source_rel_ids") or []),
                                jdump(blk.get("support_rel_ids") or []),
                                jdump(blk.get("challenge_rel_ids") or []),
                                actor,
                            ),
                        )
                    for side in ("h_a", "h_b"):
                        h = tp.get(side)
                        if isinstance(h, dict) and h.get("title"):
                            con.execute(
                                """
                                INSERT INTO hypotheses (hyp_id, topic_id, side, code, version_no, title, premise, plan, source_rel_ids_json, updated_by)
                                VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, ?)
                                """,
                                (
                                    f"{tpid}:{side}",
                                    tpid,
                                    side,
                                    h.get("code") or ("H_A" if side == "h_a" else "H_B"),
                                    h["title"],
                                    h.get("premise") or "",
                                    h.get("plan") or "",
                                    jdump(h.get("source_rel_ids") or []),
                                    actor,
                                ),
                            )

            # Persist explicit structural conflicts
            for c_idx, cf in enumerate(blueprint.get("conflicts") or [], start=1):
                cf_id = f"{tid.upper()}-CF-{c_idx}"
                tids_for_cf = [code_to_topic_id[c] for c in (cf.get("topic_codes") or []) if c in code_to_topic_id]
                if not tids_for_cf and first_topic_id:
                    tids_for_cf = [first_topic_id]
                con.execute(
                    """
                    INSERT INTO conflicts (conflict_id, track_id, topic_ids_json, title, camp_a_json, camp_b_json, root_cause, verification_action, linked_rel_ids_json, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'contested')
                    """,
                    (
                        cf_id,
                        tid,
                        jdump(tids_for_cf),
                        cf["title"],
                        jdump(cf.get("camp_a") or {}),
                        jdump(cf.get("camp_b") or {}),
                        cf.get("root_cause") or "",
                        cf.get("verification_action") or "",
                        jdump(cf.get("linked_rel_ids") or []),
                    ),
                )

            # Persist proposals, shock scenarios & permanent research_trace
            for p_idx, pr in enumerate(blueprint.get("proposals") or [], start=1):
                con.execute(
                    """
                    INSERT INTO scenarios_and_proposals (item_id, track_id, kind, title, payload_json, linked_rel_ids_json)
                    VALUES (?, ?, 'proposal_audit', ?, ?, ?)
                    """,
                    (
                        f"{tid}-prop-{p_idx}",
                        tid,
                        pr["title"],
                        jdump(pr.get("payload") or {}),
                        jdump(pr.get("linked_rel_ids") or []),
                    ),
                )
            for sh_idx, sh in enumerate(blueprint.get("shocks") or [], start=1):
                con.execute(
                    """
                    INSERT INTO scenarios_and_proposals (item_id, track_id, kind, title, payload_json, linked_rel_ids_json)
                    VALUES (?, ?, 'shock_scenario', ?, ?, ?)
                    """,
                    (
                        f"{tid}-shock-{sh_idx}",
                        tid,
                        sh["title"],
                        jdump(sh.get("payload") or {}),
                        jdump(sh.get("linked_rel_ids") or []),
                    ),
                )
            con.execute(
                """
                INSERT INTO scenarios_and_proposals (item_id, track_id, kind, title, payload_json, linked_rel_ids_json)
                VALUES (?, ?, 'research_trace', ?, ?, ?)
                """,
                (
                    f"{tid}-trace-01",
                    tid,
                    research_trace.get("title") or "初始全流程深度研究",
                    jdump(research_trace),
                    jdump(persisted_rids),
                ),
            )

        return {
            "track_id": tid,
            "stage_id": first_stage_id,
            "topic_id": first_topic_id,
            "source_rel_ids": persisted_rids,
            "hlg_count": len(persisted_rids),
            "stage_count": len(blueprint.get("stages") or []),
            "topic_count": len(code_to_topic_id),
            "conflict_count": len(blueprint.get("conflicts") or []),
            "proposal_count": len(blueprint.get("proposals") or []),
        }

    def append_deepen_to_track(
        self,
        *,
        track_id: str,
        documents: list[dict[str, Any]],
        hlg_edges: list[dict[str, Any]],
        new_stage: dict[str, Any],
        new_conflict: dict[str, Any],
        new_proposal: dict[str, Any],
        deepen_trace: dict[str, Any],
        actor: str = "Austin",
    ) -> dict[str, Any]:
        """Append a deepening round (new docs + HLG edges + new stage/topics/blocks/hypotheses + conflict + proposal + trace) to an existing track."""
        with self.connect() as con:
            self._ensure_v41_columns(con)
            if not con.execute("SELECT 1 FROM tracks WHERE track_id = ?", (track_id,)).fetchone():
                raise ValueError("未找到目标研究议题")

            persisted_rids = self._persist_deep_docs_and_edges(con, track_id, documents, hlg_edges)

            max_st_sort = con.execute("SELECT COALESCE(MAX(sort_order), 0) FROM stages WHERE track_id = ?", (track_id,)).fetchone()[0]
            max_tp_sort = con.execute("SELECT COALESCE(MAX(sort_order), 0) FROM topics WHERE track_id = ?", (track_id,)).fetchone()[0]
            sid = f"{track_id}-s{max_st_sort + 1}-{uuid.uuid4().hex[:4]}"
            con.execute(
                """
                INSERT INTO stages (stage_id, track_id, code, label, question, short_verdict, theory_name, split_rationale, theory_rel_ids_json, status, sort_order)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'contested', ?)
                """,
                (
                    sid,
                    track_id,
                    new_stage.get("code") or f"{max_st_sort + 1:02d}",
                    new_stage.get("label") or "深化专项阶段",
                    new_stage.get("question") or "",
                    new_stage.get("short_verdict") or "",
                    new_stage.get("theory_name") or "增量 HLG 迭代深化",
                    new_stage.get("split_rationale") or "",
                    jdump(new_stage.get("theory_rel_ids") or persisted_rids[:3]),
                    max_st_sort + 1,
                ),
            )
            added_topic_ids: list[str] = []
            for idx, tp in enumerate(new_stage.get("topics") or [], start=1):
                tpid = f"{track_id}-dp-{uuid.uuid4().hex[:5]}-{idx}"
                added_topic_ids.append(tpid)
                con.execute(
                    """
                    INSERT INTO topics (topic_id, track_id, stage_id, parent_topic_id, depth, drill_stopped, stop_reason, code, title, short_verdict, split_dimension, status, sort_order)
                    VALUES (?, ?, ?, NULL, 1, 0, '', ?, ?, ?, ?, 'contested', ?)
                    """,
                    (
                        tpid,
                        track_id,
                        sid,
                        tp.get("code") or f"{max_st_sort + 1}.{idx}",
                        tp["title"],
                        tp.get("short_verdict") or "",
                        tp.get("split_dimension") or "深化补充维度",
                        max_tp_sort + idx,
                    ),
                )
                for blk in tp.get("blocks") or []:
                    st_type = blk["slot_type"]
                    con.execute(
                        """
                        INSERT INTO conclusion_blocks (
                            block_id, topic_id, slot_type, slot_label, version_no, status,
                            headline, summary, gap_note, source_rel_ids_json, support_rel_ids_json, challenge_rel_ids_json, updated_by
                        ) VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            f"{tpid}:{st_type}",
                            tpid,
                            st_type,
                            blk.get("slot_label") or st_type,
                            blk.get("status") or "contested",
                            blk.get("headline") or "",
                            blk.get("summary") or "",
                            blk.get("gap_note") or "",
                            jdump(blk.get("source_rel_ids") or []),
                            jdump(blk.get("support_rel_ids") or []),
                            jdump(blk.get("challenge_rel_ids") or []),
                            actor,
                        ),
                    )
                for side in ("h_a", "h_b"):
                    h = tp.get(side)
                    if isinstance(h, dict) and h.get("title"):
                        con.execute(
                            """
                            INSERT INTO hypotheses (hyp_id, topic_id, side, code, version_no, title, premise, plan, source_rel_ids_json, updated_by)
                            VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, ?)
                            """,
                            (
                                f"{tpid}:{side}",
                                tpid,
                                side,
                                h.get("code") or ("H_A" if side == "h_a" else "H_B"),
                                h["title"],
                                h.get("premise") or "",
                                h.get("plan") or "",
                                jdump(h.get("source_rel_ids") or []),
                                actor,
                            ),
                        )

            cf_id = f"{track_id.upper()}-CF-DP-{uuid.uuid4().hex[:4]}"
            con.execute(
                """
                INSERT INTO conflicts (conflict_id, track_id, topic_ids_json, title, camp_a_json, camp_b_json, root_cause, verification_action, linked_rel_ids_json, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'contested')
                """,
                (
                    cf_id,
                    track_id,
                    jdump(added_topic_ids),
                    new_conflict["title"],
                    jdump(new_conflict.get("camp_a") or {}),
                    jdump(new_conflict.get("camp_b") or {}),
                    new_conflict.get("root_cause") or "",
                    new_conflict.get("verification_action") or "",
                    jdump(new_conflict.get("linked_rel_ids") or persisted_rids[:4]),
                ),
            )

            prop_id = f"{track_id}-prop-dp-{uuid.uuid4().hex[:5]}"
            con.execute(
                """
                INSERT INTO scenarios_and_proposals (item_id, track_id, kind, title, payload_json, linked_rel_ids_json)
                VALUES (?, ?, 'proposal_audit', ?, ?, ?)
                """,
                (
                    prop_id,
                    track_id,
                    new_proposal["title"],
                    jdump(new_proposal.get("payload") or {}),
                    jdump(new_proposal.get("linked_rel_ids") or persisted_rids[:4]),
                ),
            )

            round_no = int(deepen_trace.get("round") or 2)
            con.execute(
                """
                INSERT INTO scenarios_and_proposals (item_id, track_id, kind, title, payload_json, linked_rel_ids_json)
                VALUES (?, ?, 'research_trace', ?, ?, ?)
                """,
                (
                    f"{track_id}-trace-{round_no:02d}-{uuid.uuid4().hex[:4]}",
                    track_id,
                    deepen_trace.get("title") or f"第 {round_no} 轮继续深化",
                    jdump(deepen_trace),
                    jdump(persisted_rids),
                ),
            )
            con.execute("UPDATE tracks SET updated_at = ? WHERE track_id = ?", (utc_now(), track_id))

        return {
            "track_id": track_id,
            "stage_id": sid,
            "topic_id": added_topic_ids[0] if added_topic_ids else "",
            "added_topic_ids": added_topic_ids,
            "added_hlg_count": len(persisted_rids),
            "conflict_id": cf_id,
            "proposal_id": prop_id,
        }

    def create_subtopic(self, parent_topic_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Create an infinitely nestable child sub-question under ANY topic node (L1 -> L2 -> L3 -> ... -> Ln)."""
        selected_rels = [str(r) for r in (payload.get("source_rel_ids") or []) if str(r).strip()]
        with self.connect() as con:
            self._ensure_v41_columns(con)
            parent = con.execute("SELECT * FROM topics WHERE topic_id = ?", (parent_topic_id,)).fetchone()
            if not parent:
                raise ValueError("未找到父级研究问题")
            if parent["drill_stopped"]:
                raise ValueError("当前问题已被人为标记「停止下钻」，如需继续拆解请先点击「重新开放下钻」")
            siblings = con.execute(
                "SELECT COUNT(*) FROM topics WHERE parent_topic_id = ?", (parent_topic_id,)
            ).fetchone()[0]
            new_depth = int(parent["depth"] or 1) + 1
            code = f"{parent['code']}.{siblings + 1}"
            topic_id = f"{parent_topic_id}-c{siblings + 1}-{uuid.uuid4().hex[:4]}"
            init_status = payload.get("status") or ("contested" if selected_rels else "gap")
            gap_note = "" if selected_rels else "新拆解的子问题尚未挂载一手外部文献，可直接「投入资料」或由战略参谋检索补充。"
            con.execute(
                """
                INSERT INTO topics
                (topic_id, track_id, stage_id, parent_topic_id, depth, drill_stopped, stop_reason, code, title, short_verdict, split_dimension, status, sort_order)
                VALUES (?, ?, ?, ?, ?, 0, '', ?, ?, ?, ?, ?, ?)
                """,
                (
                    topic_id,
                    parent["track_id"],
                    parent["stage_id"],
                    parent_topic_id,
                    new_depth,
                    code,
                    payload["title"].strip(),
                    (payload.get("short_verdict") or payload.get("headline") or "待验证子问题").strip(),
                    (payload.get("split_dimension") or f"L{new_depth} 深入追问").strip(),
                    init_status,
                    siblings + 1,
                ),
            )
            con.execute(
                """
                INSERT INTO conclusion_blocks
                (block_id, topic_id, slot_type, slot_label, version_no, status, headline, summary, gap_note, source_rel_ids_json, updated_by)
                VALUES (?, ?, 'verdict', '核心结论', 1, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"{topic_id}:verdict",
                    topic_id,
                    init_status,
                    (payload.get("headline") or payload["title"]).strip(),
                    (payload.get("summary") or f"围绕上级问题「{parent['title']}」进一步向下追问，拆解核心前提与可执行判别标准。").strip(),
                    gap_note,
                    jdump(selected_rels),
                    payload.get("actor", "Austin"),
                ),
            )
            if payload.get("counter_headline") or payload.get("counter_summary"):
                con.execute(
                    """
                    INSERT INTO conclusion_blocks
                    (block_id, topic_id, slot_type, slot_label, version_no, status, headline, summary, gap_note, source_rel_ids_json, updated_by)
                    VALUES (?, ?, 'counter', '反面风险与边界', 1, 'challenged', ?, ?, '', ?, ?)
                    """,
                    (
                        f"{topic_id}:counter",
                        topic_id,
                        (payload.get("counter_headline") or "需检验的反向假设与边界条件").strip(),
                        (payload.get("counter_summary") or "在获得定量样本前，警惕过早外推该子问题结论。").strip(),
                        jdump(selected_rels),
                        payload.get("actor", "Austin"),
                    ),
                )
        return {
            "topic_id": topic_id,
            "track_id": parent["track_id"],
            "stage_id": parent["stage_id"],
            "parent_topic_id": parent_topic_id,
            "depth": new_depth,
            "code": code,
        }

    def set_topic_drill_stop(self, topic_id: str, stopped: bool, stop_reason: str = "") -> dict[str, Any]:
        """Explicitly stop (or reopen) further sub-question nesting at any human-chosen depth."""
        with self.connect() as con:
            self._ensure_v41_columns(con)
            cur = con.execute(
                "UPDATE topics SET drill_stopped = ?, stop_reason = ? WHERE topic_id = ?",
                (1 if stopped else 0, (stop_reason or ("已拆到可执行与可拍板颗粒度，人为停止继续下钻。" if stopped else "")).strip(), topic_id),
            )
            if cur.rowcount == 0:
                raise ValueError("未找到该研究问题节点")
            row = con.execute("SELECT topic_id, track_id, depth, drill_stopped, stop_reason FROM topics WHERE topic_id = ?", (topic_id,)).fetchone()
        return {
            "topic_id": row["topic_id"],
            "track_id": row["track_id"],
            "depth": row["depth"],
            "drill_stopped": bool(row["drill_stopped"]),
            "stop_reason": row["stop_reason"],
        }

    def record_decision(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Record an executive decision on ANY decision point (track/topic/hypothesis_pair/conflict/proposal) & compute cascade."""
        track_id = payload["track_id"].strip()
        target_type = payload["target_type"].strip()
        target_id = payload["target_id"].strip()
        choice_key = payload.get("choice_key", "proceed").strip()
        choice_label = payload["choice_label"].strip()
        rationale = (payload.get("rationale") or "").strip()
        owner = (payload.get("owner") or "战略负责人").strip()
        review_trigger = (payload.get("review_trigger") or "").strip()
        dec_id = f"dec-{uuid.uuid4().hex[:8]}"

        with self.connect() as con:
            self._ensure_v41_columns(con)
            # Mark prior active decision on same target as superseded/reverted so ledger keeps full audit trail
            con.execute(
                "UPDATE decisions SET status = 'reverted' WHERE target_type = ? AND target_id = ? AND status = 'active'",
                (target_type, target_id),
            )

            # Compute dynamic downstream cascade impact
            impacted_children: list[str] = []
            impacted_xlinks: list[str] = []
            if target_type == "topic":
                for c in con.execute("SELECT code, title FROM topics WHERE parent_topic_id = ?", (target_id,)).fetchall():
                    impacted_children.append(f"{c['code']} {c['title']}")
                for xl in con.execute("SELECT link_id, title FROM cross_links WHERE from_topic = ? OR to_topic = ?", (target_id, target_id)).fetchall():
                    impacted_xlinks.append(f"{xl['link_id']} {xl['title']}")
                # Dynamically update topic status when decided
                new_st = "supported" if choice_key in ("proceed", "adopt_a", "adopt_b") else ("challenged" if choice_key == "reject" else "contested")
                con.execute("UPDATE topics SET status = ? WHERE topic_id = ?", (new_st, target_id))
            elif target_type == "track":
                for c in con.execute("SELECT code, title FROM topics WHERE track_id = ? AND depth = 1 LIMIT 4", (target_id,)).fetchall():
                    impacted_children.append(f"{c['code']} {c['title']}")
                for xl in con.execute("SELECT link_id, title FROM cross_links WHERE from_track = ? OR to_track = ?", (target_id, target_id)).fetchall():
                    impacted_xlinks.append(f"{xl['link_id']} {xl['title']}")
            elif target_type == "conflict":
                new_st = "supported" if choice_key in ("adopt_a", "adopt_b", "proceed") else "contested"
                con.execute("UPDATE conflicts SET status = ? WHERE conflict_id = ?", (new_st, target_id))

            cascade_parts = []
            if impacted_children:
                cascade_parts.append(f"已动态联动下游 {len(impacted_children)} 个子问题（{'、'.join(impacted_children[:3])}）")
            if impacted_xlinks:
                cascade_parts.append(f"触发 {len(impacted_xlinks)} 条跨议题验证复核（{'、'.join(impacted_xlinks[:2])}）")
            cascade_summary = "；".join(cascade_parts) or "已写入全局决策台账并实时刷新当前研究节点状态。"

            con.execute(
                """
                INSERT INTO decisions
                (decision_id, track_id, target_type, target_id, target_title, choice_key, choice_label, rationale, owner, review_trigger, cascade_summary, status, decided_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?)
                """,
                (
                    dec_id,
                    track_id,
                    target_type,
                    target_id,
                    (payload.get("target_title") or target_id).strip(),
                    choice_key,
                    choice_label,
                    rationale,
                    owner,
                    review_trigger,
                    cascade_summary,
                    utc_now(),
                ),
            )
            row = con.execute("SELECT * FROM decisions WHERE decision_id = ?", (dec_id,)).fetchone()
        return {
            "ok": True,
            "decision": dict(row),
            "impacted_children": impacted_children,
            "impacted_cross_links": impacted_xlinks,
        }

    def list_decisions(self, track_id: str = "", include_reverted: bool = False) -> list[dict[str, Any]]:
        with self.connect() as con:
            self._ensure_v41_columns(con)
            where = []
            params: list[Any] = []
            if track_id:
                where.append("track_id = ?")
                params.append(track_id)
            if not include_reverted:
                where.append("status = 'active'")
            sql = "SELECT * FROM decisions" + (f" WHERE {' AND '.join(where)}" if where else "") + " ORDER BY decided_at DESC"
            return [dict(r) for r in con.execute(sql, params).fetchall()]

    def revert_decision(self, decision_id: str) -> dict[str, Any]:
        with self.connect() as con:
            self._ensure_v41_columns(con)
            row = con.execute("SELECT * FROM decisions WHERE decision_id = ?", (decision_id,)).fetchone()
            if not row:
                raise ValueError("未找到该决策记录")
            con.execute("UPDATE decisions SET status = 'reverted' WHERE decision_id = ?", (decision_id,))
        return {"ok": True, "decision_id": decision_id, "status": "reverted"}

    def delete_custom_track(self, track_id: str) -> dict[str, Any]:
        """Safely delete a user-created custom track and its exclusive HLG/doc/governance artifacts (strictly protects core built-in tracks ai/studio/ai4m)."""
        if track_id in ("ai", "studio", "ai4m", "outlook"):
            raise ValueError("内置核心战略议题受保护，不可直接删除")
        exclusive_json = jdump([track_id])
        with self.connect() as con:
            if not con.execute("SELECT 1 FROM tracks WHERE track_id = ?", (track_id,)).fetchone():
                raise ValueError("未找到该自定义议题")
            con.execute("DELETE FROM rebuttal_threads WHERE track_id = ?", (track_id,))
            con.execute(
                """
                DELETE FROM revision_history
                WHERE proposal_id IN (SELECT proposal_id FROM change_proposals WHERE track_id = ?)
                   OR target_id IN (
                       SELECT b.block_id FROM conclusion_blocks b JOIN topics t ON t.topic_id = b.topic_id WHERE t.track_id = ?
                       UNION SELECT h.hyp_id FROM hypotheses h JOIN topics t ON t.topic_id = h.topic_id WHERE t.track_id = ?
                       UNION SELECT conflict_id FROM conflicts WHERE track_id = ?
                   )
                """,
                (track_id, track_id, track_id, track_id),
            )
            con.execute("DELETE FROM change_proposals WHERE track_id = ?", (track_id,))
            con.execute("DELETE FROM perspective_suggestions WHERE track_id = ?", (track_id,))
            con.execute("DELETE FROM decisions WHERE track_id = ?", (track_id,))
            con.execute("DELETE FROM cross_links WHERE from_track = ? OR to_track = ?", (track_id, track_id))
            con.execute("DELETE FROM hlg_relations WHERE track_ids_json = ?", (exclusive_json,))
            con.execute("DELETE FROM hlg_nodes WHERE track_ids_json = ?", (exclusive_json,))
            orphan_doc_sql = """
                SELECT doc_id FROM documents
                WHERE track_ids_json = ?
                  AND doc_id NOT IN (SELECT doc_id FROM hlg_relations WHERE doc_id IS NOT NULL)
                  AND doc_id NOT IN (SELECT doc_id FROM intake_items WHERE doc_id IS NOT NULL)
            """
            try:
                con.execute(f"DELETE FROM documents_fts WHERE doc_id IN ({orphan_doc_sql})", (exclusive_json,))
            except Exception:
                pass
            con.execute(f"DELETE FROM documents WHERE doc_id IN ({orphan_doc_sql})", (exclusive_json,))
            con.execute("DELETE FROM tracks WHERE track_id = ?", (track_id,))
        return {"ok": True, "deleted_track_id": track_id}

    def delete_custom_topic(self, topic_id: str) -> dict[str, Any]:
        """Safely delete a user-created custom sub-question and its descendants."""
        with self.connect() as con:
            row = con.execute("SELECT topic_id, parent_topic_id, track_id FROM topics WHERE topic_id = ?", (topic_id,)).fetchone()
            if not row:
                raise ValueError("未找到该子问题")
            if row["track_id"] in ("ai", "studio", "ai4m", "outlook") and not row["parent_topic_id"] and "-t" not in topic_id:
                raise ValueError("核心 L1 预置子议题受保护，仅支持删除新增或下钻子问题")
            con.execute("DELETE FROM topics WHERE topic_id = ?", (topic_id,))
        return {"ok": True, "deleted_topic_id": topic_id}

    def create_topic(self, track_id: str, stage_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Add a sub-topic cleanly without ever binding an unrelated fallback relation."""
        selected_rels = [str(r) for r in (payload.get("source_rel_ids") or []) if str(r).strip()]
        init_status = "contested" if selected_rels else "gap"
        gap_note = "" if selected_rels else "新增子议题尚未绑定外部文献依据，待补采实证。"
        with self.connect() as con:
            st = con.execute("SELECT code FROM stages WHERE stage_id = ? AND track_id = ?", (stage_id, track_id)).fetchone()
            if not st:
                raise ValueError("未找到目标阶段")
            l1_cnt = con.execute(
                "SELECT COUNT(*) FROM topics WHERE stage_id = ? AND parent_topic_id IS NULL",
                (stage_id,),
            ).fetchone()[0]
            stage_num = st["code"].lstrip("0") or "1"
            code = f"{stage_num}.{l1_cnt + 1}"
            topic_id = f"{stage_id}-t{l1_cnt + 1}-{uuid.uuid4().hex[:4]}"
            con.execute(
                """
                INSERT INTO topics (topic_id, track_id, stage_id, code, title, short_verdict, split_dimension, status, sort_order)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    topic_id,
                    track_id,
                    stage_id,
                    code,
                    payload["title"].strip(),
                    payload.get("short_verdict", "待多源证据检验").strip(),
                    payload.get("split_dimension", "人工/视角拓展新增").strip(),
                    init_status,
                    l1_cnt + 1,
                ),
            )
            con.execute(
                """
                INSERT INTO conclusion_blocks (block_id, topic_id, slot_type, slot_label, version_no, status, headline, summary, gap_note, source_rel_ids_json, updated_by)
                VALUES (?, ?, 'verdict', '核心结论', 1, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"{topic_id}:verdict",
                    topic_id,
                    init_status,
                    payload.get("headline") or payload["title"].strip(),
                    payload.get("summary") or "新增子议题已纳入框架，当前标记为待补一手数据，可通过投入资料或定时信源持续检验。",
                    gap_note,
                    jdump(selected_rels),
                    payload.get("actor", "Austin"),
                ),
            )
            return {"topic_id": topic_id, "code": code, "source_rel_ids": selected_rels}

    def create_change_proposal(self, data: dict[str, Any]) -> dict[str, Any]:
        """Single controlled entry point for ALL edits/AI suggestions — NEVER mutates confirmed tables."""
        pid = data.get("proposal_id") or f"prop-{uuid.uuid4().hex[:10]}"
        target_type = data["target_type"]
        target_id = data["target_id"]
        with self.connect() as con:
            before = data.get("before_snapshot")
            if not before:
                before = self._load_target_snapshot(con, target_type, target_id)
            con.execute(
                """
                INSERT INTO change_proposals (
                    proposal_id, intake_id, rebuttal_id, track_id, target_type, target_id,
                    impact_type, impact_score, priority, before_snapshot_json, proposed_snapshot_json,
                    reason_and_evidence_json, affected_cross_links_json, review_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending_review')
                """,
                (
                    pid,
                    data.get("intake_id"),
                    data.get("rebuttal_id"),
                    data["track_id"],
                    target_type,
                    target_id,
                    data.get("impact_type", "manual_edit"),
                    float(data.get("impact_score", 0.80)),
                    data.get("priority", "medium"),
                    jdump(before),
                    jdump(data["proposed_snapshot"]),
                    jdump(data.get("reason_and_evidence", {})),
                    jdump(data.get("affected_cross_links", [])),
                ),
            )
            row = con.execute("SELECT * FROM change_proposals WHERE proposal_id = ?", (pid,)).fetchone()
            return self._row_to_proposal(row)

    def _load_target_snapshot(self, con: sqlite3.Connection, target_type: str, target_id: str) -> dict[str, Any]:
        if target_type == "conclusion_block":
            r = con.execute("SELECT * FROM conclusion_blocks WHERE block_id = ?", (target_id,)).fetchone()
            if r:
                return {
                    "version_no": r["version_no"],
                    "headline": r["headline"],
                    "summary": r["summary"],
                    "status": r["status"],
                    "gap_note": r["gap_note"],
                }
        elif target_type == "hypothesis":
            r = con.execute("SELECT * FROM hypotheses WHERE hyp_id = ?", (target_id,)).fetchone()
            if r:
                return {
                    "version_no": r["version_no"],
                    "title": r["title"],
                    "premise": r["premise"],
                    "plan": r["plan"],
                }
        elif target_type == "conflict":
            r = con.execute("SELECT * FROM conflicts WHERE conflict_id = ?", (target_id,)).fetchone()
            if r:
                return {
                    "title": r["title"],
                    "root_cause": r["root_cause"],
                    "verification_action": r["verification_action"],
                    "status": r["status"],
                }
        return {}

    def decide_proposal(
        self,
        proposal_id: str,
        decision: str,
        actor: str = "战略负责人",
        review_note: str = "",
        edited_snapshot: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Human Gate 2: ONLY approved decisions mutate confirmed conclusions/hypotheses, writing immutable history."""
        if decision not in ("approve", "edit_and_approve", "reject", "request_reanalysis"):
            raise ValueError(f"Unsupported decision: {decision}")
        now = utc_now()
        with self.connect() as con:
            row = con.execute("SELECT * FROM change_proposals WHERE proposal_id = ?", (proposal_id,)).fetchone()
            if not row:
                raise ValueError("未找到该待审草案")
            prop = self._row_to_proposal(row)

            if decision in ("reject", "request_reanalysis"):
                new_status = "rejected" if decision == "reject" else "revising"
                con.execute(
                    "UPDATE change_proposals SET review_status = ?, review_note = ?, reviewed_by = ?, reviewed_at = ? WHERE proposal_id = ?",
                    (new_status, review_note, actor, now, proposal_id),
                )
                return {"proposal_id": proposal_id, "review_status": new_status}

            # Approve or edit_and_approve
            final_snap = edited_snapshot if (decision == "edit_and_approve" and edited_snapshot) else prop["proposed_snapshot"]
            target_type = prop["target_type"]
            target_id = prop["target_id"]
            before_live = self._load_target_snapshot(con, target_type, target_id)
            next_ver = int(before_live.get("version_no", 1)) + 1

            if target_type == "conclusion_block":
                con.execute(
                    """
                    UPDATE conclusion_blocks
                    SET headline = ?, summary = ?, status = ?, gap_note = ?, version_no = ?, updated_by = ?, updated_at = ?
                    WHERE block_id = ?
                    """,
                    (
                        final_snap.get("headline", before_live.get("headline", "")),
                        final_snap.get("summary", before_live.get("summary", "")),
                        final_snap.get("status", before_live.get("status", "contested")),
                        final_snap.get("gap_note", before_live.get("gap_note", "")),
                        next_ver,
                        actor,
                        now,
                        target_id,
                    ),
                )
                # Append any new evidence rel_ids attached in reason_and_evidence
                new_rels = prop.get("reason_and_evidence", {}).get("new_rel_ids") or []
                if new_rels:
                    cur = con.execute("SELECT source_rel_ids_json FROM conclusion_blocks WHERE block_id = ?", (target_id,)).fetchone()
                    merged = list(dict.fromkeys([*jload(cur["source_rel_ids_json"], []), *[str(x) for x in new_rels]]))
                    con.execute("UPDATE conclusion_blocks SET source_rel_ids_json = ? WHERE block_id = ?", (jdump(merged), target_id))

            elif target_type == "hypothesis":
                con.execute(
                    """
                    UPDATE hypotheses
                    SET title = ?, premise = ?, plan = ?, version_no = ?, updated_by = ?, updated_at = ?
                    WHERE hyp_id = ?
                    """,
                    (
                        final_snap.get("title", before_live.get("title", "")),
                        final_snap.get("premise", before_live.get("premise", "")),
                        final_snap.get("plan", before_live.get("plan", "")),
                        next_ver,
                        actor,
                        now,
                        target_id,
                    ),
                )
            elif target_type == "conflict":
                con.execute(
                    "UPDATE conflicts SET root_cause = ?, verification_action = ?, status = ? WHERE conflict_id = ?",
                    (
                        final_snap.get("root_cause", before_live.get("root_cause", "")),
                        final_snap.get("verification_action", before_live.get("verification_action", "")),
                        final_snap.get("status", before_live.get("status", "contested")),
                        target_id,
                    ),
                )

            rev_id = f"rev-{uuid.uuid4().hex[:10]}"
            reason = review_note or prop.get("reason_and_evidence", {}).get("reason") or "人工确认升格"
            con.execute(
                """
                INSERT INTO revision_history (rev_id, target_type, target_id, version_no, before_content_json, after_content_json, proposal_id, edit_reason, actor, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (rev_id, target_type, target_id, next_ver, jdump(before_live), jdump(final_snap), proposal_id, reason, actor, now),
            )
            con.execute(
                "UPDATE change_proposals SET review_status = 'approved', review_note = ?, reviewed_by = ?, reviewed_at = ?, proposed_snapshot_json = ? WHERE proposal_id = ?",
                (reason, actor, now, jdump(final_snap), proposal_id),
            )
            return {
                "proposal_id": proposal_id,
                "review_status": "approved",
                "rev_id": rev_id,
                "version_no": next_ver,
            }

    def get_history(self, target_type: str, target_id: str) -> list[dict[str, Any]]:
        with self.connect() as con:
            rows = con.execute(
                "SELECT * FROM revision_history WHERE target_type = ? AND target_id = ? ORDER BY version_no DESC, created_at DESC",
                (target_type, target_id),
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["before_content"] = jload(d.pop("before_content_json"), {})
                d["after_content"] = jload(d.pop("after_content_json"), {})
                out.append(d)
            return out

    def rollback_revision(self, rev_id: str, actor: str = "战略负责人") -> dict[str, Any]:
        now = utc_now()
        with self.connect() as con:
            row = con.execute("SELECT * FROM revision_history WHERE rev_id = ?", (rev_id,)).fetchone()
            if not row:
                raise ValueError("未找到历史版本记录")
            target_type = row["target_type"]
            target_id = row["target_id"]
            restore = jload(row["before_content_json"], {})
            before_live = self._load_target_snapshot(con, target_type, target_id)
            next_ver = int(before_live.get("version_no", 1)) + 1

            if target_type == "conclusion_block":
                con.execute(
                    "UPDATE conclusion_blocks SET headline = ?, summary = ?, status = ?, gap_note = ?, version_no = ?, updated_by = ?, updated_at = ? WHERE block_id = ?",
                    (
                        restore.get("headline", ""),
                        restore.get("summary", ""),
                        restore.get("status", "contested"),
                        restore.get("gap_note", ""),
                        next_ver,
                        actor,
                        now,
                        target_id,
                    ),
                )
            elif target_type == "hypothesis":
                con.execute(
                    "UPDATE hypotheses SET title = ?, premise = ?, plan = ?, version_no = ?, updated_by = ?, updated_at = ? WHERE hyp_id = ?",
                    (
                        restore.get("title", ""),
                        restore.get("premise", ""),
                        restore.get("plan", ""),
                        next_ver,
                        actor,
                        now,
                        target_id,
                    ),
                )
            new_rev = f"rev-{uuid.uuid4().hex[:10]}"
            con.execute(
                """
                INSERT INTO revision_history (rev_id, target_type, target_id, version_no, before_content_json, after_content_json, edit_reason, actor, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (new_rev, target_type, target_id, next_ver, jdump(before_live), jdump(restore), f"回滚至版本记录 {rev_id} 之前状态", actor, now),
            )
            return {"rev_id": new_rev, "version_no": next_ver, "restored": restore}

    def pin_evidence_to_block(self, block_id: str, doc_id: str, stance: str, note: str, actor: str = "Austin") -> dict[str, Any]:
        """Attach ANY corpus document to a conclusion block by creating a traceable HLG relation + attaching rel_id."""
        with self.connect() as con:
            blk = con.execute(
                "SELECT b.*, t.track_id, t.title AS topic_title FROM conclusion_blocks b JOIN topics t ON t.topic_id = b.topic_id WHERE b.block_id = ?",
                (block_id,),
            ).fetchone()
            doc = con.execute(
                "SELECT d.*, e.name AS entity_name FROM documents d LEFT JOIN organizations_and_players e ON e.entity_id = d.entity_id WHERE d.doc_id = ?",
                (doc_id,),
            ).fetchone()
            if not blk or not doc:
                raise ValueError("未找到目标结论块或文献")
            rel_type = {"supports": "Validates", "challenges": "Challenges", "supplements": "Operationalizes"}.get(stance, "Validates")
            rel_id = f"PIN-REL-{uuid.uuid4().hex[:8]}"
            con.execute(
                """
                INSERT INTO hlg_relations (
                    rel_id, doc_id, entity_id, domain_id, track_ids_json,
                    source_key, source_cn, source_layer, target_key, target_cn, target_layer,
                    relation_type, stance, is_high_signal, evidence_grade, confidence,
                    explanation_cn, quote_snippet, rationale_tau_json, status
                ) VALUES (?, ?, ?, '10', ?, ?, ?, 'T1', ?, ?, 'T2', ?, ?, 1, ?, 0.9, ?, ?, ?, 'active')
                """,
                (
                    rel_id,
                    doc_id,
                    doc["entity_id"],
                    jdump([blk["track_id"]]),
                    f"DOC:{doc_id}",
                    doc["title"][:42],
                    f"BLK:{block_id}",
                    blk["headline"][:42],
                    rel_type,
                    stance,
                    doc["evidence_grade"],
                    note.strip() or f"人工挂载依据：{doc['title']}",
                    (doc["excerpt"] or doc["title"])[:260],
                    jdump({
                        "mechanism": note.strip() or "人工复核文献直接支撑/限定该结论。",
                        "preconditions": f"来源机构：{doc['entity_name'] or '外部文献'}（{doc['evidence_grade']}）",
                        "invalidation_trigger": "若后续出现大样本反事实或最新审计数据推翻该文献核心前提。",
                    }),
                ),
            )
            existing = jload(blk["source_rel_ids_json"], [])
            if rel_id not in existing:
                existing.append(rel_id)
            con.execute("UPDATE conclusion_blocks SET source_rel_ids_json = ? WHERE block_id = ?", (jdump(existing), block_id))
            return {"rel_id": rel_id, "block_id": block_id, "doc_id": doc_id, "source_rel_count": len(existing)}

    # ------------------------------------------------------------------
    # Inbox, Silent Logs, Sources & Perspectives
    # ------------------------------------------------------------------
    def get_inbox_changes(self, status: str = "pending_review", track_id: str = "") -> list[dict[str, Any]]:
        with self.connect() as con:
            wheres = ["1=1"]
            params: list[Any] = []
            if status:
                wheres.append("p.review_status = ?")
                params.append(status)
            if track_id:
                wheres.append("p.track_id = ?")
                params.append(track_id)
            rows = con.execute(
                f"""
                SELECT p.*, tr.name AS track_name, i.raw_title AS intake_title, i.channel AS intake_channel
                FROM change_proposals p
                LEFT JOIN tracks tr ON tr.track_id = p.track_id
                LEFT JOIN intake_items i ON i.intake_id = p.intake_id
                WHERE {' AND '.join(wheres)}
                ORDER BY CASE p.priority WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END, p.created_at DESC
                LIMIT 100
                """,
                params,
            ).fetchall()
            return [self._row_to_proposal(r) for r in rows]

    def get_silent_logs(self, limit: int = 50) -> list[dict[str, Any]]:
        with self.connect() as con:
            rows = con.execute(
                """
                SELECT i.*, s.name AS source_name
                FROM intake_items i
                LEFT JOIN info_sources s ON s.source_id = i.source_id
                WHERE i.pipeline_status IN ('silently_archived', 'prefilter_rejected', 'honest_no_link')
                ORDER BY i.created_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["impact_summary"] = jload(d.pop("impact_summary_json"), {})
                d["latent_connection"] = jload(d.pop("latent_connection_json"), {})
                out.append(d)
            return out

    def list_sources(self) -> list[dict[str, Any]]:
        with self.connect() as con:
            rows = con.execute("SELECT * FROM info_sources ORDER BY tier, enabled DESC, name").fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["track_ids"] = jload(d.pop("track_ids_json"), [])
                d["enabled"] = bool(d["enabled"])
                out.append(d)
            return out

    def upsert_source(self, data: dict[str, Any]) -> dict[str, Any]:
        sid = data.get("source_id") or f"src-{uuid.uuid4().hex[:8]}"
        with self.connect() as con:
            con.execute(
                """
                INSERT INTO info_sources (source_id, name, source_type, url_or_query, tier, track_ids_json, cron_expr, daily_cap, enabled, last_status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'ready')
                ON CONFLICT(source_id) DO UPDATE SET
                    name=excluded.name, source_type=excluded.source_type, url_or_query=excluded.url_or_query,
                    tier=excluded.tier, track_ids_json=excluded.track_ids_json, cron_expr=excluded.cron_expr,
                    daily_cap=excluded.daily_cap, enabled=excluded.enabled
                """,
                (
                    sid,
                    data["name"].strip(),
                    data.get("source_type", "rss"),
                    data["url_or_query"].strip(),
                    int(data.get("tier", 1)),
                    jdump(data.get("track_ids", ["ai"])),
                    data.get("cron_expr", "0 8 * * *"),
                    int(data.get("daily_cap", 20)),
                    1 if data.get("enabled", True) else 0,
                ),
            )
            r = con.execute("SELECT * FROM info_sources WHERE source_id = ?", (sid,)).fetchone()
            d = dict(r)
            d["track_ids"] = jload(d.pop("track_ids_json"), [])
            d["enabled"] = bool(d["enabled"])
            return d

    def delete_source(self, source_id: str) -> bool:
        with self.connect() as con:
            cur = con.execute("DELETE FROM info_sources WHERE source_id = ?", (source_id,))
            return cur.rowcount > 0

    def adopt_perspective(self, suggestion_id: str, stage_id: str | None = None) -> dict[str, Any]:
        with self.connect() as con:
            ps = con.execute("SELECT * FROM perspective_suggestions WHERE suggestion_id = ?", (suggestion_id,)).fetchone()
            if not ps:
                raise ValueError("未找到视角建议")
            pd = self._row_to_perspective(ps)
            target_stage = stage_id or pd["stage_id"]
            if not target_stage:
                st = con.execute("SELECT stage_id FROM stages WHERE track_id = ? ORDER BY sort_order LIMIT 1", (pd["track_id"],)).fetchone()
                target_stage = st["stage_id"]
            con.execute("UPDATE perspective_suggestions SET adoption_status = 'adopted' WHERE suggestion_id = ?", (suggestion_id,))
        qs = pd.get("proposed_questions") or [pd["title"]]
        q_title = (qs[0] or pd["title"]).strip()
        if q_title.endswith("?"):
            q_title = q_title[:-1] + "？"
        elif q_title and not q_title.endswith("？"):
            q_title = f"{q_title}？"
        created = self.create_topic(
            pd["track_id"],
            target_stage,
            {
                "title": q_title,
                "short_verdict": f"【{pd['framework_name']}】{pd['title']}（待补齐多源实证检验）",
                "split_dimension": f"拓展视角 · {pd['framework_name']}",
                "headline": pd["title"],
                "summary": f"盲区依据：{pd['blindspot_reason']}；决策价值：{pd['decision_value']}",
            },
        )
        return {"suggestion_id": suggestion_id, "adopted_topic": created}

    def dismiss_perspective(self, suggestion_id: str, reason: str = "") -> dict[str, Any]:
        with self.connect() as con:
            con.execute(
                "UPDATE perspective_suggestions SET adoption_status = 'dismissed', dismiss_reason = ? WHERE suggestion_id = ?",
                (reason.strip() or "暂不纳入当前优先级", suggestion_id),
            )
            return {"suggestion_id": suggestion_id, "adoption_status": "dismissed"}

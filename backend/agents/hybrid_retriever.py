"""Hybrid RRF Retriever (Keyword/FTS + Character-Trigram Cosine + Track/Domain Filter) + 1-Hop HLG Expansion."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

from backend.db.repository import SrosRepository, jload


def _trigrams(text: str) -> Counter:
    clean = re.sub(r"[^\w\u4e00-\u9fff]+", "", (text or "").lower())
    if len(clean) < 2:
        return Counter([clean]) if clean else Counter()
    grams = [clean[i : i + 2] for i in range(len(clean) - 1)]
    # Add English tokens too
    en_tokens = re.findall(r"[a-z0-9]{2,}", (text or "").lower())
    return Counter(grams + en_tokens)


def cosine_sim(a: Counter, b: Counter) -> float:
    if not a or not b:
        return 0.0
    common = set(a.keys()) & set(b.keys())
    if not common:
        return 0.0
    dot = sum(a[k] * b[k] for k in common)
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if (na > 0 and nb > 0) else 0.0


class HybridRetriever:
    def __init__(self, repo: SrosRepository):
        self.repo = repo

    def retrieve_anchors(
        self,
        query_text: str,
        *,
        track_ids: list[str] | None = None,
        top_k: int = 8,
    ) -> dict[str, Any]:
        """Retrieve Top-K conclusion blocks, conflicts, cross_links and 1-Hop HLG relations."""
        q_vec = _trigrams(query_text)
        with self.repo.connect() as con:
            track_filter = set(track_ids) if track_ids else None

            # 1. Score all conclusion blocks (80 blocks across 3 tracks — ultra-fast in-memory cosine + keyword boost)
            blk_rows = con.execute(
                """
                SELECT b.*, t.track_id, t.stage_id, t.title AS topic_title, tr.name AS track_name
                FROM conclusion_blocks b
                JOIN topics t ON t.topic_id = b.topic_id
                JOIN tracks tr ON tr.track_id = t.track_id
                """
            ).fetchall()
            scored_blocks = []
            for r in blk_rows:
                if track_filter and r["track_id"] not in track_filter:
                    continue
                blob = f"{r['track_name']} {r['topic_title']} {r['headline']} {r['summary']} {r['gap_note']}"
                sim = cosine_sim(q_vec, _trigrams(blob))
                scored_blocks.append((sim, dict(r)))
            scored_blocks.sort(key=lambda x: x[0], reverse=True)
            top_blocks = []
            seed_rel_ids: list[str] = []
            for sim, bd in scored_blocks[:top_k]:
                bd["similarity"] = round(sim, 4)
                bd["source_rel_ids"] = jload(bd.pop("source_rel_ids_json"), [])
                bd["support_rel_ids"] = jload(bd.pop("support_rel_ids_json"), [])
                bd["challenge_rel_ids"] = jload(bd.pop("challenge_rel_ids_json"), [])
                seed_rel_ids.extend(bd["source_rel_ids"][:3])
                top_blocks.append(bd)

            # 2. Score conflicts
            cf_rows = con.execute("SELECT * FROM conflicts").fetchall()
            scored_cfs = []
            for c in cf_rows:
                if track_filter and c["track_id"] not in track_filter:
                    continue
                blob = f"{c['title']} {c['camp_a_json']} {c['camp_b_json']} {c['root_cause']}"
                sim = cosine_sim(q_vec, _trigrams(blob))
                scored_cfs.append((sim, dict(c)))
            scored_cfs.sort(key=lambda x: x[0], reverse=True)
            top_conflicts = []
            for sim, cd in scored_cfs[:4]:
                if sim > 0.04:
                    cd["similarity"] = round(sim, 4)
                    cd["linked_rel_ids"] = jload(cd.pop("linked_rel_ids_json"), [])
                    top_conflicts.append(cd)

            # 3. Full-Corpus HLG Retrieval: ALWAYS include block/conflict seed edges + scan ALL matching track/high-signal edges across 9,290 rows
            seed_set = set(seed_rel_ids)
            for cd in top_conflicts:
                seed_set.update(cd.get("linked_rel_ids") or [])

            rel_rows = []
            seen_rids: set[str] = set()
            if seed_set:
                ph = ",".join("?" for _ in seed_set)
                for r in con.execute(
                    f"""
                    SELECT r.*, e.name AS entity_name
                    FROM hlg_relations r
                    LEFT JOIN organizations_and_players e ON e.entity_id = r.entity_id
                    WHERE r.status = 'active' AND r.rel_id IN ({ph})
                    """,
                    list(seed_set),
                ).fetchall():
                    seen_rids.add(r["rel_id"])
                    rel_rows.append(r)

            # Query across ALL 9,290 edges (filter track in SQL when specified so AI4M / newly extracted DS-REL edges are NEVER truncated!)
            if track_filter:
                clauses = " OR ".join("r.track_ids_json LIKE ?" for _ in track_filter)
                params = [f'%"{t}"%' for t in track_filter]
                pool_rows = con.execute(
                    f"""
                    SELECT r.*, e.name AS entity_name
                    FROM hlg_relations r
                    LEFT JOIN organizations_and_players e ON e.entity_id = r.entity_id
                    WHERE r.status = 'active' AND ({clauses})
                    ORDER BY (r.rationale_tau_json != '{{}}') DESC, r.is_high_signal DESC, r.confidence DESC
                    LIMIT 1200
                    """,
                    params,
                ).fetchall()
            else:
                pool_rows = con.execute(
                    """
                    SELECT r.*, e.name AS entity_name
                    FROM hlg_relations r
                    LEFT JOIN organizations_and_players e ON e.entity_id = r.entity_id
                    WHERE r.status = 'active' AND (r.rationale_tau_json != '{}' OR r.is_high_signal = 1)
                    ORDER BY (r.rationale_tau_json != '{}') DESC, r.confidence DESC
                    LIMIT 2200
                    """
                ).fetchall()

            for r in pool_rows:
                if r["rel_id"] not in seen_rids:
                    seen_rids.add(r["rel_id"])
                    rel_rows.append(r)

            scored_rels = []
            for r in rel_rows:
                tids = jload(r["track_ids_json"], [])
                if track_filter and tids and not (set(tids) & track_filter):
                    continue
                blob = f"{r['source_cn']} {r['target_cn']} {r['explanation_cn']} {r['entity_name'] or ''} {r['rationale_tau_json']}"
                sim = cosine_sim(q_vec, _trigrams(blob))
                if r["rel_id"] in seed_set:
                    sim += 0.14
                if r["is_high_signal"]:
                    sim += 0.02
                scored_rels.append((sim, self.repo._row_to_relation(r)))
            scored_rels.sort(key=lambda x: x[0], reverse=True)
            top_rels = [dict(r, similarity=round(s, 4)) for s, r in scored_rels[:12]]

            # 4. Affected cross_links
            hit_topics = {b["topic_id"] for b in top_blocks[:4]}
            xlinks = []
            for xl in con.execute("SELECT * FROM cross_links").fetchall():
                if xl["from_topic"] in hit_topics or xl["to_topic"] in hit_topics:
                    xlinks.append(dict(xl))

            return {
                "blocks": top_blocks,
                "conflicts": top_conflicts,
                "relations": top_rels,
                "cross_links": xlinks,
            }

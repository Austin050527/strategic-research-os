-- Strategic Research OS v4.0 — Unified HLG v3.0 Schema (Local SQLite + FTS5 + Embedding)
-- 100% isomorphic with backend/db/schema_pg.sql (PostgreSQL 16 + pgvector)

PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

-- 1. Core Research Layer
CREATE TABLE IF NOT EXISTS tracks (
    track_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    tag TEXT NOT NULL DEFAULT '',
    question TEXT NOT NULL,
    short_verdict TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'contested',
    decision_line TEXT NOT NULL DEFAULT '',
    stop_condition TEXT NOT NULL DEFAULT '',
    review_trigger TEXT NOT NULL DEFAULT '',
    sort_order INTEGER NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS stages (
    stage_id TEXT PRIMARY KEY,
    track_id TEXT NOT NULL REFERENCES tracks(track_id) ON DELETE CASCADE,
    code TEXT NOT NULL,
    label TEXT NOT NULL,
    question TEXT NOT NULL,
    short_verdict TEXT NOT NULL DEFAULT '',
    theory_name TEXT NOT NULL DEFAULT '',
    split_rationale TEXT NOT NULL DEFAULT '',
    theory_rel_ids_json TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'contested',
    sort_order INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS topics (
    topic_id TEXT PRIMARY KEY,
    track_id TEXT NOT NULL REFERENCES tracks(track_id) ON DELETE CASCADE,
    stage_id TEXT NOT NULL REFERENCES stages(stage_id) ON DELETE CASCADE,
    parent_topic_id TEXT DEFAULT NULL REFERENCES topics(topic_id) ON DELETE CASCADE,
    depth INTEGER NOT NULL DEFAULT 1, -- 1=L1, 2=L2, 3=L3... infinite nesting
    drill_stopped INTEGER NOT NULL DEFAULT 0, -- 1=human explicitly stopped further drilling
    stop_reason TEXT NOT NULL DEFAULT '',
    code TEXT NOT NULL,
    title TEXT NOT NULL,
    short_verdict TEXT NOT NULL DEFAULT '',
    split_dimension TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'contested',
    sort_order INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_topics_parent ON topics(parent_topic_id);
CREATE INDEX IF NOT EXISTS idx_topics_stage ON topics(stage_id);

CREATE TABLE IF NOT EXISTS conclusion_blocks (
    block_id TEXT PRIMARY KEY,
    topic_id TEXT NOT NULL REFERENCES topics(topic_id) ON DELETE CASCADE,
    slot_type TEXT NOT NULL, -- verdict | mechanism | counter | boundary
    slot_label TEXT NOT NULL,
    version_no INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'supported', -- supported | contested | challenged | gap
    headline TEXT NOT NULL,
    summary TEXT NOT NULL DEFAULT '',
    gap_note TEXT NOT NULL DEFAULT '',
    source_rel_ids_json TEXT NOT NULL DEFAULT '[]',
    support_rel_ids_json TEXT NOT NULL DEFAULT '[]',
    challenge_rel_ids_json TEXT NOT NULL DEFAULT '[]',
    updated_by TEXT NOT NULL DEFAULT 'system_hlg_v3',
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS hypotheses (
    hyp_id TEXT PRIMARY KEY,
    topic_id TEXT NOT NULL REFERENCES topics(topic_id) ON DELETE CASCADE,
    side TEXT NOT NULL, -- h_a | h_b
    code TEXT NOT NULL,
    version_no INTEGER NOT NULL DEFAULT 1,
    title TEXT NOT NULL,
    premise TEXT NOT NULL DEFAULT '',
    plan TEXT NOT NULL DEFAULT '',
    source_rel_ids_json TEXT NOT NULL DEFAULT '[]',
    updated_by TEXT NOT NULL DEFAULT 'system_hlg_v3',
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS conflicts (
    conflict_id TEXT PRIMARY KEY,
    track_id TEXT NOT NULL REFERENCES tracks(track_id) ON DELETE CASCADE,
    topic_ids_json TEXT NOT NULL DEFAULT '[]',
    title TEXT NOT NULL,
    camp_a_json TEXT NOT NULL DEFAULT '{}',
    camp_b_json TEXT NOT NULL DEFAULT '{}',
    root_cause TEXT NOT NULL DEFAULT '',
    verification_action TEXT NOT NULL DEFAULT '',
    linked_rel_ids_json TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'contested',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS cross_links (
    link_id TEXT PRIMARY KEY,
    kind TEXT NOT NULL, -- causal_handoff | tension_check | cycle_mirror | isomorphic_proof
    kind_label TEXT NOT NULL,
    from_track TEXT NOT NULL REFERENCES tracks(track_id),
    from_stage TEXT NOT NULL DEFAULT '',
    from_topic TEXT NOT NULL DEFAULT '',
    to_track TEXT NOT NULL REFERENCES tracks(track_id),
    to_stage TEXT NOT NULL DEFAULT '',
    to_topic TEXT NOT NULL DEFAULT '',
    title TEXT NOT NULL,
    rationale TEXT NOT NULL,
    bridge_rel_ids_json TEXT NOT NULL DEFAULT '[]'
);

-- 2. HLG v3.0 Unified Kernel Layer
CREATE TABLE IF NOT EXISTS domains (
    domain_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    group_name TEXT NOT NULL DEFAULT '',
    is_extended INTEGER NOT NULL DEFAULT 0,
    track_scope TEXT NOT NULL DEFAULT 'global',
    theory_anchor TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS organizations_and_players (
    entity_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    en_name TEXT NOT NULL DEFAULT '',
    entity_type TEXT NOT NULL DEFAULT 'org', -- org | company | source_group
    region TEXT NOT NULL DEFAULT '',
    tier TEXT NOT NULL DEFAULT '',
    org_group TEXT NOT NULL DEFAULT '',
    org_group_label TEXT NOT NULL DEFAULT '',
    profile_fact TEXT NOT NULL DEFAULT '',
    tech_scenario TEXT NOT NULL DEFAULT '',
    pricing_ledger TEXT NOT NULL DEFAULT '',
    gene_diff TEXT NOT NULL DEFAULT '',
    enriched_json TEXT NOT NULL DEFAULT '{}',
    linked_rel_ids_json TEXT NOT NULL DEFAULT '[]',
    doc_count INTEGER NOT NULL DEFAULT 0,
    relation_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS documents (
    doc_id TEXT PRIMARY KEY,
    entity_id TEXT REFERENCES organizations_and_players(entity_id),
    track_ids_json TEXT NOT NULL DEFAULT '[]',
    title TEXT NOT NULL,
    source_url TEXT NOT NULL DEFAULT '',
    storage_path TEXT NOT NULL DEFAULT '',
    doc_format TEXT NOT NULL DEFAULT 'md', -- md | pdf | docx | txt | url | note
    content_hash TEXT NOT NULL DEFAULT '',
    full_text TEXT NOT NULL DEFAULT '',
    excerpt TEXT NOT NULL DEFAULT '',
    evidence_grade TEXT NOT NULL DEFAULT 'A-已核实事实', -- A-已核实事实 | B-机构自报 | C-第三方估算 | D-内部观点
    published_at TEXT NOT NULL DEFAULT '',
    ingested_at TEXT NOT NULL DEFAULT (datetime('now')),
    embedding_json TEXT NOT NULL DEFAULT '[]'
);

CREATE VIRTUAL TABLE IF NOT EXISTS documents_fts USING fts5(
    doc_id UNINDEXED,
    title,
    excerpt,
    full_text,
    tokenize='unicode61'
);

CREATE TABLE IF NOT EXISTS hlg_nodes (
    node_id TEXT PRIMARY KEY,
    canonical_key TEXT NOT NULL UNIQUE,
    layer TEXT NOT NULL DEFAULT 'T2', -- T1 | T2 | T3
    label_cn TEXT NOT NULL,
    label_en TEXT NOT NULL DEFAULT '',
    domain_ids_json TEXT NOT NULL DEFAULT '[]',
    track_ids_json TEXT NOT NULL DEFAULT '[]',
    degree INTEGER NOT NULL DEFAULT 0,
    embedding_json TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS hlg_relations (
    rel_id TEXT PRIMARY KEY,
    doc_id TEXT REFERENCES documents(doc_id),
    entity_id TEXT REFERENCES organizations_and_players(entity_id),
    domain_id TEXT NOT NULL DEFAULT '',
    track_ids_json TEXT NOT NULL DEFAULT '[]',
    source_key TEXT NOT NULL,
    source_cn TEXT NOT NULL,
    source_layer TEXT NOT NULL DEFAULT 'T2',
    target_key TEXT NOT NULL,
    target_cn TEXT NOT NULL,
    target_layer TEXT NOT NULL DEFAULT 'T2',
    relation_type TEXT NOT NULL, -- Anchors|Emerges-From|Signals|Validates|Challenges|Operationalizes|Couples-With|Shifts-Constraint
    stance TEXT NOT NULL DEFAULT 'neutral',
    is_high_signal INTEGER NOT NULL DEFAULT 0,
    evidence_grade TEXT NOT NULL DEFAULT 'A-已核实事实',
    confidence REAL NOT NULL DEFAULT 0.85,
    explanation_cn TEXT NOT NULL,
    quote_snippet TEXT NOT NULL DEFAULT '',
    rationale_tau_json TEXT NOT NULL DEFAULT '{}', -- {mechanism, preconditions, invalidation_trigger}
    linked_entity_ids_json TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'active'
);

CREATE INDEX IF NOT EXISTS idx_hlg_rel_doc ON hlg_relations(doc_id);
CREATE INDEX IF NOT EXISTS idx_hlg_rel_type ON hlg_relations(relation_type);
CREATE INDEX IF NOT EXISTS idx_hlg_rel_domain ON hlg_relations(domain_id);
CREATE INDEX IF NOT EXISTS idx_hlg_rel_src ON hlg_relations(source_key);
CREATE INDEX IF NOT EXISTS idx_hlg_rel_tgt ON hlg_relations(target_key);

CREATE TABLE IF NOT EXISTS scenarios_and_proposals (
    item_id TEXT PRIMARY KEY,
    track_id TEXT NOT NULL REFERENCES tracks(track_id) ON DELETE CASCADE,
    kind TEXT NOT NULL, -- shock_scenario | proposal_audit | pk_pair
    title TEXT NOT NULL,
    payload_json TEXT NOT NULL DEFAULT '{}',
    linked_rel_ids_json TEXT NOT NULL DEFAULT '[]'
);

-- 3. Agent, Governance & Alert Layer
CREATE TABLE IF NOT EXISTS info_sources (
    source_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    source_type TEXT NOT NULL DEFAULT 'rss', -- rss | url | arxiv | custom
    url_or_query TEXT NOT NULL,
    tier INTEGER NOT NULL DEFAULT 1, -- 1 | 2
    track_ids_json TEXT NOT NULL DEFAULT '[]',
    cron_expr TEXT NOT NULL DEFAULT '0 8 * * *',
    daily_cap INTEGER NOT NULL DEFAULT 20,
    enabled INTEGER NOT NULL DEFAULT 0,
    last_fetched_at TEXT NOT NULL DEFAULT '',
    last_status TEXT NOT NULL DEFAULT 'ready'
);

CREATE TABLE IF NOT EXISTS intake_items (
    intake_id TEXT PRIMARY KEY,
    channel TEXT NOT NULL, -- scheduled | manual_file | manual_url | manual_text | personal_note
    source_id TEXT REFERENCES info_sources(source_id),
    doc_id TEXT REFERENCES documents(doc_id),
    raw_title TEXT NOT NULL,
    pipeline_status TEXT NOT NULL DEFAULT 'ingested', -- ingested|prefilter_rejected|hlg_extracted|impact_analyzed|silently_archived|honest_no_link
    prefilter_reason TEXT NOT NULL DEFAULT '',
    impact_summary_json TEXT NOT NULL DEFAULT '{}',
    latent_connection_json TEXT NOT NULL DEFAULT '{}',
    created_by TEXT NOT NULL DEFAULT 'Austin',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS change_proposals (
    proposal_id TEXT PRIMARY KEY,
    intake_id TEXT REFERENCES intake_items(intake_id),
    rebuttal_id TEXT,
    track_id TEXT NOT NULL REFERENCES tracks(track_id),
    target_type TEXT NOT NULL, -- conclusion_block | hypothesis | conflict | new_topic
    target_id TEXT NOT NULL,
    impact_type TEXT NOT NULL, -- supports | refutes | supplements | emerges | manual_edit
    impact_score REAL NOT NULL DEFAULT 0.75,
    priority TEXT NOT NULL DEFAULT 'medium', -- high | medium | low
    before_snapshot_json TEXT NOT NULL DEFAULT '{}',
    proposed_snapshot_json TEXT NOT NULL DEFAULT '{}',
    reason_and_evidence_json TEXT NOT NULL DEFAULT '{}',
    affected_cross_links_json TEXT NOT NULL DEFAULT '[]',
    review_status TEXT NOT NULL DEFAULT 'pending_review', -- pending_review | approved | rejected | revising
    review_note TEXT NOT NULL DEFAULT '',
    reviewed_by TEXT NOT NULL DEFAULT '',
    reviewed_at TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_proposals_status ON change_proposals(review_status, priority);
CREATE INDEX IF NOT EXISTS idx_proposals_target ON change_proposals(target_type, target_id);

CREATE TABLE IF NOT EXISTS perspective_suggestions (
    suggestion_id TEXT PRIMARY KEY,
    track_id TEXT NOT NULL REFERENCES tracks(track_id),
    stage_id TEXT NOT NULL DEFAULT '',
    framework_name TEXT NOT NULL,
    title TEXT NOT NULL,
    blindspot_reason TEXT NOT NULL,
    proposed_questions_json TEXT NOT NULL DEFAULT '[]',
    evidence_clues_json TEXT NOT NULL DEFAULT '[]',
    decision_value TEXT NOT NULL DEFAULT '',
    adoption_status TEXT NOT NULL DEFAULT 'pending', -- pending | adopted | dismissed
    dismiss_reason TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS rebuttal_threads (
    rebuttal_id TEXT PRIMARY KEY,
    track_id TEXT NOT NULL REFERENCES tracks(track_id),
    target_type TEXT NOT NULL,
    target_id TEXT NOT NULL,
    rebuttal_type TEXT NOT NULL,
    user_argument TEXT NOT NULL,
    attached_intake_id TEXT REFERENCES intake_items(intake_id),
    messages_json TEXT NOT NULL DEFAULT '[]',
    generated_proposal_id TEXT REFERENCES change_proposals(proposal_id),
    created_by TEXT NOT NULL DEFAULT '战略负责人',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS revision_history (
    rev_id TEXT PRIMARY KEY,
    target_type TEXT NOT NULL,
    target_id TEXT NOT NULL,
    version_no INTEGER NOT NULL,
    before_content_json TEXT NOT NULL DEFAULT '{}',
    after_content_json TEXT NOT NULL DEFAULT '{}',
    proposal_id TEXT REFERENCES change_proposals(proposal_id),
    edit_reason TEXT NOT NULL DEFAULT '',
    actor TEXT NOT NULL DEFAULT '战略负责人',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS alert_rules_and_logs (
    record_id TEXT PRIMARY KEY,
    record_kind TEXT NOT NULL, -- rule | log
    channel TEXT NOT NULL DEFAULT 'in_app', -- in_app | feishu_webhook | email
    trigger_level TEXT NOT NULL DEFAULT 'high',
    config_json TEXT NOT NULL DEFAULT '{}',
    payload_summary TEXT NOT NULL DEFAULT '',
    delivery_status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- 4. Dynamic Decision Ledger (Every decision point across Tracks, Topics L1..Ln, Hypotheses, Conflicts & Proposals)
CREATE TABLE IF NOT EXISTS decisions (
    decision_id TEXT PRIMARY KEY,
    track_id TEXT NOT NULL REFERENCES tracks(track_id) ON DELETE CASCADE,
    target_type TEXT NOT NULL, -- track | topic | hypothesis_pair | conflict | proposal
    target_id TEXT NOT NULL,
    target_title TEXT NOT NULL DEFAULT '',
    choice_key TEXT NOT NULL, -- adopt_a | adopt_b | proceed | conditional | defer | reject | custom
    choice_label TEXT NOT NULL,
    rationale TEXT NOT NULL DEFAULT '',
    owner TEXT NOT NULL DEFAULT '战略负责人',
    review_trigger TEXT NOT NULL DEFAULT '',
    cascade_summary TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'active', -- active | reverted
    decided_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_decisions_target ON decisions(target_type, target_id, status);
CREATE INDEX IF NOT EXISTS idx_decisions_track ON decisions(track_id, status);

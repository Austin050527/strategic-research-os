-- Strategic Research OS v4.0 — Production PostgreSQL 16 + pgvector Schema
-- 100% isomorphic with backend/db/schema_sqlite.sql; ready for single-tenant cloud deployment.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS tracks (
    track_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL DEFAULT 'default',
    name TEXT NOT NULL,
    tag TEXT NOT NULL DEFAULT '',
    question TEXT NOT NULL,
    short_verdict TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'contested',
    decision_line TEXT NOT NULL DEFAULT '',
    stop_condition TEXT NOT NULL DEFAULT '',
    review_trigger TEXT NOT NULL DEFAULT '',
    sort_order INT NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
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
    theory_rel_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    status TEXT NOT NULL DEFAULT 'contested',
    sort_order INT NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS topics (
    topic_id TEXT PRIMARY KEY,
    track_id TEXT NOT NULL REFERENCES tracks(track_id) ON DELETE CASCADE,
    stage_id TEXT NOT NULL REFERENCES stages(stage_id) ON DELETE CASCADE,
    code TEXT NOT NULL,
    title TEXT NOT NULL,
    short_verdict TEXT NOT NULL DEFAULT '',
    split_dimension TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'contested',
    sort_order INT NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS conclusion_blocks (
    block_id TEXT PRIMARY KEY,
    topic_id TEXT NOT NULL REFERENCES topics(topic_id) ON DELETE CASCADE,
    slot_type TEXT NOT NULL,
    slot_label TEXT NOT NULL,
    version_no INT NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'supported',
    headline TEXT NOT NULL,
    summary TEXT NOT NULL DEFAULT '',
    gap_note TEXT NOT NULL DEFAULT '',
    source_rel_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    support_rel_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    challenge_rel_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    updated_by TEXT NOT NULL DEFAULT 'system_hlg_v3',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS hypotheses (
    hyp_id TEXT PRIMARY KEY,
    topic_id TEXT NOT NULL REFERENCES topics(topic_id) ON DELETE CASCADE,
    side TEXT NOT NULL,
    code TEXT NOT NULL,
    version_no INT NOT NULL DEFAULT 1,
    title TEXT NOT NULL,
    premise TEXT NOT NULL DEFAULT '',
    plan TEXT NOT NULL DEFAULT '',
    source_rel_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    updated_by TEXT NOT NULL DEFAULT 'system_hlg_v3',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS conflicts (
    conflict_id TEXT PRIMARY KEY,
    track_id TEXT NOT NULL REFERENCES tracks(track_id) ON DELETE CASCADE,
    topic_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    title TEXT NOT NULL,
    camp_a JSONB NOT NULL DEFAULT '{}'::jsonb,
    camp_b JSONB NOT NULL DEFAULT '{}'::jsonb,
    root_cause TEXT NOT NULL DEFAULT '',
    verification_action TEXT NOT NULL DEFAULT '',
    linked_rel_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    status TEXT NOT NULL DEFAULT 'contested',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS cross_links (
    link_id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    kind_label TEXT NOT NULL,
    from_track TEXT NOT NULL REFERENCES tracks(track_id),
    from_stage TEXT NOT NULL DEFAULT '',
    from_topic TEXT NOT NULL DEFAULT '',
    to_track TEXT NOT NULL REFERENCES tracks(track_id),
    to_stage TEXT NOT NULL DEFAULT '',
    to_topic TEXT NOT NULL DEFAULT '',
    title TEXT NOT NULL,
    rationale TEXT NOT NULL,
    bridge_rel_ids JSONB NOT NULL DEFAULT '[]'::jsonb
);

CREATE TABLE IF NOT EXISTS domains (
    domain_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    group_name TEXT NOT NULL DEFAULT '',
    is_extended BOOLEAN NOT NULL DEFAULT FALSE,
    track_scope TEXT NOT NULL DEFAULT 'global',
    theory_anchor TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS organizations_and_players (
    entity_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    en_name TEXT NOT NULL DEFAULT '',
    entity_type TEXT NOT NULL DEFAULT 'org',
    region TEXT NOT NULL DEFAULT '',
    tier TEXT NOT NULL DEFAULT '',
    org_group TEXT NOT NULL DEFAULT '',
    org_group_label TEXT NOT NULL DEFAULT '',
    profile_fact TEXT NOT NULL DEFAULT '',
    tech_scenario TEXT NOT NULL DEFAULT '',
    pricing_ledger TEXT NOT NULL DEFAULT '',
    gene_diff TEXT NOT NULL DEFAULT '',
    enriched JSONB NOT NULL DEFAULT '{}'::jsonb,
    linked_rel_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    doc_count INT NOT NULL DEFAULT 0,
    relation_count INT NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS documents (
    doc_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL DEFAULT 'default',
    visibility_scope TEXT NOT NULL DEFAULT 'company_consensus',
    entity_id TEXT REFERENCES organizations_and_players(entity_id),
    track_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    title TEXT NOT NULL,
    source_url TEXT NOT NULL DEFAULT '',
    storage_path TEXT NOT NULL DEFAULT '',
    doc_format TEXT NOT NULL DEFAULT 'md',
    content_hash TEXT NOT NULL DEFAULT '',
    full_text TEXT NOT NULL DEFAULT '',
    excerpt TEXT NOT NULL DEFAULT '',
    evidence_grade TEXT NOT NULL DEFAULT 'A-已核实事实',
    published_at TEXT NOT NULL DEFAULT '',
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    embedding VECTOR(1536)
);

CREATE TABLE IF NOT EXISTS hlg_nodes (
    node_id TEXT PRIMARY KEY,
    canonical_key TEXT NOT NULL UNIQUE,
    layer TEXT NOT NULL DEFAULT 'T2',
    label_cn TEXT NOT NULL,
    label_en TEXT NOT NULL DEFAULT '',
    domain_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    track_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    degree INT NOT NULL DEFAULT 0,
    embedding VECTOR(1536)
);

CREATE TABLE IF NOT EXISTS hlg_relations (
    rel_id TEXT PRIMARY KEY,
    doc_id TEXT REFERENCES documents(doc_id),
    entity_id TEXT REFERENCES organizations_and_players(entity_id),
    domain_id TEXT NOT NULL DEFAULT '',
    track_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    source_key TEXT NOT NULL,
    source_cn TEXT NOT NULL,
    source_layer TEXT NOT NULL DEFAULT 'T2',
    target_key TEXT NOT NULL,
    target_cn TEXT NOT NULL,
    target_layer TEXT NOT NULL DEFAULT 'T2',
    relation_type TEXT NOT NULL,
    stance TEXT NOT NULL DEFAULT 'neutral',
    is_high_signal BOOLEAN NOT NULL DEFAULT FALSE,
    evidence_grade TEXT NOT NULL DEFAULT 'A-已核实事实',
    confidence REAL NOT NULL DEFAULT 0.85,
    explanation_cn TEXT NOT NULL,
    quote_snippet TEXT NOT NULL DEFAULT '',
    rationale_tau JSONB NOT NULL DEFAULT '{}'::jsonb,
    linked_entity_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    status TEXT NOT NULL DEFAULT 'active'
);

CREATE TABLE IF NOT EXISTS scenarios_and_proposals (
    item_id TEXT PRIMARY KEY,
    track_id TEXT NOT NULL REFERENCES tracks(track_id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    linked_rel_ids JSONB NOT NULL DEFAULT '[]'::jsonb
);

CREATE TABLE IF NOT EXISTS info_sources (
    source_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    source_type TEXT NOT NULL DEFAULT 'rss',
    url_or_query TEXT NOT NULL,
    tier INT NOT NULL DEFAULT 1,
    track_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    cron_expr TEXT NOT NULL DEFAULT '0 8 * * *',
    daily_cap INT NOT NULL DEFAULT 20,
    enabled BOOLEAN NOT NULL DEFAULT FALSE,
    last_fetched_at TIMESTAMPTZ,
    last_status TEXT NOT NULL DEFAULT 'ready'
);

CREATE TABLE IF NOT EXISTS intake_items (
    intake_id TEXT PRIMARY KEY,
    channel TEXT NOT NULL,
    source_id TEXT REFERENCES info_sources(source_id),
    doc_id TEXT REFERENCES documents(doc_id),
    raw_title TEXT NOT NULL,
    pipeline_status TEXT NOT NULL DEFAULT 'ingested',
    prefilter_reason TEXT NOT NULL DEFAULT '',
    impact_summary JSONB NOT NULL DEFAULT '{}'::jsonb,
    latent_connection JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_by TEXT NOT NULL DEFAULT 'Austin',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS change_proposals (
    proposal_id TEXT PRIMARY KEY,
    intake_id TEXT REFERENCES intake_items(intake_id),
    rebuttal_id TEXT,
    track_id TEXT NOT NULL REFERENCES tracks(track_id),
    target_type TEXT NOT NULL,
    target_id TEXT NOT NULL,
    impact_type TEXT NOT NULL,
    impact_score REAL NOT NULL DEFAULT 0.75,
    priority TEXT NOT NULL DEFAULT 'medium',
    before_snapshot JSONB NOT NULL DEFAULT '{}'::jsonb,
    proposed_snapshot JSONB NOT NULL DEFAULT '{}'::jsonb,
    reason_and_evidence JSONB NOT NULL DEFAULT '{}'::jsonb,
    affected_cross_links JSONB NOT NULL DEFAULT '[]'::jsonb,
    review_status TEXT NOT NULL DEFAULT 'pending_review',
    review_note TEXT NOT NULL DEFAULT '',
    reviewed_by TEXT NOT NULL DEFAULT '',
    reviewed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS perspective_suggestions (
    suggestion_id TEXT PRIMARY KEY,
    track_id TEXT NOT NULL REFERENCES tracks(track_id),
    stage_id TEXT NOT NULL DEFAULT '',
    framework_name TEXT NOT NULL,
    title TEXT NOT NULL,
    blindspot_reason TEXT NOT NULL,
    proposed_questions JSONB NOT NULL DEFAULT '[]'::jsonb,
    evidence_clues JSONB NOT NULL DEFAULT '[]'::jsonb,
    decision_value TEXT NOT NULL DEFAULT '',
    adoption_status TEXT NOT NULL DEFAULT 'pending',
    dismiss_reason TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS rebuttal_threads (
    rebuttal_id TEXT PRIMARY KEY,
    track_id TEXT NOT NULL REFERENCES tracks(track_id),
    target_type TEXT NOT NULL,
    target_id TEXT NOT NULL,
    rebuttal_type TEXT NOT NULL,
    user_argument TEXT NOT NULL,
    attached_intake_id TEXT REFERENCES intake_items(intake_id),
    messages JSONB NOT NULL DEFAULT '[]'::jsonb,
    generated_proposal_id TEXT REFERENCES change_proposals(proposal_id),
    created_by TEXT NOT NULL DEFAULT '战略负责人',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS revision_history (
    rev_id TEXT PRIMARY KEY,
    target_type TEXT NOT NULL,
    target_id TEXT NOT NULL,
    version_no INT NOT NULL,
    before_content JSONB NOT NULL DEFAULT '{}'::jsonb,
    after_content JSONB NOT NULL DEFAULT '{}'::jsonb,
    proposal_id TEXT REFERENCES change_proposals(proposal_id),
    edit_reason TEXT NOT NULL DEFAULT '',
    actor TEXT NOT NULL DEFAULT '战略负责人',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS alert_rules_and_logs (
    record_id TEXT PRIMARY KEY,
    record_kind TEXT NOT NULL,
    channel TEXT NOT NULL DEFAULT 'in_app',
    trigger_level TEXT NOT NULL DEFAULT 'high',
    config JSONB NOT NULL DEFAULT '{}'::jsonb,
    payload_summary TEXT NOT NULL DEFAULT '',
    delivery_status TEXT NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

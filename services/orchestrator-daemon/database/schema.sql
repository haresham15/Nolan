-- Project J.A.R.V.I.S. Core Database Schema (PostgreSQL 16 + pgvector / SQLite WAL compatible)

CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    active_protocol TEXT DEFAULT 'DEFAULT',
    active_repo_path TEXT
);

CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    session_id TEXT REFERENCES sessions(id),
    sender TEXT CHECK (sender IN ('USER', 'JARVIS', 'SUBAGENT')),
    input_mode TEXT CHECK (input_mode IN ('VOICE', 'TEXT', 'FILE', 'SIRI')),
    text_content TEXT NOT NULL,
    attachments_json TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS dag_executions (
    id TEXT PRIMARY KEY,
    message_id TEXT REFERENCES messages(id),
    hydrogen_intent_json TEXT,
    dag_structure_json TEXT,
    status TEXT DEFAULT 'QUEUED',
    execution_time_ms REAL DEFAULT 0.0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS subagent_tasks (
    id TEXT PRIMARY KEY,
    dag_id TEXT REFERENCES dag_executions(id),
    node_id TEXT NOT NULL,
    model_target TEXT NOT NULL,
    worker_node TEXT NOT NULL DEFAULT 'LOCAL_PC',
    tokens_in INTEGER DEFAULT 0,
    tokens_out INTEGER DEFAULT 0,
    cost_usd_saved REAL NOT NULL DEFAULT 0.0,
    latency_ms REAL DEFAULT 0.0,
    result_summary TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS permission_audit_log (
    id TEXT PRIMARY KEY,
    dag_id TEXT,
    tier INTEGER NOT NULL,
    mcp_server TEXT NOT NULL,
    tool_name TEXT NOT NULL,
    payload_preview TEXT,
    resolution TEXT CHECK (resolution IN ('AUTO', 'APPROVED', 'DENIED', 'REVERTED')),
    resolved_by TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS episodic_memories (
    id TEXT PRIMARY KEY,
    namespace TEXT NOT NULL,
    fact_text TEXT NOT NULL,
    embedding_json TEXT,
    confidence_score REAL DEFAULT 1.0,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS iot_entity_cache (
    entity_id TEXT PRIMARY KEY,
    domain TEXT NOT NULL,
    friendly_name TEXT NOT NULL,
    state_json TEXT NOT NULL,
    last_synced_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Autonomous Hook Engine, Watchers, Notifications, Voice Calls & Hydrogen Ledger

CREATE TABLE IF NOT EXISTS hooks (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT DEFAULT '',
    enabled INTEGER NOT NULL DEFAULT 1,
    trigger_type TEXT NOT NULL,
    trigger_config_json TEXT NOT NULL DEFAULT '{}',
    condition_json TEXT NOT NULL DEFAULT '{}',
    action_type TEXT NOT NULL,
    action_config_json TEXT NOT NULL DEFAULT '{}',
    severity TEXT NOT NULL DEFAULT 'NORMAL',
    cooldown_sec INTEGER NOT NULL DEFAULT 300,
    only_when_away INTEGER NOT NULL DEFAULT 0,
    quiet_hours_bypass INTEGER NOT NULL DEFAULT 0,
    max_tier INTEGER NOT NULL DEFAULT 1,
    last_triggered_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS hook_runs (
    id TEXT PRIMARY KEY,
    hook_id TEXT NOT NULL,
    event_topic TEXT NOT NULL,
    event_payload_json TEXT NOT NULL DEFAULT '{}',
    status TEXT NOT NULL,
    dag_id TEXT,
    output_summary TEXT,
    error_text TEXT,
    latency_ms REAL DEFAULT 0.0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS notifications (
    id TEXT PRIMARY KEY,
    severity TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    source_hook_id TEXT,
    gate_id TEXT,
    channels_json TEXT NOT NULL DEFAULT '[]',
    ack_status TEXT NOT NULL DEFAULT 'PENDING',
    ack_by TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    acked_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS voice_calls (
    id TEXT PRIMARY KEY,
    twilio_call_sid TEXT,
    direction TEXT NOT NULL DEFAULT 'OUTBOUND',
    to_number TEXT NOT NULL DEFAULT '',
    reason TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'INITIATED',
    transcript_json TEXT NOT NULL DEFAULT '[]',
    tools_invoked_json TEXT NOT NULL DEFAULT '[]',
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    ended_at TIMESTAMP,
    duration_sec REAL DEFAULT 0.0
);

CREATE TABLE IF NOT EXISTS watcher_state (
    watcher_name TEXT PRIMARY KEY,
    cursor_json TEXT NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'IDLE',
    error_count INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    events_emitted INTEGER NOT NULL DEFAULT 0,
    last_poll_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS semantic_cache (
    cache_key TEXT PRIMARY KEY,
    namespace TEXT NOT NULL DEFAULT 'default',
    prompt_text TEXT NOT NULL,
    response_json TEXT NOT NULL,
    est_tokens INTEGER NOT NULL DEFAULT 250,
    expires_at REAL NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS token_usage_ledger (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    model_target TEXT NOT NULL,
    worker_node TEXT NOT NULL DEFAULT 'LOCAL_PC',
    tokens_in INTEGER NOT NULL DEFAULT 0,
    tokens_out INTEGER NOT NULL DEFAULT 0,
    cache_hit INTEGER NOT NULL DEFAULT 0,
    tokens_saved INTEGER NOT NULL DEFAULT 0,
    cost_usd_saved REAL NOT NULL DEFAULT 0.0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_hook_runs_hook_created ON hook_runs (hook_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_notifications_status_created ON notifications (ack_status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_voice_calls_started ON voice_calls (started_at DESC);
CREATE INDEX IF NOT EXISTS idx_token_ledger_created ON token_usage_ledger (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_semantic_cache_ns_exp ON semantic_cache (namespace, expires_at);

-- A2A Bus, Blackboard Artifact Vault & Thread Time-Travel Snapshots

CREATE TABLE IF NOT EXISTS a2a_messages (
    msg_id TEXT PRIMARY KEY,
    thread_id TEXT NOT NULL,
    from_agent TEXT NOT NULL,
    to_agent TEXT NOT NULL,
    performative TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    intent_hash TEXT NOT NULL,
    hop_count INTEGER NOT NULL DEFAULT 1,
    max_hops INTEGER NOT NULL DEFAULT 4,
    remaining_token_budget INTEGER NOT NULL DEFAULT 12000,
    accepted INTEGER NOT NULL DEFAULT 1,
    rejection_reason TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS blackboard_artifacts (
    uri TEXT PRIMARY KEY,
    thread_id TEXT NOT NULL,
    artifact_type TEXT NOT NULL,
    file_path TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS thread_snapshots (
    id TEXT PRIMARY KEY,
    thread_id TEXT NOT NULL,
    repo_path TEXT,
    snapshot_json TEXT NOT NULL DEFAULT '{}',
    reverted INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_a2a_messages_thread_created ON a2a_messages (thread_id, created_at ASC);
CREATE INDEX IF NOT EXISTS idx_a2a_messages_cycle ON a2a_messages (thread_id, from_agent, to_agent, intent_hash);
CREATE INDEX IF NOT EXISTS idx_blackboard_thread_created ON blackboard_artifacts (thread_id, created_at ASC);
CREATE INDEX IF NOT EXISTS idx_thread_snapshots_thread_created ON thread_snapshots (thread_id, created_at ASC);

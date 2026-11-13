-- Project J.A.R.V.I.S. Core Database Schema (PostgreSQL 16 + pgvector / SQLite compatible)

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
    tokens_in INTEGER DEFAULT 0,
    tokens_out INTEGER DEFAULT 0,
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

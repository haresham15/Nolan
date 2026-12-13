"""
N.O.L.A.N. (formerly J.A.R.V.I.S.) Local Database Persistence (SQLite WAL + Async Offloading)
"""
import asyncio
import hashlib
import json
import os
import shutil
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, TypeVar

from .vector_memory import deserialize_embedding, embed_text, rank_semantic_memories, serialize_embedding

_BASE_DIR = Path(__file__).parent.parent
_LEGACY_DB_PATH = _BASE_DIR / "jarvis_local.db"
_DEFAULT_DB_PATH = _BASE_DIR / "nolan_local.db"


def resolve_db_path() -> str:
    explicit = os.getenv("NOLAN_DB_PATH") or os.getenv("JARVIS_DB_PATH")
    if explicit:
        return explicit
    if not _DEFAULT_DB_PATH.exists() and _LEGACY_DB_PATH.exists():
        shutil.copy2(_LEGACY_DB_PATH, _DEFAULT_DB_PATH)
    return str(_DEFAULT_DB_PATH)


DB_PATH = resolve_db_path()
SCHEMA_PATH = Path(__file__).parent / "schema.sql"

T = TypeVar("T")


class LocalDatabase:
    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self._write_lock = threading.RLock()
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA busy_timeout=5000;")
        return conn

    async def run(self, fn: Callable[..., T], *args: Any, **kwargs: Any) -> T:
        """Executes blocking SQLite operations in a worker thread to keep the asyncio loop non-blocking."""
        return await asyncio.to_thread(fn, *args, **kwargs)

    def _init_db(self):
        with self._write_lock, self._get_connection() as conn:
            if SCHEMA_PATH.exists():
                with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
                    conn.executescript(f.read())

            self._ensure_column(conn, "subagent_tasks", "worker_node", "TEXT NOT NULL DEFAULT 'LOCAL_PC'")
            self._ensure_column(conn, "subagent_tasks", "cost_usd_saved", "REAL NOT NULL DEFAULT 0.0")
            self._ensure_column(conn, "token_usage_ledger", "worker_node", "TEXT NOT NULL DEFAULT 'LOCAL_PC'")
            self._ensure_column(conn, "token_usage_ledger", "cost_usd_saved", "REAL NOT NULL DEFAULT 0.0")
            self._ensure_column(conn, "episodic_memories", "embedding_json", "TEXT")

            count = conn.execute("SELECT count(*) as cnt FROM episodic_memories").fetchone()["cnt"]
            if count == 0:
                defaults = [
                    ("CODING", "User prefers Next.js 15 App Router with Zustand over Redux.", 0.98),
                    ("SMART_HOME", "Desk bias lighting strictly set to 6500K during DaVinci color grading sessions.", 0.95),
                    ("SCHOOL", "CSE 3461 professor requires IEEE citation style on all networking labs.", 0.99),
                    ("PERSONAL", "Prefers composed, articulate British wit with situational brevity.", 1.0),
                ]
                for ns, fact, conf in defaults:
                    emb = serialize_embedding(embed_text(fact))
                    conn.execute(
                        "INSERT INTO episodic_memories (id, namespace, fact_text, embedding_json, confidence_score) VALUES (?, ?, ?, ?, ?)",
                        (str(uuid.uuid4()), ns, fact, emb, conf),
                    )

            dag_count = conn.execute("SELECT count(*) as cnt FROM dag_executions").fetchone()["cnt"]
            if dag_count == 0:
                seed_dags = [
                    {
                        "id": "dag-exec-001",
                        "prompt": "Dim desk lights to 30%, inspect Canvas rubric for CSE 3461 Lab 3, and scaffold TCP socket handler in Claude",
                        "status": "COMPLETED",
                        "time_ms": 124.5,
                        "dag": {
                            "dag_id": "dag-exec-001",
                            "prompt": "Dim desk lights to 30%, inspect Canvas rubric for CSE 3461 Lab 3, and scaffold TCP socket handler in Claude",
                            "status": "COMPLETED",
                            "execution_time_ms": 124.5,
                            "nodes": [
                                {"node_id": "node-iot-1", "title": "Dim Desk Lightbar to 30%", "model_target": "HYDROGEN", "status": "COMPLETED", "permission_tier": 0, "output_result": "Desk Lightbar set to 30% brightness (5000K).", "latency_ms": 12.0},
                                {"node_id": "node-acad-2", "title": "Ingest CSE 3461 Canvas Rubric", "model_target": "GEMINI_PRO", "status": "COMPLETED", "permission_tier": 1, "output_result": "Extracted 3 grading criteria.", "latency_ms": 48.0},
                                {"node_id": "node-code-3", "title": "Scaffold Async TCP Socket Server in Claude", "model_target": "CLAUDE", "status": "COMPLETED", "permission_tier": 1, "output_result": "Generated non-blocking asyncio TCP server complying with RFC 793 specification.", "latency_ms": 64.5},
                            ],
                        },
                    },
                ]
                for sd in seed_dags:
                    conn.execute(
                        """
                        INSERT INTO dag_executions (id, hydrogen_intent_json, dag_structure_json, status, execution_time_ms)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (sd["id"], json.dumps({"prompt": sd["prompt"]}), json.dumps(sd["dag"]), sd["status"], sd["time_ms"]),
                    )
            conn.commit()

    @staticmethod
    def _ensure_column(conn: sqlite3.Connection, table: str, column: str, definition: str) -> None:
        cols = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        if column not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

    # --- Messages & DAG History ---

    def record_message(self, session_id: str, sender: str, input_mode: str, text: str, attachments: Optional[List[str]] = None) -> str:
        msg_id = str(uuid.uuid4())
        with self._write_lock, self._get_connection() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO sessions (id) VALUES (?)",
                (session_id,),
            )
            conn.execute(
                """
                INSERT INTO messages (id, session_id, sender, input_mode, text_content, attachments_json)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (msg_id, session_id, sender, input_mode, text, json.dumps(attachments or [])),
            )
            conn.commit()
        return msg_id

    def record_permission_audit(
        self,
        dag_id: str,
        tier: int,
        mcp_server: str,
        tool_name: str,
        payload: Dict[str, Any],
        resolution: str,
        resolved_by: str = "SYSTEM",
    ) -> str:
        log_id = str(uuid.uuid4())
        with self._write_lock, self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO permission_audit_log (id, dag_id, tier, mcp_server, tool_name, payload_preview, resolution, resolved_by)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (log_id, dag_id, tier, mcp_server, tool_name, json.dumps(payload), resolution, resolved_by),
            )
            conn.commit()
        return log_id

    def update_iot_cache(self, entity_id: str, domain: str, friendly_name: str, state: Dict[str, Any]):
        with self._write_lock, self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO iot_entity_cache (entity_id, domain, friendly_name, state_json)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(entity_id) DO UPDATE SET
                    state_json = excluded.state_json,
                    last_synced_at = CURRENT_TIMESTAMP
                """,
                (entity_id, domain, friendly_name, json.dumps(state)),
            )
            conn.commit()

    # --- Episodic Memories ---

    def add_episodic_memory(self, namespace: str, fact_text: str, confidence: float = 1.0) -> str:
        mem_id = str(uuid.uuid4())
        emb_json = serialize_embedding(embed_text(fact_text))
        with self._write_lock, self._get_connection() as conn:
            conn.execute(
                "INSERT INTO episodic_memories (id, namespace, fact_text, embedding_json, confidence_score) VALUES (?, ?, ?, ?, ?)",
                (mem_id, namespace.upper(), fact_text, emb_json, confidence),
            )
            conn.commit()
        return mem_id

    def search_episodic_memories(
        self,
        query: str,
        namespace: Optional[str] = None,
        top_k: int = 5,
    ) -> Dict[str, Any]:
        with self._get_connection() as conn:
            sql = "SELECT id, namespace, fact_text, embedding_json, confidence_score, updated_at FROM episodic_memories"
            params: List[Any] = []
            if namespace and namespace != "ALL":
                sql += " WHERE namespace = ?"
                params.append(namespace.upper())
            rows = conn.execute(sql, params).fetchall()

        prepared: List[Dict[str, Any]] = []
        missing_ids: List[tuple[str, str]] = []
        for r in rows:
            emb = deserialize_embedding(r["embedding_json"])
            if emb is None:
                emb = embed_text(r["fact_text"])
                missing_ids.append((serialize_embedding(emb), r["id"]))
            prepared.append(
                {
                    "id": r["id"],
                    "namespace": r["namespace"],
                    "fact_text": r["fact_text"],
                    "confidence_score": r["confidence_score"],
                    "updated_at": r["updated_at"],
                    "embedding": emb,
                }
            )
        if missing_ids:
            with self._write_lock, self._get_connection() as conn:
                conn.executemany("UPDATE episodic_memories SET embedding_json = ? WHERE id = ?", missing_ids)
                conn.commit()
        return rank_semantic_memories(query=query, rows=prepared, top_k=top_k)

    def list_episodic_memories(self, namespace: Optional[str] = None, query: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            sql = "SELECT * FROM episodic_memories"
            params: List[Any] = []
            conditions: List[str] = []
            if namespace and namespace != "ALL":
                conditions.append("namespace = ?")
                params.append(namespace.upper())
            if query:
                conditions.append("fact_text LIKE ?")
                params.append(f"%{query}%")
            if conditions:
                sql += " WHERE " + " AND ".join(conditions)
            sql += " ORDER BY updated_at DESC"
            rows = conn.execute(sql, params).fetchall()
            return [
                {
                    "id": r["id"],
                    "namespace": r["namespace"],
                    "fact_text": r["fact_text"],
                    "confidence_score": r["confidence_score"],
                    "updated_at": r["updated_at"],
                }
                for r in rows
            ]

    def delete_episodic_memory(self, mem_id: str) -> bool:
        with self._write_lock, self._get_connection() as conn:
            cur = conn.execute("DELETE FROM episodic_memories WHERE id = ?", (mem_id,))
            conn.commit()
            return cur.rowcount > 0

    def record_dag_execution(
        self,
        dag_id: str,
        prompt: str,
        dag_data: Dict[str, Any],
        status: str = "COMPLETED",
        execution_time_ms: float = 0.0,
        message_id: Optional[str] = None,
    ) -> str:
        status_str = status.value if hasattr(status, "value") else str(status)
        with self._write_lock, self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO dag_executions (id, message_id, hydrogen_intent_json, dag_structure_json, status, execution_time_ms)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    dag_structure_json = excluded.dag_structure_json,
                    status = excluded.status,
                    execution_time_ms = excluded.execution_time_ms
                """,
                (dag_id, message_id, json.dumps({"prompt": prompt}), json.dumps(dag_data), status_str, execution_time_ms),
            )
            conn.commit()
        return dag_id

    def list_dag_executions(self, limit: int = 30) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            rows = conn.execute(
                """
                SELECT id, message_id, hydrogen_intent_json, dag_structure_json, status, execution_time_ms, created_at
                FROM dag_executions
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            results = []
            for r in rows:
                intent = json.loads(r["hydrogen_intent_json"]) if r["hydrogen_intent_json"] else {}
                dag = json.loads(r["dag_structure_json"]) if r["dag_structure_json"] else {}
                results.append({
                    "id": r["id"],
                    "message_id": r["message_id"],
                    "prompt": intent.get("prompt", ""),
                    "status": r["status"],
                    "execution_time_ms": r["execution_time_ms"],
                    "created_at": r["created_at"],
                    "dag": dag,
                    "node_count": len(dag.get("nodes", [])) if isinstance(dag, dict) else 0,
                })
            return results

    def get_dag_execution(self, dag_id: str) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            row = conn.execute("SELECT * FROM dag_executions WHERE id = ?", (dag_id,)).fetchone()
            if not row:
                return None
            dag = json.loads(row["dag_structure_json"]) if row["dag_structure_json"] else {}
            intent = json.loads(row["hydrogen_intent_json"]) if row["hydrogen_intent_json"] else {}
            return {
                "id": row["id"],
                "prompt": intent.get("prompt", ""),
                "status": row["status"],
                "execution_time_ms": row["execution_time_ms"],
                "created_at": row["created_at"],
                "dag": dag,
            }

    # --- Autonomous Hooks CRUD ---

    def upsert_hook(self, hook: Dict[str, Any]) -> str:
        with self._write_lock, self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO hooks (
                    id, name, description, enabled, trigger_type, trigger_config_json,
                    condition_json, action_type, action_config_json, severity,
                    cooldown_sec, only_when_away, quiet_hours_bypass, max_tier, last_triggered_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    description = excluded.description,
                    enabled = excluded.enabled,
                    trigger_type = excluded.trigger_type,
                    trigger_config_json = excluded.trigger_config_json,
                    condition_json = excluded.condition_json,
                    action_type = excluded.action_type,
                    action_config_json = excluded.action_config_json,
                    severity = excluded.severity,
                    cooldown_sec = excluded.cooldown_sec,
                    only_when_away = excluded.only_when_away,
                    quiet_hours_bypass = excluded.quiet_hours_bypass,
                    max_tier = excluded.max_tier,
                    last_triggered_at = COALESCE(excluded.last_triggered_at, hooks.last_triggered_at)
                """,
                (
                    hook["id"],
                    hook["name"],
                    hook.get("description", ""),
                    1 if hook.get("enabled", True) else 0,
                    hook["trigger_type"],
                    json.dumps(hook.get("trigger_config", {})),
                    json.dumps(hook.get("condition", {})),
                    hook["action_type"],
                    json.dumps(hook.get("action_config", {})),
                    hook.get("severity", "NORMAL"),
                    int(hook.get("cooldown_sec", 300)),
                    1 if hook.get("only_when_away", False) else 0,
                    1 if hook.get("quiet_hours_bypass", False) else 0,
                    int(hook.get("max_tier", 1)),
                    hook.get("last_triggered_at"),
                ),
            )
            conn.commit()
        return hook["id"]

    def list_hooks(self) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            rows = conn.execute("SELECT * FROM hooks ORDER BY created_at ASC").fetchall()
            return [
                {
                    "id": r["id"],
                    "name": r["name"],
                    "description": r["description"],
                    "enabled": bool(r["enabled"]),
                    "trigger_type": r["trigger_type"],
                    "trigger_config": json.loads(r["trigger_config_json"] or "{}"),
                    "condition": json.loads(r["condition_json"] or "{}"),
                    "action_type": r["action_type"],
                    "action_config": json.loads(r["action_config_json"] or "{}"),
                    "severity": r["severity"],
                    "cooldown_sec": r["cooldown_sec"],
                    "only_when_away": bool(r["only_when_away"]),
                    "quiet_hours_bypass": bool(r["quiet_hours_bypass"]),
                    "max_tier": r["max_tier"],
                    "last_triggered_at": r["last_triggered_at"],
                }
                for r in rows
            ]

    def set_hook_enabled(self, hook_id: str, enabled: bool) -> bool:
        with self._write_lock, self._get_connection() as conn:
            cur = conn.execute("UPDATE hooks SET enabled = ? WHERE id = ?", (1 if enabled else 0, hook_id))
            conn.commit()
            return cur.rowcount > 0

    def delete_hook(self, hook_id: str) -> bool:
        with self._write_lock, self._get_connection() as conn:
            cur = conn.execute("DELETE FROM hooks WHERE id = ?", (hook_id,))
            conn.commit()
            return cur.rowcount > 0

    def mark_hook_triggered(self, hook_id: str, ts_iso: str):
        with self._write_lock, self._get_connection() as conn:
            conn.execute("UPDATE hooks SET last_triggered_at = ? WHERE id = ?", (ts_iso, hook_id))
            conn.commit()

    def record_hook_run(self, run: Dict[str, Any]) -> str:
        run_id = run.get("id") or str(uuid.uuid4())
        with self._write_lock, self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO hook_runs (id, hook_id, event_topic, event_payload_json, status, dag_id, output_summary, error_text, latency_ms)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    run["hook_id"],
                    run["event_topic"],
                    json.dumps(run.get("event_payload", {})),
                    run.get("status", "COMPLETED"),
                    run.get("dag_id"),
                    run.get("output_summary"),
                    run.get("error_text"),
                    float(run.get("latency_ms", 0.0)),
                ),
            )
            conn.commit()
        return run_id

    def list_hook_runs(self, limit: int = 50, hook_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            if hook_id:
                rows = conn.execute(
                    "SELECT * FROM hook_runs WHERE hook_id = ? ORDER BY created_at DESC LIMIT ?",
                    (hook_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM hook_runs ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            return [
                {
                    "id": r["id"],
                    "hook_id": r["hook_id"],
                    "event_topic": r["event_topic"],
                    "event_payload": json.loads(r["event_payload_json"] or "{}"),
                    "status": r["status"],
                    "dag_id": r["dag_id"],
                    "output_summary": r["output_summary"],
                    "error_text": r["error_text"],
                    "latency_ms": r["latency_ms"],
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    # --- Notifications Ledger ---

    def record_notification(self, notif: Dict[str, Any]) -> str:
        nid = notif.get("id") or str(uuid.uuid4())
        with self._write_lock, self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO notifications (id, severity, title, body, source_hook_id, gate_id, channels_json, ack_status, ack_by)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    channels_json = excluded.channels_json,
                    ack_status = excluded.ack_status,
                    ack_by = COALESCE(excluded.ack_by, notifications.ack_by)
                """,
                (
                    nid,
                    notif.get("severity", "NORMAL"),
                    notif["title"],
                    notif["body"],
                    notif.get("source_hook_id"),
                    notif.get("gate_id"),
                    json.dumps(notif.get("channels_dispatched", [])),
                    notif.get("ack_status", "PENDING"),
                    notif.get("ack_by"),
                ),
            )
            conn.commit()
        return nid

    def ack_notification(self, notification_id: str, ack_by: str = "USER") -> bool:
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._write_lock, self._get_connection() as conn:
            cur = conn.execute(
                "UPDATE notifications SET ack_status = 'ACKED', ack_by = ?, acked_at = ? WHERE id = ?",
                (ack_by, now_iso, notification_id),
            )
            conn.commit()
            return cur.rowcount > 0

    def list_notifications(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            rows = conn.execute("SELECT * FROM notifications ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
            return [
                {
                    "id": r["id"],
                    "severity": r["severity"],
                    "title": r["title"],
                    "body": r["body"],
                    "source_hook_id": r["source_hook_id"],
                    "gate_id": r["gate_id"],
                    "channels_dispatched": json.loads(r["channels_json"] or "[]"),
                    "ack_status": r["ack_status"],
                    "ack_by": r["ack_by"],
                    "created_at": r["created_at"],
                    "acked_at": r["acked_at"],
                }
                for r in rows
            ]

    # --- Voice Call Ledger ---

    def upsert_voice_call(self, call: Dict[str, Any]) -> str:
        cid = call["id"]
        with self._write_lock, self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO voice_calls (id, twilio_call_sid, direction, to_number, reason, status, transcript_json, tools_invoked_json, ended_at, duration_sec)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    twilio_call_sid = COALESCE(excluded.twilio_call_sid, voice_calls.twilio_call_sid),
                    status = excluded.status,
                    transcript_json = excluded.transcript_json,
                    tools_invoked_json = excluded.tools_invoked_json,
                    ended_at = COALESCE(excluded.ended_at, voice_calls.ended_at),
                    duration_sec = excluded.duration_sec
                """,
                (
                    cid,
                    call.get("twilio_call_sid"),
                    call.get("direction", "OUTBOUND"),
                    call.get("to_number", ""),
                    call.get("reason", ""),
                    call.get("status", "INITIATED"),
                    json.dumps(call.get("transcript", [])),
                    json.dumps(call.get("tools_invoked", [])),
                    call.get("ended_at"),
                    float(call.get("duration_sec", 0.0)),
                ),
            )
            conn.commit()
        return cid

    def list_voice_calls(self, limit: int = 30) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            rows = conn.execute("SELECT * FROM voice_calls ORDER BY started_at DESC LIMIT ?", (limit,)).fetchall()
            return [
                {
                    "id": r["id"],
                    "twilio_call_sid": r["twilio_call_sid"],
                    "direction": r["direction"],
                    "to_number": r["to_number"],
                    "reason": r["reason"],
                    "status": r["status"],
                    "transcript": json.loads(r["transcript_json"] or "[]"),
                    "tools_invoked": json.loads(r["tools_invoked_json"] or "[]"),
                    "started_at": r["started_at"],
                    "ended_at": r["ended_at"],
                    "duration_sec": r["duration_sec"],
                }
                for r in rows
            ]

    def count_recent_outbound_calls(self, window_minutes: int = 60) -> int:
        with self._get_connection() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) as cnt FROM voice_calls
                WHERE direction = 'OUTBOUND'
                  AND status != 'FAILED'
                  AND started_at >= datetime('now', ?)
                """,
                (f"-{int(window_minutes)} minutes",),
            ).fetchone()
            return int(row["cnt"]) if row else 0

    # --- Watcher Cursors & Token Budget Ledger ---

    def upsert_watcher_state(self, name: str, status: str, cursor: Dict[str, Any], error_count: int = 0, last_error: Optional[str] = None, events_emitted: int = 0):
        with self._write_lock, self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO watcher_state (watcher_name, cursor_json, status, error_count, last_error, events_emitted, last_poll_at)
                VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(watcher_name) DO UPDATE SET
                    cursor_json = excluded.cursor_json,
                    status = excluded.status,
                    error_count = excluded.error_count,
                    last_error = excluded.last_error,
                    events_emitted = excluded.events_emitted,
                    last_poll_at = CURRENT_TIMESTAMP
                """,
                (name, json.dumps(cursor), status, error_count, last_error, events_emitted),
            )
            conn.commit()

    def get_watcher_cursor(self, name: str) -> Dict[str, Any]:
        with self._get_connection() as conn:
            row = conn.execute("SELECT cursor_json FROM watcher_state WHERE watcher_name = ?", (name,)).fetchone()
            return json.loads(row["cursor_json"]) if row and row["cursor_json"] else {}

    def record_token_usage(
        self,
        source: str,
        model_target: str,
        tokens_in: int = 0,
        tokens_out: int = 0,
        cache_hit: bool = False,
        tokens_saved: int = 0,
        worker_node: str = "LOCAL_PC",
        cost_usd_saved: float = 0.0,
    ) -> str:
        tid = str(uuid.uuid4())
        with self._write_lock, self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO token_usage_ledger (id, source, model_target, worker_node, tokens_in, tokens_out, cache_hit, tokens_saved, cost_usd_saved)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tid,
                    source,
                    model_target,
                    worker_node,
                    int(tokens_in),
                    int(tokens_out),
                    1 if cache_hit else 0,
                    int(tokens_saved),
                    float(cost_usd_saved),
                ),
            )
            conn.commit()
        return tid

    def get_token_budget_summary(self, hourly_limit: int = 50000, daily_limit: int = 300000, hourly_call_limit: int = 3) -> Dict[str, Any]:
        with self._get_connection() as conn:
            hr = conn.execute(
                """
                SELECT COALESCE(SUM(tokens_in + tokens_out), 0) as used
                FROM token_usage_ledger
                WHERE created_at >= datetime('now', '-60 minutes')
                """
            ).fetchone()
            day = conn.execute(
                """
                SELECT COALESCE(SUM(tokens_in + tokens_out), 0) as used,
                       COALESCE(SUM(cache_hit), 0) as hits,
                       COALESCE(SUM(tokens_saved), 0) as saved,
                       COALESCE(SUM(cost_usd_saved), 0.0) as usd_saved,
                       COALESCE(SUM(CASE WHEN worker_node = 'HOMELAB_QWEN' THEN tokens_in + tokens_out ELSE 0 END), 0) as homelab_used
                FROM token_usage_ledger
                WHERE created_at >= datetime('now', '-24 hours')
                """
            ).fetchone()
            hourly_used = int(hr["used"]) if hr else 0
            daily_used = int(day["used"]) if day else 0
            homelab_used = int(day["homelab_used"]) if day else 0
            total_plus_saved = daily_used + (int(day["saved"]) if day else 0)
            offload_ratio = round((homelab_used / total_plus_saved) * 100.0, 1) if total_plus_saved > 0 else 0.0
            calls_placed = self.count_recent_outbound_calls(60)
            return {
                "hourly_tokens_used": hourly_used,
                "hourly_token_limit": hourly_limit,
                "daily_tokens_used": daily_used,
                "daily_token_limit": daily_limit,
                "cache_hits_today": int(day["hits"]) if day else 0,
                "tokens_saved_estimate": int(day["saved"]) if day else 0,
                "homelab_tokens_used": homelab_used,
                "local_offload_ratio_pct": offload_ratio,
                "cost_usd_saved_today": round(float(day["usd_saved"]) if day else 0.0, 4),
                "hourly_calls_placed": calls_placed,
                "hourly_call_limit": hourly_call_limit,
                "degraded_mode": hourly_used >= hourly_limit or daily_used >= daily_limit,
            }

    # --- A2A Messages, Blackboard Artifacts & Thread Time-Travel Snapshots ---

    def save_a2a_message(
        self,
        message: Any,
        accepted: bool = True,
        rejection_reason: Optional[str] = None,
    ) -> str:
        data = message.model_dump() if hasattr(message, "model_dump") else dict(message)
        msg_id = data.get("msg_id") or f"a2a_{uuid.uuid4().hex[:8]}"
        thread_id = data["thread_id"]
        from_agent = data["from_agent"]
        to_agent = data["to_agent"]
        payload = dict(data.get("payload") or {})
        guardrails = data.get("guardrails") or {}
        performative = data["performative"]
        performative_str = performative.value if hasattr(performative, "value") else str(performative)

        intent_hash = (payload.get("intent_hash") or data.get("intent_hash") or "").strip()
        if not intent_hash:
            summary = str(payload.get("summary", ""))
            expected_output = str(payload.get("expected_output", ""))
            intent_hash = hashlib.sha256(f"{summary}|{expected_output}".encode("utf-8")).hexdigest()[:16]
        payload["intent_hash"] = intent_hash

        hop_count = int(guardrails.get("hop_count", data.get("hop_count", 1)))
        max_hops = int(guardrails.get("max_hops", data.get("max_hops", 4)))
        remaining_budget = int(guardrails.get("remaining_token_budget", data.get("remaining_token_budget", 12000)))

        with self._write_lock, self._get_connection() as conn:
            existing = conn.execute(
                "SELECT thread_id, from_agent, to_agent FROM a2a_messages WHERE msg_id = ?",
                (msg_id,),
            ).fetchone()
            if existing and (
                existing["thread_id"],
                existing["from_agent"],
                existing["to_agent"],
            ) != (thread_id, from_agent, to_agent):
                raise ValueError(
                    f"Conflicting msg_id '{msg_id}': existing envelope belongs to "
                    f"({existing['thread_id']}, {existing['from_agent']} -> {existing['to_agent']})"
                )

            conn.execute(
                """
                INSERT INTO a2a_messages (
                    msg_id, thread_id, from_agent, to_agent, performative,
                    payload_json, intent_hash, hop_count, max_hops,
                    remaining_token_budget, accepted, rejection_reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(msg_id) DO UPDATE SET
                    performative = excluded.performative,
                    payload_json = excluded.payload_json,
                    intent_hash = excluded.intent_hash,
                    hop_count = excluded.hop_count,
                    max_hops = excluded.max_hops,
                    remaining_token_budget = excluded.remaining_token_budget,
                    accepted = excluded.accepted,
                    rejection_reason = excluded.rejection_reason
                """,
                (
                    msg_id,
                    thread_id,
                    from_agent,
                    to_agent,
                    performative_str,
                    json.dumps(payload, default=str),
                    intent_hash,
                    hop_count,
                    max_hops,
                    remaining_budget,
                    1 if accepted else 0,
                    rejection_reason,
                ),
            )
            conn.commit()
        return msg_id

    def list_a2a_messages(
        self,
        thread_id: Optional[str] = None,
        limit: int = 100,
        accepted_only: bool = False,
    ) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            sql = "SELECT * FROM a2a_messages"
            conditions: List[str] = []
            params: List[Any] = []
            if thread_id:
                conditions.append("thread_id = ?")
                params.append(thread_id)
            if accepted_only:
                conditions.append("accepted = 1")
            if conditions:
                sql += " WHERE " + " AND ".join(conditions)
            if thread_id:
                sql += " ORDER BY created_at ASC, rowid ASC LIMIT ?"
            else:
                sql += " ORDER BY created_at DESC, rowid DESC LIMIT ?"
            params.append(int(limit))
            rows = conn.execute(sql, params).fetchall()
            return [
                {
                    "msg_id": r["msg_id"],
                    "thread_id": r["thread_id"],
                    "from_agent": r["from_agent"],
                    "to_agent": r["to_agent"],
                    "performative": r["performative"],
                    "payload": json.loads(r["payload_json"] or "{}"),
                    "intent_hash": r["intent_hash"],
                    "guardrails": {
                        "hop_count": r["hop_count"],
                        "max_hops": r["max_hops"],
                        "remaining_token_budget": r["remaining_token_budget"],
                    },
                    "accepted": bool(r["accepted"]),
                    "rejection_reason": r["rejection_reason"],
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    def save_blackboard_artifact(
        self,
        uri: str,
        thread_id: str,
        artifact_type: str,
        file_path: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        with self._write_lock, self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO blackboard_artifacts (uri, thread_id, artifact_type, file_path, metadata_json)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(uri) DO UPDATE SET
                    thread_id = excluded.thread_id,
                    artifact_type = excluded.artifact_type,
                    file_path = excluded.file_path,
                    metadata_json = excluded.metadata_json
                """,
                (uri, thread_id, artifact_type, file_path, json.dumps(metadata or {}, default=str)),
            )
            conn.commit()
        return uri

    def list_blackboard_artifacts(self, thread_id: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            if thread_id:
                rows = conn.execute(
                    "SELECT * FROM blackboard_artifacts WHERE thread_id = ? ORDER BY created_at ASC, rowid ASC LIMIT ?",
                    (thread_id, int(limit)),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM blackboard_artifacts ORDER BY created_at DESC, rowid DESC LIMIT ?",
                    (int(limit),),
                ).fetchall()
            return [
                {
                    "uri": r["uri"],
                    "thread_id": r["thread_id"],
                    "artifact_type": r["artifact_type"],
                    "file_path": r["file_path"],
                    "metadata": json.loads(r["metadata_json"] or "{}"),
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    def get_blackboard_artifact(self, uri: str) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM blackboard_artifacts WHERE uri = ?",
                (uri,),
            ).fetchone()
            if not row:
                return None
            return {
                "uri": row["uri"],
                "thread_id": row["thread_id"],
                "artifact_type": row["artifact_type"],
                "file_path": row["file_path"],
                "metadata": json.loads(row["metadata_json"] or "{}"),
                "created_at": row["created_at"],
            }

    def save_thread_snapshot(
        self,
        thread_id: str,
        snapshot: Dict[str, Any],
        repo_path: Optional[str] = None,
        snapshot_id: Optional[str] = None,
        reverted: bool = False,
    ) -> str:
        sid = snapshot_id or f"snap_{uuid.uuid4().hex[:10]}"
        with self._write_lock, self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO thread_snapshots (id, thread_id, repo_path, snapshot_json, reverted)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    repo_path = COALESCE(excluded.repo_path, thread_snapshots.repo_path),
                    snapshot_json = excluded.snapshot_json,
                    reverted = excluded.reverted
                """,
                (sid, thread_id, repo_path, json.dumps(snapshot, default=str), 1 if reverted else 0),
            )
            conn.commit()
        return sid

    def get_thread_snapshots(self, thread_id: str, include_reverted: bool = True) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            if include_reverted:
                rows = conn.execute(
                    "SELECT * FROM thread_snapshots WHERE thread_id = ? ORDER BY created_at ASC, rowid ASC",
                    (thread_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM thread_snapshots WHERE thread_id = ? AND reverted = 0 ORDER BY created_at ASC, rowid ASC",
                    (thread_id,),
                ).fetchall()
            parsed_rows: List[Dict[str, Any]] = []
            for r in rows:
                try:
                    snap_obj = json.loads(r["snapshot_json"] or "{}")
                    if not isinstance(snap_obj, dict):
                        snap_obj = {}
                except Exception:
                    snap_obj = {"corrupt": True}
                parsed_rows.append(
                    {
                        "id": r["id"],
                        "thread_id": r["thread_id"],
                        "repo_path": r["repo_path"],
                        "snapshot": snap_obj,
                        "reverted": bool(r["reverted"]),
                        "created_at": r["created_at"],
                    }
                )
            return parsed_rows

    def mark_thread_reverted(self, thread_id: str, snapshot_id: Optional[str] = None) -> bool:
        with self._write_lock, self._get_connection() as conn:
            if snapshot_id:
                cur = conn.execute(
                    "UPDATE thread_snapshots SET reverted = 1 WHERE thread_id = ? AND id = ?",
                    (thread_id, snapshot_id),
                )
            else:
                cur = conn.execute(
                    "UPDATE thread_snapshots SET reverted = 1 WHERE thread_id = ?",
                    (thread_id,),
                )
            conn.commit()
            return cur.rowcount > 0


db = LocalDatabase()

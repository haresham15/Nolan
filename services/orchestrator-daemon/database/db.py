"""
J.A.R.V.I.S. Local Database Persistence
"""
import sqlite3
import os
from pathlib import Path
from typing import Dict, Any, List, Optional
import json
import uuid

DB_PATH = os.getenv("JARVIS_DB_PATH", str(Path(__file__).parent.parent / "jarvis_local.db"))
SCHEMA_PATH = Path(__file__).parent / "schema.sql"


class LocalDatabase:
    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._get_connection() as conn:
            if SCHEMA_PATH.exists():
                with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
                    conn.executescript(f.read())
            # Seed default episodic memories if empty
            count = conn.execute("SELECT count(*) as cnt FROM episodic_memories").fetchone()["cnt"]
            if count == 0:
                defaults = [
                    ("CODING", "User prefers Next.js 15 App Router with Zustand over Redux.", 0.98),
                    ("SMART_HOME", "Desk bias lighting strictly set to 6500K during DaVinci color grading sessions.", 0.95),
                    ("SCHOOL", "CSE 3461 professor requires IEEE citation style on all networking labs.", 0.99),
                    ("PERSONAL", "Prefers composed, articulate British wit with situational brevity.", 1.0),
                ]
                for ns, fact, conf in defaults:
                    conn.execute(
                        "INSERT INTO episodic_memories (id, namespace, fact_text, confidence_score) VALUES (?, ?, ?, ?)",
                        (str(uuid.uuid4()), ns, fact, conf)
                    )
            conn.commit()

    def record_message(self, session_id: str, sender: str, input_mode: str, text: str, attachments: Optional[List[str]] = None) -> str:
        msg_id = str(uuid.uuid4())
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO messages (id, session_id, sender, input_mode, text_content, attachments_json)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (msg_id, session_id, sender, input_mode, text, json.dumps(attachments or []))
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
        resolved_by: str = "SYSTEM"
    ) -> str:
        log_id = str(uuid.uuid4())
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO permission_audit_log (id, dag_id, tier, mcp_server, tool_name, payload_preview, resolution, resolved_by)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (log_id, dag_id, tier, mcp_server, tool_name, json.dumps(payload), resolution, resolved_by)
            )
            conn.commit()
        return log_id

    def update_iot_cache(self, entity_id: str, domain: str, friendly_name: str, state: Dict[str, Any]):
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO iot_entity_cache (entity_id, domain, friendly_name, state_json)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(entity_id) DO UPDATE SET
                    state_json = excluded.state_json,
                    last_synced_at = CURRENT_TIMESTAMP
                """,
                (entity_id, domain, friendly_name, json.dumps(state))
            )
            conn.commit()

    def add_episodic_memory(self, namespace: str, fact_text: str, confidence: float = 1.0) -> str:
        mem_id = str(uuid.uuid4())
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO episodic_memories (id, namespace, fact_text, confidence_score)
                VALUES (?, ?, ?, ?)
                """,
                (mem_id, namespace.upper(), fact_text, confidence)
            )
            conn.commit()
        return mem_id

    def list_episodic_memories(self, namespace: Optional[str] = None, query: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            sql = "SELECT * FROM episodic_memories"
            params = []
            conditions = []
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
        with self._get_connection() as conn:
            cur = conn.execute("DELETE FROM episodic_memories WHERE id = ?", (mem_id,))
            conn.commit()
            return cur.rowcount > 0


db = LocalDatabase()

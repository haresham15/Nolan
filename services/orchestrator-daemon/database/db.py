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

    def get_all_iot_entities(self) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            rows = conn.execute("SELECT * FROM iot_entity_cache").fetchall()
            return [
                {
                    "entity_id": r["entity_id"],
                    "domain": r["domain"],
                    "friendly_name": r["friendly_name"],
                    "state": json.loads(r["state_json"]),
                    "last_synced_at": r["last_synced_at"],
                }
                for r in rows
            ]


db = LocalDatabase()

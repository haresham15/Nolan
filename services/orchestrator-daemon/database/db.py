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

            # Seed default DAG executions if empty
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
                                {
                                    "node_id": "node-iot-1",
                                    "title": "Dim Desk Lightbar to 30%",
                                    "model_target": "HYDROGEN",
                                    "status": "COMPLETED",
                                    "permission_tier": 0,
                                    "output_result": "Desk Lightbar set to 30% brightness (5000K).",
                                    "latency_ms": 12.0
                                },
                                {
                                    "node_id": "node-acad-2",
                                    "title": "Ingest CSE 3461 Canvas Rubric",
                                    "model_target": "GEMINI_PRO",
                                    "status": "COMPLETED",
                                    "permission_tier": 1,
                                    "output_result": "Extracted 3 grading criteria: Socket Concurrency (30pts), Wireshark Packet Timing (40pts), Error Handling (30pts).",
                                    "latency_ms": 48.0
                                },
                                {
                                    "node_id": "node-code-3",
                                    "title": "Scaffold Async TCP Socket Server in Claude",
                                    "model_target": "CLAUDE",
                                    "status": "COMPLETED",
                                    "permission_tier": 1,
                                    "output_result": "Generated non-blocking asyncio TCP server complying with RFC 793 specification.",
                                    "latency_ms": 64.5
                                }
                            ]
                        }
                    },
                    {
                        "id": "dag-exec-002",
                        "prompt": "Audit security keyring and verify zero unredacted API keys across repositories",
                        "status": "COMPLETED",
                        "time_ms": 45.2,
                        "dag": {
                            "dag_id": "dag-exec-002",
                            "prompt": "Audit security keyring and verify zero unredacted API keys across repositories",
                            "status": "COMPLETED",
                            "execution_time_ms": 45.2,
                            "nodes": [
                                {
                                    "node_id": "node-sec-1",
                                    "title": "Entropy & Regex Secret Scrubbing Pass",
                                    "model_target": "HYDROGEN",
                                    "status": "COMPLETED",
                                    "permission_tier": 0,
                                    "output_result": "Scanned all active files. 0 plaintext credentials detected. Keyring vault verified.",
                                    "latency_ms": 18.2
                                },
                                {
                                    "node_id": "node-arch-2",
                                    "title": "Argon Defense Architecture Verification",
                                    "model_target": "ARGON",
                                    "status": "COMPLETED",
                                    "permission_tier": 1,
                                    "output_result": "DPAPI Windows vault integrity verified nominal.",
                                    "latency_ms": 27.0
                                }
                            ]
                        }
                    },
                    {
                        "id": "dag-exec-003",
                        "prompt": "Execute Deep Sprint protocol and snap Antigravity 65% / J.A.R.V.I.S. HUD 35% in GlazeWM",
                        "status": "COMPLETED",
                        "time_ms": 68.0,
                        "dag": {
                            "dag_id": "dag-exec-003",
                            "prompt": "Execute Deep Sprint protocol and snap Antigravity 65% / J.A.R.V.I.S. HUD 35% in GlazeWM",
                            "status": "COMPLETED",
                            "execution_time_ms": 68.0,
                            "nodes": [
                                {
                                    "node_id": "node-proto-1",
                                    "title": "Protocol 02 Deep Sprint Activation",
                                    "model_target": "HYDROGEN",
                                    "status": "COMPLETED",
                                    "permission_tier": 1,
                                    "output_result": "Desk lighting set to 5000K (80%). Do Not Disturb enabled.",
                                    "latency_ms": 22.0
                                },
                                {
                                    "node_id": "node-glaze-2",
                                    "title": "GlazeWM Tiling Window Placement",
                                    "model_target": "HYDROGEN",
                                    "status": "COMPLETED",
                                    "permission_tier": 1,
                                    "output_result": "Dispatched IPC command: set-tiling-direction horizontal; 65/35 split applied.",
                                    "latency_ms": 46.0
                                }
                            ]
                        }
                    }
                ]
                for sd in seed_dags:
                    conn.execute(
                        """
                        INSERT INTO dag_executions (id, hydrogen_intent_json, dag_structure_json, status, execution_time_ms)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (sd["id"], json.dumps({"prompt": sd["prompt"]}), json.dumps(sd["dag"]), sd["status"], sd["time_ms"])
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

    def record_dag_execution(
        self,
        dag_id: str,
        prompt: str,
        dag_data: Dict[str, Any],
        status: str = "COMPLETED",
        execution_time_ms: float = 0.0,
        message_id: Optional[str] = None
    ) -> str:
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO dag_executions (id, message_id, hydrogen_intent_json, dag_structure_json, status, execution_time_ms)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    dag_structure_json = excluded.dag_structure_json,
                    status = excluded.status,
                    execution_time_ms = excluded.execution_time_ms
                """,
                (
                    dag_id,
                    message_id,
                    json.dumps({"prompt": prompt}),
                    json.dumps(dag_data),
                    status,
                    execution_time_ms,
                )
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
                (limit,)
            ).fetchall()
            results = []
            for r in rows:
                intent = {}
                try:
                    if r["hydrogen_intent_json"]:
                        intent = json.loads(r["hydrogen_intent_json"])
                except Exception:
                    pass
                dag = {}
                try:
                    if r["dag_structure_json"]:
                        dag = json.loads(r["dag_structure_json"])
                except Exception:
                    pass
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
            row = conn.execute(
                "SELECT * FROM dag_executions WHERE id = ?",
                (dag_id,)
            ).fetchone()
            if not row:
                return None
            dag = {}
            intent = {}
            try:
                if row["dag_structure_json"]:
                    dag = json.loads(row["dag_structure_json"])
            except Exception:
                pass
            try:
                if row["hydrogen_intent_json"]:
                    intent = json.loads(row["hydrogen_intent_json"])
            except Exception:
                pass
            return {
                "id": row["id"],
                "prompt": intent.get("prompt", ""),
                "status": row["status"],
                "execution_time_ms": row["execution_time_ms"],
                "created_at": row["created_at"],
                "dag": dag,
            }


db = LocalDatabase()

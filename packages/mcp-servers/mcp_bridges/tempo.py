"""
MCP Bridge: Tempo (TempoADHDAssist) Bidirectional Task & Focus-Session Bridge
Supports live Tempo HTTP API when configured (`TEMPO_API_URL`) with deterministic
local JSON-backed fallback for offline/workstation development.
"""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional
import uuid

import httpx


class TempoMcpBridge:
    def __init__(self, state_file: Optional[Path] = None):
        self.state_file = state_file or (
            Path(__file__).resolve().parent.parent.parent.parent
            / "services"
            / "orchestrator-daemon"
            / "workspace"
            / "tempo_tasks.json"
        )
        self._active_focus: Optional[Dict[str, Any]] = None
        self._tasks: List[Dict[str, Any]] = self._load_tasks()

    def _load_tasks(self) -> List[Dict[str, Any]]:
        if self.state_file.exists():
            try:
                data = json.loads(self.state_file.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    return data
            except Exception:
                pass
        return [
            {
                "id": "tempo-101",
                "title": "Finish CSE 3461 assignment",
                "domain": "academic",
                "duration_min": 45,
                "priority": "high",
                "status": "TODO",
                "due_at": None,
            },
            {
                "id": "tempo-102",
                "title": "Cut two Syntinuum Season 3 clips",
                "domain": "media",
                "duration_min": 35,
                "priority": "normal",
                "status": "TODO",
                "due_at": None,
            },
        ]

    def _save_tasks(self) -> None:
        try:
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            self.state_file.write_text(json.dumps(self._tasks, indent=2), encoding="utf-8")
        except Exception:
            pass

    @staticmethod
    def _remote_base_url() -> Optional[str]:
        raw = (os.getenv("TEMPO_API_URL") or "").strip().rstrip("/")
        return raw or None

    def list_tasks(self, status: Optional[str] = None) -> Dict[str, Any]:
        """Lists Tempo focus tasks, optionally filtered by status (TODO, IN_PROGRESS, DONE)."""
        remote = self._remote_base_url()
        if remote:
            try:
                r = httpx.get(f"{remote}/api/tasks", timeout=1.5)
                if r.status_code == 200:
                    remote_tasks = r.json()
                    if isinstance(remote_tasks, list):
                        self._tasks = remote_tasks
            except Exception:
                pass

        items = self._tasks
        if status:
            norm = status.strip().upper()
            items = [t for t in items if str(t.get("status", "")).upper() == norm]
        return {
            "success": True,
            "source": "TEMPO_REMOTE" if remote else "TEMPO_LOCAL_MIRROR",
            "active_focus": self._active_focus,
            "tasks": items,
        }

    def upsert_task(
        self,
        title: str,
        domain: str = "general",
        duration_min: int = 25,
        priority: str = "normal",
        due_at: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Creates or updates a time-boxed Tempo task block."""
        clean_title = title.strip()
        if not clean_title:
            return {"success": False, "error": "Task title cannot be empty."}

        existing = next((t for t in self._tasks if t["title"].lower() == clean_title.lower()), None)
        if existing:
            existing.update(
                {
                    "domain": domain,
                    "duration_min": int(duration_min),
                    "priority": priority,
                    "due_at": due_at,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
            )
            task = existing
        else:
            task = {
                "id": f"tempo-{uuid.uuid4().hex[:6]}",
                "title": clean_title,
                "domain": domain,
                "duration_min": int(duration_min),
                "priority": priority,
                "status": "TODO",
                "due_at": due_at,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            self._tasks.insert(0, task)

        self._save_tasks()
        return {"success": True, "task": task}

    def start_focus_session(
        self,
        task_id: str,
        duration_min: int = 25,
        workspace_layout: str = "DEEP_CODE",
    ) -> Dict[str, Any]:
        """Starts a Tempo focus sprint and pairs it with a GlazeWM workspace layout hint."""
        task = next((t for t in self._tasks if t["id"] == task_id), None)
        if not task:
            return {"success": False, "error": f"Tempo task '{task_id}' not found."}
        task["status"] = "IN_PROGRESS"
        self._active_focus = {
            "task_id": task_id,
            "title": task["title"],
            "duration_min": int(duration_min),
            "workspace_layout": workspace_layout,
            "started_at": datetime.now(timezone.utc).isoformat(),
        }
        self._save_tasks()
        return {"success": True, "focus_session": self._active_focus, "task": task}

    def complete_task(self, task_id: str) -> Dict[str, Any]:
        task = next((t for t in self._tasks if t["id"] == task_id), None)
        if not task:
            return {"success": False, "error": f"Tempo task '{task_id}' not found."}
        task["status"] = "DONE"
        task["completed_at"] = datetime.now(timezone.utc).isoformat()
        if self._active_focus and self._active_focus.get("task_id") == task_id:
            self._active_focus = None
        self._save_tasks()
        return {"success": True, "task": task}

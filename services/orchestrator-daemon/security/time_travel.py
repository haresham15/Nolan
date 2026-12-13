"""
Agentic Time-Travel & Multi-Agent Thread Undo Stack
Captures per-thread binary-safe file snapshots, optional git snapshot refs,
and UI action logs so multi-agent threads can be reverted in 1 click.
"""
import asyncio
import base64
from datetime import datetime, timezone
import hashlib
import inspect
from pathlib import Path
import threading
from typing import Any, Callable, Dict, List, Optional
import uuid

from database.db import db
from integrations.git_engine import GitEngine, git_engine
from security.permission_engine import permission_engine

_UNSET = object()


class ThreadTimeTravelManager:
    """Manages per-thread filesystem/UI snapshots and reverse-chronological 1-click revert."""

    def __init__(
        self,
        database: Any = _UNSET,
        git: Optional[GitEngine] = None,
        perms: Optional[Any] = None,
        broadcast_fn: Optional[Callable[[str, Dict[str, Any]], Any]] = None,
    ):
        self.db = db if database is _UNSET else database
        self.git_engine = git or git_engine
        self.permission_engine = perms or permission_engine
        self._broadcast_cb = broadcast_fn
        self._memory_snapshots: Dict[str, List[Dict[str, Any]]] = {}
        self._lock = threading.RLock()

    def bind_broadcast(self, broadcast_fn: Optional[Callable[[str, Dict[str, Any]], Any]]) -> None:
        """Bind WebSocket broadcast callback `(event_type, payload)`."""
        self._broadcast_cb = broadcast_fn

    def capture_file_snapshots(
        self,
        thread_id: str,
        paths: List[str],
        ui_actions: Optional[List[Dict[str, Any]]] = None,
        repo_path: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Capture pre-edit file states (existence + base64 bytes) and UI action metadata
        for `thread_id`, returning the created `snapshot_id`.
        """
        tid = (thread_id or "").strip()
        if not tid:
            raise ValueError("thread_id must be a non-empty string.")

        files_payload: List[Dict[str, Any]] = []
        for raw_path in paths or []:
            path_str = str(raw_path)
            p = Path(path_str)
            existed = p.exists() and p.is_file()
            if existed:
                raw_bytes = p.read_bytes()
                content_b64: Optional[str] = base64.b64encode(raw_bytes).decode("ascii")
                sha256: Optional[str] = hashlib.sha256(raw_bytes).hexdigest()
                size_bytes = len(raw_bytes)
            else:
                content_b64 = None
                sha256 = None
                size_bytes = 0

            files_payload.append(
                {
                    "path": path_str,
                    "existed": existed,
                    "content_b64": content_b64,
                    "sha256": sha256,
                    "size_bytes": size_bytes,
                }
            )

        git_ref: Optional[str] = None
        if repo_path:
            snap_res = GitEngine(repo_path).create_snapshot_ref(label=f"thread:{tid}")
            if snap_res.get("success") and snap_res.get("ref"):
                git_ref = str(snap_res["ref"])

        snapshot_id = f"snap_{uuid.uuid4().hex[:10]}"
        now_iso = datetime.now(timezone.utc).isoformat()
        snapshot_data: Dict[str, Any] = {
            "snapshot_id": snapshot_id,
            "thread_id": tid,
            "captured_at": now_iso,
            "files": files_payload,
            "ui_actions": [dict(a) for a in (ui_actions or [])],
            "git_ref": git_ref,
            "metadata": dict(metadata or {}),
        }

        with self._lock:
            if self.db is not None:
                self.db.save_thread_snapshot(
                    thread_id=tid,
                    snapshot=snapshot_data,
                    repo_path=repo_path,
                    snapshot_id=snapshot_id,
                    reverted=False,
                )
            else:
                self._memory_snapshots.setdefault(tid, []).append(
                    {
                        "id": snapshot_id,
                        "thread_id": tid,
                        "repo_path": repo_path,
                        "snapshot": snapshot_data,
                        "reverted": False,
                        "created_at": now_iso,
                    }
                )

        return snapshot_id

    def list_snapshots(self, thread_id: str, include_reverted: bool = True) -> List[Dict[str, Any]]:
        """List captured snapshots for `thread_id` in chronological order."""
        tid = (thread_id or "").strip()
        if not tid:
            return []
        with self._lock:
            if self.db is not None:
                return self.db.get_thread_snapshots(tid, include_reverted=include_reverted)
            records = self._memory_snapshots.get(tid, [])
            if include_reverted:
                return [dict(r) for r in records]
            return [dict(r) for r in records if not r.get("reverted")]

    def _mark_reverted(self, thread_id: str, snapshot_id: str) -> None:
        if self.db is not None:
            self.db.mark_thread_reverted(thread_id, snapshot_id=snapshot_id)
        else:
            for rec in self._memory_snapshots.get(thread_id, []):
                if rec.get("id") == snapshot_id:
                    rec["reverted"] = True

    def _emit_sync_or_schedule(self, event_type: str, payload: Dict[str, Any]) -> None:
        cb = self._broadcast_cb
        if cb is None:
            return
        try:
            maybe_coro = cb(event_type, payload)
            if inspect.isawaitable(maybe_coro):
                try:
                    loop = asyncio.get_running_loop()
                    loop.create_task(maybe_coro)
                except RuntimeError:
                    # No active loop; close unawaited coroutine cleanly if possible.
                    if hasattr(maybe_coro, "close"):
                        maybe_coro.close()
        except Exception:
            pass

    async def _emit_async(self, event_type: str, payload: Dict[str, Any]) -> None:
        cb = self._broadcast_cb
        if cb is None:
            return
        try:
            maybe_coro = cb(event_type, payload)
            if inspect.isawaitable(maybe_coro):
                await maybe_coro
        except Exception:
            pass

    def revert_thread(self, thread_id: str, _emit: bool = True) -> Dict[str, Any]:
        """
        Restore all un-reverted snapshots for `thread_id` in reverse chronological order,
        record the reversal in `permission_engine.undo_stack`, mark snapshots reverted,
        and broadcast `thread.reverted`.
        """
        tid = (thread_id or "").strip()
        if not tid:
            return {"success": False, "thread_id": tid, "error": "thread_id is required."}

        with self._lock:
            unreverted = self.list_snapshots(tid, include_reverted=False)
            if not unreverted:
                existing = self.list_snapshots(tid, include_reverted=True)
                msg = (
                    f"Thread '{tid}' has already been reverted."
                    if existing
                    else f"No snapshots found for thread '{tid}'."
                )
                return {"success": False, "thread_id": tid, "error": msg}

            reverted_files: List[str] = []
            seen_files: set[str] = set()
            reverted_ui_actions: List[Dict[str, Any]] = []
            reverted_snapshot_ids: List[str] = []

            for snap_rec in reversed(unreverted):
                snap_id = str(snap_rec.get("id") or "")
                snap = snap_rec.get("snapshot") or {}
                files = snap.get("files") or []

                for entry in reversed(files):
                    path_str = str(entry.get("path") or "")
                    if not path_str:
                        continue
                    p = Path(path_str)
                    if entry.get("existed"):
                        content_b64 = entry.get("content_b64") or ""
                        raw_bytes = base64.b64decode(content_b64.encode("ascii"))
                        p.parent.mkdir(parents=True, exist_ok=True)
                        p.write_bytes(raw_bytes)
                    else:
                        if p.exists() and (p.is_file() or p.is_symlink()):
                            p.unlink()

                    if path_str not in seen_files:
                        seen_files.add(path_str)
                        reverted_files.append(path_str)

                for action in reversed(snap.get("ui_actions") or []):
                    if isinstance(action, dict):
                        reverted_ui_actions.append(dict(action))

                if snap_id:
                    self._mark_reverted(tid, snap_id)
                    reverted_snapshot_ids.append(snap_id)

            reverted_at = datetime.now(timezone.utc).isoformat()
            summary = (
                f"Reverted {len(reverted_files)} file(s) and "
                f"{len(reverted_ui_actions)} UI action(s) across "
                f"{len(reverted_snapshot_ids)} snapshot(s)."
            )

            self.permission_engine.register_soft_undo(
                f"thread_revert:{tid}",
                {
                    "thread_id": tid,
                    "reverted_files": list(reverted_files),
                    "reverted_ui_actions": list(reverted_ui_actions),
                    "reverted_snapshot_ids": list(reverted_snapshot_ids),
                    "reverted_at": reverted_at,
                },
            )

            result: Dict[str, Any] = {
                "success": True,
                "thread_id": tid,
                "reverted_files": reverted_files,
                "reverted_ui_actions": reverted_ui_actions,
                "reverted_snapshot_ids": reverted_snapshot_ids,
                "reverted_at": reverted_at,
                "summary": summary,
            }

        if _emit:
            self._emit_sync_or_schedule("thread.reverted", result)
        return result

    async def revert_thread_async(self, thread_id: str) -> Dict[str, Any]:
        """Async wrapper for FastAPI routes that awaits WebSocket broadcast."""
        result = await asyncio.to_thread(self.revert_thread, thread_id, False)
        if result.get("success"):
            await self._emit_async("thread.reverted", result)
        return result


time_travel = ThreadTimeTravelManager()

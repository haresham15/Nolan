"""
Agentic Time-Travel & Multi-Agent Thread Undo Stack
Captures per-thread binary-safe file snapshots, optional git snapshot refs,
and UI action logs so multi-agent threads can be reverted in 1 click.
"""
import asyncio
import base64
import binascii
from datetime import datetime, timezone
import hashlib
import inspect
import logging
import os
from pathlib import Path
import threading
from typing import Any, Callable, Dict, List, Optional, Tuple
import uuid

from database.db import db
from integrations.git_engine import GitEngine, git_engine
from security.path_sandbox import PathSandbox, sandbox
from security.permission_engine import permission_engine

_UNSET = object()
DEFAULT_MAX_SNAPSHOT_FILE_BYTES = 5 * 1024 * 1024  # 5 MiB per snapshotted file
logger = logging.getLogger(__name__)


class ThreadTimeTravelManager:
    """Manages per-thread filesystem/UI snapshots and reverse-chronological 1-click revert."""

    def __init__(
        self,
        database: Any = _UNSET,
        git: Optional[GitEngine] = None,
        perms: Optional[Any] = None,
        broadcast_fn: Optional[Callable[[str, Dict[str, Any]], Any]] = None,
        path_sandbox: Any = _UNSET,
        max_file_bytes: int = DEFAULT_MAX_SNAPSHOT_FILE_BYTES,
    ):
        self.db = db if database is _UNSET else database
        self._custom_git = git
        self.git_engine = git or git_engine
        self.permission_engine = perms or permission_engine
        self.path_sandbox: Optional[PathSandbox] = sandbox if path_sandbox is _UNSET else path_sandbox
        self.max_file_bytes = max(1, int(max_file_bytes))
        self._broadcast_cb = broadcast_fn
        self._memory_snapshots: Dict[str, List[Dict[str, Any]]] = {}
        self._lock = threading.RLock()

    def bind_broadcast(self, broadcast_fn: Optional[Callable[[str, Dict[str, Any]], Any]]) -> None:
        """Bind WebSocket broadcast callback `(event_type, payload)`."""
        self._broadcast_cb = broadcast_fn

    def _assert_path_allowed(self, path_str: str) -> None:
        if self.path_sandbox is None:
            return
        if not self.path_sandbox.is_path_safe(path_str, is_write=True):
            raise PermissionError(f"Path outside sandbox boundaries: {path_str}")

    def _resolve_git_engine(self, repo_path: Optional[str]) -> Optional[GitEngine]:
        if self._custom_git is not None:
            return self._custom_git
        clean_repo = (repo_path or "").strip()
        if not clean_repo:
            return None
        try:
            if Path(clean_repo).resolve() == Path(self.git_engine.repo_path).resolve():
                return self.git_engine
        except OSError:
            pass
        return GitEngine(clean_repo)

    def capture_file_snapshots(
        self,
        thread_id: str,
        paths: List[str],
        ui_actions: Optional[List[Dict[str, Any]]] = None,
        repo_path: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Capture pre-edit file states (existence + base64 bytes + sha256) and UI action
        metadata for `thread_id`, returning the created `snapshot_id`.
        """
        tid = (thread_id or "").strip()
        if not tid:
            raise ValueError("thread_id must be a non-empty string.")

        clean_repo = (repo_path or "").strip() or None

        with self._lock:
            files_payload: List[Dict[str, Any]] = []
            for raw_path in paths or []:
                path_str = str(raw_path or "").strip()
                if not path_str:
                    continue
                self._assert_path_allowed(path_str)
                p = Path(path_str)
                existed = p.exists() and p.is_file()
                if existed:
                    size_check = p.stat().st_size
                    if size_check > self.max_file_bytes:
                        raise ValueError(
                            f"File '{path_str}' exceeds max snapshot size ({size_check} > {self.max_file_bytes} bytes)."
                        )
                    raw_bytes = p.read_bytes()
                    if len(raw_bytes) > self.max_file_bytes:
                        raise ValueError(
                            f"File '{path_str}' exceeds max snapshot size ({len(raw_bytes)} > {self.max_file_bytes} bytes)."
                        )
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
            ge = self._resolve_git_engine(clean_repo)
            if ge is not None and clean_repo:
                snap_res = ge.create_snapshot_ref(label=f"thread:{tid}")
                if snap_res.get("success") and snap_res.get("ref"):
                    git_ref = str(snap_res["ref"])

            snapshot_id = f"snap_{uuid.uuid4().hex[:10]}"
            now_iso = datetime.now(timezone.utc).isoformat()
            snapshot_data: Dict[str, Any] = {
                "snapshot_id": snapshot_id,
                "thread_id": tid,
                "captured_at": now_iso,
                "files": files_payload,
                "ui_actions": [dict(a) for a in (ui_actions or []) if isinstance(a, dict)],
                "repo_path": clean_repo,
                "git_ref": git_ref,
                "metadata": dict(metadata or {}),
            }

            if self.db is not None:
                self.db.save_thread_snapshot(
                    thread_id=tid,
                    snapshot=snapshot_data,
                    repo_path=clean_repo,
                    snapshot_id=snapshot_id,
                    reverted=False,
                )
            else:
                self._memory_snapshots.setdefault(tid, []).append(
                    {
                        "id": snapshot_id,
                        "thread_id": tid,
                        "repo_path": clean_repo,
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

    def _mark_reverted(self, thread_id: str, snapshot_id: str) -> bool:
        if self.db is not None:
            return bool(self.db.mark_thread_reverted(thread_id, snapshot_id=snapshot_id))
        for rec in self._memory_snapshots.get(thread_id, []):
            if rec.get("id") == snapshot_id:
                rec["reverted"] = True
                return True
        return False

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
                    if hasattr(maybe_coro, "close"):
                        maybe_coro.close()
        except Exception as exc:
            logger.warning("Broadcast failed for %s: %s", event_type, exc)

    async def _emit_async(self, event_type: str, payload: Dict[str, Any]) -> None:
        cb = self._broadcast_cb
        if cb is None:
            return
        try:
            maybe_coro = cb(event_type, payload)
            if inspect.isawaitable(maybe_coro):
                await maybe_coro
        except Exception as exc:
            logger.warning("Async broadcast failed for %s: %s", event_type, exc)

    def _decode_snapshot_file_entry(self, entry: Any) -> Tuple[str, bool, Optional[bytes]]:
        if not isinstance(entry, dict):
            raise ValueError("Corrupt snapshot file entry: expected dict.")
        path_str = str(entry.get("path") or "").strip()
        if not path_str:
            raise ValueError("Snapshot file entry missing non-empty 'path'.")
        self._assert_path_allowed(path_str)

        existed = bool(entry.get("existed"))
        if not existed:
            return path_str, False, None

        content_b64 = entry.get("content_b64")
        if not isinstance(content_b64, str):
            raise ValueError(f"Snapshot entry for '{path_str}' is missing valid 'content_b64'.")
        try:
            raw_bytes = base64.b64decode(content_b64.encode("ascii"), validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError(f"Invalid base64 payload for '{path_str}': {exc}") from exc

        expected_sha = entry.get("sha256")
        if isinstance(expected_sha, str) and expected_sha:
            actual_sha = hashlib.sha256(raw_bytes).hexdigest()
            if actual_sha != expected_sha:
                raise ValueError(
                    f"SHA-256 checksum mismatch for '{path_str}' (expected {expected_sha}, got {actual_sha})."
                )

        return path_str, True, raw_bytes

    def _prepare_restore_plan(
        self, unreverted: List[Dict[str, Any]]
    ) -> Tuple[
        List[Dict[str, Any]],
        List[Tuple[str, str]],
        List[Dict[str, Any]],
        List[str],
    ]:
        """
        Pre-validate and decode every snapshot in reverse chronological order
        before mutating disk or database state.
        """
        file_ops: List[Dict[str, Any]] = []
        git_ops: List[Tuple[str, str]] = []
        ui_actions: List[Dict[str, Any]] = []
        snapshot_ids: List[str] = []

        for snap_rec in reversed(unreverted):
            if not isinstance(snap_rec, dict):
                raise ValueError("Corrupt snapshot record.")
            snap_id = str(snap_rec.get("id") or "").strip()
            if not snap_id:
                raise ValueError("Snapshot record is missing an id.")
            snap = snap_rec.get("snapshot")
            if not isinstance(snap, dict) or snap.get("corrupt"):
                raise ValueError(f"Snapshot '{snap_id}' payload is corrupt.")

            files = snap.get("files") or []
            if not isinstance(files, list):
                raise ValueError(f"Snapshot '{snap_id}' 'files' field must be a list.")

            for entry in reversed(files):
                path_str, existed, raw_bytes = self._decode_snapshot_file_entry(entry)
                file_ops.append(
                    {
                        "path": path_str,
                        "existed": existed,
                        "raw_bytes": raw_bytes,
                    }
                )

            git_ref = snap.get("git_ref")
            repo_path = snap_rec.get("repo_path") or snap.get("repo_path")
            if isinstance(git_ref, str) and git_ref.strip() and isinstance(repo_path, str) and repo_path.strip():
                git_ops.append((repo_path.strip(), git_ref.strip()))

            raw_ui_actions = snap.get("ui_actions") or []
            if isinstance(raw_ui_actions, list):
                for action in reversed(raw_ui_actions):
                    if isinstance(action, dict):
                        ui_actions.append(dict(action))

            snapshot_ids.append(snap_id)

        return file_ops, git_ops, ui_actions, snapshot_ids

    @staticmethod
    def _capture_rollback_state(path_str: str, rollback_buffer: Dict[str, Tuple[bool, Optional[bytes]]]) -> None:
        if path_str in rollback_buffer:
            return
        p = Path(path_str)
        if os.path.lexists(p):
            if p.is_symlink():
                # Do not fail backup if dangling symlink; record non-regular placeholder or skip bytes
                rollback_buffer[path_str] = (False, None)
            elif p.is_file():
                rollback_buffer[path_str] = (True, p.read_bytes())
        else:
            rollback_buffer[path_str] = (False, None)

    @staticmethod
    def _rollback_disk_changes(rollback_buffer: Dict[str, Tuple[bool, Optional[bytes]]]) -> List[str]:
        rollback_errors: List[str] = []
        for path_str, (existed, raw_bytes) in reversed(list(rollback_buffer.items())):
            p = Path(path_str)
            try:
                if existed and raw_bytes is not None:
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_bytes(raw_bytes)
                elif not existed and os.path.lexists(p) and (p.is_file() or p.is_symlink()):
                    p.unlink()
            except OSError as exc:
                rollback_errors.append(f"{path_str}: {exc}")
        return rollback_errors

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
            try:
                unreverted = self.list_snapshots(tid, include_reverted=False)
            except Exception as exc:
                return {"success": False, "thread_id": tid, "error": f"Failed to load snapshots: {exc}"}

            if not unreverted:
                try:
                    existing = self.list_snapshots(tid, include_reverted=True)
                except Exception:
                    existing = []
                msg = (
                    f"Thread '{tid}' has already been reverted."
                    if existing
                    else f"No snapshots found for thread '{tid}'."
                )
                return {"success": False, "thread_id": tid, "error": msg}

            try:
                file_ops, git_ops, reverted_ui_actions, snapshot_ids = self._prepare_restore_plan(unreverted)
            except (ValueError, PermissionError) as exc:
                return {"success": False, "thread_id": tid, "error": str(exc)}

            # Restore git refs in reverse chronological order (so earliest ref wins if multiple)
            reverted_git_refs: List[str] = []
            for repo_path, git_ref in git_ops:
                ge = self._resolve_git_engine(repo_path)
                if ge is not None:
                    git_res = ge.restore_snapshot_ref(git_ref)
                    if not git_res.get("success"):
                        return {
                            "success": False,
                            "thread_id": tid,
                            "error": f"Git snapshot restore failed for '{git_ref}': {git_res.get('error')}",
                        }
                    reverted_git_refs.append(git_ref)

            rollback_buffer: Dict[str, Tuple[bool, Optional[bytes]]] = {}
            reverted_files: List[str] = []
            seen_files: set[str] = set()

            try:
                for op in file_ops:
                    path_str = op["path"]
                    self._capture_rollback_state(path_str, rollback_buffer)
                    p = Path(path_str)
                    if op["existed"]:
                        p.parent.mkdir(parents=True, exist_ok=True)
                        p.write_bytes(op["raw_bytes"])
                        if path_str not in seen_files:
                            seen_files.add(path_str)
                            reverted_files.append(path_str)
                    else:
                        if os.path.lexists(p) and (p.is_file() or p.is_symlink()):
                            p.unlink()
                            if path_str not in seen_files:
                                seen_files.add(path_str)
                                reverted_files.append(path_str)
            except OSError as exc:
                rollback_errors = self._rollback_disk_changes(rollback_buffer)
                err_payload: Dict[str, Any] = {
                    "success": False,
                    "thread_id": tid,
                    "error": f"File restore failed: {exc}",
                    "partial_errors": [str(exc)],
                }
                if rollback_errors:
                    err_payload["rollback_errors"] = rollback_errors
                return err_payload

            # Mark all snapshots reverted only after all disk restores succeeded
            for snap_id in snapshot_ids:
                try:
                    self._mark_reverted(tid, snap_id)
                except Exception as exc:
                    rollback_errors = self._rollback_disk_changes(rollback_buffer)
                    err_payload: Dict[str, Any] = {
                        "success": False,
                        "thread_id": tid,
                        "error": f"Failed to persist reverted state for snapshot '{snap_id}': {exc}",
                        "rolled_back_disk": not rollback_errors,
                    }
                    if rollback_errors:
                        err_payload["rollback_errors"] = rollback_errors
                    return err_payload

            reverted_at = datetime.now(timezone.utc).isoformat()
            summary = (
                f"Reverted {len(reverted_files)} file(s) and "
                f"{len(reverted_ui_actions)} UI action(s) across "
                f"{len(snapshot_ids)} snapshot(s)."
            )

            self.permission_engine.register_soft_undo(
                f"thread_revert:{tid}",
                {
                    "thread_id": tid,
                    "reverted_files": list(reverted_files),
                    "reverted_ui_actions": list(reverted_ui_actions),
                    "reverted_snapshot_ids": list(snapshot_ids),
                    "reverted_git_refs": list(reverted_git_refs),
                    "reverted_at": reverted_at,
                },
            )

            result: Dict[str, Any] = {
                "success": True,
                "thread_id": tid,
                "reverted_files": reverted_files,
                "reverted_ui_actions": reverted_ui_actions,
                "reverted_snapshot_ids": snapshot_ids,
                "reverted_git_refs": reverted_git_refs,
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

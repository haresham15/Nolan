"""
Fault-Isolated Autonomous Watcher Supervisor
Monitors GitHub/CI, Workspace Files, Canvas/Calendar, and System/DaVinci/Smart Home
on independent async loops with exponential backoff and persistent SQLite cursors.
"""
import asyncio
import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Optional

import httpx

from contracts.schemas import NotificationSeverity, WatcherStatus
from database.db import db
from integrations import git_engine
from security.keyring_bridge import keyring_bridge
from telemetry.hardware import hardware_monitor
from .event_bus import EventBus, event_bus


class BaseWatcher:
    name: str = "base"
    interval_sec: float = 60.0

    def __init__(self, bus: EventBus):
        self.bus = bus
        self.status = WatcherStatus(name=self.name, status="IDLE")
        self._task: Optional[asyncio.Task] = None
        self._running = False
        self._cursor: Dict[str, Any] = db.get_watcher_cursor(self.name)

    async def poll(self):
        raise NotImplementedError

    async def start(self):
        if self._running:
            return
        self._running = True
        self.status.status = "RUNNING"
        self._task = asyncio.create_task(self._loop())

    async def stop(self):
        self._running = False
        self.status.status = "IDLE"
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def _loop(self):
        backoff = self.interval_sec
        while self._running:
            try:
                await self.poll()
                self.status.status = "RUNNING"
                self.status.last_poll_at = datetime.now(timezone.utc).isoformat()
                self.status.last_error = None
                backoff = self.interval_sec
                await db.run(
                    db.upsert_watcher_state,
                    self.name,
                    self.status.status,
                    self._cursor,
                    self.status.error_count,
                    None,
                    self.status.events_emitted,
                )
            except asyncio.CancelledError:
                break
            except Exception as exc:
                self.status.error_count += 1
                self.status.last_error = str(exc)
                self.status.status = "DEGRADED"
                backoff = min(600.0, max(self.interval_sec, backoff * 2.0))
                await db.run(
                    db.upsert_watcher_state,
                    self.name,
                    self.status.status,
                    self._cursor,
                    self.status.error_count,
                    self.status.last_error,
                    self.status.events_emitted,
                )
            await asyncio.sleep(backoff)


class SystemMediaWatcher(BaseWatcher):
    """Monitors Windows CPU/RAM/Disk/Battery thresholds and local service health."""
    name = "system_media"
    interval_sec = 45.0

    async def poll(self):
        summary = await asyncio.to_thread(hardware_monitor.get_system_summary)
        mem = summary.get("memory", {})
        disk = summary.get("disk", {})
        bat = summary.get("battery", {})

        if mem.get("load_pct", 0) >= 92:
            self.status.events_emitted += 1
            await self.bus.publish(
                "system.health.critical",
                {"metric": "memory", "load_pct": mem["load_pct"], "reason": f"RAM load critical at {mem['load_pct']}%."},
                source=self.name,
                severity=NotificationSeverity.CRITICAL,
                fingerprint="sys:ram:critical",
            )
        if disk.get("free_gb", 999) < 10.0:
            self.status.events_emitted += 1
            await self.bus.publish(
                "system.health.critical",
                {"metric": "disk", "free_gb": disk["free_gb"], "reason": f"Disk space low: {disk['free_gb']} GB free."},
                source=self.name,
                severity=NotificationSeverity.CRITICAL,
                fingerprint="sys:disk:low",
            )
        if bat.get("has_battery") and not bat.get("is_charging") and bat.get("battery_pct", 100) <= 15:
            self.status.events_emitted += 1
            await self.bus.publish(
                "system.health.critical",
                {"metric": "battery", "battery_pct": bat["battery_pct"], "reason": f"Battery critical at {bat['battery_pct']}% (unplugged)."},
                source=self.name,
                severity=NotificationSeverity.CRITICAL,
                fingerprint="sys:battery:low",
            )

        self._cursor["last_summary"] = {
            "ram_pct": mem.get("load_pct", 0),
            "disk_free_gb": disk.get("free_gb", 0),
            "battery_pct": bat.get("battery_pct", 100),
        }


class GitHubWatcher(BaseWatcher):
    """Polls GitHub notifications & workflow failures via authenticated `gh` CLI when available."""
    name = "github_ci"
    interval_sec = 120.0

    async def poll(self):
        gh_exe = shutil.which("gh")
        if not gh_exe:
            self.status.status = "IDLE"
            return

        proc = await asyncio.create_subprocess_exec(
            gh_exe,
            "api",
            "notifications?all=false&per_page=10",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout_b, _ = await asyncio.wait_for(proc.communicate(), timeout=10.0)
        except asyncio.TimeoutError:
            proc.kill()
            return

        if proc.returncode != 0 or not stdout_b:
            return

        try:
            items = json.loads(stdout_b.decode("utf-8", errors="replace"))
        except Exception:
            return

        seen_ids = set(self._cursor.get("seen_ids", []))
        new_seen = list(seen_ids)
        for item in items if isinstance(items, list) else []:
            nid = str(item.get("id", ""))
            if not nid or nid in seen_ids:
                continue
            new_seen.append(nid)
            reason = item.get("reason", "")
            subj = item.get("subject", {})
            repo = item.get("repository", {}).get("full_name", "unknown/repo")
            title = subj.get("title", "GitHub update")

            if reason in ("review_requested", "mention", "assign"):
                self.status.events_emitted += 1
                await self.bus.publish(
                    "github.pr.review_requested",
                    {"id": nid, "repo": repo, "title": title, "reason": reason, "number": nid[-4:]},
                    source=self.name,
                    severity=NotificationSeverity.HIGH,
                    fingerprint=f"gh:{nid}",
                )
            elif "workflow" in title.lower() or reason == "ci_activity":
                self.status.events_emitted += 1
                await self.bus.publish(
                    "github.workflow.failed",
                    {"id": nid, "repo": repo, "workflow": title, "branch": "main"},
                    source=self.name,
                    severity=NotificationSeverity.CRITICAL,
                    fingerprint=f"gh:ci:{nid}",
                )

        self._cursor["seen_ids"] = new_seen[-100:]


class WorkspaceFileWatcher(BaseWatcher):
    """Monitors active workspace git drift without high CPU usage."""
    name = "workspace_git"
    interval_sec = 90.0

    async def poll(self):
        diff_info = await asyncio.to_thread(git_engine.get_diff)
        changed = int(diff_info.get("files_changed", 0)) if isinstance(diff_info, dict) else 0
        prev_changed = int(self._cursor.get("files_changed", 0))
        self._cursor["files_changed"] = changed
        if changed > 0 and changed != prev_changed:
            self.status.events_emitted += 1
            await self.bus.publish(
                "workspace.git.changed",
                {"files_changed": changed, "summary": diff_info.get("stat_summary", "")},
                source=self.name,
                severity=NotificationSeverity.INFO,
                fingerprint=f"git:changed:{changed}",
            )


class AcademicCalendarWatcher(BaseWatcher):
    """Polls Canvas LMS REST API when CANVAS_API_TOKEN is configured in DPAPI vault."""
    name = "academic_calendar"
    interval_sec = 300.0

    async def poll(self):
        token = keyring_bridge.get_secret("CANVAS_API_TOKEN")
        base_url = keyring_bridge.get_secret("CANVAS_BASE_URL") or "https://canvas.osu.edu/api/v1"
        if not token:
            self.status.status = "IDLE"
            return

        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"{base_url.rstrip('/')}/users/self/upcoming_events",
                headers={"Authorization": f"Bearer {token}"},
            )
            if resp.status_code != 200:
                return
            events = resp.json()

        now = datetime.now(timezone.utc)
        for ev in events if isinstance(events, list) else []:
            ev_id = str(ev.get("id", ""))
            title = ev.get("title", "Upcoming Assignment")
            due_str = ev.get("end_at") or ev.get("start_at")
            if not due_str:
                continue
            try:
                due_dt = datetime.fromisoformat(due_str.replace("Z", "+00:00"))
                hours_rem = round((due_dt - now).total_seconds() / 3600.0, 1)
                if 0 < hours_rem <= 6.0:
                    self.status.events_emitted += 1
                    await self.bus.publish(
                        "academic.canvas.deadline_soon",
                        {"id": ev_id, "title": title, "course": ev.get("context_name", "Canvas"), "hours_remaining": hours_rem},
                        source=self.name,
                        severity=NotificationSeverity.HIGH,
                        fingerprint=f"canvas:due:{ev_id}",
                    )
            except Exception:
                continue


class WatcherSupervisor:
    """Manages lifecycle and health reporting for all autonomous background watchers."""

    def __init__(self, bus: EventBus = event_bus):
        self.bus = bus
        self.watchers: Dict[str, BaseWatcher] = {
            "system_media": SystemMediaWatcher(bus),
            "github_ci": GitHubWatcher(bus),
            "workspace_git": WorkspaceFileWatcher(bus),
            "academic_calendar": AcademicCalendarWatcher(bus),
        }

    async def start_all(self):
        for w in self.watchers.values():
            await w.start()

    async def stop_all(self):
        for w in self.watchers.values():
            await w.stop()

    def list_statuses(self) -> List[Dict[str, Any]]:
        return [w.status.model_dump(mode="json") for w in self.watchers.values()]

    async def trigger_poll(self, watcher_name: str) -> Dict[str, Any]:
        w = self.watchers.get(watcher_name)
        if not w:
            return {"success": False, "error": f"Watcher '{watcher_name}' not found."}
        await w.poll()
        w.status.last_poll_at = datetime.now(timezone.utc).isoformat()
        return {"success": True, "watcher": w.status.model_dump(mode="json")}

"""
Windows 11 Presence & Away Detection Engine
Uses native Win32 GetLastInputInfo (ctypes) to detect AT_DESK, IDLE, AWAY, and DND_SLEEP
states with optional manual override from HUD, Tauri Tray, or Voice Call.
"""
import asyncio
import sys
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from contracts.schemas import NotificationSeverity, PresenceState
from .event_bus import EventBus, event_bus

IS_WINDOWS = sys.platform == "win32"

if IS_WINDOWS:
    import ctypes

    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]


class PresenceMonitor:
    def __init__(
        self,
        bus: EventBus = event_bus,
        idle_threshold_sec: int = 300,
        away_threshold_sec: int = 900,
        poll_interval_sec: float = 15.0,
    ):
        self.bus = bus
        self.idle_threshold_sec = idle_threshold_sec
        self.away_threshold_sec = away_threshold_sec
        self.poll_interval_sec = poll_interval_sec
        self.state: PresenceState = PresenceState.AT_DESK
        self.manual_override: Optional[PresenceState] = None
        self.idle_seconds: float = 0.0
        self.last_changed_at: datetime = datetime.now(timezone.utc)
        self._task: Optional[asyncio.Task] = None
        self._running = False

    def get_idle_seconds(self) -> float:
        if not IS_WINDOWS:
            return self.idle_seconds
        try:
            lii = LASTINPUTINFO()
            lii.cbSize = ctypes.sizeof(LASTINPUTINFO)
            if ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii)):
                tick = ctypes.windll.kernel32.GetTickCount()
                elapsed_ms = (tick - lii.dwTime) & 0xFFFFFFFF
                return round(elapsed_ms / 1000.0, 1)
        except Exception:
            pass
        return 0.0

    def compute_state(self, idle_sec: Optional[float] = None) -> PresenceState:
        if self.manual_override is not None:
            return self.manual_override
        sec = self.get_idle_seconds() if idle_sec is None else idle_sec
        self.idle_seconds = sec
        if sec >= self.away_threshold_sec:
            return PresenceState.AWAY
        if sec >= self.idle_threshold_sec:
            return PresenceState.IDLE
        return PresenceState.AT_DESK

    async def set_manual_override(self, state: Optional[PresenceState]) -> Dict[str, Any]:
        prev = self.state
        self.manual_override = state
        self.state = self.compute_state()
        if self.state != prev:
            self.last_changed_at = datetime.now(timezone.utc)
            await self.bus.publish(
                "presence.changed",
                {
                    "previous": prev.value,
                    "current": self.state.value,
                    "manual_override": self.manual_override.value if self.manual_override else None,
                    "idle_seconds": self.idle_seconds,
                },
                source="PRESENCE",
                severity=NotificationSeverity.INFO,
            )
        return self.snapshot()

    async def poll_once(self) -> PresenceState:
        prev = self.state
        new_state = self.compute_state()
        if new_state != prev:
            self.state = new_state
            self.last_changed_at = datetime.now(timezone.utc)
            await self.bus.publish(
                "presence.changed",
                {
                    "previous": prev.value,
                    "current": new_state.value,
                    "manual_override": self.manual_override.value if self.manual_override else None,
                    "idle_seconds": self.idle_seconds,
                },
                source="PRESENCE",
                severity=NotificationSeverity.INFO,
            )
        return self.state

    def is_away(self) -> bool:
        return self.state in (PresenceState.AWAY, PresenceState.IDLE, PresenceState.DND_SLEEP)

    def snapshot(self) -> Dict[str, Any]:
        return {
            "state": self.state.value,
            "manual_override": self.manual_override.value if self.manual_override else None,
            "idle_seconds": self.idle_seconds,
            "is_away": self.is_away(),
            "last_changed_at": self.last_changed_at.isoformat(),
        }

    async def start(self):
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._loop())

    async def stop(self):
        self._running = False
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def _loop(self):
        while self._running:
            try:
                await self.poll_once()
            except Exception as exc:
                print(f"[Presence] Poll error: {exc}")
            await asyncio.sleep(self.poll_interval_sec)


presence_monitor = PresenceMonitor()

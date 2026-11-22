"""
Presence-Aware Tiered Notification & Escalation Router
Routes updates across HUD, Windows Toast, Mobile Push, Telegram, SMS, and Outbound Phone Calls
based on PresenceState (AT_DESK / IDLE / AWAY / DND_SLEEP), NotificationSeverity, and Quiet Hours.
"""
import asyncio
from collections import OrderedDict
from datetime import datetime
from typing import Any, Awaitable, Callable, Dict, List, Optional

from contracts.schemas import NotificationChannel, NotificationSeverity, PresenceState
from database.db import db
from autonomy.presence import PresenceMonitor, presence_monitor
from .channels import MobilePushChannel, TelegramBotChannel, TwilioSmsChannel, WindowsToastChannel

BroadcastFn = Callable[[str, Dict[str, Any]], Awaitable[None]]
PlaceCallFn = Callable[[str, Dict[str, Any]], Awaitable[Dict[str, Any]]]


class NotificationRouter:
    def __init__(
        self,
        presence: PresenceMonitor = presence_monitor,
        quiet_start_hour: float = 23.5,  # 23:30
        quiet_end_hour: float = 7.5,     # 07:30
        high_escalation_delay_sec: float = 300.0,  # 5 minutes
    ):
        self.presence = presence
        self.quiet_start_hour = quiet_start_hour
        self.quiet_end_hour = quiet_end_hour
        self.high_escalation_delay_sec = high_escalation_delay_sec

        self.toast = WindowsToastChannel()
        self.push = MobilePushChannel()
        self.telegram = TelegramBotChannel()
        self.sms = TwilioSmsChannel()

        self._broadcast: Optional[BroadcastFn] = None
        self._place_call: Optional[PlaceCallFn] = None
        self._escalation_tasks: Dict[str, asyncio.Task] = {}
        self._acked_ids: "OrderedDict[str, bool]" = OrderedDict()
        self._max_acked_cache = 1000

    def bind(
        self,
        broadcast: Optional[BroadcastFn] = None,
        place_call: Optional[PlaceCallFn] = None,
    ):
        if broadcast is not None:
            self._broadcast = broadcast
        if place_call is not None:
            self._place_call = place_call

    def is_quiet_hours(self, now: Optional[datetime] = None) -> bool:
        dt = now or datetime.now()
        hour_f = dt.hour + dt.minute / 60.0
        if self.quiet_start_hour > self.quiet_end_hour:
            return hour_f >= self.quiet_start_hour or hour_f < self.quiet_end_hour
        return self.quiet_start_hour <= hour_f < self.quiet_end_hour

    def resolve_channels(
        self,
        severity: NotificationSeverity,
        presence_state: Optional[PresenceState] = None,
        quiet_hours_bypass: bool = False,
        now: Optional[datetime] = None,
    ) -> List[NotificationChannel]:
        state = presence_state or self.presence.state
        in_quiet = self.is_quiet_hours(now) and not quiet_hours_bypass
        away = state in (PresenceState.AWAY, PresenceState.IDLE, PresenceState.DND_SLEEP)

        if severity == NotificationSeverity.INFO:
            return [NotificationChannel.HUD]

        if severity == NotificationSeverity.NORMAL:
            if away:
                return [NotificationChannel.HUD, NotificationChannel.IOS_PUSH, NotificationChannel.TELEGRAM]
            return [NotificationChannel.HUD, NotificationChannel.WINDOWS_TOAST]

        if severity == NotificationSeverity.HIGH:
            if in_quiet:
                return [NotificationChannel.HUD, NotificationChannel.TELEGRAM, NotificationChannel.IOS_PUSH]
            if away:
                return [NotificationChannel.HUD, NotificationChannel.IOS_PUSH, NotificationChannel.TELEGRAM]
            return [NotificationChannel.HUD, NotificationChannel.WINDOWS_TOAST, NotificationChannel.TELEGRAM]

        # CRITICAL: honor quiet hours unless quiet_hours_bypass is explicitly enabled
        channels = [NotificationChannel.HUD, NotificationChannel.WINDOWS_TOAST, NotificationChannel.IOS_PUSH, NotificationChannel.TELEGRAM, NotificationChannel.SMS]
        if not in_quiet or quiet_hours_bypass:
            channels.append(NotificationChannel.PHONE_CALL)
        return channels

    async def dispatch(
        self,
        title: str,
        body: str,
        severity: NotificationSeverity = NotificationSeverity.NORMAL,
        source_hook_id: Optional[str] = None,
        gate_id: Optional[str] = None,
        quiet_hours_bypass: bool = False,
        schedule_escalation: bool = True,
    ) -> Dict[str, Any]:
        target_channels = self.resolve_channels(severity, quiet_hours_bypass=quiet_hours_bypass)
        dispatched: List[str] = []

        record = {
            "severity": severity.value,
            "title": title,
            "body": body,
            "source_hook_id": source_hook_id,
            "gate_id": gate_id,
            "channels_dispatched": [],
            "ack_status": "PENDING",
        }
        nid = await db.run(db.record_notification, record)
        record["id"] = nid

        # Dispatch across resolved channels concurrently
        async def _send_one(ch: NotificationChannel):
            if ch == NotificationChannel.HUD:
                dispatched.append("HUD")
            elif ch == NotificationChannel.WINDOWS_TOAST:
                r = await self.toast.send(title, body)
                if r.get("sent"):
                    dispatched.append("WINDOWS_TOAST")
            elif ch == NotificationChannel.IOS_PUSH:
                prio = "urgent" if severity == NotificationSeverity.CRITICAL else ("high" if severity == NotificationSeverity.HIGH else "default")
                r = await self.push.send(title, body, priority=prio)
                if r.get("sent"):
                    dispatched.append("IOS_PUSH")
            elif ch == NotificationChannel.TELEGRAM:
                r = await self.telegram.send(title, body, notification_id=nid, gate_id=gate_id)
                if r.get("sent"):
                    dispatched.append("TELEGRAM")
            elif ch == NotificationChannel.SMS:
                r = await self.sms.send(f"[J.A.R.V.I.S. {severity.value}] {title}: {body}")
                if r.get("sent"):
                    dispatched.append("SMS")
            elif ch == NotificationChannel.PHONE_CALL and self._place_call:
                call_res = await self._place_call(f"{title}. {body}", {"notification_id": nid, "gate_id": gate_id, "severity": severity.value})
                if call_res.get("status") not in ("BLOCKED_BUDGET", "FAILED"):
                    dispatched.append("PHONE_CALL")

        await asyncio.gather(*(_send_one(ch) for ch in target_channels), return_exceptions=True)

        record["channels_dispatched"] = dispatched
        # Preserve mid-flight ACK if user already acknowledged while external channels were completing
        if nid in self._acked_ids:
            record["ack_status"] = "ACKED"
        await db.run(db.record_notification, record)

        if self._broadcast:
            await self._broadcast("notification.dispatched", record)

        # Schedule timed escalation for unacknowledged HIGH notifications when away
        if (
            schedule_escalation
            and severity == NotificationSeverity.HIGH
            and self.presence.is_away()
            and self._place_call is not None
            and self.high_escalation_delay_sec > 0
        ):
            self._escalation_tasks[nid] = asyncio.create_task(
                self._escalate_if_unacked(nid, title, body, gate_id, quiet_hours_bypass)
            )

        return record

    async def _escalate_if_unacked(
        self,
        nid: str,
        title: str,
        body: str,
        gate_id: Optional[str],
        quiet_hours_bypass: bool,
    ):
        try:
            await asyncio.sleep(self.high_escalation_delay_sec)
            if nid in self._acked_ids or not self.presence.is_away():
                return
            if self.is_quiet_hours() and not quiet_hours_bypass:
                return
            await self.sms.send(f"[J.A.R.V.I.S. ESCALATION] Unacknowledged alert: {title} - {body}")
            if self._place_call:
                await self._place_call(
                    f"Unacknowledged high-priority alert: {title}. {body}",
                    {"notification_id": nid, "gate_id": gate_id, "escalated": True},
                )
        except asyncio.CancelledError:
            pass
        finally:
            self._escalation_tasks.pop(nid, None)

    async def acknowledge(self, notification_id: str, ack_by: str = "USER") -> bool:
        self._acked_ids[notification_id] = True
        self._acked_ids.move_to_end(notification_id)
        while len(self._acked_ids) > self._max_acked_cache:
            self._acked_ids.popitem(last=False)
        task = self._escalation_tasks.pop(notification_id, None)
        if task and not task.done():
            task.cancel()
        ok = await db.run(db.ack_notification, notification_id, ack_by)
        if ok and self._broadcast:
            await self._broadcast("notification.acked", {"id": notification_id, "ack_by": ack_by})
        return ok

    async def stop(self):
        for t in list(self._escalation_tasks.values()):
            if not t.done():
                t.cancel()
        self._escalation_tasks.clear()
        await self.telegram.stop_polling()

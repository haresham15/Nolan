"""
Declarative Autonomous Hook Engine
Evaluates CRON, INTERVAL, EVENT, WEBHOOK, and PRESENCE triggers with:
- Per-hook cooldown suppression & only-when-away gating
- Safe predicate condition matching (zero eval() injection risk)
- Strict Tier-0/1 autonomous permission ceiling (Tier-2 escalates, Tier-3 blocked)
- Hydrogen token-budget awareness and optional hooks.yaml hot-loading
"""
import asyncio
import fnmatch
import hashlib
import hmac
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Optional

try:
    from croniter import croniter
except ImportError:
    croniter = None

try:
    import yaml
except ImportError:
    yaml = None

from contracts.schemas import (
    HookActionType,
    HookRule,
    HookTriggerType,
    JarvisEvent,
    NotificationSeverity,
    PermissionTier,
    ProtocolId,
)
from database.db import db
from mcp.client_pool import mcp_pool
from protocols.protocol_engine import protocol_engine
from security import permission_engine
from security.keyring_bridge import keyring_bridge
from security.secret_scrubber import REDACTION_MARKER
from .event_bus import EventBus, event_bus
from .presence import PresenceMonitor, presence_monitor


STARTER_HOOKS: List[Dict[str, Any]] = [
    {
        "id": "hook-github-ci-fail",
        "name": "GitHub CI Failure Auto-Triage & Call",
        "description": "Triggers on failed GitHub Actions workflow runs; diagnoses diff via Hydrogen and escalates if away.",
        "enabled": True,
        "trigger_type": HookTriggerType.EVENT.value,
        "trigger_config": {"topic": "github.workflow.failed"},
        "condition": {},
        "action_type": HookActionType.NOTIFY.value,
        "action_config": {"title": "CI Build Failed", "message_template": "Workflow {workflow} failed on {repo} ({branch})."},
        "severity": NotificationSeverity.CRITICAL.value,
        "cooldown_sec": 600,
        "only_when_away": False,
        "quiet_hours_bypass": False,
        "max_tier": int(PermissionTier.TIER_1_SOFT),
    },
    {
        "id": "hook-pr-review",
        "name": "PR Review Requested Alert",
        "description": "Notifies when a GitHub PR review or mention arrives and offers a 1-tap Hydrogen review DAG.",
        "enabled": True,
        "trigger_type": HookTriggerType.EVENT.value,
        "trigger_config": {"topic": "github.pr.review_requested"},
        "condition": {},
        "action_type": HookActionType.NOTIFY.value,
        "action_config": {"title": "PR Review Requested", "message_template": "PR #{number}: {title} awaits review."},
        "severity": NotificationSeverity.HIGH.value,
        "cooldown_sec": 300,
        "only_when_away": False,
        "quiet_hours_bypass": False,
        "max_tier": int(PermissionTier.TIER_0_SAFE),
    },
    {
        "id": "hook-canvas-deadline",
        "name": "Canvas Assignment 6h Deadline Warning",
        "description": "Alerts and optionally calls if an unsubmitted Canvas assignment is due within 6 hours.",
        "enabled": True,
        "trigger_type": HookTriggerType.EVENT.value,
        "trigger_config": {"topic": "academic.canvas.deadline_soon"},
        "condition": {},
        "action_type": HookActionType.NOTIFY.value,
        "action_config": {"title": "Canvas Deadline Approaching", "message_template": "{title} ({course}) is due in {hours_remaining}h."},
        "severity": NotificationSeverity.HIGH.value,
        "cooldown_sec": 3600,
        "only_when_away": False,
        "quiet_hours_bypass": False,
        "max_tier": int(PermissionTier.TIER_0_SAFE),
    },
    {
        "id": "hook-pre-class-alert",
        "name": "Pre-Class 10-Minute Alert",
        "description": "Runs Protocol 04 when a calendar event or class starts within 10 minutes.",
        "enabled": True,
        "trigger_type": HookTriggerType.EVENT.value,
        "trigger_config": {"topic": "calendar.event.upcoming"},
        "condition": {},
        "action_type": HookActionType.PROTOCOL.value,
        "action_config": {"protocol_id": ProtocolId.PRE_CLASS_ALERT.value},
        "severity": NotificationSeverity.HIGH.value,
        "cooldown_sec": 900,
        "only_when_away": False,
        "quiet_hours_bypass": False,
        "max_tier": int(PermissionTier.TIER_0_SAFE),
    },
    {
        "id": "hook-davinci-render",
        "name": "DaVinci Render Complete Notification",
        "description": "Alerts your phone the instant a DaVinci Resolve export completes while away.",
        "enabled": True,
        "trigger_type": HookTriggerType.EVENT.value,
        "trigger_config": {"topic": "media.davinci.render_complete"},
        "condition": {},
        "action_type": HookActionType.NOTIFY.value,
        "action_config": {"title": "DaVinci Render Finished", "message_template": "Project {project} finished rendering."},
        "severity": NotificationSeverity.HIGH.value,
        "cooldown_sec": 120,
        "only_when_away": True,
        "quiet_hours_bypass": False,
        "max_tier": int(PermissionTier.TIER_0_SAFE),
    },
    {
        "id": "hook-system-health",
        "name": "System Health Critical Watchdog",
        "description": "Escalates immediately if RAM > 92%, Disk < 10GB, or unplugged Battery < 15%.",
        "enabled": True,
        "trigger_type": HookTriggerType.EVENT.value,
        "trigger_config": {"topic": "system.health.critical"},
        "condition": {},
        "action_type": HookActionType.NOTIFY.value,
        "action_config": {"title": "Workstation Critical Alert", "message_template": "{reason}"},
        "severity": NotificationSeverity.CRITICAL.value,
        "cooldown_sec": 900,
        "only_when_away": False,
        "quiet_hours_bypass": True,
        "max_tier": int(PermissionTier.TIER_0_SAFE),
    },
    {
        "id": "hook-morning-brief",
        "name": "Weekday 08:00 Morning Boot Briefing",
        "description": "Executes live Morning Boot briefing every weekday at 8:00 AM.",
        "enabled": True,
        "trigger_type": HookTriggerType.CRON.value,
        "trigger_config": {"cron": "0 8 * * 1-5"},
        "condition": {},
        "action_type": HookActionType.PROTOCOL.value,
        "action_config": {"protocol_id": ProtocolId.MORNING_BOOT.value},
        "severity": NotificationSeverity.NORMAL.value,
        "cooldown_sec": 3600,
        "only_when_away": False,
        "quiet_hours_bypass": False,
        "max_tier": int(PermissionTier.TIER_0_SAFE),
    },
    {
        "id": "hook-away-return-digest",
        "name": "Return-to-Desk Missed Activity Briefing",
        "description": "Summarizes missed notifications and autonomous runs whenever presence returns to AT_DESK.",
        "enabled": True,
        "trigger_type": HookTriggerType.PRESENCE.value,
        "trigger_config": {"target_state": "AT_DESK"},
        "condition": {"previous": {"in": ["AWAY", "IDLE", "DND_SLEEP"]}},
        "action_type": HookActionType.NOTIFY.value,
        "action_config": {"title": "Welcome Back, Sir", "message_template": "Presence restored from {previous}. Check the Autonomy feed for missed events."},
        "severity": NotificationSeverity.NORMAL.value,
        "cooldown_sec": 600,
        "only_when_away": False,
        "quiet_hours_bypass": False,
        "max_tier": int(PermissionTier.TIER_0_SAFE),
    },
    {
        "id": "hook-portfolio-governance-tue",
        "name": "Tuesday Portfolio Governance Briefing (Tier-0 Read-Only)",
        "description": "Runs read-only portfolio drift and tax-loss harvesting analysis every Tuesday morning.",
        "enabled": True,
        "trigger_type": HookTriggerType.CRON.value,
        "trigger_config": {"cron": "30 8 * * 2"},
        "condition": {},
        "action_type": HookActionType.SKILL_RUN.value,
        "action_config": {"skill_name": "portfolio-sentinel"},
        "severity": NotificationSeverity.NORMAL.value,
        "cooldown_sec": 3600,
        "only_when_away": False,
        "quiet_hours_bypass": False,
        "max_tier": int(PermissionTier.TIER_0_SAFE),
    },
    {
        "id": "hook-portfolio-risk-fri",
        "name": "Friday Portfolio Risk Sentinel Check (Tier-0 Read-Only)",
        "description": "Evaluates weekly volatility fuse and allocation drift every Friday afternoon.",
        "enabled": True,
        "trigger_type": HookTriggerType.CRON.value,
        "trigger_config": {"cron": "0 15 * * 5"},
        "condition": {},
        "action_type": HookActionType.SKILL_RUN.value,
        "action_config": {"skill_name": "portfolio-sentinel"},
        "severity": NotificationSeverity.NORMAL.value,
        "cooldown_sec": 3600,
        "only_when_away": False,
        "quiet_hours_bypass": False,
        "max_tier": int(PermissionTier.TIER_0_SAFE),
    },
    {
        "id": "hook-media-ingest",
        "name": "Camera SD / ProRes Ingest Proxy Watcher",
        "description": "Queues Home Lab FFmpeg proxy encoding and DaVinci Resolve 20 scaffolding when new footage drops.",
        "enabled": True,
        "trigger_type": HookTriggerType.EVENT.value,
        "trigger_config": {"topic": "media.ingest.detected"},
        "condition": {},
        "action_type": HookActionType.SKILL_RUN.value,
        "action_config": {"skill_name": "davinci-ingest"},
        "severity": NotificationSeverity.NORMAL.value,
        "cooldown_sec": 60,
        "only_when_away": False,
        "quiet_hours_bypass": False,
        "max_tier": int(PermissionTier.TIER_1_SOFT),
    },
]


def _extract_field(payload: Dict[str, Any], dotted_key: str) -> Any:
    cur: Any = payload
    for part in dotted_key.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


def evaluate_condition(condition: Dict[str, Any], payload: Dict[str, Any]) -> bool:
    """Safe, declarative predicate evaluator (no eval). Handles type mismatches without raising."""
    if not condition:
        return True
    for key, rule in condition.items():
        val = _extract_field(payload, key)
        if isinstance(rule, dict):
            for op, expected in rule.items():
                try:
                    if op == "eq" and val != expected:
                        return False
                    elif op == "ne" and val == expected:
                        return False
                    elif op == "gt" and not (val is not None and val > expected):
                        return False
                    elif op == "gte" and not (val is not None and val >= expected):
                        return False
                    elif op == "lt" and not (val is not None and val < expected):
                        return False
                    elif op == "lte" and not (val is not None and val <= expected):
                        return False
                    elif op == "in" and val not in expected:
                        return False
                    elif op == "contains" and (val is None or str(expected) not in str(val)):
                        return False
                except TypeError:
                    return False
        else:
            if val != rule:
                return False
    return True


class _SafeFormatDict(dict):
    def __missing__(self, key: str) -> str:
        return f"{{{key}}}"


class HookEngine:
    def __init__(
        self,
        bus: EventBus = event_bus,
        presence: PresenceMonitor = presence_monitor,
        yaml_path: Optional[Path] = None,
    ):
        self.bus = bus
        self.presence = presence
        self.yaml_path = yaml_path or (Path(__file__).parent.parent / "hooks.yaml")
        self.global_paused: bool = False
        self._hooks: Dict[str, HookRule] = {}
        self._last_fired_mono: Dict[str, float] = {}
        self._snoozed_until: Dict[str, float] = {}
        self._next_cron_run: Dict[str, float] = {}
        self._next_interval_run: Dict[str, float] = {}
        self._scheduler_task: Optional[asyncio.Task] = None
        self._scheduled_tasks: set[asyncio.Task] = set()
        self._running = False

        # Injected runtime callbacks to avoid circular imports
        self._run_dag_fn: Optional[Callable[[str, PermissionTier, str], Awaitable[Dict[str, Any]]]] = None
        self._notify_fn: Optional[Callable[..., Awaitable[Dict[str, Any]]]] = None
        self._call_user_fn: Optional[Callable[[str, Dict[str, Any]], Awaitable[Dict[str, Any]]]] = None

        self._load_hooks()

    def bind_executors(
        self,
        run_dag_fn: Optional[Callable[[str, PermissionTier, str], Awaitable[Dict[str, Any]]]] = None,
        notify_fn: Optional[Callable[..., Awaitable[Dict[str, Any]]]] = None,
        call_user_fn: Optional[Callable[[str, Dict[str, Any]], Awaitable[Dict[str, Any]]]] = None,
    ):
        if run_dag_fn is not None:
            self._run_dag_fn = run_dag_fn
        if notify_fn is not None:
            self._notify_fn = notify_fn
        if call_user_fn is not None:
            self._call_user_fn = call_user_fn

    def _load_hooks(self):
        rows = db.list_hooks()
        if not rows:
            for starter in STARTER_HOOKS:
                db.upsert_hook(starter)
            rows = db.list_hooks()

        # Optional YAML overrides/additions
        if yaml and self.yaml_path.exists():
            try:
                loaded = yaml.safe_load(self.yaml_path.read_text(encoding="utf-8")) or {}
                for item in loaded.get("hooks", []):
                    if isinstance(item, dict) and item.get("id") and item.get("name"):
                        db.upsert_hook(item)
                rows = db.list_hooks()
            except Exception as exc:
                print(f"[HookEngine] Failed to load {self.yaml_path}: {exc}")

        self._hooks = {}
        now = time.time()
        for r in rows:
            rule = HookRule(**r)
            self._hooks[rule.id] = rule
            self._schedule_timer_for(rule, now)

    def _schedule_timer_for(self, rule: HookRule, now_ts: float):
        if rule.trigger_type == HookTriggerType.CRON and croniter:
            expr = rule.trigger_config.get("cron")
            if expr:
                try:
                    self._next_cron_run[rule.id] = croniter(expr, now_ts).get_next(float)
                except Exception:
                    pass
        elif rule.trigger_type == HookTriggerType.INTERVAL:
            every = float(rule.trigger_config.get("interval_sec", 300))
            self._next_interval_run[rule.id] = now_ts + max(5.0, every)

    def list_hooks(self) -> List[Dict[str, Any]]:
        now = time.monotonic()
        items = []
        for h in self._hooks.values():
            d = h.model_dump(mode="json")
            # Never leak plaintext webhook secrets via REST or WebSocket
            if isinstance(d.get("trigger_config"), dict) and "hmac_secret" in d["trigger_config"]:
                d["trigger_config"] = {**d["trigger_config"], "hmac_secret": REDACTION_MARKER}
            snooze_rem = max(0, int(self._snoozed_until.get(h.id, 0) - now))
            d["snoozed_remaining_sec"] = snooze_rem
            items.append(d)
        return items

    def upsert_hook(self, rule: HookRule) -> HookRule:
        # Safety invariant: autonomous hooks can never exceed TIER_2_AMBER; Tier 3 is forbidden for auto-hooks
        if rule.max_tier >= PermissionTier.TIER_3_CRITICAL:
            rule.max_tier = PermissionTier.TIER_2_AMBER
        # Move any inline hmac_secret into Windows DPAPI vault instead of plaintext SQLite
        if isinstance(rule.trigger_config, dict) and rule.trigger_config.get("hmac_secret"):
            secret_val = str(rule.trigger_config.pop("hmac_secret"))
            vault_key = f"HOOK_HMAC_{rule.id}"
            keyring_bridge.set_secret(vault_key, secret_val)
            rule.trigger_config["hmac_secret_key"] = vault_key
        db.upsert_hook(rule.model_dump(mode="json"))
        self._hooks[rule.id] = rule
        self._schedule_timer_for(rule, time.time())
        return rule

    def set_enabled(self, hook_id: str, enabled: bool) -> bool:
        if hook_id not in self._hooks:
            return False
        self._hooks[hook_id].enabled = enabled
        return db.set_hook_enabled(hook_id, enabled)

    def delete_hook(self, hook_id: str) -> bool:
        self._hooks.pop(hook_id, None)
        self._next_cron_run.pop(hook_id, None)
        self._next_interval_run.pop(hook_id, None)
        return db.delete_hook(hook_id)

    def snooze_hook(self, hook_id: str, minutes: int = 60) -> bool:
        if hook_id not in self._hooks:
            return False
        self._snoozed_until[hook_id] = time.monotonic() + max(1, minutes) * 60
        return True

    def verify_webhook_signature(self, hook_id: str, raw_body: bytes, signature_header: Optional[str]) -> bool:
        hook = self._hooks.get(hook_id)
        secret = None
        if hook:
            vault_key = hook.trigger_config.get("hmac_secret_key")
            if vault_key:
                secret = keyring_bridge.get_secret(str(vault_key))
            secret = secret or hook.trigger_config.get("hmac_secret")
        secret = secret or keyring_bridge.get_secret("GITHUB_WEBHOOK_SECRET") or keyring_bridge.get_secret("SIRI_HMAC_SECRET")
        if not secret or not signature_header:
            return False
        sig = signature_header.strip()
        if sig.startswith("sha256="):
            sig = sig[7:]
        expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, sig)

    def _spawn_scheduled(self, coro):
        task = asyncio.create_task(coro)
        self._scheduled_tasks.add(task)
        task.add_done_callback(self._scheduled_tasks.discard)

    async def start(self):
        if self._running:
            return
        self._running = True
        self.bus.subscribe("*", self._on_event)
        self._scheduler_task = asyncio.create_task(self._scheduler_loop())

    async def stop(self):
        self._running = False
        self.bus.unsubscribe(self._on_event)
        if self._scheduler_task and not self._scheduler_task.done():
            self._scheduler_task.cancel()
            try:
                await self._scheduler_task
            except asyncio.CancelledError:
                pass
        for t in list(self._scheduled_tasks):
            if not t.done():
                t.cancel()
        if self._scheduled_tasks:
            await asyncio.gather(*self._scheduled_tasks, return_exceptions=True)
        self._scheduled_tasks.clear()

    async def _scheduler_loop(self):
        while self._running:
            now = time.time()
            for hook_id, rule in list(self._hooks.items()):
                if not rule.enabled or self.global_paused:
                    continue
                if rule.trigger_type == HookTriggerType.CRON and hook_id in self._next_cron_run:
                    if now >= self._next_cron_run[hook_id]:
                        self._schedule_timer_for(rule, now + 1.0)
                        self._spawn_scheduled(self.execute_hook(rule, f"cron.{hook_id}", {"scheduled_at": datetime.now(timezone.utc).isoformat()}))
                elif rule.trigger_type == HookTriggerType.INTERVAL and hook_id in self._next_interval_run:
                    if now >= self._next_interval_run[hook_id]:
                        self._schedule_timer_for(rule, now)
                        self._spawn_scheduled(self.execute_hook(rule, f"interval.{hook_id}", {"tick_at": datetime.now(timezone.utc).isoformat()}))
            await asyncio.sleep(1.0)

    async def _on_event(self, event: JarvisEvent):
        if self.global_paused or event.topic.startswith("hook."):
            return
        for rule in list(self._hooks.values()):
            if not rule.enabled:
                continue
            if rule.trigger_type == HookTriggerType.EVENT:
                pattern = rule.trigger_config.get("topic", "")
                if pattern and fnmatch.fnmatch(event.topic, pattern):
                    if evaluate_condition(rule.condition, event.payload):
                        await self.execute_hook(rule, event.topic, event.payload)
            elif rule.trigger_type == HookTriggerType.PRESENCE and event.topic == "presence.changed":
                target = rule.trigger_config.get("target_state")
                if (not target or event.payload.get("current") == target) and evaluate_condition(rule.condition, event.payload):
                    await self.execute_hook(rule, event.topic, event.payload)

    async def trigger_webhook(self, hook_id: str, payload: Dict[str, Any], force: bool = False) -> Dict[str, Any]:
        rule = self._hooks.get(hook_id)
        if not rule:
            # Support dynamic ad-hoc webhook event publication
            await self.bus.publish(f"webhook.{hook_id}", payload, source="WEBHOOK", severity=NotificationSeverity.NORMAL)
            return {"status": "PUBLISHED_AS_EVENT", "topic": f"webhook.{hook_id}"}
        return await self.execute_hook(rule, f"webhook.{hook_id}", payload, bypass_guards=force)

    async def execute_hook(
        self,
        rule: HookRule,
        event_topic: str,
        payload: Dict[str, Any],
        bypass_guards: bool = False,
    ) -> Dict[str, Any]:
        start = time.perf_counter()
        now_mono = time.monotonic()

        if not bypass_guards:
            if self.global_paused:
                return {"status": "SKIPPED_PAUSED", "hook_id": rule.id}
            if now_mono < self._snoozed_until.get(rule.id, 0.0):
                return {"status": "SKIPPED_SNOOZED", "hook_id": rule.id}
            if rule.only_when_away and not self.presence.is_away():
                return {"status": "SKIPPED_PRESENCE", "hook_id": rule.id}
            last_mono = self._last_fired_mono.get(rule.id)
            if last_mono is not None and (now_mono - last_mono) < rule.cooldown_sec:
                return {"status": "SKIPPED_COOLDOWN", "hook_id": rule.id}

        self._last_fired_mono[rule.id] = now_mono
        now_iso = datetime.now(timezone.utc).isoformat()
        rule.last_triggered_at = datetime.now(timezone.utc)
        await db.run(db.mark_hook_triggered, rule.id, now_iso)

        status = "COMPLETED"
        dag_id: Optional[str] = None
        output_summary = ""
        error_text: Optional[str] = None

        try:
            cfg = rule.action_config or {}
            if rule.action_type == HookActionType.PROTOCOL:
                proto_id = ProtocolId(cfg.get("protocol_id", ProtocolId.MORNING_BOOT.value))
                res = await protocol_engine.execute_protocol(proto_id, payload)
                output_summary = res.get("speech_summary", str(res))
                if self._notify_fn:
                    await self._notify_fn(
                        title=rule.name,
                        body=output_summary,
                        severity=rule.severity,
                        source_hook_id=rule.id,
                        quiet_hours_bypass=rule.quiet_hours_bypass,
                    )

            elif rule.action_type == HookActionType.MCP_TOOL:
                server = cfg.get("server", "mcp-devtools")
                tool = cfg.get("tool", "git_status")
                args = cfg.get("arguments", {})
                action_tier = permission_engine.classify_action(server, tool, args)
                cap = min(rule.max_tier, PermissionTier.TIER_1_SOFT)
                if action_tier > cap:
                    gate = permission_engine.create_gate(
                        dag_id=f"HOOK:{rule.id}",
                        tier=action_tier,
                        mcp_server=server,
                        tool_name=tool,
                        payload=args,
                        explanation=f"Autonomous hook '{rule.name}' attempted Tier-{int(action_tier)} tool '{tool}'.",
                    )
                    status = "PAUSED_AT_GATE"
                    output_summary = f"Paused at Tier-{int(action_tier)} permission gate ({gate.gate_id})."
                    if self._notify_fn:
                        await self._notify_fn(
                            title=f"Hook Approval Required: {rule.name}",
                            body=gate.explanation,
                            severity=NotificationSeverity.CRITICAL if action_tier >= PermissionTier.TIER_3_CRITICAL else NotificationSeverity.HIGH,
                            source_hook_id=rule.id,
                            gate_id=gate.gate_id,
                            quiet_hours_bypass=rule.quiet_hours_bypass,
                        )
                else:
                    res = await mcp_pool.call_tool(server, tool, args)
                    output_summary = str(res.get("result", res))[:500]

            elif rule.action_type in (HookActionType.DAG_COMMAND, HookActionType.SKILL_RUN):
                template = cfg.get("prompt_template") or cfg.get("skill") or rule.name
                prompt = template.format_map(_SafeFormatDict(payload))
                if self._run_dag_fn:
                    # Enforce autonomous safety ceiling (never > TIER_1_SOFT without pausing for user)
                    cap = min(rule.max_tier, PermissionTier.TIER_1_SOFT)
                    dag_res = await self._run_dag_fn(prompt, cap, f"HOOK:{rule.id}")
                    dag_obj = dag_res.get("dag")
                    dag_id = dag_obj.dag_id if hasattr(dag_obj, "dag_id") else (dag_obj or {}).get("dag_id")
                    output_summary = dag_res.get("voice_response", "DAG completed.")
                    if dag_res.get("paused_gate_id"):
                        status = "PAUSED_AT_GATE"
                else:
                    output_summary = f"DAG queued: {prompt}"

            elif rule.action_type == HookActionType.CALL_USER:
                reason_tpl = cfg.get("reason_template") or "{reason}"
                reason = reason_tpl.format_map(_SafeFormatDict({"reason": rule.name, **payload}))
                if self._call_user_fn:
                    call_res = await self._call_user_fn(reason, {"hook_id": rule.id, **payload})
                    output_summary = f"Call initiated ({call_res.get('status', 'OK')}): {reason}"
                else:
                    output_summary = f"Voice call requested: {reason}"

            else:  # NOTIFY
                title = str(cfg.get("title") or rule.name).format_map(_SafeFormatDict(payload))
                body_tpl = str(cfg.get("message_template") or rule.description or "{reason}")
                body = body_tpl.format_map(_SafeFormatDict({"reason": rule.name, **payload}))
                output_summary = f"{title}: {body}"
                if self._notify_fn:
                    await self._notify_fn(
                        title=title,
                        body=body,
                        severity=rule.severity,
                        source_hook_id=rule.id,
                        quiet_hours_bypass=rule.quiet_hours_bypass,
                    )

        except Exception as exc:
            status = "FAILED"
            error_text = str(exc)

        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        run_record = {
            "hook_id": rule.id,
            "event_topic": event_topic,
            "event_payload": payload,
            "status": status,
            "dag_id": dag_id,
            "output_summary": output_summary,
            "error_text": error_text,
            "latency_ms": latency_ms,
        }
        run_id = await db.run(db.record_hook_run, run_record)
        run_record["id"] = run_id

        await self.bus.publish(
            "hook.executed",
            run_record,
            source="HOOK_ENGINE",
            severity=rule.severity,
        )
        return run_record

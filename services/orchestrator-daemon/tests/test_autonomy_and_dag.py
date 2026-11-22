"""
Automated & Property-Based Tests for:
- Parallel Resumable DagExecutor (pause at Tier-2 gate, resume on approve, fail on deny)
- EventBus wildcards & deduplication
- Declarative HookEngine (cooldown, only_when_away, HMAC verification, Tier-3 ceiling block)
- NotificationRouter presence x severity x quiet-hours escalation matrix
- IngressGuardMiddleware public tunnel isolation
"""
import asyncio
import hashlib
import hmac
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from hypothesis import given, settings, strategies as st

daemon_dir = Path(__file__).resolve().parent.parent
root_dir = daemon_dir.parent.parent
sys.path.insert(0, str(daemon_dir))
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))
sys.path.insert(0, str(root_dir / "packages" / "hydrogen-router"))
sys.path.insert(0, str(root_dir / "packages" / "voice-pipeline"))
sys.path.insert(0, str(root_dir / "packages" / "mcp-servers"))

from contracts.schemas import (
    HookActionType,
    HookRule,
    HookTriggerType,
    NotificationChannel,
    NotificationSeverity,
    PermissionResolution,
    PermissionTier,
    PresenceState,
)
from autonomy.event_bus import EventBus
from autonomy.hook_engine import HookEngine, evaluate_condition
from autonomy.presence import PresenceMonitor
from comms.notification_router import NotificationRouter
from main import app

client = TestClient(app)


def test_dag_pause_at_tier2_gate_and_resume_on_approval():
    # Engineering prompt creates 4 nodes where eng_04_gate is TIER_2_AMBER
    res = client.post(
        "/api/v1/command",
        json={"prompt": "Refactor the Next.js component to use TypeScript", "input_mode": "TEXT"},
    )
    assert res.status_code == 200
    data = res.json()
    gate_id = data.get("paused_gate_id")
    assert gate_id is not None
    assert data["dag"]["status"] == "PAUSED_AT_GATE"

    # Approve the gate and verify DAG resumes & completes
    resolve_res = client.post(
        f"/api/v1/permissions/{gate_id}/resolve",
        json={"gate_id": gate_id, "resolution": "APPROVED", "resolved_by": "UI_CLICK"},
    )
    assert resolve_res.status_code == 200
    rdata = resolve_res.json()
    assert rdata["success"] is True
    assert rdata["resumed"] is True
    assert rdata["dag"]["status"] == "COMPLETED"


@pytest.mark.asyncio
async def test_event_bus_wildcards_and_deduplication():
    bus = EventBus(dedupe_ttl_sec=60.0)
    received = []

    async def handler(ev):
        received.append(ev.topic)

    bus.subscribe("github.*", handler)
    ev1 = await bus.publish("github.workflow.failed", {"repo": "jarvis"}, fingerprint="fp-1")
    ev2 = await bus.publish("github.workflow.failed", {"repo": "jarvis"}, fingerprint="fp-1")
    ev3 = await bus.publish("github.pr.opened", {"repo": "jarvis"}, fingerprint="fp-2")

    assert ev1 is not None
    assert ev2 is None  # Deduped
    assert ev3 is not None
    assert received == ["github.workflow.failed", "github.pr.opened"]


@pytest.mark.asyncio
async def test_hook_engine_cooldown_away_guard_and_tier3_cap():
    bus = EventBus()
    pres = PresenceMonitor(bus=bus)
    engine = HookEngine(bus=bus, presence=pres)
    notified = []

    async def fake_notify(**kwargs):
        notified.append(kwargs)
        return kwargs

    engine.bind_executors(notify_fn=fake_notify)

    # Attempt to create a Tier-3 hook -> must be capped at Tier 2 max
    rule = HookRule(
        id="test-away-hook",
        name="Away Test Hook",
        trigger_type=HookTriggerType.EVENT,
        trigger_config={"topic": "test.alert"},
        action_type=HookActionType.NOTIFY,
        action_config={"title": "Alert", "message_template": "{msg}"},
        severity=NotificationSeverity.HIGH,
        cooldown_sec=60,
        only_when_away=True,
        max_tier=PermissionTier.TIER_3_CRITICAL,
    )
    saved = engine.upsert_hook(rule)
    assert saved.max_tier <= PermissionTier.TIER_2_AMBER

    # While AT_DESK, only_when_away hook must skip
    await pres.set_manual_override(PresenceState.AT_DESK)
    r1 = await engine.execute_hook(saved, "test.alert", {"msg": "hello"})
    assert r1["status"] == "SKIPPED_PRESENCE"
    assert len(notified) == 0

    # Switch to AWAY -> executes once, then second immediate fire skips on cooldown
    await pres.set_manual_override(PresenceState.AWAY)
    r2 = await engine.execute_hook(saved, "test.alert", {"msg": "hello"})
    assert r2["status"] == "COMPLETED"
    assert len(notified) == 1

    r3 = await engine.execute_hook(saved, "test.alert", {"msg": "hello again"})
    assert r3["status"] == "SKIPPED_COOLDOWN"
    assert len(notified) == 1

    engine.delete_hook("test-away-hook")


@settings(max_examples=25)
@given(
    actual=st.integers(min_value=-100, max_value=200),
    threshold=st.integers(min_value=-100, max_value=200),
)
def test_property_condition_evaluator_numeric_invariants(actual, threshold):
    assert evaluate_condition({"metric": {"gt": threshold}}, {"metric": actual}) == (actual > threshold)
    assert evaluate_condition({"metric": {"lte": threshold}}, {"metric": actual}) == (actual <= threshold)


def test_notification_router_presence_and_quiet_hours():
    pres = PresenceMonitor()
    nr = NotificationRouter(presence=pres, quiet_start_hour=23.5, quiet_end_hour=7.5)

    daytime = datetime(2026, 11, 21, 14, 0)
    nighttime = datetime(2026, 11, 21, 2, 0)

    # Daytime AT_DESK NORMAL -> HUD + Toast (no phone call)
    ch_desk = nr.resolve_channels(NotificationSeverity.NORMAL, PresenceState.AT_DESK, now=daytime)
    assert NotificationChannel.WINDOWS_TOAST in ch_desk
    assert NotificationChannel.PHONE_CALL not in ch_desk

    # Daytime AWAY CRITICAL -> includes PHONE_CALL + SMS + PUSH
    ch_away_crit = nr.resolve_channels(NotificationSeverity.CRITICAL, PresenceState.AWAY, now=daytime)
    assert NotificationChannel.PHONE_CALL in ch_away_crit
    assert NotificationChannel.SMS in ch_away_crit
    assert NotificationChannel.IOS_PUSH in ch_away_crit

    # Nighttime HIGH without bypass -> NO phone call immediately
    ch_night_high = nr.resolve_channels(NotificationSeverity.HIGH, PresenceState.AWAY, quiet_hours_bypass=False, now=nighttime)
    assert NotificationChannel.PHONE_CALL not in ch_night_high


def test_ingress_guard_blocks_private_routes_over_public_tunnel():
    # Local request to /api/v1/credentials/status succeeds
    local_res = client.get("/api/v1/credentials/status")
    assert local_res.status_code == 200

    # Forwarded tunnel request without Bearer token is blocked with 403
    tunnel_res = client.get(
        "/api/v1/credentials/status",
        headers={"CF-Connecting-IP": "1.2.3.4", "X-Forwarded-Host": "jarvis.example.com"},
    )
    assert tunnel_res.status_code == 403

    # Forwarded tunnel request to webhook route without valid HMAC is rejected with 401 (not 403)
    bad_hook = client.post(
        "/api/v1/hooks/webhook/hook-github-ci-fail",
        json={"workflow": "CI"},
        headers={"CF-Connecting-IP": "1.2.3.4", "X-Jarvis-Signature": "bad_sig"},
    )
    assert bad_hook.status_code == 401

    # Forwarded Twilio inbound/SMS request fails closed with 403 when TWILIO_AUTH_TOKEN is unset or invalid
    bad_tw = client.post(
        "/api/v1/voice/twilio/inbound",
        data={"From": "+15550001111"},
        headers={"CF-Connecting-IP": "1.2.3.4"},
    )
    assert bad_tw.status_code == 403

    bad_sms = client.post(
        "/api/v1/comms/twilio/sms",
        data={"From": "+15550001111", "Body": "APPROVE fake"},
        headers={"CF-Connecting-IP": "1.2.3.4"},
    )
    assert bad_sms.status_code == 403


@pytest.mark.asyncio
async def test_mcp_tool_hook_enforces_permission_gate():
    bus = EventBus()
    pres = PresenceMonitor(bus=bus)
    engine = HookEngine(bus=bus, presence=pres)
    rule = HookRule(
        id="test-mcp-tier2",
        name="Attempt Git Push Hook",
        trigger_type=HookTriggerType.EVENT,
        trigger_config={"topic": "test.push"},
        action_type=HookActionType.MCP_TOOL,
        action_config={"server": "mcp-devtools", "tool": "git_push", "arguments": {}},
        max_tier=PermissionTier.TIER_1_SOFT,
    )
    res = await engine.execute_hook(rule, "test.push", {}, bypass_guards=True)
    assert res["status"] == "PAUSED_AT_GATE"


def test_autonomy_endpoints_lifecycle():
    status = client.get("/api/v1/autonomy/status")
    assert status.status_code == 200
    sdata = status.json()
    assert sdata["hooks_total"] >= 8
    assert "token_budget" in sdata

    # Test manual hook creation + toggle + delete
    create_res = client.post(
        "/api/v1/hooks",
        json={
            "id": "hook-api-test",
            "name": "API Created Hook",
            "trigger_type": "EVENT",
            "trigger_config": {"topic": "custom.ping"},
            "action_type": "NOTIFY",
            "action_config": {"title": "Ping", "message_template": "Pong"},
            "severity": "INFO",
        },
    )
    assert create_res.status_code == 200

    trig = client.post("/api/v1/hooks/hook-api-test/trigger", json={"msg": "now"})
    assert trig.status_code == 200
    assert trig.json()["run"]["status"] == "COMPLETED"

    del_res = client.delete("/api/v1/hooks/hook-api-test")
    assert del_res.status_code == 200

"""
Tests for A2A Message Bus with Anti-Loop Guardrails & FastAPI Endpoints
"""
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

daemon_dir = Path(__file__).resolve().parent.parent
root_dir = daemon_dir.parent.parent
sys.path.insert(0, str(daemon_dir))
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))
sys.path.insert(0, str(root_dir / "packages" / "hydrogen-router"))
sys.path.insert(0, str(root_dir / "packages" / "voice-pipeline"))
sys.path.insert(0, str(root_dir / "packages" / "mcp-servers"))

from autonomy.event_bus import EventBus
from contracts.schemas import (
    A2AGuardrails,
    A2AMessageEnvelope,
    A2APayload,
    A2APerformative,
)
from database.db import LocalDatabase
from neon.a2a_bus import A2ABus


def test_a2a_bus_default_constructor_works():
    bus = A2ABus()
    assert bus is not None


@pytest.mark.asyncio
async def test_a2a_bus_delivers_and_persists(tmp_path):
    test_db = LocalDatabase(str(tmp_path / "a2a_deliv.db"))
    local_event_bus = EventBus()
    bus = A2ABus(database=test_db, bus=local_event_bus)

    received = []
    broadcasts = []
    bus_events = []

    async def handler(msg: A2AMessageEnvelope):
        received.append(msg.msg_id)

    async def capture_ws(event_type: str, payload: dict):
        broadcasts.append((event_type, payload))

    async def capture_event(ev):
        bus_events.append((ev.topic, ev.payload))

    bus.subscribe("claude-code", handler)
    bus.bind_broadcast(capture_ws)
    local_event_bus.subscribe("a2a.*", capture_event)

    env = A2AMessageEnvelope(
        thread_id="t_deliv_1",
        from_agent="homelab-qwen-35b",
        to_agent="claude-code",
        performative=A2APerformative.DELEGATE,
        payload=A2APayload(
            summary="Fix race condition",
            artifact_uris=["workspace://artifacts/t_deliv_1/slice.json"],
            expected_output="patch_diff",
        ),
    )
    res = await bus.publish(env)

    assert res["accepted"] is True
    assert env.msg_id in received

    persisted = await bus.list_messages(thread_id="t_deliv_1")
    assert len(persisted) == 1
    assert persisted[0]["msg_id"] == env.msg_id
    assert persisted[0]["accepted"] is True
    assert persisted[0]["intent_hash"] == env.payload.intent_hash

    assert any(et == "a2a.message" and p["msg_id"] == env.msg_id for et, p in broadcasts)
    assert any(topic == "a2a.message" and p["msg_id"] == env.msg_id for topic, p in bus_events)


@pytest.mark.asyncio
async def test_a2a_bus_rejects_hop_ceiling_and_cycles(tmp_path):
    test_db = LocalDatabase(str(tmp_path / "a2a_guardrails.db"))
    local_event_bus = EventBus()
    bus = A2ABus(database=test_db, bus=local_event_bus)

    delivered = []
    broadcasts = []

    async def handler(msg: A2AMessageEnvelope):
        delivered.append(msg.msg_id)

    async def capture_ws(event_type: str, payload: dict):
        broadcasts.append((event_type, payload))

    bus.subscribe("b", handler)
    bus.subscribe("claude-code", handler)
    bus.bind_broadcast(capture_ws)

    over_hop = A2AMessageEnvelope(
        thread_id="t_hop_1",
        from_agent="a",
        to_agent="b",
        performative=A2APerformative.CRITIQUE,
        payload=A2APayload(summary="Loop"),
        guardrails=A2AGuardrails(hop_count=5, max_hops=4, remaining_token_budget=1000),
    )
    res_hop = await bus.publish(over_hop)
    assert res_hop["accepted"] is False
    assert res_hop["reason"] == "MAX_HOPS_EXCEEDED"
    assert over_hop.msg_id not in delivered
    assert any(
        et == "a2a.escalation"
        and p["msg_id"] == over_hop.msg_id
        and p["reason"] == "MAX_HOPS_EXCEEDED"
        for et, p in broadcasts
    )

    # Rejected probe must NOT block a subsequent valid message with same tuple
    valid_after_probe = over_hop.model_copy(
        update={
            "msg_id": "a2a_valid_after_probe",
            "guardrails": A2AGuardrails(hop_count=1, max_hops=4, remaining_token_budget=1000),
        }
    )
    res_valid = await bus.publish(valid_after_probe)
    assert res_valid["accepted"] is True
    assert "a2a_valid_after_probe" in delivered

    first = A2AMessageEnvelope(
        thread_id="t_cycle_1",
        from_agent="homelab-qwen-35b",
        to_agent="claude-code",
        performative=A2APerformative.DELEGATE,
        payload=A2APayload(summary="Same intent", expected_output="patch_diff"),
    )
    dup = first.model_copy(
        update={"msg_id": "a2a_dup2", "guardrails": A2AGuardrails(hop_count=2, max_hops=4)}
    )
    assert (await bus.publish(first))["accepted"] is True
    res_cycle = await bus.publish(dup)
    assert res_cycle["accepted"] is False
    assert res_cycle["reason"] == "CYCLE_DETECTED"
    assert "a2a_dup2" not in delivered
    assert any(
        et == "a2a.escalation"
        and p["msg_id"] == "a2a_dup2"
        and p["reason"] == "CYCLE_DETECTED"
        for et, p in broadcasts
    )

    stored_cycle = test_db.list_a2a_messages(thread_id="t_cycle_1")
    assert len(stored_cycle) == 2
    assert stored_cycle[0]["accepted"] is True
    assert stored_cycle[1]["accepted"] is False
    assert stored_cycle[1]["rejection_reason"] == "CYCLE_DETECTED"


@pytest.mark.asyncio
async def test_a2a_bus_cycle_detection_persists_across_restart(tmp_path):
    db_path = str(tmp_path / "a2a_restart.db")
    db_before = LocalDatabase(db_path)
    bus_before = A2ABus(database=db_before, bus=EventBus())

    first = A2AMessageEnvelope(
        thread_id="t_restart_1",
        from_agent="homelab-qwen-35b",
        to_agent="claude-code",
        performative=A2APerformative.DELEGATE,
        payload=A2APayload(summary="Refactor auth", expected_output="patch_diff"),
    )
    assert (await bus_before.publish(first))["accepted"] is True

    # Simulate daemon restart: new LocalDatabase and new A2ABus with empty cache
    db_after = LocalDatabase(db_path)
    bus_after = A2ABus(database=db_after, bus=EventBus())

    dup_after_restart = first.model_copy(
        update={"msg_id": "a2a_after_restart", "guardrails": A2AGuardrails(hop_count=2, max_hops=4)}
    )
    res_dup = await bus_after.publish(dup_after_restart)
    assert res_dup["accepted"] is False
    assert res_dup["reason"] == "CYCLE_DETECTED"

    # Different target agent or different intent on same thread is still allowed
    different_target = first.model_copy(
        update={
            "msg_id": "a2a_diff_target",
            "to_agent": "agy",
            "guardrails": A2AGuardrails(hop_count=2, max_hops=4),
        }
    )
    assert (await bus_after.publish(different_target))["accepted"] is True


def test_a2a_http_endpoints(tmp_path, monkeypatch):
    import main as daemon_main

    test_db = LocalDatabase(str(tmp_path / "a2a_http.db"))
    temp_bus = A2ABus(database=test_db, bus=EventBus())
    monkeypatch.setattr(daemon_main, "a2a_bus", temp_bus)

    with TestClient(daemon_main.app) as client:
        send_ok = client.post(
            "/api/v1/a2a/send",
            json={
                "thread_id": "thread_http_a2a",
                "from_agent": "hud-operator",
                "to_agent": "claude-code",
                "performative": "DELEGATE",
                "payload": {
                    "summary": "Review PR #42",
                    "artifact_uris": ["workspace://artifacts/thread_http_a2a/diff.patch"],
                    "expected_output": "review_notes",
                },
            },
        )
        assert send_ok.status_code == 200
        ok_body = send_ok.json()
        assert ok_body["accepted"] is True
        assert ok_body["thread_id"] == "thread_http_a2a"

        # Cycle duplicate via HTTP
        send_dup = client.post(
            "/api/v1/a2a/send",
            json={
                "thread_id": "thread_http_a2a",
                "from_agent": "hud-operator",
                "to_agent": "claude-code",
                "performative": "DELEGATE",
                "payload": {
                    "summary": "Review PR #42",
                    "artifact_uris": [],
                    "expected_output": "review_notes",
                },
                "guardrails": {"hop_count": 2, "max_hops": 4, "remaining_token_budget": 9000},
            },
        )
        assert send_dup.status_code == 200
        dup_body = send_dup.json()
        assert dup_body["accepted"] is False
        assert dup_body["reason"] == "CYCLE_DETECTED"

        # Over-hop via HTTP
        send_hop = client.post(
            "/api/v1/a2a/send",
            json={
                "thread_id": "thread_http_a2a",
                "from_agent": "claude-code",
                "to_agent": "agy",
                "performative": "CRITIQUE",
                "payload": {"summary": "Too many hops"},
                "guardrails": {"hop_count": 5, "max_hops": 4, "remaining_token_budget": 1000},
            },
        )
        assert send_hop.status_code == 200
        hop_body = send_hop.json()
        assert hop_body["accepted"] is False
        assert hop_body["reason"] == "MAX_HOPS_EXCEEDED"

        all_msgs = client.get("/api/v1/a2a/messages")
        assert all_msgs.status_code == 200
        all_body = all_msgs.json()
        assert all_body["success"] is True
        assert len(all_body["messages"]) == 3

        thread_msgs = client.get("/api/v1/a2a/threads/thread_http_a2a")
        assert thread_msgs.status_code == 200
        thread_body = thread_msgs.json()
        assert thread_body["success"] is True
        assert thread_body["thread_id"] == "thread_http_a2a"
        assert len(thread_body["messages"]) == 3

        accepted_only = client.get(
            "/api/v1/a2a/threads/thread_http_a2a",
            params={"accepted_only": "true"},
        )
        assert accepted_only.status_code == 200
        assert len(accepted_only.json()["messages"]) == 1


@pytest.mark.asyncio
async def test_a2a_bus_concurrent_cycle_race_and_memory_only():
    import asyncio

    bus = A2ABus(database=None, bus=None)
    broadcasts = []

    async def capture_ws(event_type: str, payload: dict):
        broadcasts.append((event_type, payload))

    bus.bind_broadcast(capture_ws)

    env1 = A2AMessageEnvelope(
        msg_id="a2a_race_1",
        thread_id="t_race_1",
        from_agent="agy",
        to_agent="claude-code",
        performative=A2APerformative.DELEGATE,
        payload=A2APayload(summary="Concurrent intent", expected_output="diff"),
    )
    env2 = env1.model_copy(update={"msg_id": "a2a_race_2"})

    r1, r2 = await asyncio.gather(bus.publish(env1), bus.publish(env2))
    accepted_flags = sorted([r1["accepted"], r2["accepted"]])
    assert accepted_flags == [False, True]
    rejected = r1 if not r1["accepted"] else r2
    assert rejected["reason"] == "CYCLE_DETECTED"

    # Explicit ESCALATE performative emits both a2a.message and a2a.escalation
    esc_env = A2AMessageEnvelope(
        msg_id="a2a_esc_1",
        thread_id="t_race_1",
        from_agent="claude-code",
        to_agent="hud-operator",
        performative=A2APerformative.ESCALATE,
        payload=A2APayload(summary="Need manual schema decision"),
    )
    esc_res = await bus.publish(esc_env)
    assert esc_res["accepted"] is True
    assert any(et == "a2a.message" and p["msg_id"] == "a2a_esc_1" for et, p in broadcasts)
    assert any(et == "a2a.escalation" and p["msg_id"] == "a2a_esc_1" for et, p in broadcasts)

    mem_msgs = await bus.list_messages(thread_id="t_race_1", accepted_only=True)
    assert len(mem_msgs) == 2


def test_a2a_send_conflicting_msg_id_returns_409_and_preserves_accepted_row(tmp_path, monkeypatch):
    import main as daemon_main

    test_db = LocalDatabase(str(tmp_path / "a2a_conflict.db"))
    temp_bus = A2ABus(database=test_db, bus=EventBus())
    monkeypatch.setattr(daemon_main, "a2a_bus", temp_bus)

    with TestClient(daemon_main.app) as client:
        first_res = client.post(
            "/api/v1/a2a/send",
            json={
                "msg_id": "a2a_fixed_1",
                "thread_id": "thread_conflict_1",
                "from_agent": "hud-operator",
                "to_agent": "claude-code",
                "performative": "DELEGATE",
                "payload": {"summary": "Initial task", "expected_output": "diff"},
            },
        )
        assert first_res.status_code == 200
        assert first_res.json()["accepted"] is True

        # Rejected cycle retry reusing the same msg_id must NOT overwrite accepted=True -> False
        retry_res = client.post(
            "/api/v1/a2a/send",
            json={
                "msg_id": "a2a_fixed_1",
                "thread_id": "thread_conflict_1",
                "from_agent": "hud-operator",
                "to_agent": "claude-code",
                "performative": "DELEGATE",
                "payload": {"summary": "Initial task", "expected_output": "diff"},
                "guardrails": {"hop_count": 2, "max_hops": 4, "remaining_token_budget": 9000},
            },
        )
        assert retry_res.status_code == 200
        assert retry_res.json()["accepted"] is False
        assert retry_res.json()["reason"] == "CYCLE_DETECTED"

        stored = test_db.list_a2a_messages(thread_id="thread_conflict_1")
        assert len(stored) == 1
        assert stored[0]["msg_id"] == "a2a_fixed_1"
        assert stored[0]["accepted"] is True
        assert stored[0]["rejection_reason"] is None

        # Conflicting msg_id with a different thread_id or agent pair returns HTTP 409
        conflict_res = client.post(
            "/api/v1/a2a/send",
            json={
                "msg_id": "a2a_fixed_1",
                "thread_id": "thread_conflict_other",
                "from_agent": "hud-operator",
                "to_agent": "agy",
                "performative": "DELEGATE",
                "payload": {"summary": "Conflicting envelope"},
            },
        )
        assert conflict_res.status_code == 409


@pytest.mark.asyncio
async def test_a2a_bus_releases_thread_lock_before_reject_broadcast(tmp_path):
    import asyncio

    test_db = LocalDatabase(str(tmp_path / "a2a_lock_release.db"))
    bus = A2ABus(database=test_db, bus=EventBus())

    esc_started = asyncio.Event()
    release_esc = asyncio.Event()
    lock_held_during_reject = None

    async def slow_ws(event_type: str, payload: dict):
        nonlocal lock_held_during_reject
        if event_type == "a2a.escalation":
            lock_held_during_reject = bus._get_thread_lock("t_lock_1").locked()
            esc_started.set()
            await release_esc.wait()

    bus.bind_broadcast(slow_ws)

    first = A2AMessageEnvelope(
        msg_id="a2a_lock_first",
        thread_id="t_lock_1",
        from_agent="a",
        to_agent="b",
        performative=A2APerformative.DELEGATE,
        payload=A2APayload(summary="Same intent"),
    )
    assert (await bus.publish(first))["accepted"] is True

    dup = first.model_copy(update={"msg_id": "a2a_lock_dup"})
    reject_task = asyncio.create_task(bus.publish(dup))
    await asyncio.wait_for(esc_started.wait(), timeout=2.0)

    assert lock_held_during_reject is False

    # A different message on the same thread must complete while _reject broadcast is stalled
    other = A2AMessageEnvelope(
        msg_id="a2a_lock_other",
        thread_id="t_lock_1",
        from_agent="a",
        to_agent="c",
        performative=A2APerformative.DELEGATE,
        payload=A2APayload(summary="Non-cyclic message"),
    )
    other_res = await asyncio.wait_for(bus.publish(other), timeout=2.0)
    assert other_res["accepted"] is True

    release_esc.set()
    reject_res = await reject_task
    assert reject_res["accepted"] is False
    assert reject_res["reason"] == "CYCLE_DETECTED"



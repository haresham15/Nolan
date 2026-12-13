"""
Tests for A2A, Blackboard, Computer Use, and Thread Snapshot Contracts & SQLite Persistence
"""
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

daemon_dir = Path(__file__).resolve().parent.parent
root_dir = daemon_dir.parent.parent
sys.path.insert(0, str(daemon_dir))
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))

from contracts.schemas import (
    A2AMessageEnvelope,
    A2APerformative,
    A2APayload,
    A2AGuardrails,
    AgentCapabilityManifest,
    ComputerUseTier,
    ComputerUseAction,
    ThreadSnapshotRecord,
)
from database.db import LocalDatabase


def test_a2a_envelope_defaults_and_validation():
    env = A2AMessageEnvelope(
        thread_id="job_4410",
        from_agent="homelab-qwen-35b",
        to_agent="claude-code-dev",
        performative=A2APerformative.ARTIFACT_HANDOFF,
        payload=A2APayload(
            summary="AST slice extracted",
            artifact_uris=["workspace://artifacts/job_4410/ast_slice.json"],
            expected_output="patch_diff",
        ),
    )
    assert env.msg_id.startswith("a2a_")
    assert env.guardrails.max_hops == 4
    assert env.guardrails.hop_count == 1
    assert len(env.payload.intent_hash) == 16


def test_a2a_payload_intent_hash_is_deterministic_and_overridable():
    p1 = A2APayload(summary="Fix race condition", expected_output="patch_diff")
    p2 = A2APayload(summary="Fix race condition", expected_output="patch_diff")
    p3 = A2APayload(summary="Different summary", expected_output="patch_diff")
    p_none = A2APayload(summary="Fix race condition", expected_output="patch_diff", intent_hash=None)
    p_custom = A2APayload(
        summary="Fix race condition",
        expected_output="patch_diff",
        intent_hash="custom_hash_1234",
    )

    assert p1.intent_hash == p2.intent_hash == p_none.intent_hash
    assert len(p1.intent_hash) == 16
    assert p1.intent_hash != p3.intent_hash
    assert p_custom.intent_hash == "custom_hash_1234"


def test_capability_computer_use_and_snapshot_models():
    manifest = AgentCapabilityManifest(
        agent_id="homelab-qwen-35b",
        display_name="Home Lab Qwen 35B",
        skills=["ast_coding", "local_inference"],
        cost_tier="LOCAL_FREE",
        avg_latency_ms=42.5,
        online_status=True,
    )
    assert manifest.agent_id == "homelab-qwen-35b"
    assert manifest.online_status is True

    action = ComputerUseAction(
        action_type="click",
        target_label="Save",
        window_title="VS Code",
        tier=ComputerUseTier.TIER_0_SAFE,
    )
    assert action.action_id.startswith("cu_")
    assert action.hard_blocked is False
    assert action.tier == ComputerUseTier.TIER_0_SAFE

    snap = ThreadSnapshotRecord(
        thread_id="thread_99",
        repo_path="C:/repo",
        snapshot={"files": [{"path": "app.py", "existed": True, "content": "v1"}]},
    )
    assert snap.id.startswith("snap_")
    assert snap.reverted is False


def test_local_database_a2a_blackboard_and_snapshot_crud(tmp_path):
    test_db = LocalDatabase(db_path=str(tmp_path / "test_a2a.db"))

    # 1. A2A message round-trip
    env = A2AMessageEnvelope(
        thread_id="thread_crud_1",
        from_agent="homelab-qwen-35b",
        to_agent="claude-code",
        performative=A2APerformative.DELEGATE,
        payload=A2APayload(
            summary="Extract handler",
            artifact_uris=["workspace://artifacts/thread_crud_1/slice.json"],
            expected_output="patch_diff",
        ),
        guardrails=A2AGuardrails(hop_count=1, max_hops=4, remaining_token_budget=8000),
    )
    saved_id = test_db.save_a2a_message(env)
    assert saved_id == env.msg_id

    msgs = test_db.list_a2a_messages(thread_id="thread_crud_1")
    assert len(msgs) == 1
    assert msgs[0]["msg_id"] == env.msg_id
    assert msgs[0]["performative"] == "DELEGATE"
    assert msgs[0]["intent_hash"] == env.payload.intent_hash
    assert msgs[0]["payload"]["summary"] == "Extract handler"
    assert msgs[0]["guardrails"]["remaining_token_budget"] == 8000
    assert msgs[0]["accepted"] is True

    # 2. Blackboard artifact round-trip
    uri = "workspace://artifacts/thread_crud_1/slice.json"
    saved_uri = test_db.save_blackboard_artifact(
        uri=uri,
        thread_id="thread_crud_1",
        artifact_type="ast_slice",
        file_path=str(tmp_path / "slice.json"),
        metadata={"symbols": ["handle_msg"]},
    )
    assert saved_uri == uri

    artifacts = test_db.list_blackboard_artifacts(thread_id="thread_crud_1")
    assert len(artifacts) == 1
    assert artifacts[0]["uri"] == uri
    assert artifacts[0]["artifact_type"] == "ast_slice"
    assert artifacts[0]["metadata"]["symbols"] == ["handle_msg"]

    # 3. Thread snapshot & revert round-trip
    snap_id = test_db.save_thread_snapshot(
        thread_id="thread_crud_1",
        repo_path=str(tmp_path),
        snapshot={"files": [{"path": "app.py", "existed": True, "content": "v1"}]},
    )
    snaps = test_db.get_thread_snapshots("thread_crud_1")
    assert len(snaps) == 1
    assert snaps[0]["id"] == snap_id
    assert snaps[0]["reverted"] is False
    assert snaps[0]["snapshot"]["files"][0]["content"] == "v1"

    assert test_db.mark_thread_reverted("thread_crud_1") is True
    reverted_snaps = test_db.get_thread_snapshots("thread_crud_1")
    assert reverted_snaps[0]["reverted"] is True
    assert test_db.get_thread_snapshots("thread_crud_1", include_reverted=False) == []


def test_a2a_guardrails_max_hops_ceiling_enforced():
    with pytest.raises(ValidationError):
        A2AGuardrails(max_hops=5)

    # Over-hop hop_count > max_hops must still construct so bus can log accepted=False
    over_hop = A2AGuardrails(hop_count=5, max_hops=4)
    assert over_hop.hop_count == 5
    assert over_hop.max_hops == 4


def test_save_a2a_message_dict_fallback_intent_hash_and_conflict_guard(tmp_path):
    test_db = LocalDatabase(db_path=str(tmp_path / "test_dict_a2a.db"))
    expected_hash = A2APayload(summary="Slice AST", expected_output="patch_diff").intent_hash

    saved_id = test_db.save_a2a_message(
        {
            "msg_id": "a2a_dict_01",
            "thread_id": "thread_dict_1",
            "from_agent": "homelab-qwen-35b",
            "to_agent": "claude-code",
            "performative": "DELEGATE",
            "payload": {"summary": "Slice AST", "expected_output": "patch_diff"},
        }
    )
    assert saved_id == "a2a_dict_01"

    msgs = test_db.list_a2a_messages(thread_id="thread_dict_1")
    assert len(msgs) == 1
    assert msgs[0]["intent_hash"] == expected_hash
    assert msgs[0]["payload"]["intent_hash"] == expected_hash

    # Idempotent upsert with identical routing tuple succeeds
    test_db.save_a2a_message(
        {
            "msg_id": "a2a_dict_01",
            "thread_id": "thread_dict_1",
            "from_agent": "homelab-qwen-35b",
            "to_agent": "claude-code",
            "performative": "DELEGATE",
            "payload": {"summary": "Slice AST", "expected_output": "patch_diff"},
        },
        accepted=False,
        rejection_reason="CYCLE_DETECTED",
    )
    updated = test_db.list_a2a_messages(thread_id="thread_dict_1")
    assert len(updated) == 1
    assert updated[0]["accepted"] is False
    assert updated[0]["rejection_reason"] == "CYCLE_DETECTED"

    # Conflicting msg_id with different thread/agents raises ValueError
    with pytest.raises(ValueError, match="Conflicting msg_id"):
        test_db.save_a2a_message(
            {
                "msg_id": "a2a_dict_01",
                "thread_id": "thread_other",
                "from_agent": "homelab-qwen-35b",
                "to_agent": "claude-code",
                "performative": "DELEGATE",
                "payload": {"summary": "Different", "expected_output": "patch_diff"},
            }
        )

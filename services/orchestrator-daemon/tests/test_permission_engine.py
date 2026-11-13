"""
Tests for Four-Tier Permission Engine & Authorization Gates
"""
import sys
from pathlib import Path

daemon_dir = Path(__file__).resolve().parent.parent
root_dir = daemon_dir.parent.parent
sys.path.insert(0, str(daemon_dir))
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))

from security.permission_engine import PermissionEngine
from contracts.schemas import (
    PermissionTier,
    PermissionResolution,
    PermissionResolveRequest,
)


def test_permission_tier_classification():
    engine = PermissionEngine()
    # Tier 0 Safe
    assert engine.classify_action("mcp-smart-home", "set_lighting", {}) == PermissionTier.TIER_0_SAFE
    assert engine.classify_action("mcp-workspace", "read_file", {}) == PermissionTier.TIER_0_SAFE

    # Tier 1 Soft
    assert engine.classify_action("mcp-antigravity", "stage_file", {}) == PermissionTier.TIER_1_SOFT

    # Tier 2 Amber Gate
    assert engine.classify_action("mcp-workspace", "send_email", {}) == PermissionTier.TIER_2_AMBER
    assert engine.classify_action("mcp-devtools", "git_push", {}) == PermissionTier.TIER_2_AMBER

    # Tier 3 Critical / Destructive
    assert engine.classify_action("mcp-devtools", "delete_database", {}) == PermissionTier.TIER_3_CRITICAL
    assert engine.classify_action("mcp-devtools", "exec", {"cmd": "rm -rf /"}) == PermissionTier.TIER_3_CRITICAL


def test_permission_gate_lifecycle():
    engine = PermissionEngine()
    gate = engine.create_gate(
        dag_id="dag_test_101",
        tier=PermissionTier.TIER_2_AMBER,
        mcp_server="mcp-devtools",
        tool_name="git_push",
        payload={"branch": "main"},
        explanation="Pushing directly to origin main.",
    )
    assert gate.gate_id in engine.pending_gates

    # Approve the gate
    resolve_req = PermissionResolveRequest(
        gate_id=gate.gate_id,
        resolution=PermissionResolution.APPROVED,
        resolved_by="VOICE",
    )
    res = engine.resolve_gate(resolve_req)
    assert res["success"] is True
    assert gate.gate_id not in engine.pending_gates


def test_tier_3_passkey_enforcement():
    engine = PermissionEngine()
    gate = engine.create_gate(
        dag_id="dag_test_critical",
        tier=PermissionTier.TIER_3_CRITICAL,
        mcp_server="mcp-devtools",
        tool_name="destroy_infrastructure",
        payload={},
    )

    # Attempt approve with wrong passkey
    bad_req = PermissionResolveRequest(
        gate_id=gate.gate_id,
        resolution=PermissionResolution.APPROVED,
        resolved_by="UI_CLICK",
        passkey="WRONG_KEY",
    )
    res = engine.resolve_gate(bad_req)
    assert res["success"] is False
    assert "Invalid passkey" in res["error"]

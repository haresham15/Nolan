"""
Tests for Computer Use 4-Tier Permission Classification, Tier-3 Hard Blocks,
Gate Refusal, and Emergency Abort Signal Integration.
"""
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

daemon_dir = Path(__file__).resolve().parent.parent
root_dir = daemon_dir.parent.parent
sys.path.insert(0, str(daemon_dir))
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))
sys.path.insert(0, str(root_dir / "packages" / "hydrogen-router"))
sys.path.insert(0, str(root_dir / "packages" / "voice-pipeline"))
sys.path.insert(0, str(root_dir / "packages" / "mcp-servers"))

import pytest
from contracts.schemas import (
    PermissionGateRequest,
    PermissionResolution,
    PermissionResolveRequest,
    PermissionTier,
)
from main import app
from security import permission_engine
from security.permission_engine import PermissionEngine


def test_computer_use_tier_mapping_tiers_0_to_2():
    eng = PermissionEngine()

    # Tier 0: read / screenshot / focus inspect
    for action in ("screenshot", "uia_read", "focus_inspect"):
        res = eng.classify_computer_action(action, "Save", "VS Code")
        assert res["tier"] == PermissionTier.TIER_0_SAFE
        assert res["hard_blocked"] is False
        assert res["reason"]

    # Tier 1: local draft typing / scroll / glazewm / non-amber clicks
    for action, label, win in [
        ("type_draft", "Editor Body", "Notes"),
        ("type_draft", "Compose Body", "Outlook"),
        ("scroll", "Body", "Docs"),
        ("glazewm_switch", "Workspace 2", "GlazeWM"),
        ("click", "Save", "Notepad"),
    ]:
        res = eng.classify_computer_action(action, label, win)
        assert res["tier"] == PermissionTier.TIER_1_SOFT
        assert res["hard_blocked"] is False

    # Drafting text containing "send" locally stays Tier 1
    draft_res = eng.classify_computer_action(
        "type_draft", "Body", "Notes", payload={"text": "send the notes tomorrow"}
    )
    assert draft_res["tier"] == PermissionTier.TIER_1_SOFT
    assert draft_res["hard_blocked"] is False

    # Tier 2: Send / Submit / Publish / Purchase / UAC -> Amber Gate (NOT hard blocked)
    for action, label, win in [
        ("click", "Publish Post", "Dia"),
        ("click", "Confirm Purchase", "Stripe"),
        ("click", "Buy Now", "Order Summary"),
        ("click", "Send Email", "Outlook"),
        ("submit", "Order Form", "Chrome"),
        ("click", "Yes", "User Account Control (UAC)"),
    ]:
        res = eng.classify_computer_action(action, label, win)
        assert res["tier"] == PermissionTier.TIER_2_AMBER, f"Failed for {(action, label, win)}: {res}"
        assert res["hard_blocked"] is False


def test_computer_use_tier_3_password_managers_hard_blocked():
    eng = PermissionEngine()

    cases = [
        ("uia_read", "Copy Password", "1Password - Vault", None),
        ("screenshot", "", "Bitwarden Browser Extension", None),
        ("type_draft", "master", "KeePassXC Database", None),
        ("focus_inspect", "Account", "Windows Credential Manager", None),
        ("click", "Autofill", "Dashlane", None),
        ("click", "Reveal", "Notes", {"app": "LastPass Vault"}),
    ]
    for action, label, win, payload in cases:
        res = eng.classify_computer_action(action, label, win, payload=payload)
        assert res["tier"] == PermissionTier.TIER_3_CRITICAL, f"Expected Tier 3 for {(action, label, win, payload)}"
        assert res["hard_blocked"] is True
        assert res["reason"]


def test_computer_use_tier_3_banking_and_brokerage_hard_blocked():
    eng = PermissionEngine()

    cases = [
        ("click", "Place Order", "Robinhood Brokerage", None),
        ("click", "Execute Trade", "Fidelity Active Trader", None),
        ("click", "Confirm", "Charles Schwab", None),
        ("click", "Submit", "ETrade", None),
        ("click", "Send", "Chase Online Banking", None),
        ("click", "Confirm", "Bank of America", None),
        ("submit", "Wire Transfer", "Treasury Portal", None),
        ("click", "Transfer Funds", "Checking Account", None),
        ("click", "Buy 100 AAPL", "Stock Trading Terminal", None),
        ("click", "Sell Shares", "Vanguard Brokerage", None),
        ("uia_read", "Submit", "Desktop", {"action": "buy", "context": "brokerage order"}),
    ]
    for action, label, win, payload in cases:
        res = eng.classify_computer_action(action, label, win, payload=payload)
        assert res["tier"] == PermissionTier.TIER_3_CRITICAL, f"Expected Tier 3 for {(action, label, win, payload)}"
        assert res["hard_blocked"] is True
        assert res["reason"]


def test_computer_use_tier_3_registry_and_system32_hard_blocked():
    eng = PermissionEngine()

    cases = [
        ("cli", "Remove-Item C:\\Windows\\System32\\drivers", "PowerShell", None),
        ("cli", "del /f /q c:/windows/system32/ntoskrnl.exe", "cmd.exe", None),
        ("cli", "rmdir /s /q C:\\Windows\\System32", "Terminal", None),
        ("click", "Delete Key", "Registry Editor - HKLM\\SOFTWARE\\Test", None),
        ("cli", "reg add HKLM\\Software\\Policies /v Test /d 1", "PowerShell", None),
        ("type_draft", "evil_value", "regedit", None),
        ("click", "Delete Key", "Registry Editor", None),
        ("click", "Modify DWORD", "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run", None),
        ("submit", "Run", "Terminal", {"cmd": "erase C:\\Windows\\System32\\config"}),
    ]
    for action, label, win, payload in cases:
        res = eng.classify_computer_action(action, label, win, payload=payload)
        assert res["tier"] == PermissionTier.TIER_3_CRITICAL, f"Expected Tier 3 for {(action, label, win, payload)}"
        assert res["hard_blocked"] is True
        assert res["reason"]


def test_tier_3_hard_blocked_gate_cannot_be_queued_or_approved():
    eng = PermissionEngine()

    # 1. create_gate refuses explicit hard_blocked=True
    with pytest.raises(ValueError):
        eng.create_gate(
            dag_id="dag-cu-1",
            tier=PermissionTier.TIER_3_CRITICAL,
            mcp_server="computer_use",
            tool_name="click",
            payload={"target_label": "Place Order", "window_title": "Robinhood"},
            hard_blocked=True,
        )
    assert len(eng.pending_gates) == 0

    # 2. create_gate refuses computer_use Tier-3 gate even without explicit flag
    with pytest.raises(ValueError):
        eng.create_gate(
            dag_id="dag-cu-2",
            tier=PermissionTier.TIER_3_CRITICAL,
            mcp_server="computer_use",
            tool_name="uia_read",
            payload={"window_title": "1Password"},
        )
    assert len(eng.pending_gates) == 0
    # 2b. create_gate refuses computer_use Tier-3 payload even if caller passes tier=TIER_2_AMBER
    for cu_tool, cu_payload in [
        ("uia_read", {"target_label": "Copy Password", "window_title": "1Password - Vault"}),
        ("click", {"target_label": "Place Order", "window_title": "Robinhood"}),
        ("cli", {"target_label": "Remove-Item C:\\Windows\\System32\\drivers", "window_title": "PowerShell"}),
    ]:
        with pytest.raises(ValueError):
            eng.create_gate(
                dag_id="dag-cu-downgraded-tier",
                tier=PermissionTier.TIER_2_AMBER,
                mcp_server="computer_use",
                tool_name=cu_tool,
                payload=cu_payload,
            )
    assert len(eng.pending_gates) == 0

    # 3. resolve_gate refuses to approve a hard-blocked gate even if manually inserted
    injected_gate = PermissionGateRequest(
        gate_id="gate-hard-blocked-1",
        dag_id="dag-cu-3",
        tier=PermissionTier.TIER_3_CRITICAL,
        mcp_server="computer_use",
        tool_name="click",
        payload_preview={"window_title": "1Password", "hard_blocked": True},
        explanation="Hard-blocked action",
    )
    eng.pending_gates[injected_gate.gate_id] = injected_gate

    res = eng.resolve_gate(
        PermissionResolveRequest(
            gate_id=injected_gate.gate_id,
            resolution=PermissionResolution.APPROVED,
            resolved_by="UI_CLICK",
            passkey="JARVIS_SECURE_2026",
        )
    )
    assert res["success"] is False
    assert res.get("hard_blocked") is True

    # 4. Non-hard-blocked legacy Tier-3 gates still work with master passkey via UI_CLICK
    legacy_gate = eng.create_gate(
        dag_id="dag-legacy-t3",
        tier=PermissionTier.TIER_3_CRITICAL,
        mcp_server="mcp-devtools",
        tool_name="destroy_infrastructure",
        payload={},
    )
    ok_res = eng.resolve_gate(
        PermissionResolveRequest(
            gate_id=legacy_gate.gate_id,
            resolution=PermissionResolution.APPROVED,
            resolved_by="UI_CLICK",
            passkey="JARVIS_SECURE_2026",
        )
    )
    assert ok_res["success"] is True


def test_permission_engine_abort_hooks_and_api_endpoint_order():
    eng = PermissionEngine()
    hook_calls = []

    def good_hook():
        hook_calls.append("fired")

    def failing_hook():
        raise RuntimeError("boom")

    eng.register_abort_hook(failing_hook)
    eng.register_abort_hook(good_hook)
    assert eng.is_aborted() is False

    eng.trigger_abort()
    assert eng.is_aborted() is True
    assert hook_calls == ["fired"]

    eng.reset_abort()
    assert eng.is_aborted() is False

    # Verify POST /api/v1/abort triggers permission_engine.trigger_abort() BEFORE dag_executor.abort_all()
    api_hook_calls = []
    aborted_before_dag = []

    def api_hook():
        api_hook_calls.append("api_hook")

    permission_engine.reset_abort()
    permission_engine.register_abort_hook(api_hook)

    async def fake_abort_all():
        aborted_before_dag.append(permission_engine.is_aborted())
        return {"cancelled_dags": 0, "cancelled_tasks": 0}

    try:
        with patch("main.dag_executor.abort_all", new=AsyncMock(side_effect=fake_abort_all)):
            with TestClient(app) as client:
                res = client.post("/api/v1/abort")
                assert res.status_code == 200
                data = res.json()
                assert data["success"] is True
                assert data["status"] == "ABORTED"
                assert aborted_before_dag == [True]
                assert api_hook_calls == ["api_hook"]
    finally:
        permission_engine.reset_abort()
        if hasattr(permission_engine, "_abort_hooks") and api_hook in permission_engine._abort_hooks:
            permission_engine._abort_hooks.remove(api_hook)

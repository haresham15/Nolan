"""
TDD Suite for Task 11: Hybrid 3-Tier Windows 11 Computer Access Engine.
Tests Layer 2 scripting bridges, Layer 1 UIA priority, Layer 3 Set-of-Marks + SendInput,
4-tier permission classification/gating/hard-blocks, and mid-execution kill-switch abort.
"""
import base64
import io
import sys
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient
from PIL import Image

daemon_dir = Path(__file__).resolve().parent.parent
root_dir = daemon_dir.parent.parent
sys.path.insert(0, str(daemon_dir))
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))
sys.path.insert(0, str(root_dir / "packages" / "hydrogen-router"))
sys.path.insert(0, str(root_dir / "packages" / "voice-pipeline"))
sys.path.insert(0, str(root_dir / "packages" / "mcp-servers"))

from contracts.schemas import ComputerUseAction, PermissionTier
from integrations.computer_use import (
    ComputerActionRequest,
    HybridComputerUseEngine,
    WindowsUiaBackend,
)
from security.permission_engine import PermissionEngine


@pytest.mark.asyncio
async def test_prefers_uia_over_vision_and_respects_abort():
    calls = []

    class FakeBackend:
        def uia_find_and_invoke(self, target, window, action):
            calls.append("uia")
            return {"ok": True, "layer": "UIA", "latency_ms": 12.0}

        def send_input(self, x, y, action):
            calls.append("vision")
            return {"ok": True}

    perm = PermissionEngine()
    engine = HybridComputerUseEngine(backend=FakeBackend(), permission_eng=perm)
    res = await engine.execute(
        ComputerActionRequest(action="click", target_label="Save", window_title="Notepad")
    )
    assert res["ok"] is True
    assert res["layer"] == "UIA"
    assert calls == ["uia"]

    # Kill switch prevents input injection
    engine.abort()
    aborted = await engine.execute(
        ComputerActionRequest(
            action="click",
            target_label="CanvasNode",
            window_title="Resolve",
            coordinates={"x": 120, "y": 240},
        )
    )
    assert aborted["ok"] is False
    assert aborted["aborted"] is True
    assert "vision" not in calls


def test_set_of_marks_grid_overlay_generates_png_and_marks():
    engine = HybridComputerUseEngine(permission_eng=PermissionEngine())
    som = engine.build_set_of_marks_grid(width=400, height=300, cols=4, rows=3)
    assert len(som["marks"]) == 12
    assert som["marks"][0]["id"] == 1
    assert som["marks"][0]["bbox"] == [0, 0, 100, 100]
    assert som["marks"][0]["x"] == 50
    assert som["marks"][0]["y"] == 50
    assert som["marks"][-1]["id"] == 12
    assert som["image_b64"]

    raw = base64.b64decode(som["image_b64"])
    img = Image.open(io.BytesIO(raw))
    assert img.format == "PNG"
    assert img.size == (400, 300)


@pytest.mark.asyncio
async def test_layer2_scripting_bridge_dispatches_before_uia_and_vision():
    calls = []

    class FakeBackend:
        def uia_find_and_invoke(self, target, window, action):
            calls.append("uia")
            return {"ok": True}

        def send_input(self, x, y, action):
            calls.append("vision")
            return {"ok": True}

    class FakeGlazeWm:
        def tile_deep_engineering_split(self):
            calls.append("glazewm")
            return {"success": True, "layout": "65_35_HORIZONTAL_SPLIT"}

    class FakeGitEngine:
        def get_diff(self, staged_only=False):
            calls.append("git")
            return {"success": True, "has_diff": False, "diff_text": ""}

    class FakeDiaBridge:
        rpc = AsyncMock(return_value={"ok": True, "clicked": "btn-1"})

    def fake_resolve(req):
        calls.append("resolve")
        return {"ok": True, "handled": True, "timeline": "Main_Edit"}

    def fake_ps(cmd):
        calls.append(("ps", cmd))
        return {"ok": True, "handled": True, "stdout": "pwsh-ok"}

    perm = PermissionEngine()
    engine = HybridComputerUseEngine(
        backend=FakeBackend(),
        permission_eng=perm,
        glazewm_bridge=FakeGlazeWm(),
        git_bridge=FakeGitEngine(),
        dia_hub=FakeDiaBridge(),
        resolve_runner=fake_resolve,
        powershell_runner=fake_ps,
    )

    # GlazeWM bridge
    r_glaze = await engine.execute_action(
        ComputerUseAction(action_type="glazewm_switch", app_bridge="glazewm", target_label="Split")
    )
    assert r_glaze["ok"] is True
    assert r_glaze["layer"] == "SCRIPTING_BRIDGE"
    assert r_glaze["bridge"] == "glazewm"

    # Git bridge (Tier 0 read)
    r_git = await engine.execute(
        ComputerActionRequest(action="uia_read", app_bridge="git_engine", payload={"op": "diff"})
    )
    assert r_git["ok"] is True
    assert r_git["layer"] == "SCRIPTING_BRIDGE"
    assert r_git["bridge"] == "git_engine"

    # Dia DOM RPC bridge
    r_dia = await engine.execute(
        ComputerActionRequest(
            action="click",
            app_bridge="dia_bridge",
            target_label="Open Tab",
            payload={"nolan_id": "btn-1"},
        )
    )
    assert r_dia["ok"] is True
    assert r_dia["layer"] == "SCRIPTING_BRIDGE"
    assert r_dia["bridge"] == "dia_bridge"
    FakeDiaBridge.rpc.assert_awaited_once()

    # DaVinci Resolve hook
    r_res = await engine.execute(
        ComputerActionRequest(action="click", app_bridge="resolve", target_label="RenderQueue")
    )
    assert r_res["ok"] is True
    assert r_res["layer"] == "SCRIPTING_BRIDGE"
    assert r_res["bridge"] == "resolve"

    # Safe PowerShell hook
    r_ps = await engine.execute(
        ComputerActionRequest(
            action="uia_read",
            app_bridge="powershell",
            payload={"command": "Get-Process"},
        )
    )
    assert r_ps["ok"] is True
    assert r_ps["layer"] == "SCRIPTING_BRIDGE"
    assert r_ps["bridge"] == "powershell"

    assert "uia" not in calls
    assert "vision" not in calls


@pytest.mark.asyncio
async def test_layer3_vision_som_fallback_and_send_input_with_mark_id():
    calls = []

    class FakeBackend:
        def uia_find_and_invoke(self, target, window, action):
            calls.append("uia_miss")
            return {"ok": False, "handled": False, "reason": "Element not in UIA tree"}

        def send_input(self, x, y, action):
            calls.append(("send_input", x, y, action))
            return {"ok": True, "injected": True}

    class FakeCapture:
        def capture_active_window(self):
            img = Image.new("RGB", (400, 300), color=(20, 20, 30))
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            return {
                "success": True,
                "image_b64": base64.b64encode(buf.getvalue()).decode("ascii"),
            }

    perm = PermissionEngine()
    engine = HybridComputerUseEngine(
        backend=FakeBackend(),
        permission_eng=perm,
        capture_bridge=FakeCapture(),
    )

    res = await engine.execute(
        ComputerActionRequest(
            action="click",
            target_label="CanvasNode",
            window_title="DaVinci Resolve",
            mark_id=1,
        )
    )
    assert res["ok"] is True
    assert res["layer"] == "VISION_SOM"
    assert calls[0] == "uia_miss"
    assert calls[1] == ("send_input", 50, 50, "click")
    assert res["som_marks_count"] == 12


@pytest.mark.asyncio
async def test_tier3_hard_blocked_actions_refused_immediately():
    calls = []

    class FakeBackend:
        def uia_find_and_invoke(self, target, window, action):
            calls.append("uia")
            return {"ok": True}

        def send_input(self, x, y, action):
            calls.append("send_input")
            return {"ok": True}

    perm = PermissionEngine()
    engine = HybridComputerUseEngine(backend=FakeBackend(), permission_eng=perm)

    for req in [
        ComputerActionRequest(action="uia_read", target_label="Copy Password", window_title="1Password - Vault"),
        ComputerActionRequest(action="click", target_label="Place Order", window_title="Robinhood Brokerage"),
        ComputerActionRequest(action="click", target_label="Delete Key", window_title="Registry Editor - HKLM\\Software"),
    ]:
        res = await engine.execute(req)
        assert res["ok"] is False
        assert res["hard_blocked"] is True
        assert res["tier"] == int(PermissionTier.TIER_3_CRITICAL)

    assert calls == []
    assert len(perm.pending_gates) == 0


@pytest.mark.asyncio
async def test_tier2_amber_actions_create_pending_gate_and_do_not_execute():
    calls = []

    class FakeBackend:
        def uia_find_and_invoke(self, target, window, action):
            calls.append("uia")
            return {"ok": True}

        def send_input(self, x, y, action):
            calls.append("send_input")
            return {"ok": True}

    perm = PermissionEngine()
    engine = HybridComputerUseEngine(backend=FakeBackend(), permission_eng=perm)

    res = await engine.execute(
        ComputerActionRequest(
            action="click",
            target_label="Send Email",
            window_title="Outlook",
            dag_id="dag-email-1",
        )
    )
    assert res["ok"] is False
    assert res["status"] == "WAITING_APPROVAL"
    assert res["tier"] == int(PermissionTier.TIER_2_AMBER)
    assert res["gate_id"] in perm.pending_gates
    assert calls == []


@pytest.mark.asyncio
async def test_mid_execution_abort_halts_before_send_input():
    calls = []
    perm = PermissionEngine()
    engine_holder = {}

    class MidAbortBackend:
        def uia_find_and_invoke(self, target, window, action):
            calls.append("uia_miss")
            # Simulate kill switch firing right after UIA misses, during vision prep
            return {"ok": False, "handled": False}

        def send_input(self, x, y, action):
            calls.append("send_input")
            return {"ok": True}

    class AbortingCapture:
        def capture_active_window(self):
            calls.append("capture")
            # Trigger global abort via permission_engine mid-loop before SendInput!
            perm.trigger_abort()
            img = Image.new("RGB", (400, 300), color=(0, 0, 0))
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            return {
                "success": True,
                "image_b64": base64.b64encode(buf.getvalue()).decode("ascii"),
            }

    engine = HybridComputerUseEngine(
        backend=MidAbortBackend(),
        permission_eng=perm,
        capture_bridge=AbortingCapture(),
    )
    engine_holder["engine"] = engine

    res = await engine.execute(
        ComputerActionRequest(
            action="click",
            target_label="ColorWheel",
            window_title="Resolve",
            coordinates={"x": 200, "y": 150},
        )
    )
    assert res["ok"] is False
    assert res["aborted"] is True
    assert "send_input" not in calls
    assert calls == ["uia_miss", "capture"]

    # Also test abort triggered inside UIA step directly halts before Layer 3 capture
    perm.reset_abort()
    engine.reset_abort()
    calls.clear()

    class UiaAbortBackend:
        def uia_find_and_invoke(self, target, window, action):
            calls.append("uia_abort")
            engine_holder["engine"].abort()
            return {"ok": False, "handled": False}

        def send_input(self, x, y, action):
            calls.append("send_input")
            return {"ok": True}

    engine2 = HybridComputerUseEngine(
        backend=UiaAbortBackend(),
        permission_eng=perm,
        capture_bridge=AbortingCapture(),
    )
    engine_holder["engine"] = engine2

    res2 = await engine2.execute(
        ComputerActionRequest(
            action="click",
            target_label="ColorWheel",
            window_title="Resolve",
            coordinates={"x": 200, "y": 150},
        )
    )
    assert res2["ok"] is False
    assert res2["aborted"] is True
    assert calls == ["uia_abort"]


def test_windows_uia_backend_safe_fallback_without_uiautomation(monkeypatch):
    backend = WindowsUiaBackend()
    # Force uiautomation import to fail cleanly even on hosts where it might exist
    monkeypatch.setitem(sys.modules, "uiautomation", None)
    res = backend.uia_find_and_invoke("Save", "Notepad", "click")
    assert res["ok"] is False
    assert res["handled"] is False


@pytest.mark.asyncio
async def test_powershell_allowlist_blocks_newline_backtick_and_read_only_mutations():
    ps_calls = []

    class NoOpBackend:
        def uia_find_and_invoke(self, target, window, action):
            return {"ok": False, "handled": False}

        def send_input(self, x, y, action):
            raise AssertionError("send_input must not run for rejected powershell bridge")

    def fake_ps(cmd):
        ps_calls.append(cmd)
        return {"ok": True, "handled": True, "stdout": cmd}

    engine = HybridComputerUseEngine(
        backend=NoOpBackend(),
        permission_eng=PermissionEngine(),
        powershell_runner=fake_ps,
    )

    rejected_cmds = [
        ("uia_read", "Get-Date\nStart-Process calc"),
        ("uia_read", "Get-Date\r\nStop-Process -Name notepad"),
        ("uia_read", "Get-Date ` Start-Process calc"),
        ("uia_read", "Get-DateEvil"),
        ("uia_read", "Set-Clipboard -Value secret"),
    ]
    for action_type, cmd in rejected_cmds:
        res = await engine.execute(
            ComputerActionRequest(
                action=action_type,
                app_bridge="powershell",
                payload={"command": cmd},
            )
        )
        assert res["ok"] is False, f"Expected rejection for {action_type}: {cmd!r}"
        assert res["rejected"] is True

    assert ps_calls == []

    # Mutating local clipboard write is allowed when action_type is non-read-only (Tier 1)
    ok_res = await engine.execute(
        ComputerActionRequest(
            action="type_draft",
            app_bridge="powershell",
            payload={"command": "Set-Clipboard -Value hello"},
        )
    )
    assert ok_res["ok"] is True
    assert ok_res["layer"] == "SCRIPTING_BRIDGE"
    assert ps_calls == ["Set-Clipboard -Value hello"]


@pytest.mark.asyncio
async def test_read_only_actions_cannot_trigger_mutating_bridges_or_send_input():
    calls = []

    class GuardBackend:
        def uia_find_and_invoke(self, target, window, action):
            calls.append("uia")
            return {"ok": False, "handled": False}

        def send_input(self, x, y, action):
            calls.append("send_input")
            return {"ok": True}

    class GuardGit:
        def revert_working_tree(self):
            calls.append("git_revert")
            return {"success": True}

        def get_diff(self, staged_only=False):
            calls.append("git_diff")
            return {"success": True, "diff_text": ""}

    class GuardGlazeWm:
        def tile_deep_engineering_split(self):
            calls.append("glazewm_tile")
            return {"success": True}

    class GuardDia:
        rpc = AsyncMock(return_value={"ok": True})

    engine = HybridComputerUseEngine(
        backend=GuardBackend(),
        permission_eng=PermissionEngine(),
        git_bridge=GuardGit(),
        glazewm_bridge=GuardGlazeWm(),
        dia_hub=GuardDia(),
    )

    # 1. uia_read smuggled with git revert payload
    r_git = await engine.execute(
        ComputerActionRequest(
            action="uia_read",
            app_bridge="git_engine",
            payload={"op": "revert"},
        )
    )
    assert r_git["ok"] is False
    assert r_git["rejected"] is True

    # 2. uia_read smuggled with Dia CLICK_ELEMENT RPC override
    r_dia = await engine.execute(
        ComputerActionRequest(
            action="uia_read",
            app_bridge="dia_bridge",
            payload={"rpc_action": "CLICK_ELEMENT", "params": {"nolanId": "danger"}},
        )
    )
    assert r_dia["ok"] is False
    assert r_dia["rejected"] is True
    GuardDia.rpc.assert_not_awaited()

    # 3. uia_read with mutating GlazeWM bridge
    r_glaze = await engine.execute(
        ComputerActionRequest(
            action="uia_read",
            app_bridge="glazewm",
        )
    )
    assert r_glaze["ok"] is False
    assert r_glaze["rejected"] is True

    # 4. uia_read missing UIA with coordinates must never invoke send_input
    r_uia_coords = await engine.execute(
        ComputerActionRequest(
            action="uia_read",
            target_label="MissingButton",
            coordinates={"x": 50, "y": 50},
        )
    )
    assert r_uia_coords["ok"] is False
    assert r_uia_coords["rejected"] is True

    # 5. WindowsUiaBackend.send_input refuses read-only action types directly
    real_backend = WindowsUiaBackend()
    for ro in ("screenshot", "uia_read", "focus_inspect"):
        ro_res = real_backend.send_input(50, 50, ro)
        assert ro_res["ok"] is False

    assert "git_revert" not in calls
    assert "glazewm_tile" not in calls
    assert "send_input" not in calls


@pytest.mark.asyncio
async def test_screenshot_action_returns_ok_with_image_and_never_calls_send_input():
    calls = []

    class NoUiaBackend:
        def uia_find_and_invoke(self, target, window, action):
            calls.append("uia")
            return {"ok": False, "handled": False}

        def send_input(self, x, y, action):
            calls.append("send_input")
            return {"ok": True}

    class FakeCapture:
        def capture_active_window(self):
            calls.append("capture")
            img = Image.new("RGB", (320, 240), color=(30, 41, 59))
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            return {
                "success": True,
                "image_b64": base64.b64encode(buf.getvalue()).decode("ascii"),
            }

    engine = HybridComputerUseEngine(
        backend=NoUiaBackend(),
        permission_eng=PermissionEngine(),
        capture_bridge=FakeCapture(),
    )

    res = await engine.execute(
        ComputerActionRequest(
            action="screenshot",
            window_title="Antigravity",
            coordinates={"x": 100, "y": 100},
        )
    )
    assert res["ok"] is True
    assert res["layer"] == "VISION_SOM"
    assert res["image_b64"]
    assert res["raw_image_b64"]
    assert len(res["som"]["marks"]) == 12
    assert "send_input" not in calls

    raw = base64.b64decode(res["image_b64"])
    img = Image.open(io.BytesIO(raw))
    assert img.format == "PNG"
    assert img.size == (320, 240)


@pytest.mark.asyncio
async def test_windows_uia_backend_initializes_com_in_worker_thread(monkeypatch):
    import threading
    import types

    cu_mod = sys.modules["integrations.computer_use"]

    main_tid = threading.get_ident()
    events = []

    class FakeInitializer:
        def __enter__(self):
            events.append(("enter", threading.get_ident()))
            return self

        def __exit__(self, exc_type, exc, tb):
            events.append(("exit", threading.get_ident()))
            return False

    class FakeInvokePattern:
        def Invoke(self):
            events.append(("invoke", threading.get_ident()))

    class FakeControl:
        Name = "Save"

        def Exists(self, max_search_time=0.0, search_interval=0.0):
            return True

        def GetInvokePattern(self):
            return FakeInvokePattern()

    class FakeWindow:
        Name = "Notepad"

        def Exists(self, max_search_time=0.0, search_interval=0.0):
            return True

        def Control(self, searchDepth=8, SubName=""):
            return FakeControl()

    fake_auto = types.ModuleType("uiautomation")
    fake_auto.UIAutomationInitializerInThread = FakeInitializer
    fake_auto.GetRootControl = lambda: FakeWindow()
    fake_auto.WindowControl = lambda searchDepth=2, SubName="": FakeWindow()

    monkeypatch.setattr(cu_mod, "IS_WINDOWS", True)
    monkeypatch.setitem(sys.modules, "uiautomation", fake_auto)

    engine = HybridComputerUseEngine(
        backend=WindowsUiaBackend(),
        permission_eng=PermissionEngine(),
    )
    res = await engine.execute(
        ComputerActionRequest(action="click", target_label="Save", window_title="Notepad")
    )
    assert res["ok"] is True
    assert res["layer"] == "UIA"
    assert len(events) == 3
    assert [e[0] for e in events] == ["enter", "invoke", "exit"]
    worker_tid = events[0][1]
    assert worker_tid != main_tid
    assert events[1][1] == worker_tid
    assert events[2][1] == worker_tid


@pytest.mark.asyncio
async def test_powershell_bridge_blocks_restricted_system_paths():
    engine = HybridComputerUseEngine(permission_eng=PermissionEngine())
    for bad_cmd in [
        r"Get-Content C:\Windows\System32\drivers\etc\hosts",
        r"Get-ChildItem C:\Users\hares\.ssh",
        "Get-Content $env:appdata\\secret.json",
    ]:
        res = await engine.execute(
            ComputerActionRequest(
                action="uia_read",
                app_bridge="powershell",
                target_label=bad_cmd,
                payload={"command": bad_cmd},
            )
        )
        assert res["ok"] is False
        assert res["rejected"] is True
        assert res["hard_blocked"] is True


def test_tier2_computer_use_gate_approve_and_deny_resume_via_http():
    import main as daemon_main
    from integrations import computer_use as cu_singleton

    cu_singleton.reset_abort()
    daemon_main.permission_engine.reset_abort()
    executed_targets = []

    class FakeBackend:
        def uia_find_and_invoke(self, target, window, action):
            executed_targets.append((target, window, action))
            return {"ok": True, "handled": True, "layer": "UIA", "control_name": target}

        def send_input(self, x, y, action, text=None, payload=None):
            return {"ok": True}

    old_backend = cu_singleton._backend
    cu_singleton._backend = FakeBackend()
    try:
        with TestClient(daemon_main.app) as client:
            gate_resp = client.post(
                "/api/v1/computer_use/execute",
                json={"action": "click", "target_label": "Send", "window_title": "Outlook"},
            )
            assert gate_resp.status_code == 200
            gate_data = gate_resp.json()
            assert gate_data["status"] == "WAITING_APPROVAL"
            gate_id = gate_data["gate_id"]
            assert executed_targets == []

            approve_resp = client.post(
                f"/api/v1/permissions/{gate_id}/resolve",
                json={"gate_id": gate_id, "resolution": "APPROVED", "resolved_by": "UI_CLICK"},
            )
            assert approve_resp.status_code == 200
            approve_body = approve_resp.json()
            assert approve_body["success"] is True
            assert approve_body["resumed"] is True
            assert approve_body["computer_use"]["ok"] is True
            assert approve_body["computer_use"]["layer"] == "UIA"
            assert executed_targets == [("Send", "Outlook", "click")]

            # Now test DENIED path does NOT execute
            deny_gate_resp = client.post(
                "/api/v1/computer_use/execute",
                json={"action": "click", "target_label": "Publish", "window_title": "Blog"},
            )
            deny_gid = deny_gate_resp.json()["gate_id"]
            deny_resp = client.post(
                f"/api/v1/permissions/{deny_gid}/resolve",
                json={"gate_id": deny_gid, "resolution": "DENIED", "resolved_by": "UI_CLICK"},
            )
            assert deny_resp.status_code == 200
            deny_body = deny_resp.json()
            assert deny_body["resumed"] is True
            assert deny_body["computer_use"]["denied"] is True
            assert len(executed_targets) == 1
    finally:
        cu_singleton._backend = old_backend




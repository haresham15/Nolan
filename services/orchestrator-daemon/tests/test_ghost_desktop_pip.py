"""
TDD Suite for Task 12: Ghost Desktop Mode, 2 fps PiP Stream & Takeover Endpoints.
"""
import asyncio
import base64
import io
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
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

from integrations.computer_use import HybridComputerUseEngine, computer_use
from integrations.screen_capture import ScreenCaptureBridge
from main import app
from security import permission_engine
from security.permission_engine import PermissionEngine


@pytest.fixture(autouse=True)
def _reset_computer_use_state():
    permission_engine.reset_abort()
    permission_engine.pending_gates.clear()
    computer_use.reset_abort()
    if hasattr(computer_use, "stop_ghost_session"):
        computer_use.stop_ghost_session(schedule_status=False)
    yield
    if hasattr(computer_use, "stop_ghost_session"):
        computer_use.stop_ghost_session(schedule_status=False)
    computer_use.reset_abort()
    permission_engine.reset_abort()
    permission_engine.pending_gates.clear()


def test_capture_pip_frame_resizes_and_never_truncates(tmp_path):
    bridge = ScreenCaptureBridge(output_dir=tmp_path)

    # Create a synthetic 1280x720 PNG on disk and point capture_active_window to it
    src_path = tmp_path / "latest_screen.png"
    Image.new("RGB", (1280, 720), color=(14, 165, 233)).save(src_path, format="PNG")

    with patch.object(
        bridge,
        "capture_active_window",
        return_value={
            "success": True,
            "window_title": "VS Code — Main",
            "file_path": str(src_path),
            "image_b64": "AAAA...[truncated]",
        },
    ):
        frame = bridge.capture_pip_frame(max_width=640)

    assert frame["success"] is True
    assert frame["window_title"] == "VS Code — Main"
    assert not frame["image_b64"].endswith("...[truncated]")

    decoded = Image.open(io.BytesIO(base64.b64decode(frame["image_b64"])))
    assert decoded.format == "PNG"
    assert decoded.size == (640, 360)

    # Verify headless fallback when capture_active_window fails
    with patch.object(bridge, "capture_active_window", side_effect=RuntimeError("headless")):
        fallback = bridge.capture_pip_frame(max_width=640)

    assert fallback["success"] is True
    assert not fallback["image_b64"].endswith("...[truncated]")
    fallback_img = Image.open(io.BytesIO(base64.b64decode(fallback["image_b64"])))
    assert fallback_img.format == "PNG"
    assert fallback_img.width <= 640


def test_ghost_desktop_fallback_when_virtual_desktop_unavailable():
    session = computer_use.start_ghost_session(
        preferred_mode="virtual_desktop",
        probe_override=False,
    )
    assert session["active"] is True
    assert session["mode"] == "foreground_guarded"
    assert session["perimeter_active"] is True
    assert session["target_desktop"] == 1

    rdp_fallback = computer_use.start_ghost_session(
        preferred_mode="rdp_loopback",
        probe_override=False,
    )
    assert rdp_fallback["active"] is True
    assert rdp_fallback["mode"] == "foreground_guarded"

    # Missing/failing pyvda probe should fall back cleanly without raising COM errors
    with patch.dict(sys.modules, {"pyvda": None}):
        safe_session = computer_use.start_ghost_session(
            preferred_mode="virtual_desktop",
            probe_override=None,
        )
    assert safe_session["active"] is True
    assert safe_session["mode"] == "foreground_guarded"


def test_ghost_desktop_virtual_desktop_and_rdp_loopback_when_available():
    session = computer_use.start_ghost_session(
        preferred_mode="virtual_desktop",
        probe_override=True,
    )
    assert session["active"] is True
    assert session["mode"] == "virtual_desktop"
    assert session["target_desktop"] == 2
    assert session["desktop_index"] == 2
    assert session["perimeter_active"] is True

    rdp_session = computer_use.start_ghost_session(
        preferred_mode="rdp_loopback",
        probe_override=True,
    )
    assert rdp_session["active"] is True
    assert rdp_session["mode"] == "rdp_loopback"
    assert rdp_session["target_desktop"] == 2
    assert rdp_session["perimeter_active"] is True


@pytest.mark.asyncio
async def test_pip_stream_loop_emits_2fps_frames_and_stops_on_takeover_and_abort(tmp_path):
    bridge = ScreenCaptureBridge(output_dir=tmp_path)
    png_buf = io.BytesIO()
    Image.new("RGB", (320, 180), color=(30, 41, 59)).save(png_buf, format="PNG")
    valid_b64 = base64.b64encode(png_buf.getvalue()).decode("ascii")

    events = []

    async def mock_broadcast(event_type, payload):
        events.append((event_type, payload))

    engine = HybridComputerUseEngine(
        permission_eng=PermissionEngine(),
        capture_bridge=bridge,
        register_abort_hook=False,
    )
    engine.bind_broadcast(mock_broadcast)

    with patch.object(
        bridge,
        "capture_pip_frame",
        return_value={
            "success": True,
            "image_b64": valid_b64,
            "mime_type": "image/png",
            "window_title": "Ghost Target Window",
        },
    ):
        engine.start_ghost_session(preferred_mode="virtual_desktop", probe_override=True)
        # Allow immediate first frame + one 0.5s (2 fps) tick
        await asyncio.sleep(0.68)

        frames = [p for et, p in events if et == "computer_use.frame"]
        statuses = [p for et, p in events if et == "computer_use.status"]

        assert len(statuses) >= 1
        assert statuses[0]["active"] is True
        assert statuses[0]["mode"] == "virtual_desktop"
        assert statuses[0]["target_desktop"] == 2
        assert statuses[0]["perimeter_active"] is True

        assert len(frames) >= 2
        assert frames[0]["fps"] == 2
        assert frames[0]["image_b64"] == valid_b64
        assert frames[0]["window_title"] == "Ghost Target Window"

        # Take over stops PiP loop and clears active/perimeter flags
        takeover_status = engine.take_over()
        await engine.stop_pip_stream()
        await asyncio.sleep(0.05)

        assert takeover_status["active"] is False
        assert takeover_status["perimeter_active"] is False
        frame_count_at_takeover = len([p for et, p in events if et == "computer_use.frame"])

        await asyncio.sleep(0.6)
        assert len([p for et, p in events if et == "computer_use.frame"]) == frame_count_at_takeover
        final_statuses = [p for et, p in events if et == "computer_use.status"]
        assert final_statuses[-1]["active"] is False
        assert final_statuses[-1]["perimeter_active"] is False

        # Abort also stops active Ghost session & PiP stream
        engine.reset_abort()
        events.clear()
        engine.start_ghost_session(preferred_mode="virtual_desktop", probe_override=True)
        await asyncio.sleep(0.1)
        engine.abort()
        await engine.stop_pip_stream()
        await asyncio.sleep(0.05)
        st = engine.get_ghost_status()
        assert st["active"] is False
        assert st["perimeter_active"] is False
        assert any(et == "computer_use.status" and p["active"] is False for et, p in events)


def test_takeover_and_status_endpoints_release_agent_control():
    with TestClient(app) as client:
        st0 = client.get("/api/v1/computer_use/status")
        assert st0.status_code == 200
        assert st0.json()["active"] is False

        computer_use.start_ghost_session(preferred_mode="virtual_desktop", probe_override=True)
        st1 = client.get("/api/v1/computer_use/status")
        assert st1.status_code == 200
        assert st1.json()["active"] is True
        assert st1.json()["mode"] == "virtual_desktop"
        assert st1.json()["target_desktop"] == 2
        assert st1.json()["perimeter_active"] is True

        res = client.post("/api/v1/computer_use/takeover")
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        assert data["active"] is False
        assert data["perimeter_active"] is False

        st2 = client.get("/api/v1/computer_use/status")
        assert st2.status_code == 200
        assert st2.json()["active"] is False


def test_execute_endpoint_triggers_ghost_session_and_respects_gates(tmp_path):
    png_buf = io.BytesIO()
    Image.new("RGB", (200, 120), color=(15, 23, 42)).save(png_buf, format="PNG")
    valid_b64 = base64.b64encode(png_buf.getvalue()).decode("ascii")

    with TestClient(app) as client:
        # 1. Tier-0 action starts Ghost session, executes via SoM/capture, and cleans up
        with patch.object(
            computer_use._screen_capture,
            "capture_active_window",
            return_value={"success": True, "window_title": "VS Code", "image_b64": valid_b64},
        ), patch.object(
            computer_use,
            "start_ghost_session",
            wraps=computer_use.start_ghost_session,
        ) as start_spy:
            res = client.post(
                "/api/v1/computer_use/execute",
                json={"action": "screenshot", "window_title": "VS Code"},
            )
            assert res.status_code == 200
            data = res.json()
            assert data["ok"] is True
            assert data["layer"] == "VISION_SOM"
            assert start_spy.called
            assert data["ghost_mode"] in ("virtual_desktop", "rdp_loopback", "foreground_guarded")

        # Transient Ghost session is cleaned up after /execute completes
        st = client.get("/api/v1/computer_use/status").json()
        assert st["active"] is False
        assert st["perimeter_active"] is False

        # 2. Tier-3 hard block does not start Ghost session
        res_t3 = client.post(
            "/api/v1/computer_use/execute",
            json={"action": "uia_read", "target_label": "Copy Password", "window_title": "1Password"},
        )
        assert res_t3.status_code == 200
        d3 = res_t3.json()
        assert d3["ok"] is False
        assert d3["hard_blocked"] is True
        assert client.get("/api/v1/computer_use/status").json()["active"] is False

        # 3. Tier-2 Amber gate pauses for approval without leaving Ghost session active
        res_t2 = client.post(
            "/api/v1/computer_use/execute",
            json={"action": "click", "target_label": "Buy Now", "window_title": "Stripe"},
        )
        assert res_t2.status_code == 200
        d2 = res_t2.json()
        assert d2["ok"] is False
        assert d2["status"] == "WAITING_APPROVAL"
        assert d2["gate_id"]
        assert client.get("/api/v1/computer_use/status").json()["active"] is False


def test_ghost_endpoint_and_hud_websocket_broadcasts():
    png_buf = io.BytesIO()
    Image.new("RGB", (320, 180), color=(20, 30, 45)).save(png_buf, format="PNG")
    valid_b64 = base64.b64encode(png_buf.getvalue()).decode("ascii")

    with TestClient(app) as client:
        with patch.object(
            computer_use._screen_capture,
            "capture_pip_frame",
            return_value={
                "success": True,
                "image_b64": valid_b64,
                "mime_type": "image/png",
                "window_title": "HUD Test Window",
            },
        ):
            with client.websocket_connect("/ws/hud") as ws:
                hello = ws.receive_json()
                assert hello["event_type"] == "handshake.ready"

                start_res = client.post(
                    "/api/v1/computer_use/ghost",
                    json={"action": "start", "preferred_mode": "virtual_desktop", "probe_override": True},
                )
                assert start_res.status_code == 200
                assert start_res.json()["active"] is True
                assert start_res.json()["mode"] == "virtual_desktop"

                received = []
                for _ in range(4):
                    msg = ws.receive_json()
                    received.append(msg)
                    if any(m["event_type"] == "computer_use.status" for m in received) and any(
                        m["event_type"] == "computer_use.frame" for m in received
                    ):
                        break

                assert any(
                    m["event_type"] == "computer_use.status" and m["payload"]["active"] is True
                    for m in received
                )
                frame_msgs = [m for m in received if m["event_type"] == "computer_use.frame"]
                assert len(frame_msgs) >= 1
                assert frame_msgs[0]["payload"]["fps"] == 2
                assert frame_msgs[0]["payload"]["image_b64"] == valid_b64

                stop_res = client.post("/api/v1/computer_use/ghost", json={"action": "stop"})
                assert stop_res.status_code == 200
                assert stop_res.json()["active"] is False


def test_global_abort_blocks_ghost_session_and_resets_state():
    with TestClient(app) as client:
        start_res = client.post(
            "/api/v1/computer_use/ghost",
            json={"action": "start", "preferred_mode": "virtual_desktop", "probe_override": True},
        )
        assert start_res.status_code == 200
        assert start_res.json()["active"] is True

        with patch("main.dag_executor.abort_all", new=AsyncMock(return_value={"cancelled_dags": 0, "cancelled_tasks": 0})):
            abort_res = client.post("/api/v1/abort")
        assert abort_res.status_code == 200
        assert abort_res.json()["status"] == "ABORTED"

        st = client.get("/api/v1/computer_use/status").json()
        assert st["active"] is False
        assert st["perimeter_active"] is False
        assert st["aborted"] is True

        # Starting a Ghost session while global abort is active must remain inactive
        blocked_ghost = client.post(
            "/api/v1/computer_use/ghost",
            json={"action": "start", "preferred_mode": "virtual_desktop", "probe_override": True},
        )
        assert blocked_ghost.status_code == 200
        bg_data = blocked_ghost.json()
        assert bg_data["success"] is False
        assert bg_data["active"] is False
        assert bg_data["perimeter_active"] is False
        assert bg_data["aborted"] is True

        direct = computer_use.start_ghost_session(preferred_mode="virtual_desktop", probe_override=True)
        assert direct["active"] is False
        assert direct["perimeter_active"] is False
        assert direct["aborted"] is True


def test_execute_remains_blocked_after_takeover_and_stream_endpoint(tmp_path):
    png_buf = io.BytesIO()
    Image.new("RGB", (320, 180), color=(15, 23, 42)).save(png_buf, format="PNG")
    valid_b64 = base64.b64encode(png_buf.getvalue()).decode("ascii")

    with TestClient(app) as client:
        with patch.object(
            computer_use._screen_capture,
            "capture_pip_frame",
            return_value={
                "success": True,
                "image_b64": valid_b64,
                "mime_type": "image/png",
                "window_title": "Stream Snapshot",
            },
        ):
            stream_start = client.post(
                "/api/v1/computer_use/stream",
                json={"action": "start", "preferred_mode": "rdp_loopback", "probe_override": True},
            )
            assert stream_start.status_code == 200
            assert stream_start.json()["active"] is True
            assert stream_start.json()["mode"] == "rdp_loopback"

            stream_get = client.get("/api/v1/computer_use/stream")
            assert stream_get.status_code == 200
            sg_data = stream_get.json()
            assert sg_data["success"] is True
            assert sg_data["active"] is True
            assert sg_data["image_b64"] == valid_b64

        takeover_res = client.post("/api/v1/computer_use/takeover")
        assert takeover_res.status_code == 200
        assert takeover_res.json()["active"] is False

        exec_res = client.post(
            "/api/v1/computer_use/execute",
            json={"action": "screenshot", "window_title": "VS Code"},
        )
        assert exec_res.status_code == 200
        exec_data = exec_res.json()
        assert exec_data["ok"] is False
        assert exec_data["aborted"] is True


@pytest.mark.asyncio
async def test_rapid_takeover_restart_and_concurrent_execute_refcount(tmp_path):
    bridge = ScreenCaptureBridge(output_dir=tmp_path)
    png_buf = io.BytesIO()
    Image.new("RGB", (320, 180), color=(30, 41, 59)).save(png_buf, format="PNG")
    valid_b64 = base64.b64encode(png_buf.getvalue()).decode("ascii")

    events = []

    async def mock_broadcast(event_type, payload):
        events.append((event_type, payload))

    engine = HybridComputerUseEngine(
        permission_eng=PermissionEngine(),
        capture_bridge=bridge,
        register_abort_hook=False,
    )
    engine.bind_broadcast(mock_broadcast)

    with patch.object(
        bridge,
        "capture_pip_frame",
        return_value={"success": True, "image_b64": valid_b64, "mime_type": "image/png", "window_title": "FastRestart"},
    ):
        engine.start_ghost_session(preferred_mode="virtual_desktop", probe_override=True)
        # Immediately take over and restart without yielding the event loop
        engine.take_over()
        restarted = engine.start_ghost_session(preferred_mode="virtual_desktop", probe_override=True)
        assert restarted["active"] is True
        await asyncio.sleep(0.15)
        assert any(et == "computer_use.frame" for et, _ in events)
        await engine.shutdown()

    # Concurrent /api/v1/computer_use/execute calls must keep Ghost session active until the last finishes
    observed_active_during_exec = []

    async def slow_execute(action, backend=None):
        observed_active_during_exec.append(computer_use.get_ghost_status()["active"])
        await asyncio.sleep(0.12)
        observed_active_during_exec.append(computer_use.get_ghost_status()["active"])
        return {"ok": True, "layer": "VISION_SOM", "action_id": "cu_conc"}

    with patch.object(computer_use, "execute_action", side_effect=slow_execute):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as ac:
            r1, r2 = await asyncio.gather(
                ac.post("/api/v1/computer_use/execute", json={"action": "screenshot", "window_title": "A"}),
                ac.post("/api/v1/computer_use/execute", json={"action": "screenshot", "window_title": "B"}),
            )
            assert r1.status_code == 200 and r1.json()["ok"] is True
            assert r2.status_code == 200 and r2.json()["ok"] is True
            assert all(observed_active_during_exec)
            st_after = await ac.get("/api/v1/computer_use/status")
            assert st_after.json()["active"] is False

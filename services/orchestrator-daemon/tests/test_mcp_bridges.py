"""
Tests for 8 MCP Bridge Connectors
"""
import sys
from pathlib import Path

daemon_dir = Path(__file__).resolve().parent.parent
root_dir = daemon_dir.parent.parent
sys.path.insert(0, str(daemon_dir))
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))
sys.path.insert(0, str(root_dir / "packages" / "mcp-servers"))

from mcp_bridges import (
    AntigravityMcpBridge,
    ClaudeCodeMcpBridge,
    AcademicSplitMcpBridge,
    SmartHomeMcpBridge,
    SiriBridgeMcp,
    DevToolsMcpBridge,
    WorkspaceMcpBridge,
    CreativeMediaMcpBridge,
)


def test_antigravity_bridge():
    bridge = AntigravityMcpBridge()
    # Read PRD.md
    res = bridge.read_file("docs/PRD.md")
    assert res["success"] is True
    assert "Project J.A.R.V.I.S." in res["content"]


def test_smart_home_lighting():
    bridge = SmartHomeMcpBridge()
    res = bridge.set_lighting(brightness_pct=75, kelvin=4000)
    assert res["success"] is True
    assert res["brightness_pct"] == 75

    scene_res = bridge.trigger_scene("CINEMA")
    assert scene_res["success"] is True
    assert scene_res["kelvin"] == 6500


def test_siri_hmac_verification():
    bridge = SiriBridgeMcp(hmac_secret="TEST_SECRET_123")
    payload = b'{"action":"pre_warm"}'
    import hmac
    import hashlib
    valid_sig = hmac.new(b"TEST_SECRET_123", payload, hashlib.sha256).hexdigest()

    assert bridge.verify_signature(payload, valid_sig) is True
    assert bridge.verify_signature(payload, "invalid_sig") is False


def test_devtools_port_check():
    bridge = DevToolsMcpBridge()
    ports = bridge.list_ports()
    assert "8420" in ports
    assert "3000" in ports


def test_academic_split_rubric():
    bridge = AcademicSplitMcpBridge()
    rubric = bridge.fetch_canvas_rubric("CSE_3461", "LAB_3")
    assert rubric["success"] is True
    assert len(rubric["rubric_criteria"]) == 3

    courses = bridge.list_active_courses()
    assert courses["success"] is True
    assert len(courses["courses"]) >= 3

    assignments = bridge.list_upcoming_assignments("CSE_3461")
    assert assignments["success"] is True
    assert len(assignments["assignments"]) >= 1

    export_res = bridge.export_assignment_deliverable("LAB_3")
    assert export_res["success"] is True
    assert "Academic Deliverable" in export_res["content"]


def test_creative_media_audio_switch():
    bridge = CreativeMediaMcpBridge()
    res = bridge.switch_audio_device("AIRPODS")
    assert res["success"] is True
    assert res["active_device"] == "AIRPODS"

    devices_res = bridge.list_audio_devices()
    assert devices_res["success"] is True
    assert len(devices_res["devices"]) > 0

    res2 = bridge.spotify_control("duck")
    assert res2["success"] is True
    assert res2["action"] == "DUCK_VOLUME_20%"

    res3 = bridge.spotify_control("play_pause")
    assert res3["success"] is True
    assert res3["action"] == "PLAY_PAUSE"

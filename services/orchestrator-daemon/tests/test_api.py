"""
Integration tests for FastAPI Daemon Endpoints
"""
import sys
from pathlib import Path

daemon_dir = Path(__file__).resolve().parent.parent
root_dir = daemon_dir.parent.parent
sys.path.insert(0, str(daemon_dir))
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))
sys.path.insert(0, str(root_dir / "packages" / "hydrogen-router"))

from fastapi.testclient import TestClient
from main import app
from contracts.schemas import ProtocolId

client = TestClient(app)


def test_health_endpoint():
    res = client.get("/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ONLINE"
    assert data["port"] == 8420


def test_command_endpoint_iot():
    res = client.post("/api/v1/command", json={"prompt": "lights on", "input_mode": "TEXT"})
    assert res.status_code == 200
    data = res.json()
    assert "dag" in data
    assert "results" in data
    assert "voice_response" in data


def test_command_endpoint_engineering():
    res = client.post(
        "/api/v1/command",
        json={"prompt": "Refactor the Next.js component to use TypeScript", "input_mode": "TEXT"}
    )
    assert res.status_code == 200
    data = res.json()
    dag = data["dag"]
    assert len(dag["nodes"]) == 4


def test_emergency_abort_endpoint():
    res = client.post("/api/v1/abort")
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["status"] == "ABORTED"


def test_trigger_macro_protocol():
    res = client.post(f"/api/v1/protocols/{ProtocolId.MORNING_BOOT.value}/trigger", json={})
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "COMPLETED"
    assert "Good morning, sir" in data["speech_summary"]


def test_get_iot_telemetry():
    res = client.get("/api/v1/telemetry/iot")
    assert res.status_code == 200
    data = res.json()
    assert "lighting" in data
    assert data["lighting"]["brightness_pct"] == 85


def test_memories_crud_lifecycle():
    # 1. List default seeded memories
    res = client.get("/api/v1/memories")
    assert res.status_code == 200
    mems = res.json()
    assert len(mems) >= 4

    # 2. Add new memory
    add_res = client.post("/api/v1/memories", json={
        "namespace": "CODING",
        "fact_text": "Always write automated tests before declaring complete.",
        "confidence": 0.99
    })
    assert add_res.status_code == 200
    mem_id = add_res.json()["id"]

    # 3. Search memory
    search_res = client.get("/api/v1/memories?query=automated")
    assert search_res.status_code == 200
    assert any(m["id"] == mem_id for m in search_res.json())

    # 4. Delete memory
    del_res = client.delete(f"/api/v1/memories/{mem_id}")
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "DELETED"


def test_active_window_telemetry_endpoint():
    res = client.get("/api/v1/telemetry/active_window")
    assert res.status_code == 200
    data = res.json()
    assert "title" in data
    assert "process_name" in data
    assert "category" in data


def test_siri_webhook_endpoint():
    res = client.post(
        "/api/v1/siri/webhook",
        json={
            "voice_transcript": "I am heading back to my desk in 5 minutes.",
            "ios_focus_mode": "Work",
            "battery_level": 0.88,
        },
        headers={"X-Siri-Signature": "sample_signature"}
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "RECEIVED"
    assert data["device"] == "iPhone"
    assert data["battery"] == 0.88


def test_voice_providers_and_auto_edit_endpoints():
    # 1. Get providers
    res_get = client.get("/api/v1/voice/providers")
    assert res_get.status_code == 200
    data = res_get.json()
    assert "active_engine" in data
    assert any(p["id"] == "WISPR_FLOW" for p in data["providers"])

    # 2. Switch provider
    res_switch = client.post("/api/v1/voice/provider", json={"engine": "WISPR_FLOW"})
    assert res_switch.status_code == 200
    assert res_switch.json()["active_engine"] == "WISPR_FLOW"

    # 3. Test Auto-Edit
    res_edit = client.post("/api/v1/voice/auto_edit", json={
        "text": "Um, set brightness to 30, wait no make it 90 percent"
    })
    assert res_edit.status_code == 200
    edit_data = res_edit.json()
    assert "90 percent" in edit_data["clean_text"]
    assert "um" not in edit_data["clean_text"].lower()

    # 4. Test Transcribe
    res_transcribe = client.post("/api/v1/voice/transcribe", json={"audio_b64": ""})
    assert res_transcribe.status_code == 200
    assert res_transcribe.json()["success"] is True


def test_connector_endpoints():
    # 1. Health Watchdog Check
    res_health = client.get("/api/v1/connectors/health")
    assert res_health.status_code == 200
    data = res_health.json()
    assert "overall_status" in data
    assert "summary_pills" in data
    assert len(data["summary_pills"]) == 5

    # 2. Antigravity IDE Hook Webhook
    res_hook = client.post("/hooks/antigravity", json={
        "hook": "PostToolUse",
        "tool": "write_file",
        "file": "example.ts"
    })
    assert res_hook.status_code == 200
    assert res_hook.json()["status"] == "ACK"

    # 3. Local MCP Bus Tools
    res_tools = client.get("/mcp/tools")
    assert res_tools.status_code == 200
    tools = res_tools.json()["tools"]
    assert any(t["name"] == "dispatch_to_agent" for t in tools)

    # 4. Local MCP Bus Call
    res_call = client.post("/mcp/tools/call", json={
        "name": "read_shared_memory",
        "arguments": {"query": "tokens", "limit": 2}
    })
    assert res_call.status_code == 200
    assert "result" in res_call.json()

    # 5. Inject Antigravity Hooks Endpoint
    res_inject = client.post("/api/v1/connectors/antigravity/inject_hooks")
    assert res_inject.status_code == 200
    assert res_inject.json()["success"] is True

    # 6. Gemini Headful Auth Session Endpoint
    res_auth = client.post("/api/v1/connectors/gemini_auth_window")
    assert res_auth.status_code == 200
    assert "success" in res_auth.json()


def test_v3_1_a2a_blackboard_computer_use_clipboard_and_abort_smoke():
    import uuid
    from integrations.computer_use import computer_use
    from security.permission_engine import permission_engine

    with TestClient(app) as local_client:
        cap_res = local_client.get("/api/v1/agents/capabilities")
        assert cap_res.status_code == 200
        cap_body = cap_res.json()
        assert cap_body["success"] is True
        assert any(a["agent_id"] == "homelab-qwen-35b" for a in cap_body["capabilities"])

        a2a_res = local_client.get("/api/v1/a2a/messages")
        assert a2a_res.status_code == 200
        assert a2a_res.json()["success"] is True

        cu_status = local_client.get("/api/v1/computer_use/status")
        assert cu_status.status_code == 200
        assert cu_status.json()["success"] is True

        clip_res = local_client.get("/api/v1/clipboard/latest")
        assert clip_res.status_code == 200
        assert clip_res.json()["success"] is True

        tid = f"smoke_{uuid.uuid4().hex[:8]}"
        bb_res = local_client.get(f"/api/v1/artifacts/blackboard/{tid}")
        assert bb_res.status_code == 200
        assert bb_res.json()["artifacts"] == []

        snap_res = local_client.get(f"/api/v1/threads/{tid}/snapshots")
        assert snap_res.status_code == 200
        assert snap_res.json()["snapshots"] == []

        # Activate Ghost Desktop session and verify /api/v1/abort resets computer_use cleanly
        computer_use.reset_abort()
        permission_engine.reset_abort()


def test_select_workspace_project_syncs_git_engine_repo_path(tmp_path):
    from integrations.git_engine import git_engine
    from workspace.workspace_service import workspace_service

    orig_root = workspace_service.root_dir
    orig_git_repo = git_engine.repo_path
    try:
        target = tmp_path / "repo_switch_target"
        target.mkdir()
        res = client.post("/api/v1/workspace/projects/select", json={"path": str(target)})
        assert res.status_code == 200
        assert git_engine.repo_path == str(target.resolve())
    finally:
        workspace_service.root_dir = orig_root
        git_engine.repo_path = orig_git_repo
        session = computer_use.start_ghost_session(preferred_mode="virtual_desktop", probe_override=True)
        assert session["active"] is True

        abort_res = local_client.post("/api/v1/abort")
        assert abort_res.status_code == 200
        assert abort_res.json()["status"] == "ABORTED"

        after_abort = local_client.get("/api/v1/computer_use/status").json()
        assert after_abort["active"] is False
        assert after_abort["perimeter_active"] is False

        computer_use.reset_abort()
        permission_engine.reset_abort()


def test_select_workspace_project_syncs_git_engine_repo_path(tmp_path):
    from integrations.git_engine import git_engine
    from workspace.workspace_service import workspace_service

    orig_root = workspace_service.root_dir
    orig_git_repo = git_engine.repo_path
    try:
        target = tmp_path / "repo_switch_target"
        target.mkdir()
        res = client.post("/api/v1/workspace/projects/select", json={"path": str(target)})
        assert res.status_code == 200
        assert git_engine.repo_path == str(target.resolve())
    finally:
        workspace_service.root_dir = orig_root
        git_engine.repo_path = orig_git_repo




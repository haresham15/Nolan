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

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

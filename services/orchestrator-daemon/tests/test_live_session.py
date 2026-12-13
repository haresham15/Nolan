"""
Phase 1 Tests for Daemon Gemini Live Session, Async Job Bridge & DB Migration Safety
"""
import sys
import time
from pathlib import Path

from fastapi.testclient import TestClient

daemon_dir = Path(__file__).resolve().parent.parent
root_dir = daemon_dir.parent.parent
sys.path.insert(0, str(daemon_dir))
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))
sys.path.insert(0, str(root_dir / "packages" / "hydrogen-router"))
sys.path.insert(0, str(root_dir / "packages" / "voice-pipeline"))
sys.path.insert(0, str(root_dir / "packages" / "mcp-servers"))

from database import db as db_mod
from main import app


def test_live_dispatch_requires_intent():
    with TestClient(app) as client:
        res = client.post("/api/v1/live/dispatch", json={"intent": "   "})
        assert res.status_code == 400


def test_live_dispatch_and_narrate_lifecycle():
    with TestClient(app) as client:
        res = client.post(
            "/api/v1/live/dispatch",
            json={"intent": "Check git status across workspace", "domain": "dev", "priority": "normal"},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["success"] is True
        job = body["job"]
        job_id = job["job_id"]
        assert job["domain"] == "dev"

        # Poll briefly for async background execution to settle
        final_job = job
        for _ in range(25):
            r = client.get(f"/api/v1/live/jobs/{job_id}")
            assert r.status_code == 200
            final_job = r.json()["job"]
            if final_job["status"] in {"COMPLETED", "WAITING_APPROVAL", "FAILED"}:
                break
            time.sleep(0.05)

        assert final_job["status"] in {"COMPLETED", "WAITING_APPROVAL", "FAILED"}

        listed = client.get("/api/v1/live/jobs")
        assert listed.status_code == 200
        assert any(j["job_id"] == job_id for j in listed.json()["jobs"])

        nar = client.post(f"/api/v1/jobs/{job_id}/narrate", json={"summary": "All clean, sir."})
        assert nar.status_code == 200
        assert nar.json()["job_id"] == job_id
        assert "All clean" in nar.json()["narration"]


def test_live_job_404s():
    with TestClient(app) as client:
        assert client.get("/api/v1/live/jobs/job-missing").status_code == 404
        assert client.post("/api/v1/jobs/job-missing/narrate", json={}).status_code == 404


def test_live_audio_websocket_handshake_and_tool_call():
    with TestClient(app) as client:
        with client.websocket_connect("/ws/live/audio") as ws:
            ready = ws.receive_json()
            assert ready["event_type"] == "live.session.ready"
            assert "dispatch_nolan_job" in ready["payload"]["tools"]

            ws.send_json({"type": "ping"})
            pong = ws.receive_json()
            assert pong["event_type"] == "live.pong"

            ws.send_json(
                {
                    "type": "tool_call",
                    "id": "call-1",
                    "name": "dispatch_nolan_job",
                    "args": {"intent": "Inspect calendar today", "domain": "ops"},
                }
            )
            # May receive live.job.updated before or after live.tool.result
            events = [ws.receive_json() for _ in range(2)]
            tool_ev = next((e for e in events if e.get("event_type") == "live.tool.result"), None)
            if tool_ev is None:
                tool_ev = ws.receive_json()
            assert tool_ev["event_type"] == "live.tool.result"
            assert tool_ev["payload"]["call_id"] == "call-1"
            assert tool_ev["payload"]["result"]["ok"] is True


def test_resolve_db_path_migrates_legacy_safely(tmp_path, monkeypatch):
    legacy = tmp_path / "jarvis_local.db"
    target = tmp_path / "nolan_local.db"
    legacy.write_bytes(b"legacy-sqlite-placeholder")

    monkeypatch.delenv("NOLAN_DB_PATH", raising=False)
    monkeypatch.delenv("JARVIS_DB_PATH", raising=False)
    monkeypatch.setattr(db_mod, "_LEGACY_DB_PATH", legacy)
    monkeypatch.setattr(db_mod, "_DEFAULT_DB_PATH", target)

    resolved = db_mod.resolve_db_path()
    assert resolved == str(target)
    assert target.exists()
    assert target.read_bytes() == b"legacy-sqlite-placeholder"
    assert legacy.exists()

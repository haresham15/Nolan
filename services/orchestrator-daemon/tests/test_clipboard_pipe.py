"""
Tests for Semantic Clipboard Pipe & Zero-Paste Home Lab Dispatch
"""
import hashlib
import sys
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest

daemon_dir = Path(__file__).resolve().parent.parent
root_dir = daemon_dir.parent.parent
sys.path.insert(0, str(daemon_dir))
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))
sys.path.insert(0, str(root_dir / "packages" / "hydrogen-router"))
sys.path.insert(0, str(root_dir / "packages" / "voice-pipeline"))
sys.path.insert(0, str(root_dir / "packages" / "mcp-servers"))

from integrations.clipboard_pipe import SemanticClipboardPipe
from neon.a2a_bus import A2ABus
from neon.capability_registry import AgentCapabilityRegistry


def _make_fake_live_session():
    calls = []

    class FakeLiveSession:
        _dispatch_neon = object()

        async def dispatch_job(self, goal: str, domain: str = "general", priority: str = "normal", context=None):
            job_id = f"job_clip_{len(calls) + 1}"
            calls.append({"goal": goal, "domain": domain, "priority": priority, "context": context})
            return SimpleNamespace(
                job_id=job_id,
                status="QUEUED",
                model_dump=lambda mode="json": {
                    "job_id": job_id,
                    "goal": goal,
                    "domain": domain,
                    "priority": priority,
                    "context": context,
                    "status": "QUEUED",
                },
            )

    return FakeLiveSession(), calls


@pytest.mark.asyncio
async def test_clipboard_classification_and_dispatch():
    bus = A2ABus(database=None)
    registry = AgentCapabilityRegistry()
    live_session, live_calls = _make_fake_live_session()
    pipe = SemanticClipboardPipe(bus=bus, registry=registry, live_session=live_session)

    assert pipe.classify_text('Traceback (most recent call last):\n  File "main.py", line 10') == "stack_trace"
    assert pipe.classify_text("https://arxiv.org/abs/2501.00001") == "url"
    assert pipe.classify_text("DaVinci Resolve GPU Memory Full error code -59") == "davinci_error"
    assert pipe.classify_text("def handle_event(payload: dict) -> bool:\n    return True") == "code"
    assert pipe.classify_text("Buy milk and check flight gate 4B") == "text"

    entry = pipe.ingest(
        "Traceback (most recent call last):\nValueError: bad token sk-abcdefghijklmnopqrstuvwxyz12345678"
    )
    assert entry["kind"] == "stack_trace"
    assert entry["redacted"] is True
    assert "__NOLAN_SECRET_REDACTED__" in entry["scrubbed_text"]
    assert "sk-abcdefghijklmnopqrstuvwxyz12345678" not in entry["scrubbed_text"]

    res = await pipe.dispatch_latest(instruction="Diagnose this trace")
    assert res["success"] is True
    assert res["kind"] == "stack_trace"
    assert res["target_agent"] == "homelab-qwen-35b"
    assert res["msg_id"].startswith("a2a_")
    assert res["job_id"] == "job_clip_1"
    assert len(live_calls) == 1
    assert "__NOLAN_SECRET_REDACTED__" in (live_calls[0]["context"] or "")
    assert "sk-abcdefghijklmnopqrstuvwxyz12345678" not in (live_calls[0]["goal"] + (live_calls[0]["context"] or ""))


def test_ring_buffer_bound_and_poll_dedup():
    events = []
    pipe = SemanticClipboardPipe(
        bus=A2ABus(database=None),
        registry=AgentCapabilityRegistry(),
        reader_fn=lambda: "Traceback (most recent call last):\nRuntimeError: boom",
        broadcast_fn=lambda evt, payload: events.append((evt, payload)),
    )

    for i in range(15):
        pipe.ingest(f"https://example.com/item/{i}")

    history = pipe.history()
    assert len(history) == 10
    assert "item/14" in pipe.latest()["scrubbed_text"]
    assert len(events) == 15
    assert events[-1][0] == "clipboard.captured"

    # First poll captures reader text; second poll with identical text is deduped by sha256
    first = pipe.poll_once()
    second = pipe.poll_once()
    assert first is not None
    assert first["sha256"] == hashlib.sha256("Traceback (most recent call last):\nRuntimeError: boom".encode("utf-8")).hexdigest()
    assert second is None


@pytest.mark.asyncio
async def test_dispatch_empty_returns_error():
    pipe = SemanticClipboardPipe(bus=A2ABus(database=None), registry=AgentCapabilityRegistry())
    res = await pipe.dispatch_latest(instruction="Analyze")
    assert res["success"] is False
    assert "empty" in res["error"].lower()


def test_http_clipboard_endpoints_and_no_default_polling(monkeypatch):
    import main as daemon_main

    monkeypatch.delenv("NOLAN_ENABLE_CLIPBOARD_POLL", raising=False)
    bus = A2ABus(database=None)
    registry = AgentCapabilityRegistry()
    live_session, _ = _make_fake_live_session()
    test_pipe = SemanticClipboardPipe(bus=bus, registry=registry, live_session=live_session)
    monkeypatch.setattr(daemon_main, "clipboard_pipe", test_pipe)

    with TestClient(daemon_main.app) as client:
        assert test_pipe.is_running is False

        empty_resp = client.get("/api/v1/clipboard/latest")
        assert empty_resp.status_code == 200
        assert empty_resp.json()["item"] is None

        empty_dispatch = client.post("/api/v1/clipboard/dispatch", json={"instruction": "Summarize"})
        assert empty_dispatch.status_code == 400

        dispatch_resp = client.post(
            "/api/v1/clipboard/dispatch",
            json={
                "target_capability": "local_inference",
                "instruction": "Explain error",
                "text": "DaVinci Resolve GPU Memory Full error code -59 with key ghp_0123456789abcdef0123456789abcdef0123",
            },
        )
        assert dispatch_resp.status_code == 200
        body = dispatch_resp.json()
        assert body["success"] is True
        assert body["kind"] == "davinci_error"
        assert "__NOLAN_SECRET_REDACTED__" in body["entry"]["scrubbed_text"]

        latest_resp = client.get("/api/v1/clipboard/latest")
        assert latest_resp.status_code == 200
        latest_body = latest_resp.json()
        assert latest_body["success"] is True
        assert latest_body["item"]["kind"] == "davinci_error"

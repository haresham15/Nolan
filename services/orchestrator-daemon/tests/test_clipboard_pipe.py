"""
Tests for Semantic Clipboard Pipe & Zero-Paste Home Lab Dispatch
"""
import asyncio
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
from workspace.blackboard import BlackboardVault


def _make_fake_live_session(raise_on_dispatch: bool = False):
    calls = []

    class FakeLiveSession:
        has_dispatch_handler = True

        async def dispatch_job(self, goal: str, domain: str = "general", priority: str = "normal", context=None):
            if raise_on_dispatch:
                raise RuntimeError("Simulated Gemini Live disconnect")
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
async def test_clipboard_classification_and_dispatch_with_blackboard_artifact(tmp_path):
    bus = A2ABus(database=None)
    registry = AgentCapabilityRegistry()
    vault = BlackboardVault(root_dir=tmp_path, database=None)
    live_session, live_calls = _make_fake_live_session()
    pipe = SemanticClipboardPipe(bus=bus, registry=registry, live_session=live_session, vault=vault)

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
    assert "sha256" not in entry
    assert "__NOLAN_SECRET_REDACTED__" in entry["scrubbed_text"]
    assert "sk-abcdefghijklmnopqrstuvwxyz12345678" not in entry["scrubbed_text"]

    res = await pipe.dispatch_latest(instruction="Diagnose this trace")
    assert res["success"] is True
    assert res["kind"] == "stack_trace"
    assert res["target_agent"] == "homelab-qwen-35b"
    assert res["msg_id"].startswith("a2a_")
    assert res["artifact_uri"].startswith("workspace://artifacts/")
    assert res["job_id"] == "job_clip_1"

    # Verify A2A message carries the Blackboard artifact URI and Blackboard preserves scrubbed payload
    msgs = await bus.list_messages(thread_id=res["thread_id"])
    assert len(msgs) == 1
    assert msgs[0]["payload"]["artifact_uris"] == [res["artifact_uri"]]
    artifact = vault.read_artifact(res["artifact_uri"])
    assert artifact["data"]["clipboard_id"] == entry["id"]
    assert artifact["data"]["instruction"] == "Diagnose this trace"
    assert "__NOLAN_SECRET_REDACTED__" in artifact["data"]["scrubbed_text"]
    assert "sk-abcdefghijklmnopqrstuvwxyz12345678" not in artifact["data"]["scrubbed_text"]

    assert len(live_calls) == 1
    assert "__NOLAN_SECRET_REDACTED__" in (live_calls[0]["context"] or "")
    assert "sk-abcdefghijklmnopqrstuvwxyz12345678" not in (live_calls[0]["goal"] + (live_calls[0]["context"] or ""))


@pytest.mark.asyncio
async def test_background_poll_loop_emits_async_broadcast_and_bounds_buffer(tmp_path):
    async_events = []
    values = iter(["Traceback (most recent call last):\nRuntimeError: first", "Traceback (most recent call last):\nRuntimeError: first", "https://example.com/updated"])

    async def async_broadcaster(evt: str, payload: dict):
        async_events.append((evt, payload))

    pipe = SemanticClipboardPipe(
        bus=A2ABus(database=None),
        registry=AgentCapabilityRegistry(),
        vault=BlackboardVault(root_dir=tmp_path, database=None),
        reader_fn=lambda: next(values, None),
        broadcast_fn=async_broadcaster,
        poll_interval_seconds=0.25,
    )

    for i in range(15):
        pipe.ingest(f"https://example.com/item/{i}", _emit=False)

    history = pipe.history()
    assert len(history) == 10
    assert "item/14" in pipe.latest()["scrubbed_text"]

    await pipe.start()
    try:
        for _ in range(25):
            if len(async_events) >= 2:
                break
            await asyncio.sleep(0.05)
    finally:
        await pipe.stop()

    # Duplicate poll value must be deduped, while first & changed values must reach async_broadcaster
    assert len(async_events) == 2
    assert async_events[0][0] == "clipboard.captured"
    assert async_events[0][1]["kind"] == "stack_trace"
    assert async_events[1][0] == "clipboard.captured"
    assert async_events[1][1]["kind"] == "url"


def test_secret_spanning_truncation_boundary_is_scrubbed(tmp_path):
    pipe = SemanticClipboardPipe(
        bus=A2ABus(database=None),
        registry=AgentCapabilityRegistry(),
        vault=BlackboardVault(root_dir=tmp_path, database=None),
    )
    prefix = "A" * 63_990
    secret = "sk-abcdefghijklmnopqrstuvwxyz1234567890"
    entry = pipe.ingest(prefix + secret)
    assert entry["redacted"] is True
    assert "sk-abcdefghijklmnopqrstuvwxyz" not in entry["scrubbed_text"]


@pytest.mark.asyncio
async def test_dispatch_empty_and_live_failure_handling(tmp_path):
    pipe = SemanticClipboardPipe(
        bus=A2ABus(database=None),
        registry=AgentCapabilityRegistry(),
        vault=BlackboardVault(root_dir=tmp_path, database=None),
    )
    res = await pipe.dispatch_latest(instruction="Analyze")
    assert res["success"] is False
    assert "empty" in res["error"].lower()

    # Explicit empty string must raise ValueError instead of falling back
    pipe.ingest("keep me")
    with pytest.raises(ValueError):
        await pipe.dispatch_latest(text="")

    # Live session error after A2A publish returns clean partial status instead of crashing
    failing_live, _ = _make_fake_live_session(raise_on_dispatch=True)
    pipe_partial = SemanticClipboardPipe(
        bus=A2ABus(database=None),
        registry=AgentCapabilityRegistry(),
        vault=BlackboardVault(root_dir=tmp_path, database=None),
        live_session=failing_live,
    )
    pipe_partial.ingest("https://example.com/spec")
    partial_res = await pipe_partial.dispatch_latest(instruction="Read this")
    assert partial_res["success"] is True
    assert partial_res["job_id"] is None
    assert "job_error" in partial_res


def test_http_clipboard_endpoints_and_no_default_polling(tmp_path, monkeypatch):
    import main as daemon_main

    monkeypatch.delenv("NOLAN_ENABLE_CLIPBOARD_POLL", raising=False)
    bus = A2ABus(database=None)
    registry = AgentCapabilityRegistry()
    vault = BlackboardVault(root_dir=tmp_path, database=None)
    live_session, _ = _make_fake_live_session()
    test_pipe = SemanticClipboardPipe(bus=bus, registry=registry, live_session=live_session, vault=vault)
    monkeypatch.setattr(daemon_main, "clipboard_pipe", test_pipe)

    with TestClient(daemon_main.app) as client:
        assert test_pipe.is_running is False

        empty_resp = client.get("/api/v1/clipboard/latest")
        assert empty_resp.status_code == 200
        assert empty_resp.json()["item"] is None

        empty_dispatch = client.post("/api/v1/clipboard/dispatch", json={"instruction": "Summarize"})
        assert empty_dispatch.status_code == 400

        blank_text_dispatch = client.post("/api/v1/clipboard/dispatch", json={"instruction": "Summarize", "text": "   "})
        assert blank_text_dispatch.status_code == 400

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
        assert body["artifact_uri"].startswith("workspace://artifacts/")
        assert "__NOLAN_SECRET_REDACTED__" in body["entry"]["scrubbed_text"]

        latest_resp = client.get("/api/v1/clipboard/latest")
        assert latest_resp.status_code == 200
        latest_body = latest_resp.json()
        assert latest_body["success"] is True
        assert latest_body["item"]["kind"] == "davinci_error"
        assert "sha256" not in latest_body["item"]

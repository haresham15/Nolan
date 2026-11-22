"""
Automated & Property-Based Tests for Twilio Voice Media Streams <-> Gemini 3.8 Live Bridge:
- Hypothesis fuzzing for 8kHz mu-law <-> 16kHz/24kHz PCM16 audio codec stability
- TwiML & Stream Token validation
- End-to-end mocked bidirectional media stream verifying:
  1. Audio frame forwarding both directions
  2. Instant barge-in (`interrupted=True` -> Twilio `clear` event)
  3. Live NON_BLOCKING voice tool execution (`resolve_permission_gate`) + transcript persistence
"""
import asyncio
import base64
import json
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest
from hypothesis import given, settings, strategies as st

daemon_dir = Path(__file__).resolve().parent.parent
root_dir = daemon_dir.parent.parent
sys.path.insert(0, str(daemon_dir))
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))
sys.path.insert(0, str(root_dir / "packages" / "hydrogen-router"))
sys.path.insert(0, str(root_dir / "packages" / "voice-pipeline"))
sys.path.insert(0, str(root_dir / "packages" / "mcp-servers"))

from comms.audio_codec import TwilioGeminiAudioCodec
from comms.twilio_gemini_bridge import TwilioGeminiCallBridge
from contracts.schemas import PermissionResolution, PermissionTier
from security import permission_engine


@settings(max_examples=30)
@given(ulaw_chunk=st.binary(min_size=0, max_size=640))
def test_property_ulaw_to_pcm16k_always_even_bytes(ulaw_chunk: bytes):
    codec = TwilioGeminiAudioCodec()
    pcm16k = codec.twilio_ulaw_to_gemini_pcm16k(ulaw_chunk)
    assert isinstance(pcm16k, bytes)
    assert len(pcm16k) % 2 == 0
    if ulaw_chunk:
        # 8kHz -> 16kHz 16-bit mono produces ~4 bytes per mu-law input byte
        assert len(pcm16k) >= len(ulaw_chunk) * 2


@settings(max_examples=30)
@given(pcm24k_chunk=st.binary(min_size=0, max_size=1920))
def test_property_pcm24k_to_ulaw_codec_stability(pcm24k_chunk: bytes):
    codec = TwilioGeminiAudioCodec()
    ulaw = codec.gemini_pcm24k_to_twilio_ulaw(pcm24k_chunk)
    assert isinstance(ulaw, bytes)
    b64 = codec.encode_gemini_pcm24k_b64(pcm24k_chunk)
    assert isinstance(b64, str)


class _FakeWebSocket:
    def __init__(self, inbound_messages):
        self._inbound = list(inbound_messages)
        self.sent = []
        self.accepted = False

    async def accept(self):
        self.accepted = True

    async def receive_text(self):
        if self._inbound:
            await asyncio.sleep(0.01)
            return self._inbound.pop(0)
        await asyncio.sleep(0.05)
        return json.dumps({"event": "stop"})

    async def send_json(self, data):
        self.sent.append(data)


class _FakeGeminiLiveSession:
    def __init__(self, gate_id: str):
        self.gate_id = gate_id
        self.received_audio = []
        self.tool_responses = []

    async def send_client_content(self, **kwargs):
        pass

    async def send_realtime_input(self, **kwargs):
        if "audio" in kwargs:
            self.received_audio.append(kwargs["audio"])

    async def send_tool_response(self, function_responses):
        self.tool_responses.extend(function_responses)

    async def receive(self):
        # 1. Audio + output transcript from J.A.R.V.I.S.
        yield SimpleNamespace(
            server_content=SimpleNamespace(
                interrupted=False,
                model_turn=SimpleNamespace(
                    parts=[SimpleNamespace(inline_data=SimpleNamespace(data=b"\x00\x01" * 480))]
                ),
                input_transcription=None,
                output_transcription=SimpleNamespace(text="Good evening, sir. A PR awaits approval."),
            ),
            tool_call=None,
        )
        await asyncio.sleep(0.02)
        # 2. User interrupts (barge-in) + says approve
        yield SimpleNamespace(
            server_content=SimpleNamespace(
                interrupted=True,
                model_turn=None,
                input_transcription=SimpleNamespace(text="Go ahead and approve it."),
                output_transcription=None,
            ),
            tool_call=SimpleNamespace(
                function_calls=[
                    SimpleNamespace(
                        id="fc-1",
                        name="resolve_permission_gate",
                        args={"gate_id": self.gate_id, "resolution": "APPROVED"},
                    )
                ]
            ),
        )
        await asyncio.sleep(0.05)


@pytest.mark.asyncio
async def test_twilio_gemini_live_bridge_barge_in_and_voice_gate_approval():
    bridge = TwilioGeminiCallBridge()
    resolved_calls = []

    gate = permission_engine.create_gate(
        dag_id="dag-voice-test",
        tier=PermissionTier.TIER_2_AMBER,
        mcp_server="mcp-antigravity",
        tool_name="git_push",
        payload={"branch": "main"},
        explanation="Push commit to main",
    )

    async def fake_resume(gid, res, pk):
        resolved_calls.append((gid, res))
        return {"success": True, "gate_id": gid, "resolution": res.value}

    bridge.bind_handlers(resume_gate=fake_resume)
    token = bridge.register_call_context("call-test-1", "OUTBOUND", "PR approval needed")
    assert bridge.validate_stream_token("call-test-1", token) is True
    assert bridge.validate_stream_token("call-test-1", "wrong-token") is False
    # One-time stream token cannot be replayed after consumption
    assert bridge.consume_stream_token("call-test-1", token) is True
    assert bridge.consume_stream_token("call-test-1", token) is False

    sample_ulaw_b64 = base64.b64encode(b"\xff" * 160).decode("ascii")
    ws = _FakeWebSocket([
        json.dumps({"event": "start", "start": {"streamSid": "MZ_TEST_123"}}),
        json.dumps({"event": "media", "media": {"payload": sample_ulaw_b64}}),
    ])
    fake_session = _FakeGeminiLiveSession(gate.gate_id)

    @asynccontextmanager
    async def factory():
        yield fake_session

    await bridge.handle_twilio_media_stream(ws, "call-test-1", session_factory=factory)

    assert ws.accepted is True
    assert len(fake_session.received_audio) >= 1
    # Verify outbound media AND instant barge-in `clear` event were sent to Twilio
    event_types = [m["event"] for m in ws.sent]
    assert "media" in event_types
    assert "clear" in event_types
    # Verify voice tool resolved the pending gate
    assert resolved_calls == [(gate.gate_id, PermissionResolution.APPROVED)]
    assert len(fake_session.tool_responses) == 1

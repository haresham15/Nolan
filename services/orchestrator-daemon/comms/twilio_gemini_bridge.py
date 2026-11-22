"""
Real-Time Bidirectional Voice Call Bridge: Twilio Media Streams <-> Gemini 3.8 Live API
- Places outbound phone calls to USER_PHONE_NUMBER and answers authenticated inbound calls
- Streams 8kHz mu-law <-> 16kHz/24kHz PCM16 over WebSocket with <300ms conversational latency
- Instant barge-in: Gemini `interrupted=True` flushes audio queue & emits Twilio `clear`
- Asynchronous NON_BLOCKING voice function calling for live gate approval, DAG execution,
  protocol triggers, hook snoozing, and system diagnostics mid-call
- Full call transcript & tool audit persisted to SQLite and streamed live to HUD
"""
import asyncio
import base64
import hashlib
import hmac
import html
import json
import secrets
import time
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional

import httpx
from fastapi import WebSocket, WebSocketDisconnect

from contracts.schemas import PermissionResolution, PermissionResolveRequest, ProtocolId
from database.db import db
from protocols.protocol_engine import protocol_engine
from security import permission_engine
from security.keyring_bridge import keyring_bridge
from telemetry.hardware import hardware_monitor
from .audio_codec import TwilioGeminiAudioCodec

try:
    from google import genai
    from google.genai import types as genai_types
except ImportError:
    genai = None
    genai_types = None

GEMINI_LIVE_MODEL = "gemini-3.8-live"

BroadcastFn = Callable[[str, Dict[str, Any]], Awaitable[None]]
RunCommandFn = Callable[[str], Awaitable[Dict[str, Any]]]
ResumeGateFn = Callable[[str, PermissionResolution, Optional[str]], Awaitable[Dict[str, Any]]]
SnoozeHookFn = Callable[[str, int], bool]


class TwilioGeminiCallBridge:
    def __init__(self, hourly_call_limit: int = 3):
        self.hourly_call_limit = hourly_call_limit
        self._broadcast: Optional[BroadcastFn] = None
        self._run_command: Optional[RunCommandFn] = None
        self._resume_gate: Optional[ResumeGateFn] = None
        self._snooze_hook: Optional[SnoozeHookFn] = None
        # Ephemeral signed call contexts keyed by call_id
        self._call_contexts: Dict[str, Dict[str, Any]] = {}

    def bind_handlers(
        self,
        broadcast: Optional[BroadcastFn] = None,
        run_command: Optional[RunCommandFn] = None,
        resume_gate: Optional[ResumeGateFn] = None,
        snooze_hook: Optional[SnoozeHookFn] = None,
    ):
        if broadcast is not None:
            self._broadcast = broadcast
        if run_command is not None:
            self._run_command = run_command
        if resume_gate is not None:
            self._resume_gate = resume_gate
        if snooze_hook is not None:
            self._snooze_hook = snooze_hook

    async def _emit(self, event_type: str, payload: Dict[str, Any]):
        if self._broadcast:
            await self._broadcast(event_type, payload)

    @staticmethod
    def verify_twilio_signature(url: str, form_params: Dict[str, Any], signature_header: Optional[str]) -> bool:
        """Validates X-Twilio-Signature HMAC-SHA1 per Twilio security specification."""
        auth_token = keyring_bridge.get_secret("TWILIO_AUTH_TOKEN")
        if not auth_token or not signature_header:
            return False
        s = url + "".join(f"{k}{form_params[k]}" for k in sorted(form_params.keys()))
        digest = hmac.new(auth_token.encode("utf-8"), s.encode("utf-8"), hashlib.sha1).digest()
        expected = base64.b64encode(digest).decode("utf-8")
        return hmac.compare_digest(expected, signature_header.strip())

    def _public_host(self) -> Optional[str]:
        raw = keyring_bridge.get_secret("JARVIS_PUBLIC_URL")
        if not raw:
            return None
        return raw.replace("https://", "").replace("http://", "").rstrip("/")

    def build_twiml(self, call_id: str, stream_token: str) -> str:
        host = self._public_host() or "127.0.0.1:8420"
        ws_scheme = "wss" if not host.startswith("127.0.0.1") and not host.startswith("localhost") else "ws"
        safe_cid = html.escape(call_id, quote=True)
        safe_url = html.escape(f"{ws_scheme}://{host}/ws/twilio/media/{call_id}?token={stream_token}", quote=True)
        return (
            '<?xml version="1.0" encoding="UTF-8"?>'
            "<Response>"
            "<Connect>"
            f'<Stream url="{safe_url}">'
            f'<Parameter name="call_id" value="{safe_cid}"/>'
            "</Stream>"
            "</Connect>"
            "</Response>"
        )

    def _prune_stale_contexts(self):
        now = time.monotonic()
        stale = [cid for cid, c in self._call_contexts.items() if (now - c.get("created_mono", now)) > 600]
        for cid in stale:
            self._call_contexts.pop(cid, None)

    def register_call_context(self, call_id: str, direction: str, reason: str, metadata: Optional[Dict[str, Any]] = None) -> str:
        self._prune_stale_contexts()
        token = secrets.token_urlsafe(24)
        self._call_contexts[call_id] = {
            "id": call_id,
            "direction": direction,
            "reason": reason,
            "metadata": metadata or {},
            "stream_token": token,
            "token_used": False,
            "created_mono": time.monotonic(),
            "transcript": [],
            "tools_invoked": [],
        }
        return token

    def validate_stream_token(self, call_id: str, token: Optional[str]) -> bool:
        self._prune_stale_contexts()
        ctx = self._call_contexts.get(call_id)
        if not ctx or not token or ctx.get("token_used"):
            return False
        if (time.monotonic() - ctx["created_mono"]) > 600:
            return False
        return hmac.compare_digest(ctx["stream_token"], token)

    def consume_stream_token(self, call_id: str, token: Optional[str]) -> bool:
        if not self.validate_stream_token(call_id, token):
            return False
        self._call_contexts[call_id]["token_used"] = True
        return True

    async def place_outbound_call(
        self,
        reason: str,
        metadata: Optional[Dict[str, Any]] = None,
        to_number: Optional[str] = None,
        bypass_budget: bool = False,
    ) -> Dict[str, Any]:
        """Places a real Twilio outbound phone call bridged to Gemini 3.8 Live API."""
        recent_calls = await db.run(db.count_recent_outbound_calls, 60)
        if not bypass_budget and recent_calls >= self.hourly_call_limit:
            return {
                "success": False,
                "status": "BLOCKED_BUDGET",
                "error": f"Hourly outbound call limit reached ({recent_calls}/{self.hourly_call_limit}).",
            }

        sid = keyring_bridge.get_secret("TWILIO_ACCOUNT_SID")
        auth_token = keyring_bridge.get_secret("TWILIO_AUTH_TOKEN")
        from_num = keyring_bridge.get_secret("TWILIO_FROM_NUMBER")
        dest_num = to_number or keyring_bridge.get_secret("USER_PHONE_NUMBER") or ""
        public_host = self._public_host()

        call_id = f"call-{secrets.token_hex(5)}"
        stream_token = self.register_call_context(call_id, "OUTBOUND", reason, metadata)

        call_record = {
            "id": call_id,
            "direction": "OUTBOUND",
            "to_number": dest_num,
            "reason": reason,
            "status": "INITIATED",
            "transcript": [],
            "tools_invoked": [],
            "duration_sec": 0.0,
        }

        if not all([sid, auth_token, from_num, dest_num, public_host]):
            call_record["status"] = "SIMULATED"
            call_record["transcript"] = [
                {
                    "role": "JARVIS",
                    "text": f"[Simulated Call - Configure TWILIO_* and JARVIS_PUBLIC_URL in DPAPI vault] Good day, sir. Calling regarding: {reason}",
                    "ts": datetime.now(timezone.utc).isoformat(),
                }
            ]
            await db.run(db.upsert_voice_call, call_record)
            await self._emit("call.started", call_record)
            return {
                "success": True,
                "simulated": True,
                "call_id": call_id,
                "status": "SIMULATED",
                "message": "Twilio/Public URL not yet configured in DPAPI vault; logged simulated call to HUD.",
                "call": call_record,
            }

        twiml_url = f"https://{public_host}/api/v1/voice/twilio/twiml/{call_id}?token={stream_token}"
        api_url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Calls.json"

        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                resp = await client.post(
                    api_url,
                    auth=(sid, auth_token),
                    data={"To": dest_num, "From": from_num, "Url": twiml_url, "Method": "POST"},
                )
                if resp.status_code >= 300:
                    call_record["status"] = "FAILED"
                    await db.run(db.upsert_voice_call, call_record)
                    return {"success": False, "status": "FAILED", "error": resp.text[:400]}
                tw_data = resp.json()
                call_record["twilio_call_sid"] = tw_data.get("sid")
                call_record["status"] = "RINGING"
                await db.run(db.upsert_voice_call, call_record)
                await self._emit("call.started", call_record)
                return {"success": True, "call_id": call_id, "twilio_call_sid": tw_data.get("sid"), "status": "RINGING", "call": call_record}
        except Exception as exc:
            call_record["status"] = "FAILED"
            await db.run(db.upsert_voice_call, call_record)
            return {"success": False, "status": "FAILED", "error": str(exc)}

    def _build_live_tools(self) -> List[Any]:
        if genai_types is None:
            return []
        non_blocking = getattr(genai_types.Behavior, "NON_BLOCKING", "NON_BLOCKING")
        declarations = [
            genai_types.FunctionDeclaration(
                name="resolve_permission_gate",
                description="Approve or deny a pending Tier-2 or Tier-3 permission gate on behalf of the user.",
                behavior=non_blocking,
                parameters=genai_types.Schema(
                    type=genai_types.Type.OBJECT,
                    properties={
                        "gate_id": genai_types.Schema(type=genai_types.Type.STRING, description="ID of the pending permission gate"),
                        "resolution": genai_types.Schema(type=genai_types.Type.STRING, description="APPROVED or DENIED"),
                        "passkey": genai_types.Schema(type=genai_types.Type.STRING, description="Spoken passkey if Tier-3 critical"),
                    },
                    required=["gate_id", "resolution"],
                ),
            ),
            genai_types.FunctionDeclaration(
                name="execute_jarvis_command",
                description="Dispatch a full Hydrogen DAG command (coding, smart home, academic, workspace) while staying on the phone.",
                behavior=non_blocking,
                parameters=genai_types.Schema(
                    type=genai_types.Type.OBJECT,
                    properties={"prompt": genai_types.Schema(type=genai_types.Type.STRING)},
                    required=["prompt"],
                ),
            ),
            genai_types.FunctionDeclaration(
                name="trigger_protocol",
                description="Trigger one of the 8 J.A.R.V.I.S. macro protocols (e.g. PROTOCOL_01_MORNING_BOOT, PROTOCOL_08_NIGHT_SHUTDOWN).",
                behavior=non_blocking,
                parameters=genai_types.Schema(
                    type=genai_types.Type.OBJECT,
                    properties={"protocol_id": genai_types.Schema(type=genai_types.Type.STRING)},
                    required=["protocol_id"],
                ),
            ),
            genai_types.FunctionDeclaration(
                name="get_live_status",
                description="Retrieve current workstation hardware metrics and list pending permission gates.",
                behavior=non_blocking,
                parameters=genai_types.Schema(type=genai_types.Type.OBJECT, properties={}),
            ),
            genai_types.FunctionDeclaration(
                name="snooze_hook",
                description="Snooze a noisy autonomous hook for a number of minutes.",
                behavior=non_blocking,
                parameters=genai_types.Schema(
                    type=genai_types.Type.OBJECT,
                    properties={
                        "hook_id": genai_types.Schema(type=genai_types.Type.STRING),
                        "minutes": genai_types.Schema(type=genai_types.Type.INTEGER),
                    },
                    required=["hook_id"],
                ),
            ),
        ]
        return [genai_types.Tool(function_declarations=declarations)]

    async def execute_voice_tool(self, call_id: str, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        """Executes a tool requested by Gemini 3.8 Live during an active phone call."""
        result: Dict[str, Any]
        try:
            if name == "resolve_permission_gate":
                gate_id = str(args.get("gate_id", ""))
                res_enum = PermissionResolution(str(args.get("resolution", "DENIED")).upper())
                passkey = args.get("passkey")
                if self._resume_gate:
                    result = await self._resume_gate(gate_id, res_enum, passkey)
                else:
                    req = PermissionResolveRequest(gate_id=gate_id, resolution=res_enum, resolved_by="VOICE_CALL", passkey=passkey)
                    result = permission_engine.resolve_gate(req)
            elif name == "execute_jarvis_command":
                prompt = str(args.get("prompt", ""))
                if self._run_command:
                    cmd_res = await self._run_command(prompt)
                    result = {"success": True, "summary": cmd_res.get("voice_response", "Executed.")}
                else:
                    result = {"success": False, "error": "Command runner unavailable"}
            elif name == "trigger_protocol":
                pid = ProtocolId(str(args.get("protocol_id", ProtocolId.MORNING_BOOT.value)))
                result = await protocol_engine.execute_protocol(pid, {})
            elif name == "get_live_status":
                hw = await asyncio.to_thread(hardware_monitor.get_system_summary)
                gates = [{"gate_id": g.gate_id, "tool": g.tool_name, "tier": int(g.tier)} for g in permission_engine.pending_gates.values()]
                result = {"hardware": hw, "pending_gates": gates}
            elif name == "snooze_hook":
                hid = str(args.get("hook_id", ""))
                mins = int(args.get("minutes", 60))
                ok = self._snooze_hook(hid, mins) if self._snooze_hook else False
                result = {"success": ok, "hook_id": hid, "minutes": mins}
            else:
                result = {"success": False, "error": f"Unknown tool '{name}'"}
        except Exception as exc:
            result = {"success": False, "error": str(exc)}

        ctx = self._call_contexts.get(call_id)
        if ctx is not None:
            entry = {"tool": name, "args": args, "result": result, "ts": datetime.now(timezone.utc).isoformat()}
            ctx["tools_invoked"].append(entry)
            await self._emit("call.tool.invoked", {"call_id": call_id, **entry})
        return result

    async def handle_twilio_media_stream(self, websocket: WebSocket, call_id: str, session_factory: Optional[Callable] = None):
        """
        Bridges Twilio Media Streams WebSocket <-> Gemini 3.8 Live API WebSocket.
        Accepts an optional `session_factory` for deterministic unit testing without live cloud calls.
        """
        await websocket.accept()
        ctx = self._call_contexts.get(call_id) or {
            "id": call_id,
            "direction": "INBOUND",
            "reason": "Direct user call to J.A.R.V.I.S.",
            "metadata": {},
            "transcript": [],
            "tools_invoked": [],
        }
        codec = TwilioGeminiAudioCodec()
        started_mono = time.monotonic()
        stream_sid: Optional[str] = None
        # Bounded outbound queue with drop-oldest backpressure so barge-in flushes instantaneously
        outbound_queue: asyncio.Queue[Dict[str, Any]] = asyncio.Queue(maxsize=64)

        pending_gates_text = json.dumps(
            [{"gate_id": g.gate_id, "tier": int(g.tier), "explanation": g.explanation} for g in permission_engine.pending_gates.values()]
        )
        system_prompt = (
            "You are J.A.R.V.I.S., a composed, articulate British AI assistant calling your user by phone. "
            "Be crisp, concise, and immediately useful—no rambling. "
            f"Call reason: {ctx['reason']}. "
            f"Pending permission gates: {pending_gates_text}. "
            "If the user verbally approves or denies a gate, immediately call resolve_permission_gate. "
            "If the user gives a new command, call execute_jarvis_command."
        )

        async def _enqueue_twilio(msg: Dict[str, Any]):
            if outbound_queue.full():
                try:
                    outbound_queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            await outbound_queue.put(msg)

        async def _twilio_writer():
            while True:
                msg = await outbound_queue.get()
                await websocket.send_json(msg)

        async def _run_with_session(session: Any):
            nonlocal stream_sid
            stream_started = asyncio.Event()
            writer_task = asyncio.create_task(_twilio_writer())

            async def _twilio_reader():
                nonlocal stream_sid
                try:
                    while True:
                        raw = await websocket.receive_text()
                        evt = json.loads(raw)
                        etype = evt.get("event")
                        if etype == "start":
                            stream_sid = evt.get("start", {}).get("streamSid")
                            stream_started.set()
                            await self._emit("call.status", {"call_id": call_id, "status": "IN_PROGRESS", "stream_sid": stream_sid})
                            # Trigger proactive J.A.R.V.I.S. greeting as soon as phone picks up
                            greeting_prompt = f"The user just answered the call. Greet them briefly and state the reason: {ctx['reason']}"
                            if hasattr(session, "send_client_content") and genai_types is not None:
                                await session.send_client_content(
                                    turns=genai_types.Content(role="user", parts=[genai_types.Part(text=greeting_prompt)]),
                                    turn_complete=True,
                                )
                            elif hasattr(session, "send_realtime_input"):
                                await session.send_realtime_input(text=greeting_prompt)
                        elif etype == "media":
                            payload_b64 = evt.get("media", {}).get("payload", "")
                            if payload_b64:
                                pcm16k = codec.decode_twilio_media_b64(payload_b64)
                                if genai_types is not None:
                                    await session.send_realtime_input(
                                        audio=genai_types.Blob(data=pcm16k, mime_type="audio/pcm;rate=16000")
                                    )
                                else:
                                    await session.send_realtime_input(audio=pcm16k)
                        elif etype == "stop":
                            stream_started.set()
                            break
                except WebSocketDisconnect:
                    stream_started.set()

            async def _gemini_reader():
                await stream_started.wait()
                async for response in session.receive():
                    # 1. Server content: audio, transcripts, and barge-in interruption
                    content = getattr(response, "server_content", None)
                    if content:
                        if getattr(content, "interrupted", False):
                            # Flush local playback queue and emit Twilio clear for instant barge-in
                            while not outbound_queue.empty():
                                try:
                                    outbound_queue.get_nowait()
                                except asyncio.QueueEmpty:
                                    break
                            if stream_sid:
                                await _enqueue_twilio({"event": "clear", "streamSid": stream_sid})

                        model_turn = getattr(content, "model_turn", None)
                        if model_turn and getattr(model_turn, "parts", None):
                            for part in model_turn.parts:
                                inline = getattr(part, "inline_data", None)
                                if inline and getattr(inline, "data", None) and stream_sid:
                                    b64_ulaw = codec.encode_gemini_pcm24k_b64(inline.data)
                                    await _enqueue_twilio({
                                        "event": "media",
                                        "streamSid": stream_sid,
                                        "media": {"payload": b64_ulaw},
                                    })

                        in_tr = getattr(content, "input_transcription", None)
                        if in_tr and getattr(in_tr, "text", None):
                            line = {"role": "USER", "text": in_tr.text, "ts": datetime.now(timezone.utc).isoformat()}
                            ctx["transcript"].append(line)
                            await self._emit("call.transcript.delta", {"call_id": call_id, **line})

                        out_tr = getattr(content, "output_transcription", None)
                        if out_tr and getattr(out_tr, "text", None):
                            line = {"role": "JARVIS", "text": out_tr.text, "ts": datetime.now(timezone.utc).isoformat()}
                            ctx["transcript"].append(line)
                            await self._emit("call.transcript.delta", {"call_id": call_id, **line})

                    # 2. Truly asynchronous NON_BLOCKING tool calls (never stall audio/barge-in loop)
                    tool_call = getattr(response, "tool_call", None)
                    if tool_call and getattr(tool_call, "function_calls", None):
                        async def _run_and_reply(calls_batch):
                            fn_responses = []
                            for fc in calls_batch:
                                res = await self.execute_voice_tool(call_id, fc.name, dict(fc.args or {}))
                                if genai_types is not None:
                                    fn_responses.append(
                                        genai_types.FunctionResponse(id=fc.id, name=fc.name, response=res)
                                    )
                                else:
                                    fn_responses.append({"id": fc.id, "name": fc.name, "response": res})
                            if fn_responses and hasattr(session, "send_tool_response"):
                                await session.send_tool_response(function_responses=fn_responses)

                        t = asyncio.create_task(_run_and_reply(list(tool_call.function_calls)))
                        tool_tasks.add(t)
                        t.add_done_callback(tool_tasks.discard)

            tool_tasks: set[asyncio.Task] = set()
            reader_task = asyncio.create_task(_twilio_reader())
            gemini_task = asyncio.create_task(_gemini_reader())
            try:
                done, pending = await asyncio.wait(
                    {reader_task, gemini_task, writer_task},
                    return_when=asyncio.FIRST_COMPLETED,
                )
                for p in pending:
                    p.cancel()
                if pending:
                    await asyncio.gather(*pending, return_exceptions=True)
                if tool_tasks:
                    await asyncio.gather(*tool_tasks, return_exceptions=True)
            finally:
                if not writer_task.done():
                    writer_task.cancel()
                    await asyncio.gather(writer_task, return_exceptions=True)

        try:
            if session_factory is not None:
                async with session_factory() as session:
                    await _run_with_session(session)
            else:
                api_key = keyring_bridge.get_secret("GEMINI_API_KEY")
                if not api_key or genai is None or genai_types is None:
                    await websocket.close(code=1011, reason="GEMINI_API_KEY or google-genai unavailable")
                    return
                client = genai.Client(api_key=api_key)
                config = genai_types.LiveConnectConfig(
                    response_modalities=[genai_types.Modality.AUDIO],
                    system_instruction=genai_types.Content(parts=[genai_types.Part(text=system_prompt)]),
                    input_audio_transcription=genai_types.AudioTranscriptionConfig(),
                    output_audio_transcription=genai_types.AudioTranscriptionConfig(),
                    tools=self._build_live_tools(),
                )
                async with client.aio.live.connect(model=GEMINI_LIVE_MODEL, config=config) as session:
                    await _run_with_session(session)
        finally:
            duration = round(time.monotonic() - started_mono, 1)
            final_rec = {
                "id": call_id,
                "direction": ctx.get("direction", "OUTBOUND"),
                "to_number": ctx.get("metadata", {}).get("to_number", ""),
                "reason": ctx.get("reason", ""),
                "status": "COMPLETED",
                "transcript": ctx.get("transcript", []),
                "tools_invoked": ctx.get("tools_invoked", []),
                "ended_at": datetime.now(timezone.utc).isoformat(),
                "duration_sec": duration,
            }
            await db.run(db.upsert_voice_call, final_rec)
            await self._emit("call.ended", final_rec)
            self._call_contexts.pop(call_id, None)

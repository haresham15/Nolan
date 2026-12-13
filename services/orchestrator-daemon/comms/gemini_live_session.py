"""
Daemon-side Gemini Live Session & Async Job Bridge (N.O.L.A.N. v3.0 Phase 1)
- Manages async background Neon jobs spawned from Gemini Live (`dispatch_nolan_job`)
- Streams job status updates (`live.job.updated`) and completion narrations (`live.job.narrate`)
- Exposes WebSocket `/ws/live/audio` supporting both event/narration bridging and optional
  daemon-relayed `BidiGenerateContent` sessions via `google-genai`.
"""
import asyncio
import base64
from collections import OrderedDict
from datetime import datetime, timezone
import json
import time
from typing import Any, Awaitable, Callable, Dict, List, Optional
import uuid

from fastapi import WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

from contracts.schemas import PermissionResolution, ProtocolId
from protocols.protocol_engine import protocol_engine
from security.keyring_bridge import keyring_bridge
from security.secret_scrubber import scrubber

try:
    from google import genai
    from google.genai import types as genai_types
except ImportError:
    genai = None
    genai_types = None

GEMINI_LIVE_MODEL = "gemini-3.8-live"

BroadcastFn = Callable[[str, Dict[str, Any]], Awaitable[None]]
DispatchNeonFn = Callable[[str, Optional[str]], Awaitable[Dict[str, Any]]]
ResolveGateFn = Callable[[str, PermissionResolution, Optional[str]], Awaitable[Dict[str, Any]]]


class LiveJobRecord(BaseModel):
    job_id: str = Field(default_factory=lambda: f"job-{uuid.uuid4().hex[:8]}")
    goal: str
    domain: str = "general"
    priority: str = "normal"
    context: Optional[str] = None
    status: str = "QUEUED"  # QUEUED | RUNNING | WAITING_APPROVAL | COMPLETED | FAILED
    plan_id: Optional[str] = None
    summary: str = ""
    pending_gate_id: Optional[str] = None
    error: Optional[str] = None
    latency_ms: float = 0.0
    narrated: bool = False
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: Optional[str] = None


class GeminiLiveSessionManager:
    """Coordinates async voice-spawned jobs, tool calls, and `/ws/live/audio` clients."""

    def __init__(self, max_jobs: int = 100):
        self._max_jobs = max_jobs
        self._jobs: "OrderedDict[str, LiveJobRecord]" = OrderedDict()
        self._tasks: Dict[str, asyncio.Task] = {}
        self._ws_clients: List[WebSocket] = []
        self._active_upstream_session: Any = None
        self._broadcast: Optional[BroadcastFn] = None
        self._dispatch_neon: Optional[DispatchNeonFn] = None
        self._resolve_gate: Optional[ResolveGateFn] = None

    @property
    def has_dispatch_handler(self) -> bool:
        """Return True when a Neon orchestrator dispatch callback is bound."""
        return self._dispatch_neon is not None

    def bind_handlers(
        self,
        broadcast: Optional[BroadcastFn] = None,
        dispatch_neon: Optional[DispatchNeonFn] = None,
        resolve_gate: Optional[ResolveGateFn] = None,
    ) -> None:
        if broadcast is not None:
            self._broadcast = broadcast
        if dispatch_neon is not None:
            self._dispatch_neon = dispatch_neon
        if resolve_gate is not None:
            self._resolve_gate = resolve_gate

    @staticmethod
    def tool_declarations() -> List[Dict[str, Any]]:
        """Canonical function declarations shared by daemon-relayed and browser-direct Live clients."""
        return [
            {
                "name": "dispatch_nolan_job",
                "description": (
                    "Dispatch a multi-step engineering, browser, research, or workspace task asynchronously "
                    "to the N.O.L.A.N. Neon Control Plane without blocking voice conversation."
                ),
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "intent": {"type": "STRING", "description": "Clear natural-language goal to execute."},
                        "domain": {
                            "type": "STRING",
                            "description": "Target domain: dev, browser, intel, ops, media, or general.",
                        },
                        "priority": {"type": "STRING", "description": "normal or urgent."},
                        "context": {"type": "STRING", "description": "Optional active page or workspace context."},
                    },
                    "required": ["intent"],
                },
            },
            {
                "name": "get_job_status",
                "description": "Check the current status and summary of an asynchronous N.O.L.A.N. background job.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {"job_id": {"type": "STRING"}},
                    "required": ["job_id"],
                },
            },
            {
                "name": "resolve_gate",
                "description": "Approve or deny a pending HITL permission gate when explicitly instructed by the user.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "gate_id": {"type": "STRING"},
                        "resolution": {"type": "STRING", "description": "APPROVED or DENIED"},
                        "passkey": {"type": "STRING"},
                    },
                    "required": ["gate_id", "resolution"],
                },
            },
            {
                "name": "trigger_protocol",
                "description": "Execute a named N.O.L.A.N. macro protocol (e.g. MORNING_BOOT, DEEP_CODE, NIGHT_WIND_DOWN).",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {"protocol_id": {"type": "STRING"}},
                    "required": ["protocol_id"],
                },
            },
        ]

    async def _emit_hud(self, event_type: str, payload: Dict[str, Any]) -> None:
        if self._broadcast:
            await self._broadcast(event_type, payload)

    async def _emit_live_ws(self, event_type: str, payload: Dict[str, Any]) -> None:
        packet = {
            "event_type": event_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "payload": payload,
        }
        for ws in list(self._ws_clients):
            try:
                await ws.send_json(packet)
            except Exception:
                if ws in self._ws_clients:
                    self._ws_clients.remove(ws)

    async def _emit_both(self, event_type: str, payload: Dict[str, Any]) -> None:
        await asyncio.gather(
            self._emit_hud(event_type, payload),
            self._emit_live_ws(event_type, payload),
            return_exceptions=True,
        )

    def _store_job(self, job: LiveJobRecord) -> None:
        if job.job_id in self._jobs:
            self._jobs.move_to_end(job.job_id)
        self._jobs[job.job_id] = job
        while len(self._jobs) > self._max_jobs:
            evicted_id, _ = self._jobs.popitem(last=False)
            self._tasks.pop(evicted_id, None)

    def get_job(self, job_id: str) -> Optional[LiveJobRecord]:
        return self._jobs.get(job_id)

    def list_jobs(self, limit: int = 25) -> List[Dict[str, Any]]:
        items = list(self._jobs.values())
        items.reverse()
        return [j.model_dump(mode="json") for j in items[:limit]]

    async def dispatch_job(
        self,
        goal: str,
        domain: str = "general",
        priority: str = "normal",
        context: Optional[str] = None,
    ) -> LiveJobRecord:
        """Creates a LiveJobRecord immediately and runs Neon orchestration in the background."""
        scrubbed_goal, _ = scrubber.scrub(goal.strip())
        scrubbed_ctx = scrubber.scrub(context)[0] if context else None
        job = LiveJobRecord(
            goal=scrubbed_goal,
            domain=domain or "general",
            priority=priority or "normal",
            context=scrubbed_ctx,
            status="QUEUED",
        )
        self._store_job(job)
        await self._emit_both("live.job.updated", job.model_dump(mode="json"))

        task = asyncio.create_task(self._execute_job(job.job_id))
        self._tasks[job.job_id] = task
        return job

    async def _execute_job(self, job_id: str) -> None:
        job = self._jobs.get(job_id)
        if not job:
            return
        start = time.perf_counter()
        job.status = "RUNNING"
        job.updated_at = datetime.now(timezone.utc).isoformat()
        await self._emit_both("live.job.updated", job.model_dump(mode="json"))

        try:
            if not self._dispatch_neon:
                raise RuntimeError("Neon dispatch handler is not bound to GeminiLiveSessionManager.")
            outcome = await self._dispatch_neon(job.goal, job.context)
            plan = outcome.get("plan") if isinstance(outcome, dict) else None
            job.plan_id = plan.get("plan_id") if isinstance(plan, dict) else None
            job.pending_gate_id = outcome.get("pending_gate_id") if isinstance(outcome, dict) else None
            job.summary = str(outcome.get("voice_summary") or outcome.get("summary") or "Task completed.")
            status_raw = str(outcome.get("status", "COMPLETED")).upper()
            if status_raw in {"WAITING_APPROVAL", "PAUSED_AT_GATE"} or job.pending_gate_id:
                job.status = "WAITING_APPROVAL"
            elif status_raw == "FAILED":
                job.status = "FAILED"
                job.error = job.summary
            else:
                job.status = "COMPLETED"
        except Exception as exc:
            job.status = "FAILED"
            job.error = str(exc)
            job.summary = f"Background task failed: {exc}"
        finally:
            job.latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
            now_iso = datetime.now(timezone.utc).isoformat()
            job.updated_at = now_iso
            if job.status in {"COMPLETED", "FAILED"}:
                job.completed_at = now_iso
            await self._emit_both("live.job.updated", job.model_dump(mode="json"))
            await self.narrate_job(job.job_id)

    async def narrate_job(self, job_id: str, custom_summary: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Emits a concise completion/gate narration payload to HUD, live WS clients, and active relay."""
        job = self._jobs.get(job_id)
        if not job:
            return None

        text = (custom_summary or job.summary or f"Job {job.job_id} is {job.status.lower()}.").strip()
        if job.status == "WAITING_APPROVAL" and job.pending_gate_id:
            narration = f"Sir, job {job.job_id} requires approval for gate {job.pending_gate_id}: {text}"
        elif job.status == "FAILED":
            narration = f"Sir, background task {job.job_id} encountered an error: {text}"
        else:
            narration = text

        job.narrated = True
        job.updated_at = datetime.now(timezone.utc).isoformat()
        payload = {
            "job_id": job.job_id,
            "status": job.status,
            "goal": job.goal,
            "pending_gate_id": job.pending_gate_id,
            "narration": narration,
        }
        await self._emit_both("live.job.narrate", payload)

        if self._active_upstream_session is not None:
            try:
                await self._active_upstream_session.send_realtime_input(
                    text=f"[SYSTEM JOB UPDATE {job.job_id} ({job.status})]: {narration}"
                )
            except Exception:
                pass
        return payload

    async def execute_tool_call(self, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        """Uniform dispatcher for Gemini Live function calls."""
        handlers: Dict[str, Callable[[Dict[str, Any]], Awaitable[Dict[str, Any]]]] = {
            "dispatch_nolan_job": self._tool_dispatch_job,
            "get_job_status": self._tool_get_job_status,
            "resolve_gate": self._tool_resolve_gate,
            "trigger_protocol": self._tool_trigger_protocol,
        }
        handler = handlers.get(name)
        if not handler:
            return {"ok": False, "error": f"Unknown tool '{name}'."}
        return await handler(args)

    async def _tool_dispatch_job(self, args: Dict[str, Any]) -> Dict[str, Any]:
        intent = str(args.get("intent") or args.get("goal") or "").strip()
        if not intent:
            return {"ok": False, "error": "Field 'intent' is required."}
        job = await self.dispatch_job(
            goal=intent,
            domain=str(args.get("domain") or "general"),
            priority=str(args.get("priority") or "normal"),
            context=str(args["context"]) if args.get("context") else None,
        )
        return {
            "ok": True,
            "job_id": job.job_id,
            "status": job.status,
            "message": "Dispatched asynchronously. Continue conversing; narration will arrive on completion.",
        }

    async def _tool_get_job_status(self, args: Dict[str, Any]) -> Dict[str, Any]:
        job_id = str(args.get("job_id") or "").strip()
        job = self.get_job(job_id)
        if not job:
            return {"ok": False, "error": f"Job '{job_id}' not found."}
        return {"ok": True, "job": job.model_dump(mode="json")}

    async def _tool_resolve_gate(self, args: Dict[str, Any]) -> Dict[str, Any]:
        if not self._resolve_gate:
            return {"ok": False, "error": "Gate resolution handler is unavailable."}
        gate_id = str(args.get("gate_id") or "").strip()
        if not gate_id:
            return {"ok": False, "error": "Field 'gate_id' is required."}
        raw_res = str(args.get("resolution") or "DENIED").upper()
        resolution = PermissionResolution.APPROVED if raw_res == "APPROVED" else PermissionResolution.DENIED
        passkey = str(args["passkey"]) if args.get("passkey") else None
        return await self._resolve_gate(gate_id, resolution, passkey)

    async def _tool_trigger_protocol(self, args: Dict[str, Any]) -> Dict[str, Any]:
        raw_proto = str(args.get("protocol_id") or "").strip().upper()
        try:
            proto = ProtocolId(raw_proto)
        except ValueError:
            return {"ok": False, "error": f"Unknown protocol_id '{raw_proto}'."}
        return await protocol_engine.execute_protocol(proto)

    async def handle_audio_websocket(self, websocket: WebSocket) -> None:
        """
        Bidirectional Live WebSocket `/ws/live/audio`:
        - Streams `live.job.updated` and `live.job.narrate` events to connected Orb clients.
        - Accepts JSON control frames (`ping`, `text`, `tool_call`, `audio_16k`, `connect_relay`)
          and optional binary PCM16 frames when upstream relay is active.
        """
        await websocket.accept()
        self._ws_clients.append(websocket)
        relay_task: Optional[asyncio.Task] = None
        upstream_cm: Any = None

        await websocket.send_json(
            {
                "event_type": "live.session.ready",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "payload": {
                    "model": GEMINI_LIVE_MODEL,
                    "tools": [t["name"] for t in self.tool_declarations()],
                    "recent_jobs": self.list_jobs(limit=10),
                },
            }
        )

        async def _start_relay_if_configured() -> None:
            nonlocal relay_task, upstream_cm
            if self._active_upstream_session is not None:
                return
            api_key = keyring_bridge.get_secret("GEMINI_API_KEY")
            if not api_key or genai is None or genai_types is None:
                await websocket.send_json(
                    {
                        "event_type": "live.relay.error",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "payload": {
                            "detail": "Daemon Gemini Live relay requires GEMINI_API_KEY in DPAPI vault and google-genai."
                        },
                    }
                )
                return

            client = genai.Client(api_key=api_key, http_options={"api_version": "v1alpha"})
            config = genai_types.LiveConnectConfig(
                response_modalities=[genai_types.Modality.AUDIO],
                tools=[{"function_declarations": self.tool_declarations()}],
            )
            upstream_cm = client.aio.live.connect(model=GEMINI_LIVE_MODEL, config=config)
            session = await upstream_cm.__aenter__()
            self._active_upstream_session = session

            async def _pump_upstream() -> None:
                try:
                    async for msg in session.receive():
                        server_content = getattr(msg, "server_content", None)
                        if server_content:
                            if getattr(server_content, "interrupted", False):
                                await self._emit_live_ws("live.audio.interrupted", {})
                            model_turn = getattr(server_content, "model_turn", None)
                            for part in getattr(model_turn, "parts", []) or []:
                                inline = getattr(part, "inline_data", None)
                                if inline and getattr(inline, "data", None):
                                    b64 = base64.b64encode(inline.data).decode("ascii")
                                    await self._emit_live_ws("live.audio.output", {"pcm24k_b64": b64})
                                if getattr(part, "text", None):
                                    await self._emit_live_ws("live.transcript", {"role": "NOLAN", "text": part.text})
                        tool_call = getattr(msg, "tool_call", None)
                        for fc in getattr(tool_call, "function_calls", []) or []:
                            res = await self.execute_tool_call(fc.name, dict(fc.args or {}))
                            await session.send_tool_response(
                                function_responses=[{"id": fc.id, "name": fc.name, "response": res}]
                            )
                except asyncio.CancelledError:
                    pass
                except Exception as exc:
                    await self._emit_live_ws("live.relay.error", {"detail": str(exc)})

            relay_task = asyncio.create_task(_pump_upstream())
            await self._emit_live_ws("live.relay.connected", {"model": GEMINI_LIVE_MODEL})

        try:
            while True:
                msg = await websocket.receive()
                if msg.get("type") == "websocket.disconnect":
                    break

                raw_bytes = msg.get("bytes")
                if raw_bytes and self._active_upstream_session is not None:
                    await self._active_upstream_session.send_realtime_input(
                        audio={"data": base64.b64encode(raw_bytes).decode("ascii"), "mime_type": "audio/pcm;rate=16000"}
                    )
                    continue

                raw_text = msg.get("text")
                if not raw_text:
                    continue
                try:
                    frame = json.loads(raw_text)
                except json.JSONDecodeError:
                    await websocket.send_json({"event_type": "live.error", "payload": {"detail": "Invalid JSON frame."}})
                    continue

                ftype = str(frame.get("type") or "")
                if ftype == "ping":
                    await websocket.send_json({"event_type": "live.pong", "payload": {"ts": time.time()}})
                elif ftype == "connect_relay":
                    await _start_relay_if_configured()
                elif ftype == "audio_16k" and self._active_upstream_session is not None:
                    await self._active_upstream_session.send_realtime_input(
                        audio={"data": str(frame.get("data", "")), "mime_type": "audio/pcm;rate=16000"}
                    )
                elif ftype == "text":
                    txt = str(frame.get("text") or "").strip()
                    if txt and self._active_upstream_session is not None:
                        await self._active_upstream_session.send_realtime_input(text=txt)
                elif ftype == "tool_call":
                    res = await self.execute_tool_call(str(frame.get("name") or ""), dict(frame.get("args") or {}))
                    await websocket.send_json(
                        {"event_type": "live.tool.result", "payload": {"call_id": frame.get("id"), "result": res}}
                    )
        except WebSocketDisconnect:
            pass
        finally:
            if websocket in self._ws_clients:
                self._ws_clients.remove(websocket)
            if relay_task and not relay_task.done():
                relay_task.cancel()
            if upstream_cm is not None and not self._ws_clients:
                try:
                    await upstream_cm.__aexit__(None, None, None)
                except Exception:
                    pass
                self._active_upstream_session = None


gemini_live_session = GeminiLiveSessionManager()

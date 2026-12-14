"""
Project J.A.R.V.I.S. — FastAPI Autonomous Orchestration Daemon (Port 8420)
Local-first 24/7 desktop background service managing:
- Hydrogen v2 token-optimized routing & parallel resumable DAG execution
- Autonomous EventBus, Windows PresenceMonitor, declarative HookEngine & Watchers
- Presence-aware Tiered Notification Router (HUD, Toast, Push, Telegram, SMS, Phone Call)
- Real-time Twilio Voice Media Streams <-> Gemini 3.8 Live API bidirectional phone calls
- IngressGuardMiddleware isolating public tunnel webhook routes from local admin APIs
"""
import sys
from pathlib import Path
import os

current_dir = Path(__file__).parent.resolve()
root_dir = current_dir.parent.parent.resolve()
sys.path.insert(0, str(current_dir))
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))
sys.path.insert(0, str(root_dir / "packages" / "hydrogen-router"))
sys.path.insert(0, str(root_dir / "packages" / "voice-pipeline"))
sys.path.insert(0, str(root_dir / "packages" / "mcp-servers"))

import asyncio
import base64
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import hmac
import html
import json
import secrets
from typing import Any, Dict, List, Optional
import uuid

from fastapi import FastAPI, Header, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from pydantic import BaseModel, Field

from contracts.schemas import (
    A2AMessageEnvelope,
    CommandRequest,
    HookRule,
    LightingState,
    NotificationSeverity,
    PermissionResolution,
    PermissionResolveRequest,
    PermissionTier,
    PresenceState,
    ProtocolId,
    VoiceEngineType,
    WebSocketEvent,
    WisprFlowContext,
)
from agents.agent_matrix import dispatcher
from autonomy.event_bus import event_bus
from autonomy.hook_engine import HookEngine
from autonomy.presence import presence_monitor
from autonomy.watchers import WatcherSupervisor
from comms.notification_router import NotificationRouter
from comms.twilio_gemini_bridge import TwilioGeminiCallBridge
from comms.gemini_live_session import gemini_live_session
from database.db import db
from engine.dag_executor import DagExecutor
from hydrogen_router import HydrogenRouter
from hydrogen_router.ast_slicer import ast_slicer
from integrations import (
    ComputerActionRequest,
    clipboard_pipe,
    computer_use,
    git_engine,
    glazewm,
    screen_capture,
)
from mcp.client_pool import mcp_pool
from neon import (
    a2a_bus,
    capability_registry,
    dia_bridge,
    mcp_hub,
    native_tools,
    neon_orchestrator,
    run_scout_builder_verifier,
    serialize_manifest,
    skill_loader,
)
from protocols.protocol_engine import protocol_engine
from security import keyring_bridge, permission_engine, scrubber, time_travel
from telemetry.hardware import hardware_monitor
from telemetry.window_tracker import window_tracker
from voice_pipeline import stt_engine, wispr_flow_engine
from workspace import blackboard_vault, workspace_service
from contracts.connector_contracts import TargetConnector
from adapters import watchdog, local_mcp_hub, homelab_watchdog, RoutingPolicy


# --- Real-time WebSocket Connection Manager ---

class HudConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, event_type: str, payload: Dict[str, Any]):
        event = WebSocketEvent(
            event_type=event_type,
            timestamp=datetime.now(timezone.utc),
            payload=payload,
        )
        data = event.model_dump(mode="json")
        for connection in list(self.active_connections):
            try:
                await connection.send_json(data)
            except Exception:
                self.disconnect(connection)


manager = HudConnectionManager()
router = HydrogenRouter()
dag_executor = DagExecutor()
hook_engine = HookEngine(bus=event_bus, presence=presence_monitor)
watcher_supervisor = WatcherSupervisor(bus=event_bus)
notification_router = NotificationRouter(presence=presence_monitor)
call_bridge = TwilioGeminiCallBridge()

active_lighting = LightingState(
    entity_id="light.desk_lightbar",
    name="Desk Arc Lightbar",
    is_on=True,
    brightness_pct=85,
    kelvin=5000,
    rgb_hex="#38bdf8",
)

_window_push_task: Optional[asyncio.Task] = None
_computer_use_exec_lock = asyncio.Lock()
_computer_use_transient_count = 0
_computer_use_persistent_session = False


async def _run_command_internal(
    prompt: str,
    input_mode: str = "TEXT",
    session_id: Optional[str] = None,
    file_attachments: Optional[List[str]] = None,
    max_auto_tier: PermissionTier = PermissionTier.TIER_1_SOFT,
    source: str = "COMMAND",
) -> Dict[str, Any]:
    sid = session_id or str(uuid.uuid4())
    scrubbed_prompt, redaction_count = scrubber.scrub(prompt)
    msg_id = await db.run(db.record_message, sid, "USER", input_mode, scrubbed_prompt, file_attachments or [])

    budget = await db.run(db.get_token_budget_summary)
    degraded = bool(budget.get("degraded_mode", False))
    router.set_budget_degraded(degraded)
    hl_snap = homelab_watchdog.get_snapshot()
    router.set_homelab_state(
        available=bool(hl_snap.online and not hl_snap.circuit_open),
        policy=hl_snap.routing_policy.value,
    )

    dag = router.decompose_into_dag(scrubbed_prompt, sid, budget_degraded=degraded)
    await manager.broadcast("hydrogen.dag.initialized", dag.model_dump(mode="json"))

    exec_outcome = await dag_executor.run_dag(
        dag=dag,
        scrubbed_prompt=scrubbed_prompt,
        session_id=sid,
        message_id=msg_id,
        source=source,
        max_auto_tier=max_auto_tier,
    )
    voice_speech = exec_outcome["voice_response"]
    await db.run(db.record_message, sid, "JARVIS", "TEXT", voice_speech)

    updated_budget = await db.run(db.get_token_budget_summary)
    await manager.broadcast("hydrogen.budget.update", updated_budget)

    return {
        "session_id": sid,
        "dag": exec_outcome["dag"].model_dump(mode="json"),
        "results": exec_outcome["results"],
        "voice_response": voice_speech,
        "redactions_applied": redaction_count,
        "paused_gate_id": exec_outcome.get("paused_gate_id"),
    }


async def _resolve_gate_and_resume(
    gate_id: str,
    resolution: PermissionResolution,
    passkey: Optional[str] = None,
    resolved_by: str = "UI_CLICK",
) -> Dict[str, Any]:
    req = PermissionResolveRequest(
        gate_id=gate_id,
        resolution=resolution,
        resolved_by=resolved_by,
        passkey=passkey,
    )
    outcome = permission_engine.resolve_gate(req, is_away=(presence_monitor.state == PresenceState.AWAY))
    if not outcome.get("success"):
        return outcome

    await db.run(
        db.record_permission_audit,
        "GATE_RESOLVED",
        2,
        "mcp-antigravity",
        "gate_resolve",
        {"gate_id": gate_id},
        resolution.value,
        resolved_by,
    )
    await manager.broadcast("permission.gate.resolved", outcome)

    resumed = await dag_executor.resume_after_gate(gate_id, resolution)
    if resumed is not None:
        outcome["resumed"] = True
        outcome["dag"] = resumed["dag"].model_dump(mode="json")
        outcome["voice_response"] = resumed["voice_response"]
    else:
        neon_res = await neon_orchestrator.resume_approval(gate_id, resolution)
        if neon_res is not None:
            outcome["resumed"] = True
            outcome["neon"] = neon_res
            outcome["voice_response"] = neon_res.get("voice_summary")
        else:
            cu_res = await computer_use.resume_after_gate(gate_id, resolution)
            if cu_res is not None:
                outcome["resumed"] = True
                outcome["computer_use"] = cu_res
                outcome["voice_response"] = (
                    f"Computer action executed ({cu_res.get('layer', 'OS')})."
                    if cu_res.get("ok")
                    else cu_res.get("reason", f"Computer action {resolution.value.lower()}.")
                )
            else:
                outcome["resumed"] = False
    return outcome


async def _on_gate_pending_escalate(gate_dict: Dict[str, Any]):
    severity = NotificationSeverity.CRITICAL if int(gate_dict.get("tier", 2)) >= 3 else NotificationSeverity.HIGH
    await notification_router.dispatch(
        title=f"Approval Required (Tier {gate_dict.get('tier')})",
        body=gate_dict.get("explanation", "An action requires your authorization."),
        severity=severity,
        gate_id=gate_dict.get("gate_id"),
    )


async def _window_delta_broadcaster():
    last_sig = ""
    while True:
        try:
            if manager.active_connections:
                win = await asyncio.to_thread(window_tracker.get_active_window)
                sig = f"{win.get('process_name')}|{win.get('title')}"
                if sig != last_sig:
                    last_sig = sig
                    await manager.broadcast("telemetry.active_window", win)
        except asyncio.CancelledError:
            break
        except Exception:
            pass
        await asyncio.sleep(3.0)


def _wire_subsystems():
    event_bus.set_ws_mirror(manager.broadcast)
    dag_executor.set_callbacks(broadcast=manager.broadcast, on_gate_pending=_on_gate_pending_escalate)
    neon_orchestrator.bind_broadcast(manager.broadcast)
    native_tools.bind_broadcast(manager.broadcast)
    a2a_bus.bind_broadcast(manager.broadcast)
    call_bridge.bind_handlers(
        broadcast=manager.broadcast,
        run_command=lambda p: _run_command_internal(p, input_mode="VOICE", source="VOICE_CALL"),
        resume_gate=lambda gid, res, pk: _resolve_gate_and_resume(gid, res, passkey=pk, resolved_by="VOICE_CALL"),
        snooze_hook=hook_engine.snooze_hook,
    )
    notification_router.bind(
        broadcast=manager.broadcast,
        place_call=lambda reason, meta: call_bridge.place_outbound_call(reason, metadata=meta),
    )
    notification_router.telegram.bind_handlers(
        on_command=lambda txt: _telegram_handle_command(txt),
        on_gate_action=lambda gid, dec: _telegram_handle_gate(gid, dec),
        on_call_request=lambda reason: _telegram_handle_call(reason),
        on_ack=notification_router.acknowledge,
    )
    hook_engine.bind_executors(
        run_dag_fn=lambda prompt, cap, src: _run_command_internal(prompt, input_mode="TEXT", max_auto_tier=cap, source=src),
        notify_fn=notification_router.dispatch,
        call_user_fn=lambda reason, meta: call_bridge.place_outbound_call(reason, metadata=meta),
    )
    gemini_live_session.bind_handlers(
        broadcast=manager.broadcast,
        dispatch_neon=lambda goal, ctx: neon_orchestrator.dispatch(goal=goal, page_context=ctx),
        resolve_gate=lambda gid, res, pk: _resolve_gate_and_resume(gid, res, passkey=pk, resolved_by="VOICE_LIVE"),
    )
    homelab_watchdog.bind_broadcast(manager.broadcast)
    computer_use.bind_broadcast(manager.broadcast)
    time_travel.bind_broadcast(manager.broadcast)
    clipboard_pipe.bind_broadcast(manager.broadcast)


async def _telegram_handle_command(text: str) -> str:
    res = await _run_command_internal(text, input_mode="TEXT", source="TELEGRAM")
    return str(res.get("voice_response", "Executed, sir."))


async def _telegram_handle_gate(gate_id: str, decision: str) -> str:
    res = await _resolve_gate_and_resume(gate_id, PermissionResolution(decision), resolved_by="TELEGRAM")
    if res.get("success"):
        return f"Gate {gate_id[:8]} {decision}."
    return str(res.get("error", "Unable to resolve gate."))


async def _telegram_handle_call(reason: str) -> str:
    res = await call_bridge.place_outbound_call(reason, bypass_budget=True)
    return f"Call status: {res.get('status', 'INITIATED')}"


_wire_subsystems()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global _window_push_task, _computer_use_transient_count, _computer_use_persistent_session
    _computer_use_transient_count = 0
    _computer_use_persistent_session = False
    # Inject Antigravity IDE activity hooks into ~/.gemini/config/hooks.json
    try:
        from adapters import inject_antigravity_hooks
        inject_antigravity_hooks()
    except Exception:
        pass
    await presence_monitor.start()
    await hook_engine.start()
    await watcher_supervisor.start_all()
    await notification_router.telegram.start_polling()
    await homelab_watchdog.start()
    if os.environ.get("NOLAN_ENABLE_CLIPBOARD_POLL") == "1":
        await clipboard_pipe.start()
    _window_push_task = asyncio.create_task(_window_delta_broadcaster())
    try:
        yield
    finally:
        if _window_push_task and not _window_push_task.done():
            _window_push_task.cancel()
        _computer_use_transient_count = 0
        _computer_use_persistent_session = False
        await clipboard_pipe.stop()
        await computer_use.shutdown()
        await homelab_watchdog.stop()
        await notification_router.stop()
        await watcher_supervisor.stop_all()
        await hook_engine.stop()
        await presence_monitor.stop()


app = FastAPI(
    title="Project J.A.R.V.I.S. Autonomous Daemon",
    version="2.0.0",
    description="Hydrogen-Orchestrated Autonomous Desktop AI, Hook Engine & Real-Time Voice Calling Daemon",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_origin_regex=r"^(chrome-extension://[a-z]{32}|http://(localhost|127\.0\.0\.1)(:\d+)?)$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Public Tunnel Security Isolation Middleware ---
PUBLIC_TUNNEL_ALLOWED_PREFIXES = (
    "/api/v1/hooks/webhook/",
    "/api/v1/siri/webhook",
    "/api/v1/voice/twilio/",
    "/api/v1/comms/twilio/",
    "/ws/twilio/media/",
)


def _is_forwarded_headers(headers: Any) -> bool:
    return bool(
        headers.get("cf-connecting-ip")
        or headers.get("x-forwarded-host")
        or headers.get("x-forwarded-for")
    )


def _has_valid_bearer(headers: Any) -> bool:
    expected_bearer = keyring_bridge.get_secret("JARVIS_API_BEARER_TOKEN")
    auth_header = headers.get("authorization", "")
    if not expected_bearer or not auth_header.startswith("Bearer "):
        return False
    return hmac.compare_digest(auth_header[7:], expected_bearer)


def _effective_public_url(request: Request) -> str:
    public_raw = keyring_bridge.get_secret("JARVIS_PUBLIC_URL")
    if public_raw and _is_forwarded_headers(request.headers):
        host = public_raw.replace("https://", "").replace("http://", "").rstrip("/")
        q = f"?{request.url.query}" if request.url.query else ""
        return f"https://{host}{request.url.path}{q}"
    return str(request.url)


@app.middleware("http")
async def ingress_guard_middleware(request: Request, call_next):
    """
    Blocks private admin/credential/command endpoints if traffic arrives via a public
    reverse tunnel (Cloudflare Tunnel / Tailscale Funnel) without a valid bearer token.
    """
    path = request.url.path
    if _is_forwarded_headers(request.headers) and not any(path.startswith(p) for p in PUBLIC_TUNNEL_ALLOWED_PREFIXES):
        if not _has_valid_bearer(request.headers):
            return JSONResponse(
                status_code=403,
                content={"detail": "Forbidden over public tunnel ingress. Use signed webhook endpoints or valid Bearer token."},
            )
    return await call_next(request)


@app.get("/health")
async def health_check():
    return {
        "status": "ONLINE",
        "service": "J.A.R.V.I.S. Autonomous Orchestrator Daemon",
        "version": "2.0.0",
        "port": 8420,
        "active_hud_clients": len(manager.active_connections),
        "presence": presence_monitor.state.value,
        "autonomy_paused": hook_engine.global_paused,
        "active_hooks": sum(1 for h in hook_engine.list_hooks() if h.get("enabled")),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.websocket("/ws/hud")
async def hud_websocket_endpoint(websocket: WebSocket):
    if _is_forwarded_headers(websocket.headers) and not _has_valid_bearer(websocket.headers):
        await websocket.close(code=1008, reason="Forbidden over public tunnel ingress")
        return
    await manager.connect(websocket)
    budget = await db.run(db.get_token_budget_summary)
    try:
        await websocket.send_json({
            "event_type": "handshake.ready",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "payload": {
                "persona": "J.A.R.V.I.S. 2.0.0",
                "mcp_servers": mcp_pool.list_servers(),
                "lighting": active_lighting.model_dump(),
                "pending_gates": [g.model_dump(mode="json") for g in permission_engine.pending_gates.values()],
                "active_window": window_tracker.get_active_window(),
                "presence": presence_monitor.snapshot(),
                "hooks": hook_engine.list_hooks(),
                "watchers": watcher_supervisor.list_statuses(),
                "token_budget": budget,
                "autonomy_paused": hook_engine.global_paused,
            },
        })
        while True:
            data = await websocket.receive_text()
            try:
                msg = json.loads(data)
            except Exception:
                continue
            if isinstance(msg, dict) and msg.get("action") == "ping":
                await websocket.send_json({"event_type": "pong", "timestamp": datetime.now(timezone.utc).isoformat()})
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(websocket)


# --- Core Command, DAG, Abort & Permission Endpoints ---

@app.post("/api/v1/command")
async def execute_command(req: CommandRequest):
    return await _run_command_internal(
        prompt=req.prompt,
        input_mode=req.input_mode.value,
        session_id=req.session_id,
        file_attachments=req.file_attachments,
        source="COMMAND",
    )


@app.post("/api/v1/abort")
async def emergency_abort_agents():
    global _computer_use_persistent_session
    # Trigger synchronous abort signal first so any OS input injection halts immediately (< 50ms)
    permission_engine.trigger_abort()
    async with _computer_use_exec_lock:
        _computer_use_persistent_session = False
        await computer_use.stop_pip_stream()
    abort_stats = await dag_executor.abort_all()
    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "ABORTED",
        "scope": "ALL_SUBAGENTS_AND_ACTIVE_DAGS",
        **abort_stats,
    }
    await manager.broadcast("computer_use.status", computer_use.get_ghost_status())
    await manager.broadcast("agent.aborted", payload)
    return {
        "success": True,
        "status": "ABORTED",
        "message": "Authoritative abort executed. Active tasks and subprocesses cancelled.",
        **abort_stats,
        "timestamp": payload["timestamp"],
    }


@app.post("/api/v1/permissions/{gate_id}/resolve")
async def resolve_permission(gate_id: str, req: PermissionResolveRequest):
    outcome = await _resolve_gate_and_resume(
        gate_id=gate_id,
        resolution=req.resolution,
        passkey=req.passkey,
        resolved_by=req.resolved_by,
    )
    if not outcome.get("success"):
        raise HTTPException(status_code=400, detail=outcome.get("error"))
    return outcome


@app.post("/api/v1/protocols/{protocol_id}/trigger")
async def trigger_macro_protocol(protocol_id: ProtocolId, payload: Optional[Dict[str, Any]] = None):
    res = await protocol_engine.execute_protocol(protocol_id, payload or {})
    await manager.broadcast("protocol.executed", res)
    return res


@app.post("/api/v1/siri/webhook")
async def siri_webhook(request: Request, x_siri_signature: Optional[str] = Header(None)):
    raw_body = await request.body()
    try:
        payload = json.loads(raw_body.decode("utf-8")) if raw_body else {}
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload.")

    is_forwarded = _is_forwarded_headers(request.headers)
    has_secret = bool(keyring_bridge.get_secret("SIRI_HMAC_SECRET"))
    siri_bridge = mcp_pool.bridges["siri_bridge"]
    sig_valid = siri_bridge.verify_signature(raw_body, x_siri_signature or "")

    if (has_secret or is_forwarded) and not sig_valid:
        raise HTTPException(status_code=401, detail="Invalid X-Siri-Signature HMAC.")

    transcript = payload.get("voice_transcript", "")
    focus_mode = payload.get("ios_focus_mode", "Normal")
    battery = payload.get("battery_level", 1.0)

    if "heading back" in transcript.lower() or "5 minutes" in transcript.lower():
        res = await protocol_engine.execute_protocol(ProtocolId.SIRI_DESK_PREWARM)
    else:
        res = await _run_command_internal(transcript, input_mode="SIRI", source="SIRI")

    return {
        "status": "RECEIVED",
        "device": "iPhone",
        "battery": battery,
        "focus_mode": focus_mode,
        "signature_verified": sig_valid,
        "response": res,
    }


# --- Autonomous Hooks, Presence, Watchers, Notifications & Hydrogen Budget Endpoints ---

@app.get("/api/v1/autonomy/status")
async def get_autonomy_status():
    budget = await db.run(db.get_token_budget_summary)
    hooks = hook_engine.list_hooks()
    return {
        "presence": presence_monitor.snapshot(),
        "autonomy_paused": hook_engine.global_paused,
        "hooks_total": len(hooks),
        "hooks_enabled": sum(1 for h in hooks if h.get("enabled")),
        "watchers": watcher_supervisor.list_statuses(),
        "token_budget": budget,
        "hydrogen_cache": router.cache.stats(),
        "quiet_hours_active": notification_router.is_quiet_hours(),
        "telegram_active": notification_router.telegram.is_configured(),
    }


@app.post("/api/v1/autonomy/pause")
async def set_autonomy_paused(payload: Dict[str, Any]):
    paused = bool(payload.get("paused", not hook_engine.global_paused))
    hook_engine.global_paused = paused
    await manager.broadcast("autonomy.paused.changed", {"paused": paused})
    return {"success": True, "autonomy_paused": paused}


@app.post("/api/v1/autonomy/presence")
async def set_presence_override(payload: Dict[str, Any]):
    raw_state = payload.get("state")
    if not raw_state or str(raw_state).upper() == "AUTO":
        snap = await presence_monitor.set_manual_override(None)
    else:
        try:
            snap = await presence_monitor.set_manual_override(PresenceState(str(raw_state).upper()))
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid presence state '{raw_state}'.")
    await manager.broadcast("presence.changed", snap)
    return {"success": True, "presence": snap}


@app.get("/api/v1/hooks")
async def list_hooks():
    return {"success": True, "hooks": hook_engine.list_hooks()}


@app.post("/api/v1/hooks")
async def create_or_update_hook(rule: HookRule):
    saved = hook_engine.upsert_hook(rule)
    await manager.broadcast("hook.updated", saved.model_dump(mode="json"))
    return {"success": True, "hook": saved.model_dump(mode="json")}


@app.post("/api/v1/hooks/{hook_id}/toggle")
async def toggle_hook(hook_id: str, payload: Dict[str, Any]):
    enabled = bool(payload.get("enabled", True))
    ok = hook_engine.set_enabled(hook_id, enabled)
    if not ok:
        raise HTTPException(status_code=404, detail="Hook not found.")
    await manager.broadcast("hook.toggled", {"hook_id": hook_id, "enabled": enabled})
    return {"success": True, "hook_id": hook_id, "enabled": enabled}


@app.post("/api/v1/hooks/{hook_id}/trigger")
async def manually_trigger_hook(hook_id: str, payload: Optional[Dict[str, Any]] = None):
    hooks = {h["id"]: h for h in hook_engine.list_hooks()}
    if hook_id not in hooks:
        raise HTTPException(status_code=404, detail="Hook not found.")
    res = await hook_engine.trigger_webhook(hook_id, payload or {"reason": "Manual test trigger"}, force=True)
    return {"success": True, "run": res}


@app.post("/api/v1/hooks/{hook_id}/snooze")
async def snooze_hook(hook_id: str, payload: Optional[Dict[str, Any]] = None):
    minutes = int((payload or {}).get("minutes", 60))
    ok = hook_engine.snooze_hook(hook_id, minutes=minutes)
    if not ok:
        raise HTTPException(status_code=404, detail="Hook not found.")
    return {"success": True, "hook_id": hook_id, "snoozed_minutes": minutes}


@app.delete("/api/v1/hooks/{hook_id}")
async def remove_hook(hook_id: str):
    ok = hook_engine.delete_hook(hook_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Hook not found.")
    return {"success": True, "hook_id": hook_id}


@app.get("/api/v1/hooks/runs")
async def get_hook_runs(limit: int = 40, hook_id: Optional[str] = None):
    runs = await db.run(db.list_hook_runs, limit, hook_id)
    return {"success": True, "runs": runs}


@app.post("/api/v1/hooks/webhook/{hook_id}")
async def inbound_hook_webhook(
    hook_id: str,
    request: Request,
    x_jarvis_signature: Optional[str] = Header(None),
    x_hub_signature_256: Optional[str] = Header(None),
):
    raw_body = await request.body()
    sig = x_jarvis_signature or x_hub_signature_256
    is_forwarded = _is_forwarded_headers(request.headers)
    has_secret = bool(keyring_bridge.get_secret("GITHUB_WEBHOOK_SECRET") or keyring_bridge.get_secret("SIRI_HMAC_SECRET"))

    if (is_forwarded or has_secret) and not hook_engine.verify_webhook_signature(hook_id, raw_body, sig):
        raise HTTPException(status_code=401, detail="Invalid webhook HMAC signature.")

    try:
        payload = json.loads(raw_body.decode("utf-8")) if raw_body else {}
    except Exception:
        payload = {"raw": raw_body.decode("utf-8", errors="replace")}

    res = await hook_engine.trigger_webhook(hook_id, payload)
    return {"success": True, "hook_id": hook_id, "result": res}


@app.get("/api/v1/watchers")
async def list_watchers():
    return {"success": True, "watchers": watcher_supervisor.list_statuses()}


@app.post("/api/v1/watchers/{watcher_name}/poll")
async def poll_watcher_now(watcher_name: str):
    res = await watcher_supervisor.trigger_poll(watcher_name)
    if not res.get("success"):
        raise HTTPException(status_code=404, detail=res.get("error"))
    return res


@app.get("/api/v1/notifications")
async def list_notifications(limit: int = 40):
    items = await db.run(db.list_notifications, limit)
    return {"success": True, "notifications": items}


@app.post("/api/v1/notifications/{notification_id}/ack")
async def ack_notification(notification_id: str):
    ok = await notification_router.acknowledge(notification_id, ack_by="HUD")
    if not ok:
        raise HTTPException(status_code=404, detail="Notification not found.")
    return {"success": True, "id": notification_id}


@app.post("/api/v1/notifications/test")
async def send_test_notification(payload: Optional[Dict[str, Any]] = None):
    p = payload or {}
    sev = NotificationSeverity(str(p.get("severity", "NORMAL")).upper())
    rec = await notification_router.dispatch(
        title=p.get("title", "J.A.R.V.I.S. Diagnostic Ping"),
        body=p.get("body", "Autonomous notification router is online and operational, sir."),
        severity=sev,
        schedule_escalation=False,
    )
    return {"success": True, "notification": rec}


@app.get("/api/v1/hydrogen/budget")
async def get_hydrogen_budget():
    budget = await db.run(db.get_token_budget_summary)
    return {"success": True, "budget": budget, "cache": router.cache.stats()}


# --- Real-Time Voice Calling (Twilio Voice Media Streams <-> Gemini 3.8 Live) ---

@app.get("/api/v1/voice/calls")
async def list_voice_calls(limit: int = 25):
    calls = await db.run(db.list_voice_calls, limit)
    return {"success": True, "calls": calls}


@app.post("/api/v1/voice/call")
async def trigger_outbound_voice_call(payload: Optional[Dict[str, Any]] = None):
    p = payload or {}
    reason = str(p.get("reason", "Manual status briefing requested from J.A.R.V.I.S. HUD."))
    bypass = bool(p.get("bypass_budget", True))
    to_number = p.get("to_number")
    return await call_bridge.place_outbound_call(reason=reason, metadata=p.get("metadata"), to_number=to_number, bypass_budget=bypass)


@app.api_route("/api/v1/voice/twilio/twiml/{call_id}", methods=["GET", "POST"])
async def twilio_outbound_twiml(call_id: str, token: Optional[str] = None):
    if not call_bridge.validate_stream_token(call_id, token):
        raise HTTPException(status_code=401, detail="Invalid or expired call stream token.")
    xml = call_bridge.build_twiml(call_id, token or "")
    return Response(content=xml, media_type="application/xml")


@app.post("/api/v1/voice/twilio/inbound")
async def twilio_inbound_call(request: Request, x_twilio_signature: Optional[str] = Header(None)):
    form = dict(await request.form())
    has_auth_token = bool(keyring_bridge.get_secret("TWILIO_AUTH_TOKEN"))
    if has_auth_token or _is_forwarded_headers(request.headers):
        if not has_auth_token or not call_bridge.verify_twilio_signature(_effective_public_url(request), form, x_twilio_signature):
            raise HTTPException(status_code=403, detail="Invalid or unconfigured X-Twilio-Signature.")

    caller = str(form.get("From", "")).strip()
    allowed_user = keyring_bridge.get_secret("USER_PHONE_NUMBER")
    if allowed_user and (not caller or caller != allowed_user):
        reject_xml = '<?xml version="1.0" encoding="UTF-8"?><Response><Say>Unauthorized caller. Goodbye.</Say><Hangup/></Response>'
        return Response(content=reject_xml, media_type="application/xml")

    call_id = f"call-{secrets.token_hex(5)}"
    token = call_bridge.register_call_context(call_id, "INBOUND", "Inbound call from user", {"from_number": caller})
    await db.run(db.upsert_voice_call, {
        "id": call_id,
        "twilio_call_sid": form.get("CallSid"),
        "direction": "INBOUND",
        "to_number": caller,
        "reason": "Inbound user voice call",
        "status": "IN_PROGRESS",
        "transcript": [],
        "tools_invoked": [],
        "duration_sec": 0.0,
    })
    xml = call_bridge.build_twiml(call_id, token)
    return Response(content=xml, media_type="application/xml")


@app.post("/api/v1/comms/twilio/sms")
async def twilio_inbound_sms(request: Request, x_twilio_signature: Optional[str] = Header(None)):
    form = dict(await request.form())
    has_auth_token = bool(keyring_bridge.get_secret("TWILIO_AUTH_TOKEN"))
    if has_auth_token or _is_forwarded_headers(request.headers):
        if not has_auth_token or not call_bridge.verify_twilio_signature(_effective_public_url(request), form, x_twilio_signature):
            raise HTTPException(status_code=403, detail="Invalid or unconfigured X-Twilio-Signature.")

    sender = str(form.get("From", "")).strip()
    allowed_user = keyring_bridge.get_secret("USER_PHONE_NUMBER")
    if allowed_user and (not sender or sender != allowed_user):
        raise HTTPException(status_code=403, detail="Unauthorized SMS sender.")

    body = str(form.get("Body", "")).strip()
    parts = body.split()
    reply = "Command received, sir."
    if len(parts) >= 2 and parts[0].upper() in ("APPROVE", "DENY"):
        dec = PermissionResolution.APPROVED if parts[0].upper() == "APPROVE" else PermissionResolution.DENIED
        passkey = parts[2] if len(parts) >= 3 else None
        out = await _resolve_gate_and_resume(parts[1], dec, passkey=passkey, resolved_by="SMS")
        reply = f"Gate {parts[1][:8]} {dec.value}." if out.get("success") else str(out.get("error", "Gate error."))
    elif body:
        res = await _run_command_internal(body, input_mode="TEXT", source="SMS")
        reply = str(res.get("voice_response", "Executed."))

    safe_reply = html.escape(reply[:300])
    xml = f'<?xml version="1.0" encoding="UTF-8"?><Response><Message>{safe_reply}</Message></Response>'
    return Response(content=xml, media_type="application/xml")


@app.websocket("/ws/twilio/media/{call_id}")
async def twilio_media_stream_ws(websocket: WebSocket, call_id: str, token: Optional[str] = None):
    if not call_bridge.consume_stream_token(call_id, token):
        await websocket.close(code=1008, reason="Unauthorized or expired stream token")
        return
    await call_bridge.handle_twilio_media_stream(websocket, call_id)


# --- PRD 1 & PRD 2: Neon Orchestrator, Hydrogen Fleet, Dia Bridge & Ephemeral Live Tokens ---

@app.post("/api/v1/neon/dispatch")
async def neon_dispatch_orchestration(payload: Dict[str, Any]):
    """Deep-Path Neon Orchestrator entry point invoked by Gemini Live `dispatch_orchestration` or HUD."""
    goal = str(payload.get("goal", "")).strip()
    if not goal:
        raise HTTPException(status_code=400, detail="Field 'goal' is required.")
    page_context = payload.get("context")
    return await neon_orchestrator.dispatch(goal=goal, page_context=str(page_context) if page_context else None)


@app.get("/api/v1/neon/skills")
async def list_neon_skills(refresh: bool = False):
    if refresh:
        skill_loader.refresh()
    return {"success": True, "skills": skill_loader.list_metadata()}


@app.get("/api/v1/neon/tools")
async def list_neon_tools(profile: Optional[str] = None):
    return {
        "success": True,
        "native_tools": native_tools.list_tools(),
        "mcp_tools": mcp_hub.list_namespaced_tools(worker_profile=profile),
        "dia_bridge": dia_bridge.status(),
    }


@app.post("/api/v1/voice/ephemeral_token")
async def mint_gemini_live_ephemeral_token():
    """
    Mints a single-use short-lived Gemini 3.8 Live ephemeral token from the local Windows DPAPI
    GEMINI_API_KEY so browsers and the Dia extension never hold raw API keys in memory.
    Localhost/Tailscale-only (blocked over public tunnel by IngressGuardMiddleware).
    """
    api_key = keyring_bridge.get_secret("GEMINI_API_KEY")
    if not api_key:
        return {
            "success": False,
            "fallback_mode": "BYOK_REQUIRED",
            "model": "gemini-3.8-live",
            "detail": "GEMINI_API_KEY not set in Windows DPAPI vault. Use BYOK or run `.\\nolan.ps1 set-key GEMINI_API_KEY <key>`.",
        }
    try:
        from google import genai as _genai
        client = _genai.Client(api_key=api_key, http_options={"api_version": "v1alpha"})
        tok = await asyncio.to_thread(
            client.auth_tokens.create,
            config={
                "uses": 1,
                "live_connect_constraints": {
                    "model": "gemini-3.8-live",
                    "config": {"response_modalities": ["AUDIO"]},
                },
            },
        )
        token_name = getattr(tok, "name", None) or (tok.get("name") if isinstance(tok, dict) else None)
        if not token_name:
            raise RuntimeError("Empty ephemeral token returned by Gemini API.")
        return {
            "success": True,
            "token": token_name,
            "is_ephemeral": True,
            "model": "gemini-3.8-live",
            "expires_in_sec": 300,
        }
    except Exception as exc:
        return {
            "success": False,
            "fallback_mode": "BYOK_REQUIRED",
            "model": "gemini-3.8-live",
            "detail": f"Ephemeral token creation unavailable: {exc}",
        }


@app.websocket("/ws/live/audio")
async def live_audio_websocket(websocket: WebSocket):
    """Bidirectional PCM/control WebSocket between @nolan/orb-core and daemon Gemini Live bridge."""
    if _is_forwarded_headers(websocket.headers) and not _has_valid_bearer(websocket.headers):
        await websocket.close(code=1008, reason="Forbidden over public tunnel ingress")
        return
    await gemini_live_session.handle_audio_websocket(websocket)


@app.post("/api/v1/live/dispatch")
async def live_dispatch_job(payload: Dict[str, Any]):
    """Non-blocking tool-call receiver invoked by Gemini Live (`dispatch_nolan_job`)."""
    intent = str(payload.get("intent") or payload.get("goal") or "").strip()
    if not intent:
        raise HTTPException(status_code=400, detail="Field 'intent' (or 'goal') is required.")
    job = await gemini_live_session.dispatch_job(
        goal=intent,
        domain=str(payload.get("domain") or "general"),
        priority=str(payload.get("priority") or "normal"),
        context=str(payload["context"]) if payload.get("context") else None,
    )
    return {"success": True, "job": job.model_dump(mode="json")}


@app.get("/api/v1/live/jobs")
async def list_live_jobs(limit: int = 25):
    return {"success": True, "jobs": gemini_live_session.list_jobs(limit=limit)}


@app.get("/api/v1/live/jobs/{job_id}")
async def get_live_job(job_id: str):
    job = gemini_live_session.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    return {"success": True, "job": job.model_dump(mode="json")}


@app.post("/api/v1/jobs/{job_id}/narrate")
async def narrate_live_job(job_id: str, payload: Optional[Dict[str, Any]] = None):
    custom = str((payload or {}).get("summary") or "").strip() or None
    narration = await gemini_live_session.narrate_job(job_id, custom_summary=custom)
    if not narration:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    return {"success": True, **narration}


@app.get("/api/v1/homelab/status")
async def get_homelab_status(probe: bool = False):
    snap = await homelab_watchdog.probe_once() if probe else homelab_watchdog.get_snapshot()
    return {"success": True, "homelab": snap.model_dump(mode="json")}


@app.post("/api/v1/homelab/routing")
async def set_homelab_routing(payload: Dict[str, Any]):
    raw_policy = str(payload.get("policy") or "").strip().upper()
    try:
        policy = RoutingPolicy(raw_policy)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid routing policy. Expected LOCAL_FIRST, HYBRID_BALANCED, or CLOUD_ONLY.",
        )
    snap = homelab_watchdog.set_routing_policy(policy)
    router.set_homelab_state(
        available=bool(snap.online and not snap.circuit_open),
        policy=policy.value,
    )
    await manager.broadcast("homelab.status.update", snap.model_dump(mode="json"))
    return {"success": True, "homelab": snap.model_dump(mode="json")}


@app.websocket("/ws/dia")
async def dia_extension_bridge_ws(websocket: WebSocket):
    """Bi-directional WebSocket bridge connecting Dia MV3 background service worker to Neon."""
    if _is_forwarded_headers(websocket.headers) and not _has_valid_bearer(websocket.headers):
        await websocket.close(code=1008, reason="Forbidden over public tunnel ingress")
        return
    origin = (websocket.headers.get("origin") or "").strip()
    # Prevent CSWSH from arbitrary websites: require chrome-extension:// origin or valid Bearer token
    if origin and not origin.startswith("chrome-extension://") and not _has_valid_bearer(websocket.headers):
        await websocket.close(code=1008, reason="Unauthorized Origin for Dia extension bridge")
        return
    await dia_bridge.handle_websocket(websocket)


# --- Existing IoT, MCP, Credentials, Telemetry, Git, Context, Memory, Voice & Workspace Endpoints ---

@app.get("/api/v1/telemetry/iot")
async def get_iot_telemetry():
    return {
        "lighting": active_lighting.model_dump(),
        "devices": [
            {"name": "Philips Hue Bridge", "status": "ONLINE", "type": "LAN"},
            {"name": "Home Assistant Matter Hub", "status": "ONLINE", "type": "MATTER"},
            {"name": "iPhone (Tailscale / Push)", "status": "CONNECTED", "battery": "88%"},
        ],
    }


@app.post("/api/v1/telemetry/iot/lighting")
async def set_iot_lighting(state: LightingState):
    global active_lighting
    active_lighting = state
    await mcp_pool.call_tool("mcp-smart-home", "set_lighting", state.model_dump())
    await manager.broadcast("iot.telemetry.update", {"lighting": state.model_dump()})
    return {"success": True, "lighting": state.model_dump()}


@app.get("/api/v1/mcp/servers")
async def get_mcp_servers():
    return mcp_pool.list_servers()


@app.post("/api/v1/mcp/{server_name}/call")
async def call_mcp_tool(server_name: str, payload: Dict[str, Any]):
    tool_name = payload.get("tool_name", "")
    arguments = payload.get("arguments", {})
    return await mcp_pool.call_tool(server_name, tool_name, arguments)


@app.get("/api/v1/credentials/status")
async def get_credentials_status():
    return keyring_bridge.list_keys()


@app.post("/api/v1/credentials/{key_name}")
async def set_credential(key_name: str, payload: Dict[str, str]):
    secret = payload.get("secret", "")
    if not secret:
        raise HTTPException(status_code=400, detail="Secret value cannot be empty.")
    keyring_bridge.set_secret(key_name, secret)
    return {"success": True, "key_name": key_name, "status": "ENCRYPTED_IN_DPAPI_VAULT"}


@app.get("/api/v1/permissions/pin")
async def get_away_voice_pin():
    """Returns the current rotating 4-digit voice confirmation PIN for AWAY Tier-2 gates (localhost-only)."""
    return {"success": True, **permission_engine.get_away_pin_status()}


@app.post("/api/v1/permissions/pin/rotate")
async def rotate_away_voice_pin(ttl_sec: int = 120):
    return {"success": True, **permission_engine.rotate_away_pin(ttl_sec=ttl_sec)}


@app.post("/api/v1/context/screen")
async def capture_screen_context():
    return await asyncio.to_thread(screen_capture.capture_active_window)


@app.get("/api/v1/context/screen/stream/status")
async def get_screen_stream_status():
    return {"success": True, **screen_capture.get_ambient_stream_status()}


@app.post("/api/v1/context/screen/stream/toggle")
async def toggle_screen_stream(payload: Dict[str, Any]):
    enabled = bool(payload.get("enabled", False))
    status = screen_capture.set_ambient_stream_enabled(enabled)
    await manager.broadcast("context.screen.stream", status)
    return {"success": True, **status}


@app.post("/api/v1/context/screen/stream/frame")
async def capture_screen_stream_frame():
    return await asyncio.to_thread(screen_capture.capture_differential_frame)


# --- Ghost Desktop Computer Use, 2 fps PiP & Take Over Endpoints ---

class GhostSessionRequest(BaseModel):
    action: str = "start"
    preferred_mode: str = "virtual_desktop"
    probe_override: Optional[bool] = None
    window_title: Optional[str] = None


async def _handle_ghost_stream_control(req: Optional[GhostSessionRequest] = None) -> Dict[str, Any]:
    global _computer_use_persistent_session
    body = req or GhostSessionRequest()
    act = (body.action or "start").strip().lower()
    async with _computer_use_exec_lock:
        if act == "stop":
            _computer_use_persistent_session = False
            status = computer_use.stop_ghost_session(reason="manual_stop", schedule_status=False)
            await computer_use.stop_pip_stream()
            await manager.broadcast("computer_use.status", status)
            return {"success": True, **status}

        status = computer_use.start_ghost_session(
            preferred_mode=body.preferred_mode,
            probe_override=body.probe_override,
            window_title=body.window_title,
            schedule_status=False,
        )
        if status.get("aborted") or not status.get("active"):
            _computer_use_persistent_session = False
            await computer_use.stop_pip_stream()
            await manager.broadcast("computer_use.status", status)
            return {"success": False, **status}

        _computer_use_persistent_session = True
        await computer_use.start_pip_stream()
        await manager.broadcast("computer_use.status", status)
        return {"success": True, **status}


@app.get("/api/v1/computer_use/status")
async def get_computer_use_status():
    return {"success": True, **computer_use.get_ghost_status()}


@app.get("/api/v1/computer_use/stream")
async def get_computer_use_stream(max_width: int = 640):
    status = computer_use.get_ghost_status()
    frame = await asyncio.to_thread(screen_capture.capture_pip_frame, max_width=max_width)
    return {
        "success": True,
        **status,
        "frame": frame,
        "image_b64": frame.get("image_b64"),
        "mime_type": frame.get("mime_type", "image/png"),
    }


@app.post("/api/v1/computer_use/stream")
async def control_computer_use_stream(req: Optional[GhostSessionRequest] = None):
    return await _handle_ghost_stream_control(req)


@app.post("/api/v1/computer_use/ghost")
async def manage_ghost_desktop_session(req: Optional[GhostSessionRequest] = None):
    return await _handle_ghost_stream_control(req)


@app.post("/api/v1/computer_use/takeover")
async def takeover_computer_use():
    global _computer_use_persistent_session
    async with _computer_use_exec_lock:
        _computer_use_persistent_session = False
        status = computer_use.take_over(schedule_status=False)
        await computer_use.stop_pip_stream()
        await manager.broadcast("computer_use.status", status)
        return {"success": True, **status}


@app.post("/api/v1/computer_use/execute")
async def execute_computer_use_action(req: ComputerActionRequest):
    global _computer_use_transient_count, _computer_use_persistent_session
    if computer_use.is_aborted():
        return await computer_use.execute_action(req)

    effective_payload = computer_use.effective_payload(req)

    classification = permission_engine.classify_computer_action(
        action_type=req.action_type,
        target_label=req.target_label,
        window_title=req.window_title,
        payload=effective_payload,
    )
    tier = classification["tier"]

    if classification.get("hard_blocked") or tier in (
        PermissionTier.TIER_2_AMBER,
        PermissionTier.TIER_3_CRITICAL,
    ):
        res = await computer_use.execute_action(req)
        if res.get("status") == "WAITING_APPROVAL" and res.get("gate_id"):
            gate = permission_engine.pending_gates.get(res["gate_id"])
            if gate is not None:
                await manager.broadcast("permission.gate.pending", gate.model_dump(mode="json"))
        return res

    keep_session = bool((req.payload or {}).get("keep_session", False))
    async with _computer_use_exec_lock:
        if computer_use.is_aborted():
            return await computer_use.execute_action(req)

        currently_active = bool(computer_use.get_ghost_status().get("active"))
        if _computer_use_transient_count == 0:
            _computer_use_persistent_session = currently_active
        _computer_use_transient_count += 1
        if keep_session:
            _computer_use_persistent_session = True

        if not currently_active:
            ghost_status = computer_use.start_ghost_session(
                preferred_mode=req.preferred_mode or "virtual_desktop",
                window_title=req.window_title or None,
                schedule_status=False,
            )
            if ghost_status.get("aborted") or not ghost_status.get("active"):
                _computer_use_transient_count = max(0, _computer_use_transient_count - 1)
                return await computer_use.execute_action(req)
            await computer_use.start_pip_stream()
            await manager.broadcast("computer_use.status", ghost_status)
        else:
            ghost_status = computer_use.get_ghost_status()

    res: Dict[str, Any] = {}
    try:
        res = await computer_use.execute_action(req)
        res["ghost_mode"] = ghost_status["mode"]
        res["target_desktop"] = ghost_status["target_desktop"]
        return res
    finally:
        async with _computer_use_exec_lock:
            _computer_use_transient_count = max(0, _computer_use_transient_count - 1)
            should_stop = bool(res.get("aborted")) or (
                _computer_use_transient_count == 0 and not _computer_use_persistent_session
            )
            if should_stop:
                _computer_use_persistent_session = False
                end_status = computer_use.stop_ghost_session(
                    reason="aborted" if res.get("aborted") else "action_complete",
                    schedule_status=False,
                )
                await computer_use.stop_pip_stream()
                await manager.broadcast("computer_use.status", end_status)


@app.post("/api/v1/glazewm/tile")
async def trigger_glazewm_tiling():
    return await asyncio.to_thread(glazewm.tile_deep_engineering_split)


@app.get("/api/v1/telemetry/hardware")
async def get_hardware_telemetry():
    return await asyncio.to_thread(hardware_monitor.get_system_summary)


@app.get("/api/v1/telemetry/active_window")
async def get_active_window_telemetry():
    return await asyncio.to_thread(window_tracker.get_active_window)


@app.get("/api/v1/git/diff")
async def get_working_tree_diff():
    return await asyncio.to_thread(git_engine.get_diff)


@app.get("/api/v1/git/commits")
async def get_recent_git_commits(limit: int = 5):
    return await asyncio.to_thread(git_engine.get_recent_commits, limit)


@app.post("/api/v1/git/revert")
async def revert_working_tree():
    return await asyncio.to_thread(git_engine.revert_working_tree)


@app.post("/api/v1/context/slice")
async def slice_code_context(payload: Dict[str, Any]):
    code = payload.get("code", "")
    lang = payload.get("language", "python")
    symbols = payload.get("target_symbols")
    if lang == "python":
        return ast_slicer.slice_python(code, target_symbols=symbols)
    return ast_slicer.slice_typescript(code, target_symbols=symbols)


@app.get("/api/v1/memories")
async def list_memories(namespace: Optional[str] = None, query: Optional[str] = None):
    return await db.run(db.list_episodic_memories, namespace, query)


@app.get("/api/v1/memories/search")
async def search_memories_semantic(q: str, namespace: Optional[str] = None, top_k: int = 5):
    if not q.strip():
        raise HTTPException(status_code=400, detail="Query parameter 'q' is required.")
    return await db.run(db.search_episodic_memories, q.strip(), namespace, top_k)


@app.post("/api/v1/memories")
async def add_memory(payload: Dict[str, Any]):
    namespace = payload.get("namespace", "PERSONAL")
    fact = payload.get("fact_text", "")
    confidence = payload.get("confidence", 1.0)
    if not fact:
        raise HTTPException(status_code=400, detail="fact_text is required.")
    mem_id = await db.run(db.add_episodic_memory, namespace, fact, confidence)
    return {"success": True, "id": mem_id, "status": "STORED_IN_VAULT"}


@app.delete("/api/v1/memories/{mem_id}")
async def delete_memory(mem_id: str):
    deleted = await db.run(db.delete_episodic_memory, mem_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Memory record not found.")
    return {"success": True, "id": mem_id, "status": "DELETED"}


@app.get("/api/v1/voice/providers")
async def get_voice_providers():
    has_wispr_key = bool(keyring_bridge.get_secret("WISPR_FLOW_API_KEY"))
    return {
        "active_engine": stt_engine.active_engine.value,
        "providers": [
            {
                "id": VoiceEngineType.WISPR_FLOW.value,
                "name": "Wispr Flow",
                "mode": "Context-Aware Auto-Editing Dictation",
                "has_api_key": has_wispr_key,
                "features": [
                    "Filler Word Elimination (um, uh, like)",
                    "Spoken Self-Correction Resolution",
                    "Active Application Context Biasing",
                    "Technical Vocabulary Boosting",
                ],
            },
            {
                "id": VoiceEngineType.FASTER_WHISPER.value,
                "name": "Faster-Whisper Large-v3-Turbo",
                "mode": "Offline Local Whisper",
                "has_api_key": True,
                "features": [
                    "Zero Cloud Latency",
                    "Local GPU / CPU Inference",
                    "Sub-30ms Acoustic Transcription",
                ],
            },
        ],
    }


@app.post("/api/v1/voice/provider")
async def set_voice_provider(payload: Dict[str, str]):
    engine_str = payload.get("engine", "").upper()
    try:
        engine_type = VoiceEngineType(engine_str)
        stt_engine.set_engine(engine_type)
        await manager.broadcast("voice.provider.switched", {"active_engine": engine_type.value})
        return {"success": True, "active_engine": engine_type.value}
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid voice engine '{engine_str}'. Choose WISPR_FLOW or FASTER_WHISPER.")


@app.post("/api/v1/voice/auto_edit")
async def auto_edit_speech_text(payload: Dict[str, Any]):
    raw_text = payload.get("text", "")
    win_info = await asyncio.to_thread(window_tracker.get_active_window)
    context = WisprFlowContext(
        active_app=win_info.get("process_name", "Desktop"),
        window_title=win_info.get("title", "Workspace"),
    )
    clean_text = wispr_flow_engine.auto_edit_speech(raw_text, context)
    return {
        "success": True,
        "clean_text": clean_text,
        "raw_text": raw_text,
        "context_applied": {"app": context.active_app, "title": context.window_title},
    }


@app.post("/api/v1/voice/transcribe")
async def transcribe_audio_payload(payload: Dict[str, Any]):
    audio_b64 = payload.get("audio_b64", "")
    audio_bytes = b""
    if audio_b64:
        try:
            audio_bytes = base64.b64decode(audio_b64)
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid base64 audio payload.")
    win_info = await asyncio.to_thread(window_tracker.get_active_window)
    context = WisprFlowContext(
        active_app=win_info.get("process_name", "Desktop"),
        window_title=win_info.get("title", "Workspace"),
    )
    return await stt_engine.transcribe(audio_bytes, context=context)


@app.get("/api/v1/workspace/projects")
async def list_workspace_projects():
    """Lists real Antigravity projects in the environment with git branch, dirty status, and tech stack."""
    projects = await asyncio.to_thread(workspace_service.list_antigravity_projects)
    return {
        "success": True,
        "total": len(projects),
        "projects": projects,
        "active_root": str(workspace_service.root_dir),
    }


@app.post("/api/v1/workspace/projects/select")
async def select_workspace_project(payload: Dict[str, Any]):
    """Switches active workspace to inspect in the HUD (tree, diff, commits)."""
    target_path = payload.get("path", "")
    if not target_path:
        raise HTTPException(status_code=400, detail="Missing required 'path' field.")
    try:
        selection = await asyncio.to_thread(workspace_service.set_active_workspace, target_path)
        git_engine.repo_path = str(workspace_service.root_dir)
        return selection
    except FileNotFoundError as fnf:
        raise HTTPException(status_code=404, detail=str(fnf))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/workspace/projects/open")
async def open_project_in_editor(payload: Dict[str, Any]):
    """Opens target project directory in the OS / Antigravity editor."""
    target_path = payload.get("path", "")
    if not target_path:
        raise HTTPException(status_code=400, detail="Missing required 'path' field.")
    return await asyncio.to_thread(workspace_service.open_in_antigravity, target_path)


@app.get("/api/v1/workspace/tree")
async def get_workspace_tree(subpath: str = "", max_depth: int = 4):
    try:
        return await asyncio.to_thread(workspace_service.get_file_tree, subpath, max_depth)
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate workspace tree: {str(e)}")


@app.get("/api/v1/workspace/file")
async def get_workspace_file_content(path: str):
    if not path:
        raise HTTPException(status_code=400, detail="Missing required 'path' query parameter.")
    try:
        return await asyncio.to_thread(workspace_service.read_file_content, path)
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except FileNotFoundError as fnf:
        raise HTTPException(status_code=404, detail=str(fnf))
    except ValueError as ve:
        raise HTTPException(status_code=413, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read file: {str(e)}")


@app.get("/api/v1/workspace/artifacts")
async def get_workspace_artifacts():
    return {"success": True, "artifacts": await asyncio.to_thread(workspace_service.list_artifacts)}


class BlackboardArtifactWriteRequest(BaseModel):
    thread_id: str
    name: str
    artifact_type: str = "json"
    content: Any
    metadata: Optional[Dict[str, Any]] = None


class CapabilityHeartbeatRequest(BaseModel):
    agent_id: str
    latency_ms: float = 0.0
    online: bool = True
    skills: Optional[List[str]] = None
    display_name: Optional[str] = None
    cost_tier: Optional[str] = None


class ScoutVerifyWorkflowRequest(BaseModel):
    thread_id: Optional[str] = None
    repo_file: str
    target_symbols: Optional[List[str]] = None
    goal: str


class ThreadSnapshotRequest(BaseModel):
    paths: List[str] = Field(default_factory=list)
    ui_actions: Optional[List[Dict[str, Any]]] = None
    repo_path: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class ClipboardDispatchRequest(BaseModel):
    target_capability: str = "local_inference"
    instruction: str = ""
    text: Optional[str] = None


@app.get("/api/v1/artifacts/blackboard/{thread_id}")
async def list_blackboard_thread_artifacts(thread_id: str):
    try:
        artifacts = await asyncio.to_thread(blackboard_vault.list_thread_artifacts, thread_id)
        return {"success": True, "thread_id": thread_id, "artifacts": artifacts}
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))


@app.post("/api/v1/artifacts/blackboard")
async def write_blackboard_artifact(req: BlackboardArtifactWriteRequest):
    try:
        record = await asyncio.to_thread(
            blackboard_vault.write_artifact,
            req.thread_id,
            req.name,
            req.artifact_type,
            req.content,
            req.metadata,
        )
        return {"success": True, **record}
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))


@app.get("/api/v1/agents/capabilities")
async def get_agent_capabilities(skill: Optional[str] = None, max_cost_tier: Optional[str] = None):
    if (skill and skill.strip()) or (max_cost_tier and max_cost_tier.strip()):
        manifests = capability_registry.discover(skill or "", max_cost_tier=max_cost_tier)
        return {"success": True, "capabilities": [serialize_manifest(m) for m in manifests]}
    return {"success": True, "capabilities": capability_registry.list_all()}


@app.post("/api/v1/agents/capabilities/heartbeat")
async def post_agent_capability_heartbeat(req: CapabilityHeartbeatRequest):
    manifest = capability_registry.heartbeat(
        agent_id=req.agent_id,
        latency_ms=req.latency_ms,
        online=req.online,
        skills=req.skills,
        display_name=req.display_name,
        cost_tier=req.cost_tier,
    )
    return {"success": True, "capability": serialize_manifest(manifest)}


@app.post("/api/v1/a2a/send")
async def send_a2a_message(envelope: A2AMessageEnvelope):
    try:
        return await a2a_bus.publish(envelope)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@app.get("/api/v1/a2a/messages")
async def list_a2a_messages_endpoint(
    thread_id: Optional[str] = None,
    limit: int = 50,
    accepted_only: bool = False,
):
    safe_limit = max(1, min(limit, 500))
    messages = await a2a_bus.list_messages(
        thread_id=thread_id,
        limit=safe_limit,
        accepted_only=accepted_only,
    )
    return {"success": True, "messages": messages, "total_count": len(messages)}


@app.get("/api/v1/a2a/threads/{thread_id}")
async def get_a2a_thread_messages(
    thread_id: str,
    limit: int = 100,
    accepted_only: bool = False,
):
    safe_limit = max(1, min(limit, 500))
    messages = await a2a_bus.list_messages(
        thread_id=thread_id,
        limit=safe_limit,
        accepted_only=accepted_only,
    )
    return {
        "success": True,
        "thread_id": thread_id,
        "messages": messages,
        "total_count": len(messages),
    }


@app.post("/api/v1/a2a/workflows/scout_verify")
async def run_a2a_scout_verify_workflow(req: ScoutVerifyWorkflowRequest):
    repo_file = req.repo_file.strip()
    goal = req.goal.strip()
    if not repo_file or not goal:
        raise HTTPException(status_code=400, detail="Fields 'repo_file' and 'goal' are required.")
    tid = (req.thread_id or "").strip() or f"t_sbv_{uuid.uuid4().hex[:8]}"
    try:
        result = await run_scout_builder_verifier(
            thread_id=tid,
            repo_file=repo_file,
            target_symbols=req.target_symbols,
            goal=goal,
        )
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    if result.get("status") == "FAILED" and "not found" in str(result.get("error", "")).lower():
        raise HTTPException(status_code=404, detail=result.get("error"))
    return {"success": result.get("status") == "VERIFIED", **result}


@app.get("/api/v1/threads/{thread_id}/snapshots")
async def get_thread_snapshots_endpoint(thread_id: str, include_reverted: bool = True):
    tid = thread_id.strip()
    if not tid:
        raise HTTPException(status_code=400, detail="thread_id must be non-empty.")
    snapshots = await asyncio.to_thread(
        time_travel.list_snapshots,
        tid,
        include_reverted,
    )
    return {
        "success": True,
        "thread_id": tid,
        "snapshots": snapshots,
        "total_count": len(snapshots),
    }


@app.post("/api/v1/threads/{thread_id}/snapshots")
async def create_thread_snapshot_endpoint(thread_id: str, req: ThreadSnapshotRequest):
    tid = thread_id.strip()
    if not tid:
        raise HTTPException(status_code=400, detail="thread_id must be non-empty.")
    try:
        snapshot_id = await asyncio.to_thread(
            time_travel.capture_file_snapshots,
            tid,
            req.paths,
            req.ui_actions,
            req.repo_path,
            req.metadata,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except (ValueError, OSError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"success": True, "thread_id": tid, "snapshot_id": snapshot_id}


@app.post("/api/v1/threads/{thread_id}/revert")
async def revert_thread_endpoint(thread_id: str):
    tid = thread_id.strip()
    if not tid:
        raise HTTPException(status_code=400, detail="thread_id must be non-empty.")
    return await time_travel.revert_thread_async(tid)


@app.get("/api/v1/clipboard/latest")
async def get_latest_clipboard_item():
    return {
        "success": True,
        "item": clipboard_pipe.latest(),
        "history": clipboard_pipe.history(),
    }


@app.post("/api/v1/clipboard/dispatch")
async def dispatch_clipboard_item(req: ClipboardDispatchRequest):
    try:
        result = await clipboard_pipe.dispatch_latest(
            target_capability=req.target_capability,
            instruction=req.instruction,
            text=req.text,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if not result.get("success"):
        err_msg = str(result.get("error") or "Clipboard dispatch failed.")
        if "empty" in err_msg.lower():
            raise HTTPException(status_code=400, detail=err_msg)
    return result


@app.get("/api/v1/workspace/tasks/history")
async def get_task_history(limit: int = 30):
    history = await db.run(db.list_dag_executions, limit)
    return {"success": True, "total_count": len(history), "history": history}


@app.get("/api/v1/workspace/academic")
async def get_academic_courses():
    return {"success": True, "courses": await asyncio.to_thread(workspace_service.get_academic_courses)}


@app.get("/api/v1/workspace/zones")
async def get_smart_home_zones():
    return {"success": True, "zones": await asyncio.to_thread(workspace_service.get_smart_home_zones)}


# --- Standardized Connectors, Hooks & MCP Bus Endpoints ---

@app.get("/api/v1/connectors/health")
async def get_connectors_health():
    """Returns non-blocking health matrix and status pills across all 4 connectors."""
    return await watchdog.run_full_check()


@app.post("/hooks/antigravity")
async def receive_antigravity_hook(request: Request):
    """
    Receives real-time IDE activity hooks from Antigravity App (hooks.json):
    SessionStart, PreToolUse, PostToolUse, PostInvocation, Stop
    Broadcasts directly to the Windows HUD command deck.
    """
    try:
        body = await request.json()
    except Exception:
        body = {}
    hook_name = body.get("hook", "UnknownHook")
    antigravity_bridge = watchdog.get_adapter(TargetConnector.ANTIGRAVITY_APP)
    if antigravity_bridge and hasattr(antigravity_bridge, "handle_webhook_event"):
        antigravity_bridge.handle_webhook_event(hook_name, body)
    await manager.broadcast("ide.activity", {"source": "antigravity_app", "hook": hook_name, "payload": body})
    return {"status": "ACK", "hook": hook_name}


@app.get("/mcp/tools")
async def list_mcp_tools():
    """Returns tool schemas exposed on the shared localhost MCP bus."""
    return {"tools": local_mcp_hub.get_tool_definitions()}


@app.post("/mcp/tools/call")
async def call_mcp_tool(payload: Dict[str, Any]):
    """Executes a tool on the shared localhost MCP hub."""
    name = payload.get("name", "")
    args = payload.get("arguments", {})
    res = await local_mcp_hub.execute_tool(name, args)
    return {"result": res}


@app.post("/api/v1/connectors/gemini_auth_window")
async def launch_gemini_headful_auth_window():
    """
    Launches a visible, headful Edge/Chrome browser window for consumer Google sign-in / 2FA.
    Bypasses the embedded WebView2 Google Sign-in landmine ("browser or app may not be secure").
    """
    bridge = watchdog.get_adapter(TargetConnector.GEMINI_CHAT)
    if bridge and hasattr(bridge, "launch_headful_auth_session"):
        return bridge.launch_headful_auth_session()
    raise HTTPException(status_code=500, detail="GeminiWebBridge not available.")


@app.get("/api/v1/voice/gemini_web/status")
async def get_gemini_web_status():
    """Returns active connection and authentication status for commercial Gemini Web."""
    bridge = watchdog.get_adapter(TargetConnector.GEMINI_CHAT)
    if bridge and hasattr(bridge, "get_session_status"):
        return await bridge.get_session_status()
    return {"online": False, "authenticated": False, "error": "GeminiWebBridge not loaded"}


@app.post("/api/v1/voice/gemini_web/send")
async def send_to_gemini_web(payload: Dict[str, Any]):
    """
    Routes a spoken voice prompt or question to consumer/commercial gemini.google.com via CDP.
    $0 API cost, leverages the user's logged-in personal / Gemini Advanced account.
    """
    prompt = payload.get("prompt", "")
    if not prompt.strip():
        raise HTTPException(status_code=400, detail="Prompt cannot be empty")

    bridge = watchdog.get_adapter(TargetConnector.GEMINI_CHAT)
    if not bridge or not hasattr(bridge, "query_gemini_web"):
        raise HTTPException(status_code=500, detail="GeminiWebBridge not available.")

    res = await bridge.query_gemini_web(prompt)
    return res


@app.post("/api/v1/voice/gemini_web/auth")
async def trigger_gemini_web_auth():
    """Opens a headful visible browser window to log in or refresh cookies on the single pinned Gemini Web chat."""
    bridge = watchdog.get_adapter(TargetConnector.GEMINI_CHAT)
    if bridge and hasattr(bridge, "launch_headful_auth_session"):
        return bridge.launch_headful_auth_session()
    raise HTTPException(status_code=500, detail="GeminiWebBridge not available.")


@app.post("/api/v1/voice/gemini_web/pin")
async def pin_gemini_web_chat(payload: Dict[str, Any]):
    """Pins (or clears if empty) the single Gemini Web chat URL used for testing."""
    bridge = watchdog.get_adapter(TargetConnector.GEMINI_CHAT)
    if not bridge or not hasattr(bridge, "set_pinned_chat_url"):
        raise HTTPException(status_code=500, detail="GeminiWebBridge not available.")
    raw_url = payload.get("url")
    try:
        pinned = bridge.set_pinned_chat_url(raw_url)
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    return {"success": True, "single_chat_mode": bridge.single_chat_mode, "pinned_chat_url": pinned}


@app.post("/api/v1/connectors/antigravity/inject_hooks")
async def inject_hooks_endpoint():
    """Manually forces an injection/update of J.A.R.V.I.S. hooks into ~/.gemini/config/hooks.json."""
    from adapters import inject_antigravity_hooks
    ok = inject_antigravity_hooks()
    return {"success": ok, "message": "Hooks injected into ~/.gemini/config/hooks.json"}


# --- Static Files Mount for Production Desktop HUD ---
from fastapi.staticfiles import StaticFiles

HUD_OUT_DIR = Path(__file__).resolve().parent.parent.parent / "apps" / "hud-frontend" / "out"
if HUD_OUT_DIR.exists() and (HUD_OUT_DIR / "index.html").exists():
    app.mount("/", StaticFiles(directory=str(HUD_OUT_DIR), html=True), name="hud-static")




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

from contracts.schemas import (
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
from database.db import db
from engine.dag_executor import DagExecutor
from hydrogen_router import HydrogenRouter
from hydrogen_router.ast_slicer import ast_slicer
from integrations import git_engine, glazewm, screen_capture
from mcp.client_pool import mcp_pool
from protocols.protocol_engine import protocol_engine
from security import keyring_bridge, permission_engine, scrubber
from telemetry.hardware import hardware_monitor
from telemetry.window_tracker import window_tracker
from voice_pipeline import stt_engine, wispr_flow_engine
from workspace import workspace_service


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
    outcome = permission_engine.resolve_gate(req)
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
    global _window_push_task
    await presence_monitor.start()
    await hook_engine.start()
    await watcher_supervisor.start_all()
    await notification_router.telegram.start_polling()
    _window_push_task = asyncio.create_task(_window_delta_broadcaster())
    try:
        yield
    finally:
        if _window_push_task and not _window_push_task.done():
            _window_push_task.cancel()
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
    abort_stats = await dag_executor.abort_all()
    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "ABORTED",
        "scope": "ALL_SUBAGENTS_AND_ACTIVE_DAGS",
        **abort_stats,
    }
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


@app.post("/api/v1/context/screen")
async def capture_screen_context():
    return await asyncio.to_thread(screen_capture.capture_active_window)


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


@app.get("/api/v1/workspace/tree")
async def get_workspace_tree(subpath: str = "", max_depth: int = 4):
    try:
        return await asyncio.to_thread(workspace_service.get_file_tree, subpath, max_depth)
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

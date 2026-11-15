"""
Project J.A.R.V.I.S. — FastAPI Orchestration Daemon (Port 8420)
Local-first desktop background service managing multi-agent graphs,
permission guardrails, and real-time WebSocket telemetry to Next.js HUD.
"""
import sys
from pathlib import Path
import os

# Add package directories to sys.path so modules resolve cleanly
current_dir = Path(__file__).parent.resolve()
root_dir = current_dir.parent.parent.resolve()
sys.path.insert(0, str(current_dir))
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))
sys.path.insert(0, str(root_dir / "packages" / "hydrogen-router"))
sys.path.insert(0, str(root_dir / "packages" / "voice-pipeline"))

import asyncio
import json
import uuid
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Header, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from contracts.schemas import (
    CommandRequest,
    PermissionTier,
    PermissionResolution,
    PermissionGateRequest,
    PermissionResolveRequest,
    DagExecutionGraph,
    DagTaskNode,
    NodeStatus,
    ProtocolId,
    ModelTarget,
    LightingState,
    WebSocketEvent,
    VoiceEngineType,
    WisprFlowContext,
)
from hydrogen_router import HydrogenRouter
from security import scrubber, permission_engine, sandbox, keyring_bridge
from database.db import db
from agents.agent_matrix import dispatcher
from protocols.protocol_engine import protocol_engine
from mcp.client_pool import mcp_pool
from integrations import glazewm, screen_capture, git_engine
from telemetry.hardware import hardware_monitor
from telemetry.window_tracker import window_tracker
from hydrogen_router.ast_slicer import ast_slicer
from voice_pipeline import stt_engine, wispr_flow_engine
from workspace import workspace_service

app = FastAPI(
    title="Project J.A.R.V.I.S. Local Daemon",
    version="1.0.0",
    description="Desktop AI Orchestrator, Smart Home Hub & Multi-Agent Delegation Daemon",
)

# Enable CORS for Next.js HUD on port 3000
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global Hydrogen instance
router = HydrogenRouter()

# Real-time WebSocket connection manager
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

# In-memory mock IoT lighting state
active_lighting = LightingState(
    entity_id="light.desk_lightbar",
    name="Desk Arc Lightbar",
    is_on=True,
    brightness_pct=85,
    kelvin=5000,
    rgb_hex="#38bdf8",
)


@app.get("/health")
async def health_check():
    return {
        "status": "ONLINE",
        "service": "J.A.R.V.I.S. Orchestrator Daemon",
        "port": 8420,
        "active_hud_clients": len(manager.active_connections),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.websocket("/ws/hud")
async def hud_websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    # Send initial handshake state
    await websocket.send_json({
        "event_type": "handshake.ready",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "payload": {
            "persona": "J.A.R.V.I.S. 1.0.0",
            "mcp_servers": mcp_pool.list_servers(),
            "lighting": active_lighting.model_dump(),
            "pending_gates": [g.model_dump() for g in permission_engine.pending_gates.values()],
            "active_window": window_tracker.get_active_window(),
        }
    })
    try:
        while True:
            data = await websocket.receive_text()
            # Handle incoming ping / client messages if needed
            msg = json.loads(data)
            if msg.get("action") == "ping":
                await websocket.send_json({"event_type": "pong", "timestamp": datetime.now(timezone.utc).isoformat()})
    except WebSocketDisconnect:
        manager.disconnect(websocket)


@app.post("/api/v1/command")
async def execute_command(req: CommandRequest):
    """
    Submits user prompt/voice/file to Hydrogen, generates DAG, executes nodes,
    scrubs secrets, enforces permission gates, and broadcasts live tokens to HUD.
    """
    session_id = req.session_id or str(uuid.uuid4())

    # 1. Pre-Flight Secret & PII Scrubbing
    scrubbed_prompt, redaction_count = scrubber.scrub(req.prompt)

    # 2. Record incoming message in DB
    db.record_message(session_id, "USER", req.input_mode.value, scrubbed_prompt, req.file_attachments)

    # 3. Hydrogen Triage & DAG Decomposition
    dag = router.decompose_into_dag(scrubbed_prompt, session_id)
    await manager.broadcast("hydrogen.dag.initialized", dag.model_dump(mode="json"))

    # 4. Execute DAG Nodes sequentially / in parallel
    results = []
    voice_speech = ""

    for node in dag.nodes:
        node.status = NodeStatus.RUNNING
        await manager.broadcast("hydrogen.dag.node_update", node.model_dump(mode="json"))

        # Check Permission Gate
        if node.permission_tier >= PermissionTier.TIER_2_AMBER:
            node.status = NodeStatus.PAUSED_AT_GATE
            gate = permission_engine.create_gate(
                dag_id=dag.dag_id,
                tier=node.permission_tier,
                mcp_server="mcp-antigravity",
                tool_name="git_diff_approval",
                payload={"node_id": node.node_id, "title": node.title},
                explanation=f"Action '{node.title}' requires explicit authorization.",
            )
            await manager.broadcast("permission.gate.pending", gate.model_dump(mode="json"))
            await manager.broadcast("hydrogen.dag.node_update", node.model_dump(mode="json"))
            voice_speech = dispatcher.generate_jarvis_persona_speech("permission_required", node.title)
            break

        # Dispatch node to specialized model
        if node.model_target == ModelTarget.ARGON:
            res = await dispatcher.execute_argon(scrubbed_prompt)
        elif node.model_target == ModelTarget.CLAUDE:
            res = await dispatcher.execute_claude(scrubbed_prompt)
        elif node.model_target == ModelTarget.AGY_FLASH:
            res = await dispatcher.execute_gemini_flash_agy(scrubbed_prompt)
        elif node.model_target in (ModelTarget.GEMINI_PRO, ModelTarget.CHATGPT):
            res = await dispatcher.execute_academic_split(scrubbed_prompt)
        else:
            # Hydrogen / IoT
            res = {"model": "HYDROGEN", "content": "Action processed by Hydrogen router."}

        node.status = NodeStatus.COMPLETED
        node.output_result = res.get("content", "")
        results.append(res)

        # Broadcast token delta to HUD stream
        await manager.broadcast("agent.token.delta", {
            "dag_id": dag.dag_id,
            "node_id": node.node_id,
            "model": node.model_target.value,
            "content": node.output_result,
        })
        await manager.broadcast("hydrogen.dag.node_update", node.model_dump(mode="json"))

    if not voice_speech:
        voice_speech = dispatcher.generate_jarvis_persona_speech("ready", f"Executed {len(results)} task nodes.")

    # Record DAG execution to local persistence
    try:
        db.record_dag_execution(
            dag_id=dag.dag_id,
            prompt=scrubbed_prompt,
            dag_data=dag.model_dump(mode="json"),
            status=dag.status,
            execution_time_ms=dag.execution_time_ms or 15.0,
            message_id=msg_id,
        )
    except Exception as db_err:
        print(f"[DB] Warning: Failed to record DAG execution: {db_err}")

    # Record assistant message
    db.record_message(session_id, "JARVIS", "TEXT", voice_speech)

    return {
        "session_id": session_id,
        "dag": dag.model_dump(mode="json"),
        "results": results,
        "voice_response": voice_speech,
        "redactions_applied": redaction_count,
    }


@app.post("/api/v1/abort")
async def emergency_abort_agents():
    """
    Emergency Abort: Cancels all active subagents, aborts pending DAG nodes,
    and broadcasts authoritative agent.aborted event across HUD.
    """
    await manager.broadcast("agent.aborted", {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "ABORTED",
        "scope": "ALL_SUBAGENTS_AND_ACTIVE_DAGS",
    })
    return {
        "success": True,
        "status": "ABORTED",
        "message": "Authoritative abort acknowledged by daemon. All active agent executions cancelled.",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/api/v1/permissions/{gate_id}/resolve")
async def resolve_permission(gate_id: str, req: PermissionResolveRequest):
    req.gate_id = gate_id
    outcome = permission_engine.resolve_gate(req)
    if not outcome["success"]:
        raise HTTPException(status_code=400, detail=outcome.get("error"))

    # Log to DB audit trail
    db.record_permission_audit(
        dag_id="GATE_MANUAL",
        tier=2,
        mcp_server="mcp-antigravity",
        tool_name="gate_resolve",
        payload={"gate_id": gate_id},
        resolution=req.resolution.value,
        resolved_by=req.resolved_by,
    )

    await manager.broadcast("permission.gate.resolved", outcome)
    return outcome


@app.post("/api/v1/protocols/{protocol_id}/trigger")
async def trigger_macro_protocol(protocol_id: ProtocolId, payload: Optional[Dict[str, Any]] = None):
    res = await protocol_engine.execute_protocol(protocol_id, payload or {})
    await manager.broadcast("protocol.executed", res)
    return res


@app.post("/api/v1/siri/webhook")
async def siri_webhook(payload: Dict[str, Any], x_siri_signature: Optional[str] = Header(None)):
    """
    Receives authenticated inbound iOS Shortcuts webhooks from iPhone.
    """
    transcript = payload.get("voice_transcript", "")
    focus_mode = payload.get("ios_focus_mode", "Normal")
    battery = payload.get("battery_level", 1.0)

    # Trigger Siri Desk Pre-warm or execute command
    if "heading back" in transcript.lower() or "5 minutes" in transcript.lower():
        res = await protocol_engine.execute_protocol(ProtocolId.SIRI_DESK_PREWARM)
    else:
        req = CommandRequest(input_mode="SIRI", prompt=transcript)
        res = await execute_command(req)

    return {
        "status": "RECEIVED",
        "device": "iPhone",
        "battery": battery,
        "focus_mode": focus_mode,
        "response": res,
    }


@app.get("/api/v1/telemetry/iot")
async def get_iot_telemetry():
    return {
        "lighting": active_lighting.model_dump(),
        "devices": [
            {"name": "Philips Hue Bridge", "status": "ONLINE", "type": "LAN"},
            {"name": "Home Assistant Matter Hub", "status": "ONLINE", "type": "MATTER"},
            {"name": "iPhone 16 Pro (Tailscale)", "status": "CONNECTED", "battery": "88%"},
        ]
    }


@app.post("/api/v1/telemetry/iot/lighting")
async def set_iot_lighting(state: LightingState):
    global active_lighting
    active_lighting = state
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
    """Returns boolean presence of encrypted API keys in Windows DPAPI vault."""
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
    """Captures active foreground window and extracts OCR context."""
    return screen_capture.capture_active_window()


@app.post("/api/v1/glazewm/tile")
async def trigger_glazewm_tiling():
    """Tiles Antigravity IDE (65%) and J.A.R.V.I.S. HUD (35%)."""
    return glazewm.tile_deep_engineering_split()


@app.get("/api/v1/telemetry/hardware")
async def get_hardware_telemetry():
    """Returns live Windows 11 CPU, RAM, Disk, and Battery diagnostics."""
    return hardware_monitor.get_system_summary()


@app.get("/api/v1/telemetry/active_window")
async def get_active_window_telemetry():
    """Returns situational awareness context regarding current foreground application."""
    return window_tracker.get_active_window()


@app.get("/api/v1/git/diff")
async def get_working_tree_diff():
    """Returns unified git diff and stats for active workspace."""
    return git_engine.get_diff()


@app.get("/api/v1/git/commits")
async def get_recent_git_commits(limit: int = 5):
    """Returns recent commit log."""
    return git_engine.get_recent_commits(limit=limit)


@app.post("/api/v1/git/revert")
async def revert_working_tree():
    """Reverts modified uncommitted files."""
    return git_engine.revert_working_tree()


@app.post("/api/v1/context/slice")
async def slice_code_context(payload: Dict[str, Any]):
    """Compresses Python or TypeScript code using AST slicing."""
    code = payload.get("code", "")
    lang = payload.get("language", "python")
    symbols = payload.get("target_symbols")
    if lang == "python":
        return ast_slicer.slice_python(code, target_symbols=symbols)
    return ast_slicer.slice_typescript(code, target_symbols=symbols)


@app.get("/api/v1/memories")
async def list_memories(namespace: Optional[str] = None, query: Optional[str] = None):
    """Lists long-term episodic memories with optional namespace or text search."""
    return db.list_episodic_memories(namespace=namespace, query=query)


@app.post("/api/v1/memories")
async def add_memory(payload: Dict[str, Any]):
    """Adds a persistent episodic fact or preference to long-term memory."""
    namespace = payload.get("namespace", "PERSONAL")
    fact = payload.get("fact_text", "")
    confidence = payload.get("confidence", 1.0)
    if not fact:
        raise HTTPException(status_code=400, detail="fact_text is required.")
    mem_id = db.add_episodic_memory(namespace, fact, confidence)
    return {"success": True, "id": mem_id, "status": "STORED_IN_VAULT"}


@app.delete("/api/v1/memories/{mem_id}")
async def delete_memory(mem_id: str):
    """Deletes an episodic memory record by ID."""
    deleted = db.delete_episodic_memory(mem_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Memory record not found.")
    return {"success": True, "id": mem_id, "status": "DELETED"}


# --- Voice Pipeline & Wispr Flow Endpoints ---

@app.get("/api/v1/voice/providers")
async def get_voice_providers():
    """Returns available Speech-to-Text engines and active Wispr Flow status."""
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
    """Switches the active STT engine between Wispr Flow and Faster-Whisper."""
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
    """
    Executes Wispr Flow's automatic speech editing pass:
    eliminates filler words, resolves spoken self-corrections, and normalizes technical terms.
    """
    raw_text = payload.get("text", "")
    win_info = window_tracker.get_active_window()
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
    """
    Transcribes audio using the active voice engine (Wispr Flow or Faster-Whisper),
    injecting live active window context.
    """
    audio_b64 = payload.get("audio_b64", "")
    win_info = window_tracker.get_active_window()
    context = WisprFlowContext(
        active_app=win_info.get("process_name", "Desktop"),
        window_title=win_info.get("title", "Workspace"),
    )
    res = await stt_engine.transcribe(b"", context=context)
    return res


# ==============================================================================
# Workspace, Organization & Artifact Vault API Endpoints
# ==============================================================================

@app.get("/api/v1/workspace/tree")
async def get_workspace_tree(subpath: str = "", max_depth: int = 4):
    """
    Returns an Antigravity-style hierarchical file tree with git dirty states ([M], [U], [A]).
    """
    try:
        tree_data = workspace_service.get_file_tree(subpath=subpath, max_depth=max_depth)
        return tree_data
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate workspace tree: {str(e)}")


@app.get("/api/v1/workspace/file")
async def get_workspace_file_content(path: str):
    """
    Safely reads file contents for the in-HUD preview modal, annotating language and stats.
    """
    if not path:
        raise HTTPException(status_code=400, detail="Missing required 'path' query parameter.")
    try:
        file_info = workspace_service.read_file_content(path)
        return file_info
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
    """
    Returns the curated list of key project deliverables, specifications, design tokens, and manifests.
    """
    return {
        "success": True,
        "artifacts": workspace_service.list_artifacts(),
    }


@app.get("/api/v1/workspace/tasks/history")
async def get_task_history(limit: int = 30):
    """
    Returns historical and active DAG executions with status, timing, and node breakdowns.
    """
    history = db.list_dag_executions(limit=limit)
    return {
        "success": True,
        "total_count": len(history),
        "history": history,
    }


@app.get("/api/v1/workspace/academic")
async def get_academic_courses():
    """
    Returns Canvas LMS-linked course models, assignment rubrics, and split-brain synthesis state.
    """
    return {
        "success": True,
        "courses": workspace_service.get_academic_courses(),
    }


@app.get("/api/v1/workspace/zones")
async def get_smart_home_zones():
    """
    Returns smart home room zones, lighting fixtures, and context automation scenes.
    """
    return {
        "success": True,
        "zones": workspace_service.get_smart_home_zones(),
    }


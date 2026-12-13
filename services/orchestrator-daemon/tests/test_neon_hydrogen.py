"""
Automated Tests for PRD 2 (Neon Orchestrator & Hydrogen Agent Runtime) + PRD 1 Backend Bridges:
- Dynamic SKILL.md lazy metadata loading vs. full worker SOP injection
- mcp_config.json namespacing (`mcp__<server>__<tool>`) & strict per-worker tool allowlists
- Bounded 8-step ReAct HydrogenWorker loop + HITL APPROVAL_REQUIRED pause & confirm resume
- NeonOrchestrator Fast-Path vs Deep-Path classification, DAG compilation & live telemetry events
- POST /api/v1/neon/dispatch, GET /api/v1/neon/skills, GET /api/v1/neon/tools
- POST /api/v1/voice/ephemeral_token localhost access vs public tunnel 403 isolation
"""
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

daemon_dir = Path(__file__).resolve().parent.parent
root_dir = daemon_dir.parent.parent
sys.path.insert(0, str(daemon_dir))
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))
sys.path.insert(0, str(root_dir / "packages" / "hydrogen-router"))
sys.path.insert(0, str(root_dir / "packages" / "voice-pipeline"))
sys.path.insert(0, str(root_dir / "packages" / "mcp-servers"))

from contracts.schemas import PermissionResolution
from main import app
from neon import (
    HydrogenProfile,
    HydrogenWorker,
    NeonOrchestrator,
    mcp_hub,
    skill_loader,
)
from neon.hydrogen_runtime import WorkerStepCall
from neon.mcp_hub import is_tool_allowed_for_worker

client = TestClient(app)


def test_skill_loader_lazy_metadata_and_full_worker_sop():
    skills = skill_loader.list_metadata()
    names = [s["name"] for s in skills]
    assert "dia-page-audit" in names
    assert "github-pr-triage" in names
    # Metadata-only payload must NOT include full markdown body
    assert "instructions_markdown" not in skills[0]

    # Full SOP lazy-loads exclusively for the assigned worker
    doc = skill_loader.load_full_skill("dia-page-audit")
    assert doc is not None
    assert "Dia Page Audit SOP" in doc.instructions_markdown
    assert "native__dia_extract_dom" in doc.metadata.allowed_tools

    matched = skill_loader.match_skills("Inspect this Dia browser pricing table and highlight elements")
    assert any(m.name == "dia-page-audit" for m in matched)


def test_mcp_hub_namespacing_and_strict_per_worker_allowlists():
    browser_tools = [t["name"] for t in mcp_hub.list_namespaced_tools("hydrogen-browser")]
    dev_tools = [t["name"] for t in mcp_hub.list_namespaced_tools("hydrogen-dev")]

    assert any(t.startswith("mcp__playwright__") for t in browser_tools)
    assert any(t.startswith("mcp__github__") for t in dev_tools)

    # Security invariant: hydrogen-browser MUST NOT invoke shell/filesystem/git_push tools
    assert is_tool_allowed_for_worker("hydrogen-browser", "mcp__filesystem__write_file") is False
    assert is_tool_allowed_for_worker("hydrogen-browser", "mcp__mcp-devtools__execute_terminal") is False
    assert is_tool_allowed_for_worker("hydrogen-browser", "mcp__mcp-devtools__git_push", extra_skill_tools=["mcp__*"]) is False
    # Skill frontmatter cannot escalate profile ceiling (even with wildcard "*")
    assert is_tool_allowed_for_worker("hydrogen-ops", "mcp__filesystem__write_file", extra_skill_tools=["*"]) is False
    # Skill allowlist narrows (intersects) the profile ceiling
    assert is_tool_allowed_for_worker("hydrogen-dev", "mcp__mcp-devtools__git_status", extra_skill_tools=["mcp__github__list_issues"]) is False
    # Whereas hydrogen-dev is explicitly allowed git/devtools
    assert is_tool_allowed_for_worker("hydrogen-dev", "mcp__mcp-devtools__git_status") is True


@pytest.mark.asyncio
async def test_hydrogen_worker_hitl_approval_pause_and_allowlist_block():
    events = []

    async def capture(ev_type, payload):
        events.append((ev_type, payload))

    # 1. Attempting a mutating Dia click triggers Tier-1 HITL APPROVAL_REQUIRED
    worker = HydrogenWorker(
        task_id="t-click",
        profile=HydrogenProfile.BROWSER,
        goal="Click submit button",
        planned_calls=[WorkerStepCall(tool="native__dia_click_element", arguments={"nolan_id": "nolan-4"})],
        emit=capture,
    )
    res = await worker.run()
    assert res.status == "WAITING_APPROVAL"
    assert res.pending_gate_id is not None
    assert any(e[0] == "neon.APPROVAL_REQUIRED" for e in events)

    # 2. Attempting a forbidden dev tool inside hydrogen-browser fails cleanly with allowlist block
    rogue = HydrogenWorker(
        task_id="t-rogue",
        profile=HydrogenProfile.BROWSER,
        goal="Read local filesystem",
        planned_calls=[WorkerStepCall(tool="mcp__filesystem__read_file", arguments={"path": "README.md"})],
        emit=capture,
    )
    rogue_res = await rogue.run()
    assert rogue_res.status == "FAILED"
    assert "forbidden" in (rogue_res.error or "").lower()


@pytest.mark.asyncio
async def test_neon_orchestrator_telemetry_stream_and_fast_vs_deep_routing():
    orch = NeonOrchestrator()
    streamed = []

    async def capture(ev_type, payload):
        streamed.append((ev_type, payload))

    orch.bind_broadcast(capture)

    assert orch.classify_path("Hello Nolan") == "FAST_PATH"
    assert orch.classify_path("Inspect this Dia repo page, pull open issues, and draft a fix plan") == "DEEP_PATH"

    outcome = await orch.dispatch("Inspect repository git status and draft a fix plan")
    assert outcome["success"] is True
    event_names = [e[0] for e in streamed]
    assert "neon.PLAN_CREATED" in event_names
    assert "neon.AGENT_SPAWNED" in event_names
    assert "neon.TOOL_CALLED" in event_names
    assert "neon.ARTIFACT_READY" in event_names


def test_neon_and_ephemeral_token_api_endpoints_and_tunnel_isolation():
    skills_res = client.get("/api/v1/neon/skills")
    assert skills_res.status_code == 200
    assert len(skills_res.json()["skills"]) >= 2

    tools_res = client.get("/api/v1/neon/tools?profile=hydrogen-browser")
    assert tools_res.status_code == 200
    assert "native_tools" in tools_res.json()

    disp_res = client.post("/api/v1/neon/dispatch", json={"goal": "Check local repo code status and draft a fix plan"})
    assert disp_res.status_code == 200
    assert disp_res.json()["success"] is True

    # Ephemeral token endpoint returns graceful response locally (200)
    local_tok = client.post("/api/v1/voice/ephemeral_token")
    assert local_tok.status_code == 200
    assert "model" in local_tok.json()

    # Ephemeral token endpoint MUST be blocked over public tunnel without Bearer token (403)
    tunnel_tok = client.post(
        "/api/v1/voice/ephemeral_token",
        headers={"CF-Connecting-IP": "1.2.3.4", "X-Forwarded-Host": "nolan.example.com"},
    )
    assert tunnel_tok.status_code == 403


@pytest.mark.asyncio
async def test_neon_resume_approval_executes_only_gated_tool_and_downstream_dag():
    from neon.orchestrator import ExecutionPlan, PlanStep

    orch = NeonOrchestrator()
    streamed = []

    async def capture(ev_type, payload):
        streamed.append((ev_type, payload))

    orch.bind_broadcast(capture)

    step1 = PlanStep(
        task_id="step-click",
        title="Click confirmation button in Dia",
        profile=HydrogenProfile.BROWSER,
        dependencies=[],
        calls=[
            WorkerStepCall(tool="native__hud_set_orb_mood", arguments={"mood": "INSPECTING_PAGE"}),
            WorkerStepCall(tool="native__dia_click_element", arguments={"nolan_id": "nolan-7"}),
        ],
    )
    step2 = PlanStep(
        task_id="step-dev",
        title="Check git status after browser click",
        profile=HydrogenProfile.DEV,
        dependencies=["step-click"],
        calls=[WorkerStepCall(tool="mcp__mcp-devtools__git_status", arguments={})],
    )
    plan = ExecutionPlan(
        plan_id="plan-resume-test",
        goal="Click button then inspect git status",
        steps=[step1, step2],
    )

    # Simulate pausing on step1's 2nd tool call (index 1)
    w1 = HydrogenWorker(
        task_id=step1.task_id,
        profile=step1.profile,
        goal=step1.title,
        planned_calls=step1.calls,
        emit=capture,
    )
    w1_res = await w1.run()
    assert w1_res.status == "WAITING_APPROVAL"
    assert w1_res.paused_step_index == 1
    assert w1_res.paused_tool == "native__dia_click_element"
    gate_id = w1_res.pending_gate_id
    assert gate_id is not None

    orch._paused_workers[gate_id] = {
        "plan": plan,
        "step": step1,
        "goal": plan.goal,
        "paused_step_index": w1_res.paused_step_index,
        "paused_tool": w1_res.paused_tool,
        "remaining": [step2],
        "results_by_task": {step1.task_id: w1_res},
    }

    resumed = await orch.resume_approval(gate_id, PermissionResolution.APPROVED)
    assert resumed["resumed"] is True
    assert resumed["status"] == "COMPLETED"
    # Step 1 resumed ONLY from index 1 (did not re-run index 0 hud_set_orb_mood)
    assert resumed["worker"]["steps_taken"] == 1
    # Downstream step-dev executed and completed
    worker_ids = [w["task_id"] for w in resumed["workers"]]
    assert "step-click" in worker_ids
    assert "step-dev" in worker_ids


def test_dia_ws_rejects_untrusted_web_origin_cswsh():
    from starlette.websockets import WebSocketDisconnect

    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect("/ws/dia", headers={"Origin": "https://evil.example.com"}) as ws:
            ws.receive_text()
    assert exc_info.value.code == 1008

"""
Tests for Task 9: Three Practical A2A Workflows & Peer-Review Gate
- Workflow 1: Scout-Builder-Verifier (Qwen AST slice -> Blackboard URI -> ARTIFACT_HANDOFF -> CRITIQUE)
- Workflow 2: Live-to-Local Escalation (Gemini Live -> Qwen -> REQUEST_CONTEXT to dia-browser on block -> narrate_job)
- Workflow 3: Peer-Review Gate (scrubber + destructive rule checks -> ESCALATE before Tier-2 PermissionGateRequest)
- DagExecutor Tier-2 Peer-Review Gate integration
- NeonOrchestrator A2A ARTIFACT_HANDOFF emission
- POST /api/v1/a2a/workflows/scout_verify HTTP endpoint
"""
import sys
import uuid
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

daemon_dir = Path(__file__).resolve().parent.parent
root_dir = daemon_dir.parent.parent
sys.path.insert(0, str(daemon_dir))
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))
sys.path.insert(0, str(root_dir / "packages" / "hydrogen-router"))
sys.path.insert(0, str(root_dir / "packages" / "voice-pipeline"))
sys.path.insert(0, str(root_dir / "packages" / "mcp-servers"))

from autonomy.event_bus import EventBus
from comms.gemini_live_session import LiveJobRecord, gemini_live_session
from contracts.schemas import (
    AgentCapabilityManifest,
    DagExecutionGraph,
    DagTaskNode,
    ModelTarget,
    NodeStatus,
    PermissionTier,
)
from database.db import LocalDatabase
from engine.dag_executor import DagExecutor
from neon.a2a_bus import A2ABus
from neon.a2a_workflows import (
    peer_review_tier2_payload,
    run_live_local_escalation,
    run_scout_builder_verifier,
)
from neon.capability_registry import AgentCapabilityRegistry
from security import permission_engine
from security.path_sandbox import PathSandbox
from workspace.blackboard import BlackboardVault


def _isolated_env(tmp_path: Path):
    test_db = LocalDatabase(str(tmp_path / "workflows_test.db"))
    bus = A2ABus(database=test_db, bus=EventBus())
    vault = BlackboardVault(root_dir=tmp_path, database=test_db)
    registry = AgentCapabilityRegistry()
    return test_db, bus, vault, registry


@pytest.mark.asyncio
async def test_scout_builder_verifier_writes_blackboard_and_hops(tmp_path, monkeypatch):
    import neon.a2a_workflows as wf

    _, bus, vault, registry = _isolated_env(tmp_path)
    monkeypatch.setattr(wf, "a2a_bus", bus)
    monkeypatch.setattr(wf, "blackboard_vault", vault)
    monkeypatch.setattr(wf, "capability_registry", registry)
    monkeypatch.setattr(wf, "path_sandbox", PathSandbox(allowed_roots=[str(tmp_path)], allow_temp=True))

    sample = tmp_path / "broker.py"
    sample.write_text("def handle_msg(x):\n    return x\n\ndef unrelated(y):\n    return y * 2\n")

    res = await run_scout_builder_verifier("t_sbv_1", str(sample), ["handle_msg"], "Fix race")
    assert res["status"] == "VERIFIED"
    assert res["artifact_uri"].startswith("workspace://artifacts/t_sbv_1/")
    assert res["hops"] == 2

    stored_slice = vault.read_artifact(res["artifact_uri"])
    assert "handle_msg" in stored_slice["data"]["slice"]["compressed_code"]

    msgs = await bus.list_messages(thread_id="t_sbv_1", accepted_only=True)
    assert len(msgs) == 2
    assert msgs[0]["performative"] == "ARTIFACT_HANDOFF"
    assert msgs[0]["guardrails"]["hop_count"] == 1
    assert res["artifact_uri"] in msgs[0]["payload"]["artifact_uris"]
    assert msgs[1]["performative"] == "CRITIQUE"
    assert msgs[1]["guardrails"]["hop_count"] == 2
    assert msgs[1]["to_agent"] == res["verifier_agent"]


@pytest.mark.asyncio
async def test_scout_builder_verifier_discovers_agents_from_registry(tmp_path, monkeypatch):
    import neon.a2a_workflows as wf

    _, bus, vault, registry = _isolated_env(tmp_path)
    registry.register(
        AgentCapabilityManifest(
            agent_id="custom-fast-builder",
            display_name="Custom Fast Builder",
            skills=["patch_diff", "multi_file_refactor"],
            cost_tier="LOW",
            avg_latency_ms=25.0,
            online_status=True,
        )
    )
    monkeypatch.setattr(wf, "a2a_bus", bus)
    monkeypatch.setattr(wf, "blackboard_vault", vault)
    monkeypatch.setattr(wf, "capability_registry", registry)
    monkeypatch.setattr(wf, "path_sandbox", PathSandbox(allowed_roots=[str(tmp_path)], allow_temp=True))

    sample = tmp_path / "service.py"
    sample.write_text("def run():\n    return True\n")

    res = await run_scout_builder_verifier(f"t_disc_{uuid.uuid4().hex[:6]}", str(sample), ["run"], "Optimize run")
    assert res["status"] == "VERIFIED"
    assert res["builder_agent"] == "custom-fast-builder"


@pytest.mark.asyncio
async def test_live_local_escalation_blocked_and_clean_paths(tmp_path, monkeypatch):
    import neon.a2a_workflows as wf

    _, bus, vault, registry = _isolated_env(tmp_path)
    monkeypatch.setattr(wf, "a2a_bus", bus)
    monkeypatch.setattr(wf, "blackboard_vault", vault)
    monkeypatch.setattr(wf, "capability_registry", registry)
    monkeypatch.setattr(wf, "path_sandbox", PathSandbox(allowed_roots=[str(tmp_path)], allow_temp=True))

    fake_rpc = AsyncMock(return_value={"ok": True, "url": "https://example.com/pricing", "dom_nodes": 12})
    monkeypatch.setattr(wf.dia_bridge, "rpc", fake_rpc)

    job_blocked = LiveJobRecord(job_id="job_cf_1", goal="Scrape pricing", status="RUNNING")
    gemini_live_session._store_job(job_blocked)
    narrated_calls = []

    async def fake_narrate(job_id: str, custom_summary: str = None):
        narrated_calls.append((job_id, custom_summary))
        return {"job_id": job_id, "narration": custom_summary or "Narrated"}

    monkeypatch.setattr(wf.gemini_live_session, "narrate_job", fake_narrate)

    # Blocked by Cloudflare -> escalates to dia-browser via REQUEST_CONTEXT + narrate_job
    tid_blocked = f"t_live_blk_{uuid.uuid4().hex[:6]}"
    res_blk = await run_live_local_escalation(
        thread_id=tid_blocked,
        job_id="job_cf_1",
        url_or_goal="https://example.com/pricing",
        blocked_by_cloudflare=True,
    )
    assert res_blk["status"] == "ESCALATED_TO_DIA"
    assert res_blk["hops"] == 2
    assert res_blk["context_uri"].startswith(f"workspace://artifacts/{tid_blocked}/")
    assert fake_rpc.await_count == 1
    assert len(narrated_calls) == 1
    assert narrated_calls[0][0] == "job_cf_1"

    msgs_blk = await bus.list_messages(thread_id=tid_blocked, accepted_only=True)
    assert len(msgs_blk) == 2
    assert msgs_blk[0]["performative"] == "DELEGATE"
    assert msgs_blk[1]["performative"] == "REQUEST_CONTEXT"
    assert msgs_blk[1]["to_agent"] == "dia-browser"

    # Clean path -> completes locally at hop 1 without touching dia_bridge
    fake_rpc.reset_mock()
    narrated_calls.clear()
    tid_clean = f"t_live_ok_{uuid.uuid4().hex[:6]}"
    res_ok = await run_live_local_escalation(
        thread_id=tid_clean,
        job_id="job_cf_1",
        url_or_goal="Summarize daily notes",
        blocked_by_cloudflare=False,
    )
    assert res_ok["status"] == "COMPLETED"
    assert res_ok["hops"] == 1
    assert fake_rpc.await_count == 0
    assert len(narrated_calls) == 1


@pytest.mark.asyncio
async def test_peer_review_gate_catches_leaked_secret_before_drawer(tmp_path, monkeypatch):
    import neon.a2a_workflows as wf

    _, bus, vault, registry = _isolated_env(tmp_path)
    broadcasts = []

    async def capture_ws(ev_type: str, payload: dict):
        broadcasts.append((ev_type, payload))

    bus.bind_broadcast(capture_ws)
    monkeypatch.setattr(wf, "a2a_bus", bus)
    monkeypatch.setattr(wf, "blackboard_vault", vault)
    monkeypatch.setattr(wf, "capability_registry", registry)
    monkeypatch.setattr(wf, "path_sandbox", PathSandbox(allowed_roots=[str(tmp_path)], allow_temp=True))

    secret_val = "sk-proj-abcdefghijklmnopqrstuvwxyz12345678"
    verdict = await peer_review_tier2_payload(
        thread_id="t_pr_1",
        tool_name="git_push",
        payload={"diff": f"OPENAI_KEY = '{secret_val}'"},
    )
    assert verdict["approved_for_drawer"] is False
    assert verdict["redactions"] >= 1
    assert secret_val not in str(verdict["redacted_payload"])
    assert "__NOLAN_SECRET_REDACTED__" in str(verdict["redacted_payload"])
    assert any(et == "a2a.escalation" for et, _ in broadcasts)

    msgs = await bus.list_messages(thread_id="t_pr_1", accepted_only=True)
    assert len(msgs) == 1
    assert msgs[0]["performative"] == "ESCALATE"


@pytest.mark.asyncio
async def test_peer_review_gate_catches_destructive_rules_and_passes_clean(tmp_path, monkeypatch):
    import neon.a2a_workflows as wf

    _, bus, vault, registry = _isolated_env(tmp_path)
    monkeypatch.setattr(wf, "a2a_bus", bus)
    monkeypatch.setattr(wf, "blackboard_vault", vault)
    monkeypatch.setattr(wf, "capability_registry", registry)
    monkeypatch.setattr(wf, "path_sandbox", PathSandbox(allowed_roots=[str(tmp_path)], allow_temp=True))

    v_rm = await peer_review_tier2_payload(
        thread_id=f"t_rm_{uuid.uuid4().hex[:6]}",
        tool_name="execute_terminal",
        payload={"command": "rm -rf /var/lib/data"},
    )
    assert v_rm["approved_for_drawer"] is False
    assert len(v_rm["rule_violations"]) >= 1

    v_drop = await peer_review_tier2_payload(
        thread_id=f"t_drop_{uuid.uuid4().hex[:6]}",
        tool_name="execute_terminal",
        payload={"sql": "DROP TABLE users;"},
    )
    assert v_drop["approved_for_drawer"] is False
    assert len(v_drop["rule_violations"]) >= 1

    v_sys32 = await peer_review_tier2_payload(
        thread_id=f"t_sys_{uuid.uuid4().hex[:6]}",
        tool_name="execute_terminal",
        payload={"command": "rmdir /s /q C:\\Windows\\System32"},
    )
    assert v_sys32["approved_for_drawer"] is False
    assert len(v_sys32["rule_violations"]) >= 1

    v_clean = await peer_review_tier2_payload(
        thread_id=f"t_clean_{uuid.uuid4().hex[:6]}",
        tool_name="git_push",
        payload={"branch": "feat/nolan", "diff": "+ def add(a, b):\n+     return a + b"},
    )
    assert v_clean["approved_for_drawer"] is True
    assert v_clean["redactions"] == 0
    assert v_clean["rule_violations"] == []


@pytest.mark.asyncio
async def test_dag_executor_tier2_peer_review_blocks_leak_without_gate(tmp_path, monkeypatch):
    import engine.dag_executor as dag_exec_mod
    import neon.a2a_workflows as wf

    _, bus, vault, registry = _isolated_env(tmp_path)
    monkeypatch.setattr(wf, "a2a_bus", bus)
    monkeypatch.setattr(wf, "blackboard_vault", vault)
    monkeypatch.setattr(wf, "capability_registry", registry)
    monkeypatch.setattr(wf, "path_sandbox", PathSandbox(allowed_roots=[str(tmp_path)], allow_temp=True))
    monkeypatch.setattr(dag_exec_mod, "a2a_bus", bus)

    events = []
    gate_notifications = []

    async def capture_ws(ev_type: str, payload: dict):
        events.append((ev_type, payload))

    async def capture_gate(gate_dict: dict):
        gate_notifications.append(gate_dict)

    executor = DagExecutor(broadcast=capture_ws, on_gate_pending=capture_gate)
    bus.bind_broadcast(capture_ws)

    leaked_token = "ghp_1234567890abcdefghijklmnopqrstuvwxyz1234"
    dag = DagExecutionGraph(
        dag_id=f"dag_leak_{uuid.uuid4().hex[:6]}",
        session_id="s_leak",
        prompt="Push commit",
        nodes=[
            DagTaskNode(
                node_id="push_node",
                title="Git Push Diff",
                model_target=ModelTarget.HYDROGEN,
                permission_tier=PermissionTier.TIER_2_AMBER,
                input_payload={"task": "git_push", "diff": f"TOKEN={leaked_token}"},
            )
        ],
    )

    initial_gate_count = len(permission_engine.pending_gates)
    res = await executor.run_dag(dag, scrubbed_prompt="Push commit", session_id="s_leak")
    assert res["paused_gate_id"] is None
    assert res["dag"].status == NodeStatus.FAILED
    assert len(permission_engine.pending_gates) == initial_gate_count
    assert gate_notifications == []
    assert any(et == "a2a.escalation" for et, _ in events)
    assert not any(et == "permission.gate.pending" for et, _ in events)
    assert leaked_token not in (dag.nodes[0].output_result or "")
    assert "__NOLAN_SECRET_REDACTED__" in (dag.nodes[0].output_result or "")

    # Clean Tier-2 payload passes peer-review and surfaces PermissionGateRequest normally
    clean_dag = DagExecutionGraph(
        dag_id=f"dag_clean_{uuid.uuid4().hex[:6]}",
        session_id="s_clean",
        prompt="Push clean diff",
        nodes=[
            DagTaskNode(
                node_id="push_clean",
                title="Git Push Clean Diff",
                model_target=ModelTarget.HYDROGEN,
                permission_tier=PermissionTier.TIER_2_AMBER,
                input_payload={"task": "git_push", "diff": "+ return True"},
            )
        ],
    )
    clean_res = await executor.run_dag(clean_dag, scrubbed_prompt="Push clean diff", session_id="s_clean")
    assert clean_res["paused_gate_id"] is not None
    assert clean_res["dag"].status == NodeStatus.PAUSED_AT_GATE
    permission_engine.pending_gates.pop(clean_res["paused_gate_id"], None)


@pytest.mark.asyncio
async def test_neon_orchestrator_emits_a2a_handoff_on_multistep(tmp_path, monkeypatch):
    import neon.orchestrator as orch_mod
    from neon.orchestrator import ExecutionPlan, NeonOrchestrator, PlanStep
    from neon.hydrogen_runtime import HydrogenProfile, WorkerStepCall

    _, bus, vault, _ = _isolated_env(tmp_path)
    monkeypatch.setattr(orch_mod, "a2a_bus", bus, raising=False)
    monkeypatch.setattr(orch_mod, "blackboard_vault", vault, raising=False)

    orch = NeonOrchestrator()

    step1 = PlanStep(
        task_id="step_1",
        title="Read orb mood",
        profile=HydrogenProfile.BROWSER,
        dependencies=[],
        calls=[WorkerStepCall(tool="native__hud_set_orb_mood", arguments={"state": "THINKING"})],
    )
    step2 = PlanStep(
        task_id="step_2",
        title="Inspect git status",
        profile=HydrogenProfile.DEV,
        dependencies=["step_1"],
        calls=[WorkerStepCall(tool="mcp__mcp-devtools__git_status", arguments={})],
    )
    plan = ExecutionPlan(
        plan_id=f"plan_a2a_{uuid.uuid4().hex[:6]}",
        goal="Inspect browser and repo",
        steps=[step1, step2],
    )
    monkeypatch.setattr(orch, "compile_plan", lambda goal, page_context=None: plan)

    outcome = await orch.dispatch("Inspect browser and repo")
    assert outcome["success"] is True

    msgs = await bus.list_messages(thread_id=plan.plan_id, accepted_only=True)
    assert len(msgs) >= 1
    assert msgs[0]["performative"] == "ARTIFACT_HANDOFF"
    assert msgs[0]["from_agent"] == HydrogenProfile.BROWSER.value
    assert msgs[0]["to_agent"] == HydrogenProfile.DEV.value
    assert msgs[0]["guardrails"]["hop_count"] == 1


@pytest.mark.asyncio
async def test_live_local_escalation_returns_escalated_when_hop2_rejected(tmp_path, monkeypatch):
    import neon.a2a_workflows as wf
    from contracts.schemas import A2AGuardrails, A2AMessageEnvelope, A2APayload, A2APerformative

    _, bus, vault, registry = _isolated_env(tmp_path)
    monkeypatch.setattr(wf, "a2a_bus", bus)
    monkeypatch.setattr(wf, "blackboard_vault", vault)
    monkeypatch.setattr(wf, "capability_registry", registry)
    monkeypatch.setattr(wf, "path_sandbox", PathSandbox(allowed_roots=[str(tmp_path)], allow_temp=True))

    fake_rpc = AsyncMock(return_value={"ok": True})
    monkeypatch.setattr(wf.dia_bridge, "rpc", fake_rpc)

    tid = f"t_hop2_rej_{uuid.uuid4().hex[:6]}"
    target_url = "https://example.com/protected"
    # Pre-seed the hop-2 tuple on the bus so hop-2 triggers CYCLE_DETECTED
    await bus.publish(
        A2AMessageEnvelope(
            thread_id=tid,
            from_agent="homelab-qwen-35b",
            to_agent="dia-browser",
            performative=A2APerformative.REQUEST_CONTEXT,
            payload=A2APayload(
                summary=f"Cloudflare/anti-bot block on {target_url}; extract live Dia DOM context",
                expected_output="dom_snapshot_uri",
            ),
            guardrails=A2AGuardrails(hop_count=1, max_hops=4),
        )
    )

    res = await run_live_local_escalation(
        thread_id=tid,
        job_id="job_hop2_rej",
        url_or_goal=target_url,
        blocked_by_cloudflare=True,
    )
    assert res["status"] == "ESCALATED"
    assert res["hops"] == 2
    assert res["reason"] == "CYCLE_DETECTED"
    assert len(res["messages"]) == 2
    assert fake_rpc.await_count == 0


@pytest.mark.asyncio
async def test_dag_executor_tier2_no_duplicate_escalation_with_bound_method(tmp_path, monkeypatch):
    import engine.dag_executor as dag_exec_mod
    import neon.a2a_workflows as wf

    _, bus, vault, registry = _isolated_env(tmp_path)
    monkeypatch.setattr(wf, "a2a_bus", bus)
    monkeypatch.setattr(wf, "blackboard_vault", vault)
    monkeypatch.setattr(wf, "capability_registry", registry)
    monkeypatch.setattr(wf, "path_sandbox", PathSandbox(allowed_roots=[str(tmp_path)], allow_temp=True))
    monkeypatch.setattr(dag_exec_mod, "a2a_bus", bus)

    events = []

    class DummyManager:
        async def broadcast(self, ev_type: str, payload: dict):
            events.append((ev_type, payload))

    mgr = DummyManager()
    # Evaluate mgr.broadcast twice to match main.py's separate bound-method objects
    executor = DagExecutor(broadcast=mgr.broadcast)
    bus.bind_broadcast(mgr.broadcast)
    assert executor._broadcast is not bus._broadcast
    assert executor._broadcast == bus._broadcast

    dag = DagExecutionGraph(
        dag_id=f"dag_dedup_{uuid.uuid4().hex[:6]}",
        session_id="s_dedup",
        prompt="Push commit",
        nodes=[
            DagTaskNode(
                node_id="push_node",
                title="Git Push Diff",
                model_target=ModelTarget.HYDROGEN,
                permission_tier=PermissionTier.TIER_2_AMBER,
                input_payload={"task": "git_push", "diff": "OPENAI_KEY = 'sk-proj-abcdefghijklmnopqrstuvwxyz12345678'"},
            )
        ],
    )
    res = await executor.run_dag(dag, scrubbed_prompt="Push commit", session_id="s_dedup")
    assert res["dag"].status == NodeStatus.FAILED
    escalations = [p for et, p in events if et == "a2a.escalation"]
    assert len(escalations) == 1


@pytest.mark.asyncio
async def test_neon_orchestrator_multistep_increments_hop_count_and_enforces_max_hops(tmp_path, monkeypatch):
    import neon.orchestrator as orch_mod
    from neon.orchestrator import ExecutionPlan, NeonOrchestrator, PlanStep
    from neon.hydrogen_runtime import HydrogenProfile, WorkerStepCall

    _, bus, vault, _ = _isolated_env(tmp_path)
    monkeypatch.setattr(orch_mod, "a2a_bus", bus, raising=False)
    monkeypatch.setattr(orch_mod, "blackboard_vault", vault, raising=False)

    orch = NeonOrchestrator()
    steps = []
    for idx in range(1, 7):
        profile = HydrogenProfile.BROWSER if idx % 2 == 1 else HydrogenProfile.DEV
        call = (
            WorkerStepCall(tool="native__hud_set_orb_mood", arguments={"state": "THINKING"})
            if profile == HydrogenProfile.BROWSER
            else WorkerStepCall(tool="mcp__mcp-devtools__git_status", arguments={})
        )
        steps.append(
            PlanStep(
                task_id=f"step_{idx}",
                title=f"Chain step {idx}",
                profile=profile,
                dependencies=[f"step_{idx - 1}"] if idx > 1 else [],
                calls=[call],
            )
        )
    plan = ExecutionPlan(
        plan_id=f"plan_hops_{uuid.uuid4().hex[:6]}",
        goal="Six step chain",
        steps=steps,
    )
    monkeypatch.setattr(orch, "compile_plan", lambda goal, page_context=None: plan)

    outcome = await orch.dispatch("Six step chain")
    assert outcome["success"] is True

    all_msgs = await bus.list_messages(thread_id=plan.plan_id, limit=20)
    assert len(all_msgs) == 5
    assert [m["guardrails"]["hop_count"] for m in all_msgs] == [1, 2, 3, 4, 5]
    assert [m["accepted"] for m in all_msgs] == [True, True, True, True, False]
    assert all_msgs[4]["rejection_reason"] == "MAX_HOPS_EXCEEDED"


def test_a2a_scout_verify_http_endpoint(tmp_path, monkeypatch):
    import main as daemon_main
    import neon.a2a_workflows as wf

    _, bus, vault, registry = _isolated_env(tmp_path)
    monkeypatch.setattr(daemon_main, "a2a_bus", bus)
    monkeypatch.setattr(wf, "a2a_bus", bus)
    monkeypatch.setattr(wf, "blackboard_vault", vault)
    monkeypatch.setattr(wf, "capability_registry", registry)
    monkeypatch.setattr(wf, "path_sandbox", PathSandbox(allowed_roots=[str(tmp_path)], allow_temp=True))

    sample = tmp_path / "worker.py"
    sample.write_text("async def process_job(job_id: str):\n    return {'ok': True, 'job_id': job_id}\n")

    tid = f"t_http_{uuid.uuid4().hex[:6]}"
    with TestClient(daemon_main.app) as client:
        resp = client.post(
            "/api/v1/a2a/workflows/scout_verify",
            json={
                "thread_id": tid,
                "repo_file": str(sample),
                "target_symbols": ["process_job"],
                "goal": "Verify job processing",
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["success"] is True
        assert body["status"] == "VERIFIED"
        assert body["hops"] == 2
        assert body["artifact_uri"].startswith(f"workspace://artifacts/{tid}/")

        # Disallowed system path must fail with HTTP 403 PermissionError
        blocked = client.post(
            "/api/v1/a2a/workflows/scout_verify",
            json={
                "thread_id": f"{tid}_blocked",
                "repo_file": r"C:\Windows\System32\drivers\etc\hosts",
                "target_symbols": [],
                "goal": "Read system file",
            },
        )
        assert blocked.status_code == 403

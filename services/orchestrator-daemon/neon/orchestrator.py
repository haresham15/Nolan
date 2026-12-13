"""
Neon Control Plane Orchestrator (PRD 2 Section 1 & 2)
- Fast-Path (<400ms) vs Deep-Path intent routing
- Compiles goals into structured JSON `ExecutionPlan` DAGs across the 4 Hydrogen profiles
- Lazy-matches `SKILL.md` metadata and injects full SOP exclusively into assigned workers
- Dispatches independent Hydrogen worker waves in parallel (`asyncio.gather`)
- Streams live telemetry (`PLAN_CREATED`, `AGENT_SPAWNED`, `TOOL_CALLED`, `APPROVAL_REQUIRED`,
  `ARTIFACT_READY`, `AGENT_FAILED`) over WebSocket to drive the 3D Nolan Neural Sphere
"""
import asyncio
import time
import uuid
from collections import OrderedDict
from typing import Any, Awaitable, Callable, Dict, List, Optional

from pydantic import BaseModel, Field

from adapters.homelab_watchdog import homelab_watchdog
from contracts.schemas import PermissionResolution
from database.db import db
from .hydrogen_runtime import HydrogenProfile, HydrogenWorker, WorkerResult, WorkerStepCall
from .skill_loader import skill_loader


class PlanStep(BaseModel):
    task_id: str
    title: str
    profile: HydrogenProfile
    dependencies: List[str] = Field(default_factory=list)
    skill_name: Optional[str] = None
    calls: List[WorkerStepCall] = Field(default_factory=list)


class ExecutionPlan(BaseModel):
    plan_id: str = Field(default_factory=lambda: f"plan-{uuid.uuid4().hex[:8]}")
    goal: str
    route_mode: str = "DEEP_PATH"  # FAST_PATH | DEEP_PATH
    matched_skills: List[str] = Field(default_factory=list)
    steps: List[PlanStep] = Field(default_factory=list)
    status: str = "CREATED"


BroadcastFn = Callable[[str, Dict[str, Any]], Awaitable[None]]


class NeonOrchestrator:
    def __init__(self):
        self._broadcast: Optional[BroadcastFn] = None
        # Bounded map of paused worker approvals -> resume context
        self._paused_workers: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()
        self._max_paused = 64

    def bind_broadcast(self, broadcast: BroadcastFn):
        self._broadcast = broadcast

    async def _emit(self, event_type: str, payload: Dict[str, Any]):
        if self._broadcast:
            await self._broadcast(event_type, payload)

    def classify_path(self, goal: str) -> str:
        low = goal.lower()
        deep_markers = (
            "inspect", "github", "issue", "pr", "pull request", "fix plan", "refactor",
            "compare", "scrape", "research", "calendar", "schedule", "email", "click",
            "highlight", "build", "test", "deploy", "audit", "summarize repo",
        )
        if any(m in low for m in deep_markers) or len(goal.split()) >= 14:
            return "DEEP_PATH"
        return "FAST_PATH"

    def compile_plan(self, goal: str, page_context: Optional[str] = None) -> ExecutionPlan:
        """Compiles a natural-language goal into a structured multi-agent ExecutionPlan DAG."""
        low = goal.lower()
        route_mode = self.classify_path(goal)
        matched = skill_loader.match_skills(goal, top_k=2)
        matched_names = [m.name for m in matched]

        steps: List[PlanStep] = []

        needs_browser = any(k in low for k in ("dia", "page", "tab", "dom", "pricing", "table", "highlight", "click", "inspect", "browser"))
        needs_dev = any(k in low for k in ("github", "repo", "issue", "pr", "code", "fix", "refactor", "test", "diff", "build"))
        needs_intel = any(k in low for k in ("research", "compare", "docs", "canvas", "syllabus", "reading", "synthesis", "analyze"))
        needs_ops = any(k in low for k in ("calendar", "schedule", "light", "alarm", "notify", "music", "spotify", "meeting", "email"))

        if needs_browser:
            calls = [WorkerStepCall(tool="native__dia_extract_dom", arguments={"include_screenshot": True})]
            if "click" in low or "submit" in low:
                calls.append(WorkerStepCall(tool="native__dia_click_element", arguments={"nolan_id": "nolan-1"}))
            steps.append(
                PlanStep(
                    task_id="step_browser",
                    title="Inspect active Dia tab DOM & screenshot",
                    profile=HydrogenProfile.BROWSER,
                    dependencies=[],
                    skill_name=next((n for n in matched_names if "dia" in n or "page" in n), None),
                    calls=calls,
                )
            )

        if needs_dev:
            deps = ["step_browser"] if needs_browser else []
            calls = [
                WorkerStepCall(tool="mcp__mcp-devtools__git_status", arguments={}),
                WorkerStepCall(tool="mcp__mcp-antigravity__gemini_argon_plan", arguments={"prompt": goal}),
            ]
            if "pr" in low and "create" in low:
                calls.append(WorkerStepCall(tool="mcp__mcp-devtools__github_create_pr", arguments={"title": goal[:72], "body": "Drafted by Neon"}))
            steps.append(
                PlanStep(
                    task_id="step_dev",
                    title="Inspect repository & draft engineering plan",
                    profile=HydrogenProfile.DEV,
                    dependencies=deps,
                    skill_name=next((n for n in matched_names if "github" in n or "pr" in n), None),
                    calls=calls,
                )
            )

        if needs_intel:
            use_hl, _ = homelab_watchdog.should_route_to_homelab("intel")
            steps.append(
                PlanStep(
                    task_id="step_intel",
                    title="High-context retrieval & synthesis",
                    profile=HydrogenProfile.LOCAL_QWEN if use_hl else HydrogenProfile.INTEL,
                    dependencies=[],
                    calls=[WorkerStepCall(tool="mcp__mcp-chatgpt__chatgpt_synthesize", arguments={"prompt": goal})],
                )
            )

        if needs_ops:
            use_hl, _ = homelab_watchdog.should_route_to_homelab("ops")
            steps.append(
                PlanStep(
                    task_id="step_ops",
                    title="Workspace calendar & local ops dispatch",
                    profile=HydrogenProfile.LOCAL_QWEN if use_hl else HydrogenProfile.OPS,
                    dependencies=[],
                    calls=[WorkerStepCall(tool="mcp__mcp-workspace__list_calendar_events", arguments={"day": "today"})],
                )
            )

        if not steps:
            use_hl, _ = homelab_watchdog.should_route_to_homelab("general")
            steps.append(
                PlanStep(
                    task_id="step_general",
                    title="Direct Neon architectural response",
                    profile=HydrogenProfile.LOCAL_QWEN if use_hl else HydrogenProfile.DEV,
                    dependencies=[],
                    calls=[WorkerStepCall(tool="mcp__mcp-antigravity__gemini_argon_plan", arguments={"prompt": goal})],
                )
            )

        return ExecutionPlan(
            goal=goal,
            route_mode=route_mode,
            matched_skills=matched_names,
            steps=steps,
            status="CREATED",
        )

    async def dispatch(self, goal: str, page_context: Optional[str] = None) -> Dict[str, Any]:
        start = time.perf_counter()
        plan = self.compile_plan(goal, page_context=page_context)

        await self._emit("neon.PLAN_CREATED", plan.model_dump(mode="json"))

        results_by_task: Dict[str, WorkerResult] = {}
        remaining = list(plan.steps)
        paused_gate_id: Optional[str] = None

        while remaining:
            ready = [s for s in remaining if all(dep in results_by_task and results_by_task[dep].status == "COMPLETED" for dep in s.dependencies)]
            if not ready:
                plan.status = "FAILED"
                break

            async def _run_step(step: PlanStep) -> WorkerResult:
                skill_doc = skill_loader.load_full_skill(step.skill_name) if step.skill_name else None
                worker = HydrogenWorker(
                    task_id=step.task_id,
                    profile=step.profile,
                    goal=f"{step.title}: {goal}",
                    planned_calls=step.calls,
                    skill_doc=skill_doc,
                    emit=self._emit,
                )
                return await worker.run()

            wave_results = await asyncio.gather(*(_run_step(s) for s in ready))

            for step, wres in zip(ready, wave_results):
                results_by_task[step.task_id] = wres
                remaining.remove(step)
                if wres.status == "WAITING_APPROVAL" and wres.pending_gate_id:
                    paused_gate_id = wres.pending_gate_id
                    self._paused_workers[paused_gate_id] = {
                        "plan": plan,
                        "step": step,
                        "goal": goal,
                        "paused_step_index": wres.paused_step_index or 0,
                        "paused_tool": wres.paused_tool,
                        "remaining": list(remaining),
                        "results_by_task": dict(results_by_task),
                    }
                    while len(self._paused_workers) > self._max_paused:
                        self._paused_workers.popitem(last=False)

            if paused_gate_id:
                plan.status = "WAITING_APPROVAL"
                break

            if any(r.status == "FAILED" for r in wave_results):
                plan.status = "FAILED"
                break

        if not remaining and plan.status == "CREATED":
            plan.status = "COMPLETED"

        total_tokens = sum(r.tokens_used for r in results_by_task.values())
        await db.run(db.record_token_usage, "NEON_ORCHESTRATOR", "HYDROGEN_FLEET", total_tokens, total_tokens // 2, False, 0)

        spoken_summary = (
            f"Approval required before proceeding, sir."
            if paused_gate_id
            else f"Neon orchestration {plan.status.lower()}. Executed {len(results_by_task)} Hydrogen worker(s) in {round((time.perf_counter() - start) * 1000, 1)}ms."
        )

        return {
            "success": plan.status in ("COMPLETED", "WAITING_APPROVAL"),
            "plan": plan.model_dump(mode="json"),
            "workers": [r.model_dump(mode="json") for r in results_by_task.values()],
            "paused_gate_id": paused_gate_id,
            "voice_summary": spoken_summary,
        }

    async def resume_approval(self, gate_id: str, resolution: PermissionResolution) -> Optional[Dict[str, Any]]:
        ctx = self._paused_workers.pop(gate_id, None)
        if not ctx:
            return None
        plan: ExecutionPlan = ctx["plan"]
        step: PlanStep = ctx["step"]
        goal: str = ctx["goal"]
        paused_step_index: int = int(ctx.get("paused_step_index", 0))
        paused_tool: Optional[str] = ctx.get("paused_tool")
        remaining: List[PlanStep] = list(ctx.get("remaining", []))
        results_by_task: Dict[str, WorkerResult] = dict(ctx.get("results_by_task", {}))

        if resolution != PermissionResolution.APPROVED:
            plan.status = "FAILED"
            await self._emit("neon.AGENT_FAILED", {"task_id": step.task_id, "profile": step.profile.value, "error": "Denied by user"})
            return {"resumed": True, "status": "DENIED", "voice_summary": "Understood, sir. Action cancelled."}

        skill_doc = skill_loader.load_full_skill(step.skill_name) if step.skill_name else None
        worker = HydrogenWorker(
            task_id=step.task_id,
            profile=step.profile,
            goal=f"{step.title}: {goal}",
            planned_calls=step.calls,
            skill_doc=skill_doc,
            emit=self._emit,
        )
        # Only approve the specific gated tool and resume from the paused step index (no duplicate side effects)
        approved_tools = {paused_tool} if paused_tool else set()
        wres = await worker.run(approved_tools=approved_tools, start_step_index=paused_step_index)
        results_by_task[step.task_id] = wres

        if wres.status == "WAITING_APPROVAL" and wres.pending_gate_id:
            self._paused_workers[wres.pending_gate_id] = {
                "plan": plan,
                "step": step,
                "goal": goal,
                "paused_step_index": wres.paused_step_index or 0,
                "paused_tool": wres.paused_tool,
                "remaining": remaining,
                "results_by_task": results_by_task,
            }
            return {
                "resumed": True,
                "status": "WAITING_APPROVAL",
                "pending_gate_id": wres.pending_gate_id,
                "worker": wres.model_dump(mode="json"),
                "voice_summary": "Additional confirmation required for the next mutating tool, sir.",
            }

        # Continue executing remaining downstream DAG steps
        while remaining and wres.status == "COMPLETED":
            ready = [s for s in remaining if all(dep in results_by_task and results_by_task[dep].status == "COMPLETED" for dep in s.dependencies)]
            if not ready:
                break
            async def _run_next(s: PlanStep) -> WorkerResult:
                sdoc = skill_loader.load_full_skill(s.skill_name) if s.skill_name else None
                nw = HydrogenWorker(
                    task_id=s.task_id,
                    profile=s.profile,
                    goal=f"{s.title}: {goal}",
                    planned_calls=s.calls,
                    skill_doc=sdoc,
                    emit=self._emit,
                )
                return await nw.run()

            wave_res = await asyncio.gather(*(_run_next(s) for s in ready))
            next_pause = False
            for s, wr in zip(ready, wave_res):
                results_by_task[s.task_id] = wr
                remaining.remove(s)
                if wr.status == "WAITING_APPROVAL" and wr.pending_gate_id:
                    next_pause = True
                    self._paused_workers[wr.pending_gate_id] = {
                        "plan": plan,
                        "step": s,
                        "goal": goal,
                        "paused_step_index": wr.paused_step_index or 0,
                        "paused_tool": wr.paused_tool,
                        "remaining": list(remaining),
                        "results_by_task": dict(results_by_task),
                    }
            if next_pause:
                plan.status = "WAITING_APPROVAL"
                break

        if not remaining and wres.status == "COMPLETED":
            plan.status = "COMPLETED"
        return {
            "resumed": True,
            "status": plan.status,
            "worker": wres.model_dump(mode="json"),
            "workers": [r.model_dump(mode="json") for r in results_by_task.values()],
            "voice_summary": f"Confirmed and completed {step.profile.value} and downstream tasks cleanly, sir.",
        }


neon_orchestrator = NeonOrchestrator()

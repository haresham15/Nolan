"""
Hydrogen Ephemeral Sub-Agent Runtime (PRD 2 Section 3)
Four specialized worker profiles:
- `hydrogen-browser`: Fast multimodal -> Dia DOM, screenshot, highlight, click
- `hydrogen-dev`: High-precision coding -> Filesystem, GitHub, Terminal, Context7
- `hydrogen-intel`: High-context retrieval -> Web search, Firecrawl, Vector/Memory
- `hydrogen-ops`: Fast tool-calling -> Calendar, Email, Smart Home, OS automation

Each worker executes a bounded ReAct loop (max_steps=8, strict token budget,
exponential backoff on tool timeouts, and Tier-1+ HITL approval pauses).
"""
import asyncio
import json
import os
import time
import uuid
from enum import Enum
from typing import Any, Awaitable, Callable, Dict, List, Optional

import httpx
from pydantic import BaseModel, Field

from adapters.homelab_watchdog import homelab_watchdog
from contracts.schemas import PermissionTier
from database.db import db
from security import permission_engine
from .mcp_hub import is_tool_allowed_for_worker, mcp_hub
from .native_tools import native_tools
from .skill_loader import SkillDocument


class HydrogenProfile(str, Enum):
    BROWSER = "hydrogen-browser"
    DEV = "hydrogen-dev"
    INTEL = "hydrogen-intel"
    OPS = "hydrogen-ops"
    LOCAL_QWEN = "hydrogen-local-qwen"


class WorkerStepCall(BaseModel):
    tool: str
    arguments: Dict[str, Any] = Field(default_factory=dict)


class WorkerResult(BaseModel):
    worker_id: str
    task_id: str
    profile: HydrogenProfile
    status: str = "COMPLETED"  # COMPLETED | WAITING_APPROVAL | FAILED | BUDGET_EXCEEDED
    summary: str = ""
    artifacts: List[Dict[str, Any]] = Field(default_factory=list)
    steps_taken: int = 0
    tokens_used: int = 0
    latency_ms: float = 0.0
    pending_gate_id: Optional[str] = None
    paused_step_index: Optional[int] = None
    paused_tool: Optional[str] = None
    error: Optional[str] = None
    worker_node: str = "LOCAL_PC"
    cost_usd_saved: float = 0.0


async def call_homelab_qwen_json(
    goal: str,
    schema_hint: Optional[Dict[str, Any]] = None,
    timeout_sec: float = 8.0,
) -> Dict[str, Any]:
    """
    Invokes the Home Lab OpenAI-compatible Qwen endpoint with strict JSON-object mode.
    Returns `{"ok": True, "data": ..., "tokens": int, "worker_node": "HOMELAB_QWEN"}`
    or `{"ok": False, "error": ...}` for clean circuit-breaker fallback.
    """
    use_homelab, reason = homelab_watchdog.should_route_to_homelab()
    if not use_homelab:
        return {"ok": False, "fallback": "CLOUD", "error": f"Home Lab bypassed: {reason}"}

    base_url = homelab_watchdog.get_inference_base_url()
    model_alias = os.getenv("NOLAN_HOMELAB_MODEL", homelab_watchdog.get_snapshot().active_model or "qwen-35b-local")
    sys_msg = (
        "You are a N.O.L.A.N. Hydrogen worker. Respond strictly with valid JSON matching the requested schema."
    )
    user_msg = goal if not schema_hint else f"{goal}\n\nRequired JSON schema keys: {json.dumps(schema_hint)}"

    homelab_watchdog.increment_queue(1)
    try:
        async with httpx.AsyncClient(timeout=timeout_sec) as client:
            resp = await client.post(
                f"{base_url}/v1/chat/completions",
                json={
                    "model": model_alias,
                    "messages": [
                        {"role": "system", "content": sys_msg},
                        {"role": "user", "content": user_msg},
                    ],
                    "temperature": 0.1,
                    "response_format": {"type": "json_object"},
                },
            )
            if resp.status_code != 200:
                return {"ok": False, "fallback": "CLOUD", "error": f"Home Lab HTTP {resp.status_code}"}
            payload = resp.json()
            content = payload["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            usage = payload.get("usage") or {}
            total_tok = int(usage.get("total_tokens") or max(64, len(content) // 4))
            return {"ok": True, "data": parsed, "tokens": total_tok, "worker_node": "HOMELAB_QWEN"}
    except Exception as exc:
        return {"ok": False, "fallback": "CLOUD", "error": str(exc)}
    finally:
        homelab_watchdog.increment_queue(-1)


TelemetryEmitFn = Callable[[str, Dict[str, Any]], Awaitable[None]]


# Mutating tools that trigger Tier-1+ HITL reddish-orange orb confirmation (PRD 2 Section 5)
HITL_MUTATING_KEYWORDS = (
    "click_element",
    "submit",
    "write_file",
    "edit_file",
    "github_create_pr",
    "create_issue",
    "git_push",
    "send_email",
    "delete",
    "execute_terminal",
)


class HydrogenWorker:
    """Ephemeral, stateless ReAct sub-agent with strict step, token, and allowlist bounds."""

    def __init__(
        self,
        task_id: str,
        profile: HydrogenProfile,
        goal: str,
        planned_calls: List[WorkerStepCall],
        skill_doc: Optional[SkillDocument] = None,
        max_steps: int = 8,
        token_budget: int = 4000,
        emit: Optional[TelemetryEmitFn] = None,
    ):
        self.worker_id = f"hw-{uuid.uuid4().hex[:8]}"
        self.task_id = task_id
        self.profile = profile
        self.goal = goal
        self.planned_calls = planned_calls[:max_steps]
        self.skill_doc = skill_doc
        self.max_steps = max_steps
        self.token_budget = token_budget
        self._emit = emit

    async def _publish(self, event_name: str, payload: Dict[str, Any]):
        if self._emit:
            await self._emit(f"neon.{event_name}", {"worker_id": self.worker_id, "task_id": self.task_id, "profile": self.profile.value, **payload})

    def _needs_hitl_approval(self, tool_name: str) -> Optional[PermissionTier]:
        low = tool_name.lower()
        if any(k in low for k in ("delete", "drop", "destroy", "transfer_funds")):
            return PermissionTier.TIER_3_CRITICAL
        if any(k in low for k in HITL_MUTATING_KEYWORDS):
            return PermissionTier.TIER_1_SOFT
        return None

    async def _invoke_with_backoff(self, tool_name: str, args: Dict[str, Any], extra_tools: List[str], max_retries: int = 2) -> Dict[str, Any]:
        delay = 0.25
        last_res: Dict[str, Any] = {"ok": False, "error": "No attempt made"}
        for attempt in range(max_retries + 1):
            if tool_name.startswith("native__"):
                if not is_tool_allowed_for_worker(self.profile.value, tool_name, extra_tools):
                    return {"ok": False, "blocked": True, "error": f"Tool '{tool_name}' forbidden for {self.profile.value}."}
                last_res = await native_tools.invoke(tool_name, args)
            else:
                last_res = await mcp_hub.invoke(self.profile.value, tool_name, args, extra_skill_tools=extra_tools)

            if last_res.get("ok") or last_res.get("blocked"):
                return last_res
            if attempt < max_retries:
                await asyncio.sleep(delay)
                delay *= 2.0
        return last_res

    async def run(self, approved_tools: Optional[set[str]] = None, start_step_index: int = 0) -> WorkerResult:
        start = time.perf_counter()
        approved = set(approved_tools or set())
        extra_skill_tools = self.skill_doc.metadata.allowed_tools if self.skill_doc else []
        artifacts: List[Dict[str, Any]] = []
        tokens_used = len(self.goal) // 4 + (len(self.skill_doc.instructions_markdown) // 4 if self.skill_doc else 0)

        await self._publish("AGENT_SPAWNED", {
            "label": self.goal[:80],
            "skill": self.skill_doc.metadata.name if self.skill_doc else None,
            "max_steps": self.max_steps,
        })

        steps_taken = 0
        for step_idx in range(max(0, start_step_index), len(self.planned_calls)):
            call = self.planned_calls[step_idx]
            if steps_taken >= self.max_steps:
                break
            if tokens_used >= self.token_budget:
                latency = round((time.perf_counter() - start) * 1000, 1)
                return WorkerResult(
                    worker_id=self.worker_id,
                    task_id=self.task_id,
                    profile=self.profile,
                    status="BUDGET_EXCEEDED",
                    summary=f"Worker reached token budget ({tokens_used}/{self.token_budget}).",
                    artifacts=artifacts,
                    steps_taken=steps_taken,
                    tokens_used=tokens_used,
                    latency_ms=latency,
                )

            # Tiered HITL Guardrail Check
            required_tier = self._needs_hitl_approval(call.tool)
            if required_tier is not None and call.tool not in approved:
                gate = permission_engine.create_gate(
                    dag_id=f"NEON:{self.task_id}",
                    tier=required_tier,
                    mcp_server=self.profile.value,
                    tool_name=call.tool,
                    payload=call.arguments,
                    explanation=f"{self.profile.value} requests confirmation to invoke '{call.tool}'.",
                )
                await self._publish("APPROVAL_REQUIRED", {
                    "gate_id": gate.gate_id,
                    "tool_name": call.tool,
                    "tier": int(required_tier),
                    "explanation": gate.explanation,
                })
                latency = round((time.perf_counter() - start) * 1000, 1)
                return WorkerResult(
                    worker_id=self.worker_id,
                    task_id=self.task_id,
                    profile=self.profile,
                    status="WAITING_APPROVAL",
                    summary=f"Paused awaiting user confirmation for {call.tool}.",
                    artifacts=artifacts,
                    steps_taken=steps_taken,
                    tokens_used=tokens_used,
                    latency_ms=latency,
                    pending_gate_id=gate.gate_id,
                    paused_step_index=step_idx,
                    paused_tool=call.tool,
                )

            await self._publish("TOOL_CALLED", {"step": step_idx + 1, "tool": call.tool})
            res = await self._invoke_with_backoff(call.tool, call.arguments, extra_skill_tools)
            steps_taken += 1
            tokens_used += max(32, len(str(res)) // 4)
            artifacts.append({"tool": call.tool, "ok": bool(res.get("ok")), "output": res})

            if res.get("blocked"):
                await self._publish("AGENT_FAILED", {"error": res.get("error")})
                latency = round((time.perf_counter() - start) * 1000, 1)
                return WorkerResult(
                    worker_id=self.worker_id,
                    task_id=self.task_id,
                    profile=self.profile,
                    status="FAILED",
                    summary=str(res.get("error")),
                    artifacts=artifacts,
                    steps_taken=steps_taken,
                    tokens_used=tokens_used,
                    latency_ms=latency,
                    error=str(res.get("error")),
                )

        latency = round((time.perf_counter() - start) * 1000, 1)
        is_local_qwen = self.profile == HydrogenProfile.LOCAL_QWEN
        worker_node = "HOMELAB_QWEN" if is_local_qwen else "LOCAL_PC"
        # Estimate saved cloud cost (~$0.003 per 1k blended tokens avoided on Home Lab)
        cost_saved = round((tokens_used / 1000.0) * 0.003, 6) if is_local_qwen else 0.0
        if is_local_qwen:
            qwen_res = await call_homelab_qwen_json(self.goal)
            if qwen_res.get("ok"):
                artifacts.append({"tool": "homelab__qwen_json", "ok": True, "output": qwen_res.get("data")})
                tokens_used += int(qwen_res.get("tokens") or 0)
                cost_saved = round((tokens_used / 1000.0) * 0.003, 6)
            else:
                worker_node = "CLOUD"
                cost_saved = 0.0
                artifacts.append({"tool": "homelab__fallback_cloud", "ok": False, "output": qwen_res})

        db.record_token_usage(
            source=f"NEON:{self.task_id}",
            model_target="HOMELAB_QWEN" if worker_node == "HOMELAB_QWEN" else self.profile.value,
            tokens_in=tokens_used // 2,
            tokens_out=tokens_used - (tokens_used // 2),
            worker_node=worker_node,
            cost_usd_saved=cost_saved,
        )

        summary = f"{self.profile.value} ({worker_node}) completed {steps_taken} step(s) for '{self.goal[:70]}'."
        result = WorkerResult(
            worker_id=self.worker_id,
            task_id=self.task_id,
            profile=self.profile,
            status="COMPLETED",
            summary=summary,
            artifacts=artifacts,
            steps_taken=steps_taken,
            tokens_used=tokens_used,
            latency_ms=latency,
            worker_node=worker_node,
            cost_usd_saved=cost_saved,
        )
        await self._publish(
            "ARTIFACT_READY",
            {
                "summary": summary,
                "steps_taken": steps_taken,
                "latency_ms": latency,
                "worker_node": worker_node,
                "cost_usd_saved": cost_saved,
            },
        )
        return result

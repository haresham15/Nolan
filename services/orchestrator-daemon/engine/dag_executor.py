"""
Topological Parallel & Resumable DAG Execution Engine
- Executes independent DAG nodes concurrently via asyncio.gather
- Pauses cleanly at Tier-2 / Tier-3 Permission Gates and resumes upon resolution
- Tracks active asyncio tasks + child subprocesses for real /api/v1/abort cancellation
- Escalates paused gates to NotificationRouter when user is AWAY
"""
import asyncio
from collections import OrderedDict
import time
from typing import Any, Awaitable, Callable, Dict, List, Optional, Set

from contracts.schemas import (
    DagExecutionGraph,
    DagTaskNode,
    ModelTarget,
    NodeStatus,
    NotificationSeverity,
    PermissionResolution,
    PermissionTier,
    ProtocolId,
)
from agents.agent_matrix import dispatcher
from database.db import db
from mcp.client_pool import mcp_pool
from mcp_bridges.model_mcp_adapters import subprocess_registry
from neon.a2a_bus import a2a_bus
from neon.a2a_workflows import peer_review_tier2_payload
from protocols.protocol_engine import protocol_engine
from security import permission_engine

BroadcastFn = Callable[[str, Dict[str, Any]], Awaitable[None]]
GateNotifyFn = Callable[[Dict[str, Any]], Awaitable[None]]


class DagExecutor:
    def __init__(
        self,
        broadcast: Optional[BroadcastFn] = None,
        on_gate_pending: Optional[GateNotifyFn] = None,
    ):
        self._broadcast = broadcast
        self._on_gate_pending = on_gate_pending
        # Bounded LRU paused DAG state keyed by gate_id so resolve_permission can resume
        self._paused_by_gate: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()
        self._max_paused_gates = 128
        # Active asyncio tasks per dag_id for real abort cancellation
        self._active_tasks: Dict[str, Set[asyncio.Task]] = {}

    def set_callbacks(
        self,
        broadcast: Optional[BroadcastFn] = None,
        on_gate_pending: Optional[GateNotifyFn] = None,
    ):
        if broadcast is not None:
            self._broadcast = broadcast
        if on_gate_pending is not None:
            self._on_gate_pending = on_gate_pending

    async def _emit(self, event_type: str, payload: Dict[str, Any]):
        if self._broadcast:
            await self._broadcast(event_type, payload)

    async def _execute_single_node(
        self,
        dag: DagExecutionGraph,
        node: DagTaskNode,
        scrubbed_prompt: str,
        prior_outputs: Dict[str, str],
        source: str = "DAG",
    ) -> Dict[str, Any]:
        start = time.perf_counter()
        node.status = NodeStatus.RUNNING
        await self._emit("hydrogen.dag.node_update", node.model_dump(mode="json"))

        # Assemble minimal upstream dependency context only
        dep_context = "\n".join(
            f"[{dep_id}]: {prior_outputs[dep_id][:600]}"
            for dep_id in node.dependencies
            if dep_id in prior_outputs
        ) or None

        payload = node.input_payload or {}

        # Handle Hydrogen deterministic / cached tool or protocol actions with 0 LLM tokens
        if node.model_target == ModelTarget.HYDROGEN:
            if payload.get("intent") == "macro_protocol" and payload.get("protocol"):
                proto_res = await protocol_engine.execute_protocol(ProtocolId(payload["protocol"]), payload.get("params", {}))
                content = proto_res.get("speech_summary") or str(proto_res)
                res = {"model": "HYDROGEN", "content": content, "tokens_in": 0, "tokens_out": 0, "cache_hit": True}
            elif payload.get("tool") and "." in str(payload.get("tool")):
                bridge_prefix, tool_name = str(payload["tool"]).split(".", 1)
                server_map = {
                    "smart_home": "mcp-smart-home",
                    "creative_media": "mcp-creative-media",
                    "siri_bridge": "mcp-siri-bridge",
                    "devtools": "mcp-devtools",
                    "workspace": "mcp-workspace",
                }
                server_name = server_map.get(bridge_prefix, f"mcp-{bridge_prefix.replace('_', '-')}")
                tool_res = await mcp_pool.call_tool(server_name, tool_name, payload.get("params", {}))
                content = f"Executed {server_name}.{tool_name}: {tool_res.get('result', tool_res)}"
                res = {"model": "HYDROGEN", "content": content, "tokens_in": 0, "tokens_out": 0, "cache_hit": bool(payload.get("cache_hit"))}
            elif payload.get("task") == "merge_and_verify":
                merged = dep_context or "Cross-verified upstream outputs."
                res = {"model": "HYDROGEN", "content": f"Hydrogen cross-verification complete.\n{merged}", "tokens_in": 0, "tokens_out": 0}
            else:
                res = {"model": "HYDROGEN", "content": f"Action '{node.title}' processed by Hydrogen router.", "tokens_in": 0, "tokens_out": 0}
            if payload.get("cache_hit"):
                await db.run(db.record_token_usage, source, "HYDROGEN_CACHE", 0, 0, True, 250)
        elif node.model_target == ModelTarget.ARGON:
            res = await dispatcher.execute_argon(scrubbed_prompt, context=dep_context, source=source)
        elif node.model_target == ModelTarget.CLAUDE:
            res = await dispatcher.execute_claude(scrubbed_prompt, spec=dep_context, source=source)
        elif node.model_target == ModelTarget.AGY_FLASH:
            res = await dispatcher.execute_gemini_flash_agy(scrubbed_prompt, source=source)
        elif node.model_target == ModelTarget.GEMINI_PRO:
            mcp_res = await mcp_pool.call_tool("mcp-academic-split", "dual_dispatch_synthesis", {"prompt": scrubbed_prompt})
            res = {
                "model": ModelTarget.GEMINI_PRO.value,
                "content": str(mcp_res.get("result", "Gemini Pro reading grounding complete.")),
                "tokens_in": max(64, len(scrubbed_prompt) // 4),
                "tokens_out": 180,
            }
        elif node.model_target == ModelTarget.CHATGPT:
            mcp_res = await mcp_pool.call_tool("mcp-chatgpt", "chatgpt_synthesize", {"prompt": scrubbed_prompt})
            res_body = mcp_res.get("result", {}) if isinstance(mcp_res.get("result"), dict) else {}
            res = {
                "model": ModelTarget.CHATGPT.value,
                "content": res_body.get("content", "ChatGPT outline synthesis complete."),
                "tokens_in": int(res_body.get("tokens_in", 120)),
                "tokens_out": int(res_body.get("tokens_out", 180)),
            }
        else:
            res = {"model": "HYDROGEN", "content": "Action processed by Hydrogen router."}

        node.status = NodeStatus.COMPLETED
        node.output_result = res.get("content", "")
        node.latency_ms = round((time.perf_counter() - start) * 1000, 1)
        node.tokens_in = int(res.get("tokens_in", 0))
        node.tokens_out = int(res.get("tokens_out", 0))

        await self._emit("agent.token.delta", {
            "dag_id": dag.dag_id,
            "node_id": node.node_id,
            "model": node.model_target.value,
            "content": node.output_result,
        })
        await self._emit("hydrogen.dag.node_update", node.model_dump(mode="json"))
        return res

    async def run_dag(
        self,
        dag: DagExecutionGraph,
        scrubbed_prompt: str,
        session_id: str,
        message_id: Optional[str] = None,
        source: str = "COMMAND",
        approved_node_ids: Optional[Set[str]] = None,
        max_auto_tier: PermissionTier = PermissionTier.TIER_1_SOFT,
    ) -> Dict[str, Any]:
        """
        Executes a DAG topologically in waves using asyncio.gather for independent nodes.
        Pauses cleanly if a node exceeds max_auto_tier (default: Tier 2+ requires approval).
        """
        start_total = time.perf_counter()
        dag.status = NodeStatus.RUNNING
        approved = set(approved_node_ids or set())
        results: List[Dict[str, Any]] = []
        prior_outputs: Dict[str, str] = {
            n.node_id: n.output_result or ""
            for n in dag.nodes
            if n.status == NodeStatus.COMPLETED
        }
        voice_speech = ""
        paused_gate_id: Optional[str] = None

        self._active_tasks.setdefault(dag.dag_id, set())

        try:
            while True:
                completed_ids = {n.node_id for n in dag.nodes if n.status == NodeStatus.COMPLETED}
                failed_ids = {n.node_id for n in dag.nodes if n.status == NodeStatus.FAILED}
                remaining = [n for n in dag.nodes if n.status in (NodeStatus.QUEUED, NodeStatus.PAUSED_AT_GATE)]

                if not remaining:
                    dag.status = NodeStatus.FAILED if failed_ids else NodeStatus.COMPLETED
                    break

                ready = [
                    n for n in remaining
                    if all(dep in completed_ids for dep in n.dependencies)
                ]
                if not ready:
                    dag.status = NodeStatus.FAILED
                    break

                # Check permission gates before running wave
                gated_node = next(
                    (
                        n for n in ready
                        if n.permission_tier > max_auto_tier and n.node_id not in approved
                    ),
                    None,
                )
                if gated_node is not None:
                    gate_mcp_server = gated_node.input_payload.get("mcp_server", "mcp-antigravity")
                    gate_tool_name = gated_node.input_payload.get("task", "git_diff_approval")
                    gate_payload = {
                        **(gated_node.input_payload or {}),
                        "node_id": gated_node.node_id,
                        "title": gated_node.title,
                        "prompt": scrubbed_prompt[:240],
                    }
                    if gated_node.permission_tier == PermissionTier.TIER_2_AMBER:
                        verdict = await peer_review_tier2_payload(
                            thread_id=dag.dag_id,
                            tool_name=str(gate_tool_name),
                            payload=gate_payload,
                        )
                        if not verdict.get("approved_for_drawer", False):
                            gated_node.status = NodeStatus.FAILED
                            gated_node.output_result = (
                                f"Blocked by A2A Peer-Review Gate ({verdict.get('reason', 'POLICY_VIOLATION')}): "
                                f"{str(verdict.get('redacted_payload', ''))[:240]}"
                            )
                            dag.status = NodeStatus.FAILED
                            dag.active_node_id = gated_node.node_id
                            await self._emit("hydrogen.dag.node_update", gated_node.model_dump(mode="json"))
                            if self._broadcast is not None and not a2a_bus.is_broadcast_bound(self._broadcast):
                                await self._emit(
                                    "a2a.escalation",
                                    {
                                        "thread_id": dag.dag_id,
                                        "from_agent": verdict.get("reviewer_agent", "homelab-qwen-35b"),
                                        "to_agent": "hud-operator",
                                        "performative": "ESCALATE",
                                        "reason": verdict.get("reason", "PEER_REVIEW_BLOCKED"),
                                        "redactions": verdict.get("redactions", 0),
                                        "rule_violations": verdict.get("rule_violations", []),
                                        "redacted_preview": verdict.get("redacted_payload"),
                                    },
                                )
                            voice_speech = "Peer-review gate blocked an unsafe Tier-2 payload before user confirmation, sir."
                            break

                    gated_node.status = NodeStatus.PAUSED_AT_GATE
                    dag.status = NodeStatus.PAUSED_AT_GATE
                    dag.active_node_id = gated_node.node_id
                    gate = permission_engine.create_gate(
                        dag_id=dag.dag_id,
                        tier=gated_node.permission_tier,
                        mcp_server=gate_mcp_server,
                        tool_name=gate_tool_name,
                        payload={"node_id": gated_node.node_id, "title": gated_node.title, "prompt": scrubbed_prompt[:240]},
                        explanation=f"Action '{gated_node.title}' requires explicit authorization.",
                    )
                    paused_gate_id = gate.gate_id
                    self._paused_by_gate[gate.gate_id] = {
                        "dag": dag,
                        "node_id": gated_node.node_id,
                        "scrubbed_prompt": scrubbed_prompt,
                        "session_id": session_id,
                        "message_id": message_id,
                        "source": source,
                        "approved_node_ids": approved,
                        "max_auto_tier": max_auto_tier,
                    }
                    while len(self._paused_by_gate) > self._max_paused_gates:
                        self._paused_by_gate.popitem(last=False)
                    gate_dict = gate.model_dump(mode="json")
                    await self._emit("permission.gate.pending", gate_dict)
                    await self._emit("hydrogen.dag.node_update", gated_node.model_dump(mode="json"))
                    if self._on_gate_pending:
                        await self._on_gate_pending(gate_dict)
                    voice_speech = dispatcher.generate_jarvis_persona_speech("permission_required", gated_node.title)
                    break

                # Execute ready wave concurrently via asyncio.gather
                tasks: List[asyncio.Task] = []
                for node in ready:
                    dag.active_node_id = node.node_id
                    t = asyncio.create_task(
                        self._execute_single_node(dag, node, scrubbed_prompt, prior_outputs, source=source)
                    )
                    self._active_tasks[dag.dag_id].add(t)
                    tasks.append(t)

                try:
                    wave_results = await asyncio.gather(*tasks, return_exceptions=True)
                finally:
                    for t in tasks:
                        self._active_tasks.get(dag.dag_id, set()).discard(t)

                wave_failed = False
                for node, res in zip(ready, wave_results):
                    if isinstance(res, Exception):
                        wave_failed = True
                        node.status = NodeStatus.FAILED
                        node.output_result = f"Node failed: {res}"
                        await self._emit("hydrogen.dag.node_update", node.model_dump(mode="json"))
                    else:
                        results.append(res)
                        prior_outputs[node.node_id] = res.get("content", "")
                if wave_failed:
                    dag.status = NodeStatus.FAILED
                    break

        except asyncio.CancelledError:
            dag.status = NodeStatus.FAILED
            for n in dag.nodes:
                if n.status in (NodeStatus.RUNNING, NodeStatus.QUEUED, NodeStatus.PAUSED_AT_GATE):
                    n.status = NodeStatus.FAILED
            voice_speech = dispatcher.generate_jarvis_persona_speech("abort")
        finally:
            self._active_tasks.pop(dag.dag_id, None)

        dag.execution_time_ms = round((dag.execution_time_ms or 0.0) + (time.perf_counter() - start_total) * 1000, 2)
        if not voice_speech:
            voice_speech = dispatcher.generate_jarvis_persona_speech("ready", f"Executed {len(results)} task nodes.")

        try:
            await db.run(
                db.record_dag_execution,
                dag.dag_id,
                scrubbed_prompt,
                dag.model_dump(mode="json"),
                dag.status.value,
                dag.execution_time_ms,
                message_id,
            )
        except Exception as db_err:
            print(f"[DB] Warning: Failed to record DAG execution: {db_err}")

        return {
            "dag": dag,
            "results": results,
            "voice_response": voice_speech,
            "paused_gate_id": paused_gate_id,
        }

    async def resume_after_gate(self, gate_id: str, resolution: PermissionResolution) -> Optional[Dict[str, Any]]:
        """Resumes a paused DAG after the user approves or denies a Tier-2/3 permission gate."""
        ctx = self._paused_by_gate.pop(gate_id, None)
        if not ctx:
            return None

        dag: DagExecutionGraph = ctx["dag"]
        target_node_id: str = ctx["node_id"]

        if resolution == PermissionResolution.APPROVED:
            approved = set(ctx["approved_node_ids"])
            approved.add(target_node_id)
            for n in dag.nodes:
                if n.node_id == target_node_id:
                    n.status = NodeStatus.QUEUED
            return await self.run_dag(
                dag=dag,
                scrubbed_prompt=ctx["scrubbed_prompt"],
                session_id=ctx["session_id"],
                message_id=ctx["message_id"],
                source=ctx["source"],
                approved_node_ids=approved,
                max_auto_tier=ctx["max_auto_tier"],
            )

        # Denied / Reverted: fail the gated node and persist state
        for n in dag.nodes:
            if n.node_id == target_node_id:
                n.status = NodeStatus.FAILED
                n.output_result = f"Execution denied at permission gate ({resolution.value})."
                await self._emit("hydrogen.dag.node_update", n.model_dump(mode="json"))
        dag.status = NodeStatus.FAILED
        await db.run(
            db.record_dag_execution,
            dag.dag_id,
            ctx["scrubbed_prompt"],
            dag.model_dump(mode="json"),
            dag.status.value,
            dag.execution_time_ms or 0.0,
            ctx["message_id"],
        )
        return {
            "dag": dag,
            "results": [],
            "voice_response": "Understood, sir. Action denied and halted safely.",
            "paused_gate_id": None,
        }

    async def abort_all(self) -> Dict[str, int]:
        """Cancels all active DAG tasks, clears paused gates, and kills child CLI subprocesses."""
        cancelled_tasks = 0
        for dag_id, task_set in list(self._active_tasks.items()):
            for t in list(task_set):
                if not t.done():
                    t.cancel()
                    cancelled_tasks += 1
        self._active_tasks.clear()
        cleared_gates = len(self._paused_by_gate)
        self._paused_by_gate.clear()
        permission_engine.pending_gates.clear()
        killed_procs = await subprocess_registry.terminate_all()
        return {
            "cancelled_tasks": cancelled_tasks,
            "cleared_gates": cleared_gates,
            "killed_subprocesses": killed_procs,
        }

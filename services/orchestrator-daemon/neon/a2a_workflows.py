"""
Three Practical A2A Workflows & Peer-Review Gate (N.O.L.A.N. v3.1)
1. Scout-Builder-Verifier (`run_scout_builder_verifier`):
   Local Qwen AST slice -> Blackboard URI -> ARTIFACT_HANDOFF to builder -> CRITIQUE back to Qwen
2. Live-to-Local Escalation (`run_live_local_escalation`):
   Gemini Live -> Local Qwen -> REQUEST_CONTEXT to `dia-browser` on Cloudflare/block -> `narrate_job`
3. Peer-Review Gate (`peer_review_tier2_payload`):
   Scans Tier-2 payloads for leaked secrets (`SecretScrubber`) and destructive rule violations
   before surfacing `PermissionGateRequest` to the user drawer; emits `ESCALATE` on block.
"""
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from comms.gemini_live_session import gemini_live_session
from contracts.schemas import (
    A2AGuardrails,
    A2AMessageEnvelope,
    A2APayload,
    A2APerformative,
)
from hydrogen_router.ast_slicer import ast_slicer
from security.path_sandbox import PathSandbox, sandbox
from security.secret_scrubber import scrubber
from workspace.blackboard import blackboard_vault

path_sandbox: PathSandbox = sandbox

from .a2a_bus import a2a_bus
from .capability_registry import capability_registry
from .dia_bridge import dia_bridge

DESTRUCTIVE_RULE_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    (
        "destructive_rm_rf",
        re.compile(r"(?<![A-Za-z0-9_])rm\s+-[a-zA-Z]*r[a-zA-Z]*f\b", re.IGNORECASE),
    ),
    (
        "destructive_sql_drop",
        re.compile(r"\bDROP\s+(?:TABLE|DATABASE|SCHEMA)\b", re.IGNORECASE),
    ),
    (
        "destructive_system32",
        re.compile(
            r"(?:\b(?:del|erase|rmdir|rd|rm|remove-item|format)\b[^\n;]*system32"
            r"|system32[^\n;]*\b(?:del|erase|rmdir|rd|rm|remove-item)\b)",
            re.IGNORECASE,
        ),
    ),
    (
        "destructive_disk_format",
        re.compile(r"\b(?:format\s+[a-z]:|mkfs(?:\.[a-z0-9]+)?)\b", re.IGNORECASE),
    ),
]


def _discover_agent(
    required_skill: str,
    fallback: str,
    max_cost_tier: Optional[str] = None,
    exclude_agent_id: Optional[str] = None,
) -> str:
    """Resolves the highest-ranked matching agent from capability_registry."""
    candidates = capability_registry.discover(
        required_skill=required_skill,
        max_cost_tier=max_cost_tier,
    )
    for manifest in candidates:
        if exclude_agent_id and manifest.agent_id == exclude_agent_id:
            continue
        return manifest.agent_id
    if max_cost_tier is not None:
        return _discover_agent(
            required_skill=required_skill,
            fallback=fallback,
            max_cost_tier=None,
            exclude_agent_id=exclude_agent_id,
        )
    return fallback


def _scrub_recursive(value: Any) -> Tuple[Any, int]:
    """Recursively scrubs strings inside dicts/lists while preserving structure."""
    if isinstance(value, str):
        return scrubber.scrub(value)
    if isinstance(value, dict):
        total = 0
        out: Dict[str, Any] = {}
        for k, v in value.items():
            clean_k, c_k = scrubber.scrub(str(k)) if isinstance(k, str) else (k, 0)
            clean_v, c_v = _scrub_recursive(v)
            total += c_k + c_v
            out[clean_k] = clean_v
        return out, total
    if isinstance(value, list):
        total = 0
        out_list: List[Any] = []
        for item in value:
            clean_item, c_item = _scrub_recursive(item)
            total += c_item
            out_list.append(clean_item)
        return out_list, total
    if isinstance(value, tuple):
        cleaned, total = _scrub_recursive(list(value))
        return tuple(cleaned), total
    return value, 0


def _collect_rule_violations(payload: Any) -> List[str]:
    """Checks serialized payload text against destructive command/query invariants."""
    serialized = payload if isinstance(payload, str) else json.dumps(payload, default=str)
    return [
        rule_name
        for rule_name, pattern in DESTRUCTIVE_RULE_PATTERNS
        if pattern.search(serialized)
    ]


async def run_scout_builder_verifier(
    thread_id: str,
    repo_file: str,
    target_symbols: Optional[List[str]],
    goal: str,
) -> Dict[str, Any]:
    """
    Workflow 1 (Scout-Builder-Verifier):
    1. Scout (Qwen) slices `repo_file` down to `target_symbols` using `AstCodeSlicer`.
    2. Writes the scrubbed AST slice to `blackboard_vault` -> `workspace://artifacts/...`.
    3. Publishes `ARTIFACT_HANDOFF` (hop 1) to discovered builder (`claude-code` / `agy`).
    4. Writes builder patch proposal to `blackboard_vault` and publishes `CRITIQUE` (hop 2) back to verifier.
    """
    if not path_sandbox.is_path_safe(repo_file, is_write=True):
        raise PermissionError(f"Repository file outside approved workspace sandbox: {repo_file}")

    scout_id = _discover_agent("context_compression", fallback="homelab-qwen-35b", max_cost_tier="LOCAL_FREE")
    builder_id = _discover_agent("patch_diff", fallback="claude-code", exclude_agent_id=scout_id)
    verifier_id = _discover_agent("code_review", fallback=scout_id)

    slice_res = ast_slicer.slice_file(repo_file, target_symbols=target_symbols)
    if not slice_res.get("success"):
        return {
            "status": "FAILED",
            "thread_id": thread_id,
            "error": slice_res.get("error", f"Unable to slice file '{repo_file}'."),
            "hops": 0,
        }

    scrubbed_code, _ = scrubber.scrub(str(slice_res.get("compressed_code", "")))
    sanitized_slice = {**slice_res, "compressed_code": scrubbed_code}

    slice_record = blackboard_vault.write_artifact(
        thread_id=thread_id,
        name="ast_slice.json",
        artifact_type="ast_slice",
        content={
            "repo_file": str(Path(repo_file).name),
            "target_symbols": list(target_symbols or []),
            "goal": goal,
            "scout_agent": scout_id,
            "slice": sanitized_slice,
        },
        metadata={"scout_agent": scout_id, "symbols": slice_res.get("symbols", [])},
    )
    artifact_uri = slice_record["uri"]

    hop1_env = A2AMessageEnvelope(
        thread_id=thread_id,
        from_agent=scout_id,
        to_agent=builder_id,
        performative=A2APerformative.ARTIFACT_HANDOFF,
        payload=A2APayload(
            summary=f"AST slice ready for '{goal}' ({Path(repo_file).name})",
            artifact_uris=[artifact_uri],
            expected_output="patch_diff",
        ),
        guardrails=A2AGuardrails(hop_count=1, max_hops=4),
    )
    hop1_res = await a2a_bus.publish(hop1_env)
    if not hop1_res.get("accepted"):
        return {
            "status": "ESCALATED",
            "thread_id": thread_id,
            "artifact_uri": artifact_uri,
            "hops": 1,
            "reason": hop1_res.get("reason"),
            "messages": [hop1_res],
        }

    builder_record = blackboard_vault.write_artifact(
        thread_id=thread_id,
        name="builder_patch.json",
        artifact_type="patch_diff",
        content={
            "goal": goal,
            "builder_agent": builder_id,
            "source_slice_uri": artifact_uri,
            "target_symbols": list(target_symbols or []),
            "status": "PATCH_PROPOSED",
        },
        metadata={"builder_agent": builder_id, "source_uri": artifact_uri},
    )
    builder_uri = builder_record["uri"]

    hop2_env = A2AMessageEnvelope(
        thread_id=thread_id,
        from_agent=builder_id,
        to_agent=verifier_id,
        performative=A2APerformative.CRITIQUE,
        payload=A2APayload(
            summary=f"Verify patch against AST slice for '{goal}'",
            artifact_uris=[artifact_uri, builder_uri],
            expected_output="verification_verdict",
        ),
        guardrails=A2AGuardrails(hop_count=2, max_hops=4),
    )
    hop2_res = await a2a_bus.publish(hop2_env)
    if not hop2_res.get("accepted"):
        return {
            "status": "ESCALATED",
            "thread_id": thread_id,
            "artifact_uri": artifact_uri,
            "builder_artifact_uri": builder_uri,
            "hops": 2,
            "reason": hop2_res.get("reason"),
            "messages": [hop1_res, hop2_res],
        }

    return {
        "status": "VERIFIED",
        "thread_id": thread_id,
        "artifact_uri": artifact_uri,
        "builder_artifact_uri": builder_uri,
        "hops": 2,
        "scout_agent": scout_id,
        "builder_agent": builder_id,
        "verifier_agent": verifier_id,
        "slice_summary": {
            "symbols": slice_res.get("symbols", []),
            "compression_ratio_pct": slice_res.get("compression_ratio_pct", 0.0),
        },
        "messages": [hop1_res, hop2_res],
    }


async def run_live_local_escalation(
    thread_id: str,
    job_id: str,
    url_or_goal: str,
    blocked_by_cloudflare: bool = False,
) -> Dict[str, Any]:
    """
    Workflow 2 (Live-to-Local Escalation):
    1. Gemini Live delegates background job to local Qwen (`DELEGATE`, hop 1).
    2. If `blocked_by_cloudflare` is True, Qwen requests authenticated browser DOM context from
       `dia-browser` (`REQUEST_CONTEXT`, hop 2), calls `dia_bridge.rpc(...)`, and stores context on blackboard.
    3. Triggers `gemini_live_session.narrate_job(...)` to update the voice/HUD stream.
    """
    live_id = _discover_agent("voice_triage", fallback="gemini-live")
    qwen_id = _discover_agent("local_inference", fallback="homelab-qwen-35b")
    dia_id = _discover_agent("dom_extraction", fallback="dia-browser")

    hop1_env = A2AMessageEnvelope(
        thread_id=thread_id,
        from_agent=live_id,
        to_agent=qwen_id,
        performative=A2APerformative.DELEGATE,
        payload=A2APayload(
            summary=f"Live job {job_id}: {url_or_goal}",
            expected_output="local_summary_or_dom_request",
        ),
        guardrails=A2AGuardrails(hop_count=1, max_hops=4),
    )
    hop1_res = await a2a_bus.publish(hop1_env)
    if not hop1_res.get("accepted"):
        return {
            "status": "ESCALATED",
            "thread_id": thread_id,
            "job_id": job_id,
            "hops": 1,
            "reason": hop1_res.get("reason"),
            "messages": [hop1_res],
        }

    if blocked_by_cloudflare:
        hop2_env = A2AMessageEnvelope(
            thread_id=thread_id,
            from_agent=qwen_id,
            to_agent=dia_id,
            performative=A2APerformative.REQUEST_CONTEXT,
            payload=A2APayload(
                summary=f"Cloudflare/anti-bot block on {url_or_goal}; extract live Dia DOM context",
                expected_output="dom_snapshot_uri",
            ),
            guardrails=A2AGuardrails(hop_count=2, max_hops=4),
        )
        hop2_res = await a2a_bus.publish(hop2_env)
        if not hop2_res.get("accepted"):
            return {
                "status": "ESCALATED",
                "thread_id": thread_id,
                "job_id": job_id,
                "hops": 2,
                "reason": hop2_res.get("reason"),
                "messages": [hop1_res, hop2_res],
            }
        dia_res = await dia_bridge.rpc(
            "INSPECT_ACTIVE_TAB",
            {"includeScreenshot": True, "url": url_or_goal},
        )
        ctx_record = blackboard_vault.write_artifact(
            thread_id=thread_id,
            name="dia_context.json",
            artifact_type="dom_context",
            content={
                "job_id": job_id,
                "url_or_goal": url_or_goal,
                "browser_agent": dia_id,
                "dia_result": dia_res,
            },
            metadata={"job_id": job_id, "blocked_by_cloudflare": True},
        )
        narration = await gemini_live_session.narrate_job(
            job_id,
            custom_summary=f"Escalated blocked target '{url_or_goal}' to {dia_id} for job {job_id}.",
        )
        return {
            "status": "ESCALATED_TO_DIA",
            "thread_id": thread_id,
            "job_id": job_id,
            "hops": 2,
            "context_uri": ctx_record["uri"],
            "dia_result": dia_res,
            "narration": narration,
            "agents": {"live": live_id, "local": qwen_id, "browser": dia_id},
            "messages": [hop1_res, hop2_res],
        }

    summary_record = blackboard_vault.write_artifact(
        thread_id=thread_id,
        name="local_summary.json",
        artifact_type="local_summary",
        content={"job_id": job_id, "goal": url_or_goal, "local_agent": qwen_id, "status": "COMPLETED"},
        metadata={"job_id": job_id, "blocked_by_cloudflare": False},
    )
    narration = await gemini_live_session.narrate_job(
        job_id,
        custom_summary=f"Local analyst {qwen_id} completed '{url_or_goal}' for job {job_id}.",
    )
    return {
        "status": "COMPLETED",
        "thread_id": thread_id,
        "job_id": job_id,
        "hops": 1,
        "artifact_uri": summary_record["uri"],
        "narration": narration,
        "agents": {"live": live_id, "local": qwen_id},
        "messages": [hop1_res],
    }


async def peer_review_tier2_payload(
    thread_id: str,
    tool_name: str,
    payload: Any,
) -> Dict[str, Any]:
    """
    Workflow 3 (Peer-Review Gate):
    Scans Tier-2 action payloads for leaked secrets (`scrubber.scrub`) and destructive rule violations
    before surfacing a `PermissionGateRequest` to the user drawer.
    - Clean payloads pass with `approved_for_drawer=True`.
    - Leaks or destructive violations fail closed with `approved_for_drawer=False` and emit `ESCALATE`.
    """
    reviewer_id = _discover_agent("code_review", fallback="homelab-qwen-35b")
    redacted_payload, redactions = _scrub_recursive(payload)
    violations = _collect_rule_violations(payload)

    if redactions == 0 and not violations:
        return {
            "approved_for_drawer": True,
            "redactions": 0,
            "rule_violations": [],
            "redacted_payload": payload,
            "reason": "CLEAN",
            "reviewer_agent": reviewer_id,
            "escalation": None,
        }

    reasons: List[str] = []
    if redactions > 0:
        reasons.append(f"{redactions} secret(s) redacted")
    if violations:
        reasons.append(f"rule violation(s): {', '.join(violations)}")
    reason_str = "; ".join(reasons)

    fingerprint = hashlib.sha256(
        f"{tool_name}|{json.dumps(redacted_payload, sort_keys=True, default=str)}|{','.join(violations)}".encode("utf-8")
    ).hexdigest()[:8]

    esc_env = A2AMessageEnvelope(
        thread_id=thread_id,
        from_agent=reviewer_id,
        to_agent="hud-operator",
        performative=A2APerformative.ESCALATE,
        payload=A2APayload(
            summary=f"Tier-2 Peer-Review blocked '{tool_name}': {reason_str} [{fingerprint}]",
            expected_output="operator_remediation",
        ),
        guardrails=A2AGuardrails(hop_count=1, max_hops=4),
    )
    esc_res = await a2a_bus.publish(esc_env)

    return {
        "approved_for_drawer": False,
        "redactions": redactions,
        "rule_violations": violations,
        "redacted_payload": redacted_payload,
        "reason": reason_str,
        "reviewer_agent": reviewer_id,
        "escalation": esc_res,
    }

"""
Dynamic Agent Capability Registry (N.O.L.A.N. v3.1)
- Pre-seeds manifests for `gemini-live`, `homelab-qwen-35b`, `claude-code`, `agy`, `dia-browser`, and `computer-use`
- Syncs live health/latency for `homelab-qwen-35b` from `homelab_watchdog`
- Discovers and ranks agents by `(online_status desc, cost_tier_rank asc, avg_latency_ms asc)`
"""
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from adapters.homelab_watchdog import homelab_watchdog
from contracts.schemas import AgentCapabilityManifest

COST_TIER_RANK: Dict[str, int] = {
    "LOCAL_FREE": 0,
    "LOCAL": 0,
    "FREE": 0,
    "LOW": 1,
    "MEDIUM": 2,
    "HIGH": 3,
}


def _cost_rank(cost_tier: Optional[str]) -> int:
    if not cost_tier:
        return 99
    return COST_TIER_RANK.get(cost_tier.strip().upper(), 99)


def serialize_manifest(manifest: AgentCapabilityManifest) -> Dict[str, Any]:
    data = manifest.model_dump(mode="json")
    # Preserve `online` alongside `online_status` for HUD frontend compatibility.
    data["online"] = manifest.online_status
    return data


class AgentCapabilityRegistry:
    """In-memory dynamic registry of agent manifests, heartbeats, and skill discovery."""

    def __init__(self):
        self._manifests: Dict[str, AgentCapabilityManifest] = {}
        self._last_watchdog_sig: Optional[Tuple[Any, ...]] = None
        self._seed_defaults()
        self._sync_homelab_watchdog(force=True)

    def _seed_defaults(self) -> None:
        defaults = [
            AgentCapabilityManifest(
                agent_id="gemini-live",
                display_name="Gemini 3.8 Live",
                skills=["voice_triage", "multimodal_reasoning", "intent_routing", "audio_streaming"],
                cost_tier="LOW",
                avg_latency_ms=180.0,
                online_status=True,
                max_context_tokens=128000,
                metadata={"transport": "gemini-live-ws"},
            ),
            AgentCapabilityManifest(
                agent_id="homelab-qwen-35b",
                display_name="Home Lab Qwen 35B",
                skills=["ast_coding", "local_inference", "code_review", "context_compression", "summarization"],
                cost_tier="LOCAL_FREE",
                avg_latency_ms=45.0,
                online_status=False,
                max_context_tokens=32768,
                endpoint=homelab_watchdog.get_inference_base_url(),
                metadata={"node": "HOMELAB_QWEN"},
            ),
            AgentCapabilityManifest(
                agent_id="claude-code",
                display_name="Claude Code CLI",
                skills=["ast_coding", "multi_file_refactor", "patch_diff", "tdd_verification"],
                cost_tier="HIGH",
                avg_latency_ms=850.0,
                online_status=True,
                max_context_tokens=200000,
                metadata={"transport": "mcp-stdio"},
            ),
            AgentCapabilityManifest(
                agent_id="agy",
                display_name="Antigravity IDE (AGY)",
                skills=["ast_coding", "ide_orchestration", "symbol_navigation", "mcp_tools"],
                cost_tier="MEDIUM",
                avg_latency_ms=420.0,
                online_status=True,
                max_context_tokens=128000,
                metadata={"transport": "antigravity-hooks"},
            ),
            AgentCapabilityManifest(
                agent_id="dia-browser",
                display_name="Dia Browser Bridge",
                skills=["dom_extraction", "browser_automation", "page_screenshot", "element_click"],
                cost_tier="LOCAL_FREE",
                avg_latency_ms=35.0,
                online_status=True,
                max_context_tokens=65536,
                endpoint="ws://127.0.0.1:8420/ws/dia",
                metadata={"transport": "dia-ws-rpc"},
            ),
            AgentCapabilityManifest(
                agent_id="computer-use",
                display_name="Windows Computer Use",
                skills=["os_control", "gui_automation", "window_management", "screen_capture"],
                cost_tier="LOCAL_FREE",
                avg_latency_ms=60.0,
                online_status=True,
                max_context_tokens=32768,
                metadata={"transport": "win32-uia"},
            ),
        ]
        for manifest in defaults:
            self._manifests[manifest.agent_id] = manifest

    def _sync_homelab_watchdog(self, force: bool = False) -> None:
        try:
            snap = homelab_watchdog.get_snapshot()
        except Exception:
            return

        sig = (snap.online, snap.circuit_open, snap.latency_ms, snap.last_checked_at)
        if not force and sig == self._last_watchdog_sig:
            return
        self._last_watchdog_sig = sig

        hl = self._manifests.get("homelab-qwen-35b")
        if hl is None:
            return

        hl.online_status = bool(snap.online and not snap.circuit_open)
        if snap.latency_ms is not None:
            hl.avg_latency_ms = float(snap.latency_ms)
        hl.endpoint = snap.endpoint
        hl.metadata = {
            **hl.metadata,
            "active_model": snap.active_model,
            "circuit_open": snap.circuit_open,
            "circuit_reason": snap.circuit_reason,
            "routing_policy": snap.routing_policy.value if hasattr(snap.routing_policy, "value") else str(snap.routing_policy),
        }

    def register(self, manifest: AgentCapabilityManifest) -> AgentCapabilityManifest:
        self._manifests[manifest.agent_id] = manifest
        return manifest

    def heartbeat(
        self,
        agent_id: str,
        latency_ms: float,
        online: bool,
        skills: Optional[List[str]] = None,
        display_name: Optional[str] = None,
        cost_tier: Optional[str] = None,
    ) -> AgentCapabilityManifest:
        now = datetime.now(timezone.utc)
        existing = self._manifests.get(agent_id)
        if existing is None:
            manifest = AgentCapabilityManifest(
                agent_id=agent_id,
                display_name=display_name or agent_id,
                skills=skills or [],
                cost_tier=cost_tier or "LOW",
                avg_latency_ms=float(latency_ms),
                online_status=bool(online),
                last_heartbeat_at=now,
            )
            self._manifests[agent_id] = manifest
            return manifest

        existing.avg_latency_ms = float(latency_ms)
        existing.online_status = bool(online)
        existing.last_heartbeat_at = now
        if skills is not None:
            existing.skills = skills
        if display_name is not None:
            existing.display_name = display_name
        if cost_tier is not None:
            existing.cost_tier = cost_tier
        return existing

    def discover(
        self,
        required_skill: str = "",
        max_cost_tier: Optional[str] = None,
    ) -> List[AgentCapabilityManifest]:
        self._sync_homelab_watchdog()
        skill_needle = (required_skill or "").strip().lower()
        max_rank = _cost_rank(max_cost_tier) if (max_cost_tier and max_cost_tier.strip()) else None

        matches: List[AgentCapabilityManifest] = []
        for manifest in self._manifests.values():
            if skill_needle and not any(s.lower() == skill_needle for s in manifest.skills):
                continue
            if max_rank is not None and _cost_rank(manifest.cost_tier) > max_rank:
                continue
            matches.append(manifest)

        matches.sort(
            key=lambda m: (
                0 if m.online_status else 1,
                _cost_rank(m.cost_tier),
                m.avg_latency_ms,
                m.agent_id,
            )
        )
        return matches

    def list_all(self) -> List[Dict[str, Any]]:
        self._sync_homelab_watchdog()
        ordered = sorted(
            self._manifests.values(),
            key=lambda m: (
                0 if m.online_status else 1,
                _cost_rank(m.cost_tier),
                m.avg_latency_ms,
                m.agent_id,
            ),
        )
        return [serialize_manifest(m) for m in ordered]


capability_registry = AgentCapabilityRegistry()

"""
Startup Health & Version Watchdog
Runs a non-blocking boot check on orchestrator startup that validates:
- CLI binary presence and version strings (agy --version, claude --version)
- API key environment variables (GEMINI_API_KEY, ANTHROPIC_API_KEY)
- MCP port binding readiness (127.0.0.1:8420)
- WebView2 partition and Google session status
Returns real-time status matrix with green/amber/red indicator pills for the Windows HUD.
"""
import asyncio
from typing import Any, Dict, List, Optional
from contracts.connector_contracts import ConnectorAdapter, ConnectorHealth, HealthStatus, TargetConnector
from adapters.agy_adapter import AgyCliAdapter
from adapters.antigravity_bridge import AntigravityAppBridge
from adapters.claude_adapter import ClaudeCodeAdapter, ClaudeDesktopBridge
from adapters.gemini_web_bridge import GeminiWebBridge


class StartupHealthWatchdog:
    """
    Coordinates multi-connector health probing and provides
    the HUD with live health telemetry pills.
    """

    def __init__(self, workspace_path: Optional[str] = None):
        self.workspace_path = workspace_path
        self.adapters: Dict[TargetConnector, ConnectorAdapter] = {
            TargetConnector.AGY_CLI: AgyCliAdapter(workspace_path=workspace_path),
            TargetConnector.ANTIGRAVITY_APP: AntigravityAppBridge(workspace_path=workspace_path),
            TargetConnector.CLAUDE_CODE: ClaudeCodeAdapter(workspace_path=workspace_path),
            TargetConnector.CLAUDE_DESKTOP: ClaudeDesktopBridge(),
            TargetConnector.GEMINI_CHAT: GeminiWebBridge(),
        }
        self._cached_health: Dict[str, ConnectorHealth] = {}

    def get_adapter(self, target: TargetConnector) -> Optional[ConnectorAdapter]:
        return self.adapters.get(target)

    async def run_full_check(self) -> Dict[str, Any]:
        """
        Runs non-blocking parallel health probes across all connectors.
        """
        tasks = [adapter.health() for adapter in self.adapters.values()]
        results: List[ConnectorHealth] = await asyncio.gather(*tasks, return_exceptions=False)

        health_map = {}
        all_online = True
        has_degraded = False

        for health in results:
            health_map[health.target.value] = health.model_dump(mode="json")
            self._cached_health[health.target.value] = health
            if health.status == HealthStatus.DEGRADED:
                has_degraded = True
            elif health.status in (HealthStatus.OFFLINE, HealthStatus.UNCONFIGURED):
                all_online = False

        overall_status = "HEALTHY" if all_online and not has_degraded else ("DEGRADED" if not all_online and has_degraded else "ATTENTION_REQUIRED")

        return {
            "overall_status": overall_status,
            "connectors": health_map,
            "count": len(results),
            "summary_pills": [
                {
                    "target": h.target.value,
                    "status": h.status.value,
                    "color": h.pill_color,
                    "auth_type": h.auth_type,
                    "version": h.version,
                }
                for h in results
            ],
        }


watchdog = StartupHealthWatchdog()

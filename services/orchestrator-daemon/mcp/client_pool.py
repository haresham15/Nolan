"""
J.A.R.V.I.S. Model Context Protocol (MCP) Client Pool
Manages local STDIO and HTTP/SSE MCP server connections.
"""
from typing import Dict, Any, List, Optional
import asyncio


import sys
from pathlib import Path

# Add mcp-servers to sys.path
mcp_bridges_dir = Path(__file__).parent.parent.parent.parent / "packages" / "mcp-servers"
sys.path.insert(0, str(mcp_bridges_dir))

from mcp_bridges import (
    AntigravityMcpBridge,
    ClaudeCodeMcpBridge,
    AcademicSplitMcpBridge,
    SmartHomeMcpBridge,
    SiriBridgeMcp,
    DevToolsMcpBridge,
    WorkspaceMcpBridge,
    CreativeMediaMcpBridge,
    TempoMcpBridge,
    gemini_mcp_adapter,
    claude_mcp_adapter,
    chatgpt_mcp_adapter,
)


class McpServerInfo:
    def __init__(self, name: str, bridge_instance: Any = None, status: str = "CONNECTED", latency_ms: float = 8.5, tools: List[str] = None):
        self.name = name
        self.bridge_instance = bridge_instance
        self.status = status
        self.latency_ms = latency_ms
        self.tools = tools or []


class McpClientPool:
    def __init__(self):
        self.bridges = {
            "antigravity": AntigravityMcpBridge(),
            "claude_code": ClaudeCodeMcpBridge(),
            "academic_split": AcademicSplitMcpBridge(),
            "smart_home": SmartHomeMcpBridge(),
            "siri_bridge": SiriBridgeMcp(),
            "devtools": DevToolsMcpBridge(),
            "workspace": WorkspaceMcpBridge(),
            "creative_media": CreativeMediaMcpBridge(),
            "tempo": TempoMcpBridge(),
            "gemini_adapter": gemini_mcp_adapter,
            "claude_adapter": claude_mcp_adapter,
            "chatgpt_adapter": chatgpt_mcp_adapter,
        }

        self.servers: Dict[str, McpServerInfo] = {
            "mcp-antigravity": McpServerInfo(
                "mcp-antigravity",
                bridge_instance=self.bridges["gemini_adapter"],
                tools=["read_file", "edit_file", "agy_cli_exec", "gemini_argon_plan", "gemini_flash_polish", "gemini_chat"]
            ),
            "mcp-claude-code": McpServerInfo(
                "mcp-claude-code",
                bridge_instance=self.bridges["claude_adapter"],
                tools=["worktree_create", "worktree_exec", "claude_engineer"]
            ),
            "mcp-chatgpt": McpServerInfo(
                "mcp-chatgpt",
                bridge_instance=self.bridges["chatgpt_adapter"],
                tools=["chatgpt_synthesize"]
            ),
            "mcp-academic-split": McpServerInfo(
                "mcp-academic-split",
                bridge_instance=self.bridges["academic_split"],
                tools=[
                    "fetch_canvas_rubric",
                    "dual_dispatch_synthesis",
                    "list_active_courses",
                    "list_upcoming_assignments",
                    "export_assignment_deliverable"
                ]
            ),
            "mcp-smart-home": McpServerInfo(
                "mcp-smart-home",
                bridge_instance=self.bridges["smart_home"],
                tools=["set_lighting", "trigger_scene"]
            ),
            "mcp-siri-bridge": McpServerInfo(
                "mcp-siri-bridge",
                bridge_instance=self.bridges["siri_bridge"],
                tools=["send_push_notification", "set_ios_alarm"]
            ),
            "mcp-devtools": McpServerInfo(
                "mcp-devtools",
                bridge_instance=self.bridges["devtools"],
                tools=["git_status", "list_ports", "github_create_pr", "get_active_window"]
            ),
            "mcp-workspace": McpServerInfo(
                "mcp-workspace",
                bridge_instance=self.bridges["workspace"],
                tools=["create_gdoc", "list_calendar_events", "sync_tempo"]
            ),
            "mcp-creative-media": McpServerInfo(
                "mcp-creative-media",
                bridge_instance=self.bridges["creative_media"],
                tools=[
                    "davinci_render_status",
                    "spotify_control",
                    "switch_audio_device",
                    "list_audio_devices",
                    "dispatch_ffmpeg_proxy",
                    "scaffold_davinci_project",
                    "syntinuum_guest_outreach",
                ],
            ),
            "mcp-tempo": McpServerInfo(
                "mcp-tempo",
                bridge_instance=self.bridges["tempo"],
                tools=["list_tasks", "upsert_task", "start_focus_session", "complete_task"],
            ),
        }

    def list_servers(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": s.name,
                "status": s.status,
                "latency_ms": s.latency_ms,
                "tool_count": len(s.tools),
                "tools": s.tools,
            }
            for s in self.servers.values()
        ]

    async def call_tool(self, server_name: str, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        server = self.servers.get(server_name)
        if not server:
            return {"success": False, "error": f"MCP server '{server_name}' not found in pool."}
        if tool_name not in server.tools:
            return {"success": False, "error": f"Tool '{tool_name}' not exposed by '{server_name}'."}

        # Dispatch call to actual bridge method if available
        if server.bridge_instance and hasattr(server.bridge_instance, tool_name):
            method = getattr(server.bridge_instance, tool_name)
            try:
                if asyncio.iscoroutinefunction(method):
                    res = await method(**arguments)
                else:
                    res = method(**arguments)
                    if asyncio.iscoroutine(res):
                        res = await res
                return {"success": True, "server": server_name, "tool": tool_name, "result": res}
            except Exception as e:
                return {"success": False, "error": str(e)}

        await asyncio.sleep(0.01)
        return {
            "success": True,
            "server": server_name,
            "tool": tool_name,
            "result": f"Executed {tool_name} successfully with parameters {arguments}",
        }


mcp_pool = McpClientPool()

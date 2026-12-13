"""
Unified MCP Client Hub (`mcp_config.json`) with Namespacing & Per-Worker Tool Allowlists
- Supports local `stdio` subprocess MCP servers, remote `http`/`sse` Streamable HTTP MCP servers,
  and all in-process J.A.R.V.I.S./Nolan MCP bridges.
- Namespaces every tool deterministically (`mcp__<server>__<tool>`) to prevent collisions.
- Enforces strict per-Hydrogen-worker allowlists so a browser worker can NEVER invoke
  destructive shell or filesystem write tools.
"""
import asyncio
import fnmatch
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

from mcp.client_pool import mcp_pool


# Strict least-privilege per-worker tool allowlists (PRD 2 Section 3 & 4)
WORKER_TOOL_ALLOWLISTS: Dict[str, List[str]] = {
    "hydrogen-browser": [
        "native__dia_*",
        "native__hud_*",
        "mcp__playwright__*",
        "mcp__mcp-siri-bridge__send_push_notification",
    ],
    "hydrogen-dev": [
        "native__hud_*",
        "native__clipboard_read",
        "mcp__mcp-antigravity__*",
        "mcp__mcp-claude-code__*",
        "mcp__mcp-devtools__*",
        "mcp__github__*",
        "mcp__filesystem__*",
        "mcp__context7__*",
    ],
    "hydrogen-intel": [
        "native__dia_extract_dom",
        "native__hud_*",
        "mcp__mcp-academic-split__*",
        "mcp__mcp-chatgpt__*",
        "mcp__firecrawl__*",
        "mcp__memory__*",
        "mcp__context7__*",
    ],
    "hydrogen-ops": [
        "native__hud_*",
        "native__clipboard_read",
        "mcp__mcp-workspace__*",
        "mcp__mcp-smart-home__*",
        "mcp__mcp-siri-bridge__*",
        "mcp__mcp-creative-media__*",
        "mcp__mcp-tempo__*",
        "mcp__calendar__*",
        "mcp__linear__*",
    ],
    "hydrogen-local-qwen": [
        "native__hud_*",
        "native__dia_extract_dom",
        "native__clipboard_read",
        "mcp__mcp-devtools__*",
        "mcp__mcp-workspace__*",
        "mcp__mcp-academic-split__*",
        "mcp__mcp-smart-home__*",
        "mcp__mcp-tempo__*",
        "mcp__mcp-creative-media__*",
        "mcp__memory__*",
        "mcp__context7__*",
    ],
}


def is_tool_allowed_for_worker(profile: str, namespaced_tool: str, extra_skill_tools: Optional[List[str]] = None) -> bool:
    """
    Enforces strict least-privilege per-worker allowlists.
    Profile allowlists act as an immutable ceiling; skill `allowed_tools` can only
    narrow (intersect) permissions, NEVER expand a worker beyond its profile ceiling.
    """
    patterns = WORKER_TOOL_ALLOWLISTS.get(profile, [])
    if not any(fnmatch.fnmatch(namespaced_tool, pat) for pat in patterns):
        return False
    if extra_skill_tools:
        return any(fnmatch.fnmatch(namespaced_tool, pat) for pat in extra_skill_tools)
    return True


class McpToolHub:
    def __init__(self, config_path: Optional[Path] = None):
        self.config_path = config_path or (Path(__file__).resolve().parent.parent / "mcp_config.json")
        self._external_servers: Dict[str, Dict[str, Any]] = {}
        self.load_config()

    def load_config(self):
        self._external_servers = {}
        if not self.config_path.exists():
            return
        try:
            raw = json.loads(self.config_path.read_text(encoding="utf-8"))
            servers = raw.get("mcpServers", {})
            if isinstance(servers, dict):
                self._external_servers = servers
        except Exception as exc:
            print(f"[McpToolHub] Failed loading {self.config_path}: {exc}")

    def list_namespaced_tools(self, worker_profile: Optional[str] = None) -> List[Dict[str, Any]]:
        tools: List[Dict[str, Any]] = []
        # 1. In-process pooled bridges
        for srv in mcp_pool.list_servers():
            sname = srv["name"]
            for t in srv["tools"]:
                ns = f"mcp__{sname}__{t}"
                if worker_profile is None or is_tool_allowed_for_worker(worker_profile, ns):
                    tools.append({"name": ns, "server": sname, "tool": t, "transport": "in-process"})

        # 2. Configured external stdio / Streamable HTTP servers from mcp_config.json
        for sname, cfg in self._external_servers.items():
            transport = cfg.get("transport", "stdio" if "command" in cfg else "http")
            declared = cfg.get("tools", [])
            for t in declared:
                ns = f"mcp__{sname}__{t}"
                if worker_profile is None or is_tool_allowed_for_worker(worker_profile, ns):
                    tools.append({"name": ns, "server": sname, "tool": t, "transport": transport})
        return tools

    async def invoke(
        self,
        worker_profile: str,
        namespaced_tool: str,
        arguments: Dict[str, Any],
        extra_skill_tools: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        if not is_tool_allowed_for_worker(worker_profile, namespaced_tool, extra_skill_tools):
            return {
                "ok": False,
                "blocked": True,
                "error": f"Tool '{namespaced_tool}' is forbidden by allowlist for profile '{worker_profile}'.",
            }

        parts = namespaced_tool.split("__", 2)
        if len(parts) != 3 or parts[0] != "mcp":
            return {"ok": False, "error": f"Invalid namespaced MCP tool '{namespaced_tool}'."}

        _, server_name, tool_name = parts

        # Route to in-process pool if registered
        if server_name in mcp_pool.servers:
            res = await mcp_pool.call_tool(server_name, tool_name, arguments)
            return {"ok": bool(res.get("success", False)), **res}

        # Route to Streamable HTTP / SSE external MCP server from mcp_config.json
        ext_cfg = self._external_servers.get(server_name)
        if not ext_cfg:
            return {"ok": False, "error": f"MCP server '{server_name}' not configured."}

        if ext_cfg.get("transport") in ("http", "sse") and ext_cfg.get("url"):
            try:
                async with httpx.AsyncClient(timeout=15.0) as client:
                    resp = await client.post(
                        ext_cfg["url"],
                        json={"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool_name, "arguments": arguments}},
                        headers=ext_cfg.get("headers", {}),
                    )
                    return {"ok": resp.status_code < 300, "server": server_name, "tool": tool_name, "result": resp.json()}
            except Exception as exc:
                return {"ok": False, "server": server_name, "tool": tool_name, "error": str(exc)}

        return {
            "ok": False,
            "server": server_name,
            "tool": tool_name,
            "error": f"STDIO MCP server '{server_name}' requires active host command '{ext_cfg.get('command', '')}'.",
        }


mcp_hub = McpToolHub()

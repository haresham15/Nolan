"""
Unit tests for Standardized Connector Adapters, Windows Subprocess Hygiene,
Shared Local MCP Hub, and Startup Health Watchdog.
"""
import asyncio
import os
import sys
from pathlib import Path
import pytest

# Ensure path resolution
root_dir = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))
sys.path.insert(0, str(root_dir / "services" / "orchestrator-daemon"))

from contracts.connector_contracts import (
    ConnectorAdapter,
    ConnectorHealth,
    ConnectorResponse,
    HealthStatus,
    StreamEvent,
    StreamEventType,
    TargetConnector,
)
from adapters.windows_process import (
    CREATE_NO_WINDOW,
    prepare_windows_env,
    resolve_binary,
)
from adapters.agy_adapter import AgyCliAdapter
from adapters.antigravity_bridge import AntigravityAppBridge, inject_antigravity_hooks
from adapters.claude_adapter import ClaudeCodeAdapter, ClaudeDesktopBridge
from adapters.gemini_web_bridge import GeminiWebBridge, DESKTOP_EDGE_USER_AGENT
from adapters.bus_mcp_hub import JarvisLocalMcpHub, local_mcp_hub
from adapters.health_watchdog import StartupHealthWatchdog, watchdog


def test_windows_process_hygiene():
    """Verify Windows process environment and creation flag constants."""
    assert CREATE_NO_WINDOW == 0x08000000 or sys.platform != "win32"
    env = prepare_windows_env({"TEST_VAR": "VALUE"})
    assert env["PYTHONUTF8"] == "1"
    assert env["PYTHONIOENCODING"] == "utf-8"
    assert env["TEST_VAR"] == "VALUE"


def test_binary_resolution():
    """Verify shim resolution returns valid executable or None."""
    py_bin = resolve_binary("python")
    assert py_bin is not None
    assert "python" in py_bin.lower()


def test_agy_cli_adapter_contract():
    """Verify agy CLI adapter satisfies the ConnectorAdapter interface."""
    adapter = AgyCliAdapter(gemini_api_key="test_key")
    assert adapter.target == TargetConnector.AGY_CLI
    
    health = asyncio.run(adapter.health())
    assert isinstance(health, ConnectorHealth)
    assert health.target == TargetConnector.AGY_CLI
    assert health.status in (HealthStatus.ONLINE, HealthStatus.DEGRADED, HealthStatus.OFFLINE)
    assert health.pill_color in ("#22c55e", "#f59e0b", "#ef4444")


def test_antigravity_bridge_hooks():
    """Verify Antigravity App Bridge receives and broadcasts hooks.json events."""
    bridge = AntigravityAppBridge()
    assert bridge.target == TargetConnector.ANTIGRAVITY_APP

    received = []
    bridge.register_event_subscriber(lambda ev: received.append(ev))

    res = bridge.handle_webhook_event("PreToolUse", {"tool": "edit_file", "path": "test.py"})
    assert res["status"] == "ACK"
    assert len(received) == 1
    assert received[0]["hook"] == "PreToolUse"
    assert received[0]["payload"]["tool"] == "edit_file"


def test_claude_adapters():
    """Verify Claude Code and Claude Desktop bridges."""
    code_adapter = ClaudeCodeAdapter(anthropic_api_key="test_key")
    assert code_adapter.target == TargetConnector.CLAUDE_CODE
    health = asyncio.run(code_adapter.health())
    assert health.target == TargetConnector.CLAUDE_CODE

    desktop_bridge = ClaudeDesktopBridge()
    assert desktop_bridge.target == TargetConnector.CLAUDE_DESKTOP
    d_health = asyncio.run(desktop_bridge.health())
    assert d_health.target == TargetConnector.CLAUDE_DESKTOP


def test_gemini_web_bridge_js_generation():
    """Verify Gemini Web JS bridge script generates valid selectors and MutationObserver."""
    bridge = GeminiWebBridge()
    assert bridge.target == TargetConnector.GEMINI_CHAT
    js_code = bridge.get_injected_js_bridge()
    assert "window.__JARVIS_SEND__" in js_code
    assert "MutationObserver" in js_code
    assert "window.chrome.webview.postMessage" in js_code


def test_jarvis_local_mcp_hub():
    """Verify Shared Local MCP Hub tools and execution."""
    hub = JarvisLocalMcpHub()
    tools = hub.get_tool_definitions()
    tool_names = [t["name"] for t in tools]
    assert "get_workspace_context" in tool_names
    assert "read_shared_memory" in tool_names
    assert "save_artifact" in tool_names
    assert "dispatch_to_agent" in tool_names

    # Test tool execution
    ctx = asyncio.run(hub.execute_tool("get_workspace_context", {}))
    assert "workspace_path" in ctx
    assert ctx["git_branch"] == "main"

    save_res = asyncio.run(hub.execute_tool("save_artifact", {"name": "test.txt", "content": "Sample content"}))
    assert save_res["success"] is True

    dispatch_res = asyncio.run(hub.execute_tool("dispatch_to_agent", {"target": "claude_code", "prompt": "Review diff"}))
    assert dispatch_res["dispatched"] is True


def test_startup_health_watchdog():
    """Verify startup watchdog runs parallel health checks with color pills."""
    dog = StartupHealthWatchdog()
    summary = asyncio.run(dog.run_full_check())
    assert "overall_status" in summary
    assert "summary_pills" in summary
    assert len(summary["summary_pills"]) == 5
    for pill in summary["summary_pills"]:
        assert "target" in pill
        assert "color" in pill
        assert pill["color"].startswith("#")


def test_antigravity_hooks_injection(tmp_path):
    """Verify inject_antigravity_hooks safely merges and preserves existing custom hooks."""
    test_hooks_file = tmp_path / "hooks.json"
    # Seed with custom user hook
    test_hooks_file.write_text('{"my-custom-guard": {"enabled": true}}', encoding="utf-8")

    ok = inject_antigravity_hooks(test_hooks_file)
    assert ok is True

    import json
    data = json.loads(test_hooks_file.read_text(encoding="utf-8"))
    assert "my-custom-guard" in data
    assert "jarvis-orchestrator-hooks" in data
    assert "SessionStart" in data["jarvis-orchestrator-hooks"]
    assert "PreToolUse" in data["jarvis-orchestrator-hooks"]
    assert "PostToolUse" in data["jarvis-orchestrator-hooks"]


def test_gemini_webview2_and_headful_cdp_config():
    """Verify Gemini Web Bridge WebView2 configuration and headful CDP resolution."""
    bridge = GeminiWebBridge()
    cfg = bridge.get_webview2_config()
    assert cfg["user_agent"] == DESKTOP_EDGE_USER_AGENT
    assert "JarvisGeminiProfile" in cfg["user_data_folder"]
    assert cfg["are_dev_tools_enabled"] is True

    # Check browser binary resolver returns path or None without crashing
    browser_bin = bridge.resolve_browser_binary()
    if browser_bin:
        assert ("edge" in browser_bin.lower() or "chrome" in browser_bin.lower())


def test_gemini_web_bridge_single_chat_pinning(tmp_path):
    """Verify GeminiWebBridge enforces a single pinned chat URL and reuses that tab."""
    bridge = GeminiWebBridge(profile_dir=str(tmp_path), single_chat_mode=True)
    assert bridge.get_pinned_chat_url() is None
    assert bridge.get_webview2_config()["single_chat_mode"] is True

    with pytest.raises(ValueError):
        bridge.set_pinned_chat_url("https://gemini.google.com/app")  # must target a specific chat ID

    pinned = bridge.set_pinned_chat_url("https://gemini.google.com/app/abc123def")
    assert pinned == "https://gemini.google.com/app/abc123def"
    assert bridge.get_pinned_chat_url() == "https://gemini.google.com/app/abc123def"
    assert bridge.get_webview2_config()["default_url"] == "https://gemini.google.com/app/abc123def"

    tabs = [
        {"url": "https://gemini.google.com/app/other999", "webSocketDebuggerUrl": "ws://other"},
        {"url": "https://gemini.google.com/app/abc123def", "webSocketDebuggerUrl": "ws://pinned"},
    ]
    chosen = bridge._select_single_gemini_tab(tabs, pinned)
    assert chosen is not None
    assert chosen["webSocketDebuggerUrl"] == "ws://pinned"

    assert bridge.set_pinned_chat_url(None) is None
    assert bridge.get_pinned_chat_url() is None



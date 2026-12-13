"""
Unified Connector Adapters Module
"""
from .windows_process import (
    CREATE_NO_WINDOW,
    resolve_binary,
    prepare_windows_env,
    spawn_windows_process,
    read_stream_lines,
    process_registry,
)
from .agy_adapter import AgyCliAdapter
from .antigravity_bridge import AntigravityAppBridge, inject_antigravity_hooks
from .claude_adapter import ClaudeCodeAdapter, ClaudeDesktopBridge
from .gemini_web_bridge import GeminiWebBridge, DESKTOP_EDGE_USER_AGENT
from .bus_mcp_hub import JarvisLocalMcpHub, local_mcp_hub
from .health_watchdog import StartupHealthWatchdog, watchdog
from .homelab_watchdog import HomeLabStatusSnapshot, HomeLabWatchdog, RoutingPolicy, homelab_watchdog

__all__ = [
    "CREATE_NO_WINDOW",
    "resolve_binary",
    "prepare_windows_env",
    "spawn_windows_process",
    "read_stream_lines",
    "process_registry",
    "AgyCliAdapter",
    "AntigravityAppBridge",
    "inject_antigravity_hooks",
    "ClaudeCodeAdapter",
    "ClaudeDesktopBridge",
    "GeminiWebBridge",
    "DESKTOP_EDGE_USER_AGENT",
    "JarvisLocalMcpHub",
    "local_mcp_hub",
    "StartupHealthWatchdog",
    "watchdog",
    "HomeLabStatusSnapshot",
    "HomeLabWatchdog",
    "RoutingPolicy",
    "homelab_watchdog",
]

"""
Unit tests for Model-as-MCP (Model Context Protocol) Adapters & JSON-RPC Protocol framing.
Verifies that Gemini Argon/Flash, Claude Code, and ChatGPT execute through MCP transports
without requiring raw API keys.
"""
import sys
from pathlib import Path
import asyncio

# Ensure paths
root_dir = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))
sys.path.insert(0, str(root_dir / "packages" / "mcp-servers"))
sys.path.insert(0, str(root_dir / "services" / "orchestrator-daemon"))

from contracts.mcp_protocol import (
    McpRequest,
    McpResponse,
    McpInitializeParams,
    McpToolCallParams,
    create_mcp_tool_request,
    create_mcp_success_response,
    create_mcp_error_response,
)
from mcp_bridges.model_mcp_adapters import (
    GeminiAntigravityMcpAdapter,
    ClaudeCodeMcpAdapter,
    ChatGptMcpAdapter,
    gemini_mcp_adapter,
    claude_mcp_adapter,
    chatgpt_mcp_adapter,
)
from mcp.client_pool import mcp_pool


def test_mcp_protocol_framing():
    """Verify standard JSON-RPC 2.0 message construction for MCP."""
    req = create_mcp_tool_request(
        tool_name="gemini_argon_plan",
        arguments={"prompt": "Design microservices architecture"},
        request_id=101
    )
    assert req.jsonrpc == "2.0"
    assert req.method == "tools/call"
    assert req.params["name"] == "gemini_argon_plan"
    assert req.params["arguments"]["prompt"] == "Design microservices architecture"

    resp = create_mcp_success_response(
        request_id=101,
        result={"content": "Blueprint approved", "tokens": 400}
    )
    assert resp.jsonrpc == "2.0"
    assert resp.id == 101
    assert resp.result["content"] == "Blueprint approved"
    assert resp.error is None

    err_resp = create_mcp_error_response(
        request_id=102,
        code=-32601,
        message="Method not found"
    )
    assert err_resp.error["code"] == -32601
    assert "Method not found" in err_resp.error["message"]


def test_gemini_antigravity_mcp_adapter():
    """Verify Gemini Antigravity adapter operates without cloud API keys."""
    adapter = GeminiAntigravityMcpAdapter()
    
    # Test Argon Blueprint
    argon_res = asyncio.run(adapter.gemini_argon_plan("Scaffold auth microservice"))
    assert argon_res["success"] is True
    assert argon_res["mcp_server"] == "mcp-antigravity"
    assert argon_res["transport"] == "STDIO_AGY_MCP"
    assert "Architectural Blueprint" in argon_res["content"]
    assert argon_res["latency_ms"] >= 0

    # Test Flash micro-code polish
    flash_res = asyncio.run(adapter.gemini_flash_polish("Fix button hover token"))
    assert flash_res["success"] is True
    assert flash_res["tool"] == "gemini_flash_edit"
    assert "Antigravity Gemini Flash MCP Patch" in flash_res["content"]


def test_claude_code_mcp_adapter():
    """Verify Claude Code CLI MCP adapter produces structured engineering output."""
    adapter = ClaudeCodeMcpAdapter()
    res = asyncio.run(adapter.claude_engineer("Implement WebSocket reconnection logic"))
    assert res["success"] is True
    assert res["mcp_server"] == "mcp-claude-code"
    assert res["transport"] == "STDIO_CLAUDE_MCP"
    assert "Claude Code MCP" in res["content"]


def test_chatgpt_mcp_adapter():
    """Verify ChatGPT MCP adapter generates synthesis pass."""
    adapter = ChatGptMcpAdapter()
    res = asyncio.run(adapter.chatgpt_synthesize("Outline history essay thesis"))
    assert res["success"] is True
    assert res["mcp_server"] == "mcp-chatgpt"
    assert res["transport"] == "STDIO_OPENAI_MCP"
    assert "ChatGPT MCP Synthesis" in res["content"]


def test_client_pool_model_tool_dispatch():
    """Verify orchestrator daemon McpClientPool correctly routes tools to model adapters."""
    # Test calling mcp-antigravity gemini_argon_plan via pool
    res_argon = asyncio.run(
        mcp_pool.call_tool("mcp-antigravity", "gemini_argon_plan", {"prompt": "Design DB schema"})
    )
    assert res_argon["success"] is True
    assert res_argon["server"] == "mcp-antigravity"
    assert "Architectural Blueprint" in res_argon["result"]["content"]

    # Test calling mcp-claude-code claude_engineer via pool
    res_claude = asyncio.run(
        mcp_pool.call_tool("mcp-claude-code", "claude_engineer", {"prompt": "Write Fastify handler"})
    )
    assert res_claude["success"] is True
    assert res_claude["server"] == "mcp-claude-code"
    assert "Claude Code MCP" in res_claude["result"]["content"]

    # Test calling mcp-chatgpt chatgpt_synthesize via pool
    res_gpt = asyncio.run(
        mcp_pool.call_tool("mcp-chatgpt", "chatgpt_synthesize", {"prompt": "Critique philosophy essay"})
    )
    assert res_gpt["success"] is True
    assert res_gpt["server"] == "mcp-chatgpt"
    assert "ChatGPT MCP Synthesis" in res_gpt["result"]["content"]

"""
Standard Model Context Protocol (MCP) JSON-RPC 2.0 Protocol Engine
Provides typed message framing and client abstractions for STDIO and SSE MCP transports.
"""
from typing import Dict, Any, List, Optional, Union
from pydantic import BaseModel, Field
import json
import uuid


class JsonRpcRequest(BaseModel):
    jsonrpc: str = "2.0"
    id: Union[int, str] = Field(default_factory=lambda: str(uuid.uuid4()))
    method: str
    params: Dict[str, Any] = Field(default_factory=dict)


McpRequest = JsonRpcRequest


class JsonRpcResponse(BaseModel):
    jsonrpc: str = "2.0"
    id: Optional[Union[int, str]] = None
    result: Optional[Any] = None
    error: Optional[Dict[str, Any]] = None


McpResponse = JsonRpcResponse


class McpInitializeParams(BaseModel):
    protocolVersion: str = "2024-11-05"
    capabilities: Dict[str, Any] = Field(default_factory=dict)
    clientInfo: Dict[str, str] = Field(default_factory=lambda: {"name": "JARVIS-Orchestrator", "version": "1.0.0"})


class McpToolCallParams(BaseModel):
    name: str
    arguments: Dict[str, Any] = Field(default_factory=dict)


class McpToolDefinition(BaseModel):
    name: str
    description: str
    inputSchema: Dict[str, Any] = Field(default_factory=dict)


class McpServerCapabilities(BaseModel):
    tools: Optional[Dict[str, Any]] = None
    resources: Optional[Dict[str, Any]] = None
    prompts: Optional[Dict[str, Any]] = None


class McpInitializeResult(BaseModel):
    protocolVersion: str = "2024-11-05"
    capabilities: McpServerCapabilities = Field(default_factory=McpServerCapabilities)
    serverInfo: Dict[str, str] = Field(default_factory=lambda: {"name": "jarvis-mcp", "version": "1.0.0"})


def create_init_request() -> JsonRpcRequest:
    return JsonRpcRequest(
        method="initialize",
        params={
            "protocolVersion": "2024-11-05",
            "capabilities": {"roots": {"listChanged": True}},
            "clientInfo": {"name": "JARVIS-Orchestrator", "version": "1.0.0"},
        }
    )


def create_tools_list_request() -> JsonRpcRequest:
    return JsonRpcRequest(method="tools/list", params={})


def create_tool_call_request(tool_name: str, arguments: Dict[str, Any], request_id: Optional[Union[int, str]] = None) -> JsonRpcRequest:
    kwargs: Dict[str, Any] = {
        "method": "tools/call",
        "params": {"name": tool_name, "arguments": arguments}
    }
    if request_id is not None:
        kwargs["id"] = request_id
    return JsonRpcRequest(**kwargs)


create_mcp_tool_request = create_tool_call_request


def create_mcp_success_response(request_id: Union[int, str], result: Any) -> JsonRpcResponse:
    return JsonRpcResponse(id=request_id, result=result, error=None)


def create_mcp_error_response(request_id: Union[int, str], code: int, message: str, data: Optional[Any] = None) -> JsonRpcResponse:
    err: Dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        err["data"] = data
    return JsonRpcResponse(id=request_id, error=err, result=None)

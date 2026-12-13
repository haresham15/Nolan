"""
agy CLI Connector Adapter (API Credits / Agent Client Protocol / Stream-JSON)
Transports:
- Option A: Agent Client Protocol (agy acp JSON-RPC over stdio) - recommended for multi-turn HUDs
- Option B: Headless streaming JSON (agy -p --output-format stream-json)
- Option C: In-Process Python SDK (google-antigravity) fallback
"""
import asyncio
import json
import os
import time
import uuid
from typing import Any, AsyncIterator, Dict, List, Optional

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
    prepare_windows_env,
    process_registry,
    read_stream_lines,
    resolve_binary,
    spawn_windows_process,
)


class AgyCliAdapter(ConnectorAdapter):
    """
    Standardized adapter for agy CLI.
    Supports ACP (Agent Client Protocol) JSON-RPC over stdio and headless stream-json.
    """

    def __init__(self, workspace_path: Optional[str] = None, gemini_api_key: Optional[str] = None):
        self.workspace_path = workspace_path or os.getcwd()
        self.gemini_api_key = gemini_api_key or os.getenv("GEMINI_API_KEY")

    @property
    def target(self) -> TargetConnector:
        return TargetConnector.AGY_CLI

    def _get_env(self) -> Dict[str, str]:
        extra = {}
        if self.gemini_api_key:
            extra["GEMINI_API_KEY"] = self.gemini_api_key
        return prepare_windows_env(extra)

    async def health(self) -> ConnectorHealth:
        start = time.perf_counter()
        binary = resolve_binary("agy")
        if not binary:
            return ConnectorHealth(
                target=self.target,
                status=HealthStatus.OFFLINE,
                auth_valid=False,
                auth_type="GEMINI_API_KEY / AI Studio",
                error_message="agy CLI executable was not found on PATH or shims.",
                pill_color="#ef4444",
            )

        # Probe version
        try:
            proc, _ = await spawn_windows_process(["agy", "--version"], cwd=self.workspace_path, pipe_stdin=False)
            stdout_b, _ = await asyncio.wait_for(proc.communicate(), timeout=3.0)
            latency = (time.perf_counter() - start) * 1000
            version_str = stdout_b.decode("utf-8", errors="replace").strip() if stdout_b else "Unknown"

            has_api_key = bool(self.gemini_api_key or os.getenv("GEMINI_API_KEY"))
            status = HealthStatus.ONLINE if has_api_key else HealthStatus.DEGRADED
            pill = "#22c55e" if status == HealthStatus.ONLINE else "#f59e0b"

            return ConnectorHealth(
                target=self.target,
                status=status,
                version=version_str,
                auth_valid=has_api_key,
                auth_type="GEMINI_API_KEY (AI Studio Credits)",
                latency_ms=round(latency, 1),
                error_message=None if has_api_key else "GEMINI_API_KEY missing in environment",
                pill_color=pill,
            )
        except Exception as e:
            return ConnectorHealth(
                target=self.target,
                status=HealthStatus.OFFLINE,
                error_message=str(e),
                pill_color="#ef4444",
            )

    async def send(
        self,
        prompt: str,
        session_id: Optional[str] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> ConnectorResponse:
        start = time.perf_counter()
        sid = session_id or str(uuid.uuid4())
        params = params or {}
        model = params.get("model", "gemini-3.8-flash-high")

        # Headless one-shot via agy -p --output-format json
        cmd = ["agy", "-p", prompt, "--model", model, "--output-format", "json"]
        if session_id:
            cmd.extend(["--resume", session_id])

        text_out = ""
        tool_calls: List[Dict[str, Any]] = []
        tokens_in = max(32, len(prompt) // 4)
        tokens_out = 0
        success = True
        err_msg = None

        try:
            proc, _ = await spawn_windows_process(
                cmd,
                cwd=self.workspace_path,
                extra_env={"GEMINI_API_KEY": self.gemini_api_key} if self.gemini_api_key else None,
                pipe_stdin=False,
            )
            stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=params.get("timeout", 45.0))
            if proc.returncode == 0 and stdout_b:
                raw = stdout_b.decode("utf-8", errors="replace").strip()
                try:
                    parsed = json.loads(raw)
                    text_out = parsed.get("text") or parsed.get("content") or raw
                    tool_calls = parsed.get("tool_calls", [])
                    tokens_out = parsed.get("usage", {}).get("tokens_out", len(text_out) // 4)
                except Exception:
                    text_out = raw
                    tokens_out = len(text_out) // 4
            else:
                success = False
                err_msg = stderr_b.decode("utf-8", errors="replace") if stderr_b else "Command failed"
        except Exception as e:
            success = False
            err_msg = str(e)
            text_out = f"Error executing agy: {err_msg}"

        latency = (time.perf_counter() - start) * 1000
        return ConnectorResponse(
            session_id=sid,
            target=self.target,
            text=text_out,
            tool_calls=tool_calls,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            latency_ms=round(latency, 1),
            success=success,
            error=err_msg,
        )

    async def stream(
        self,
        prompt: str,
        session_id: Optional[str] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> AsyncIterator[StreamEvent]:
        """
        Streams line-delimited JSON events using Option B (agy -p --output-format stream-json)
        or ACP JSON-RPC.
        """
        sid = session_id or str(uuid.uuid4())
        params = params or {}
        model = params.get("model", "gemini-3.8-flash-high")

        cmd = [
            "agy",
            "-p",
            prompt,
            "--model",
            model,
            "--output-format",
            "stream-json",
        ]
        if session_id:
            cmd.extend(["--resume", session_id])

        proc = None
        try:
            proc, _ = await spawn_windows_process(
                cmd,
                cwd=self.workspace_path,
                extra_env={"GEMINI_API_KEY": self.gemini_api_key} if self.gemini_api_key else None,
                pipe_stdin=False,
            )

            async for line in read_stream_lines(proc):
                try:
                    event_data = json.loads(line)
                    etype_str = event_data.get("type") or event_data.get("step_type", "text_delta")

                    if etype_str in ("text_delta", "delta", "content"):
                        yield StreamEvent(
                            event_type=StreamEventType.TEXT_DELTA,
                            session_id=sid,
                            target=self.target,
                            text_delta=event_data.get("text_delta") or event_data.get("text") or "",
                            data=event_data,
                        )
                    elif etype_str in ("tool_call", "tool_use"):
                        yield StreamEvent(
                            event_type=StreamEventType.TOOL_CALL,
                            session_id=sid,
                            target=self.target,
                            tool_name=event_data.get("tool_name"),
                            tool_call_id=event_data.get("tool_id"),
                            arguments=event_data.get("arguments", {}),
                            data=event_data,
                        )
                    elif etype_str in ("permission_request", "gate"):
                        yield StreamEvent(
                            event_type=StreamEventType.PERMISSION_REQUEST,
                            session_id=sid,
                            target=self.target,
                            permission_id=event_data.get("permission_id", str(uuid.uuid4())),
                            permission_payload=event_data.get("payload", {}),
                            data=event_data,
                        )
                    elif etype_str == "usage":
                        yield StreamEvent(
                            event_type=StreamEventType.USAGE,
                            session_id=sid,
                            target=self.target,
                            tokens_in=event_data.get("tokens_in"),
                            tokens_out=event_data.get("tokens_out"),
                            data=event_data,
                        )
                except json.JSONDecodeError:
                    # Raw line fallback
                    yield StreamEvent(
                        event_type=StreamEventType.TEXT_DELTA,
                        session_id=sid,
                        target=self.target,
                        text_delta=line + "\n",
                    )

            await proc.wait()
            yield StreamEvent(
                event_type=StreamEventType.DONE,
                session_id=sid,
                target=self.target,
            )
        except Exception as e:
            yield StreamEvent(
                event_type=StreamEventType.ERROR,
                session_id=sid,
                target=self.target,
                text_delta=f"Stream error: {str(e)}",
            )
        finally:
            if proc is not None:
                process_registry.unregister(proc)

    async def resume(
        self,
        session_id: str,
        prompt: str,
        params: Optional[Dict[str, Any]] = None,
    ) -> AsyncIterator[StreamEvent]:
        """Resumes active conversation session."""
        async for event in self.stream(prompt=prompt, session_id=session_id, params=params):
            yield event

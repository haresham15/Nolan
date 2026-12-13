"""
Antigravity App (IDE) Connector Bridge
Architecture:
- CLI-to-IDE Continuum: Shared workspace and conversation database (.gemini/, .agents/)
- Real-time IDE activity hook receiver (hooks.json HTTP callbacks)
- Orchestrator local MCP server registration inside Antigravity App
- Remote Control tunnel monitoring (agy --remote-control)
"""
import asyncio
import json
import os
import time
import uuid
from pathlib import Path
from typing import Any, AsyncIterator, Callable, Dict, List, Optional

from contracts.connector_contracts import (
    ConnectorAdapter,
    ConnectorHealth,
    ConnectorResponse,
    HealthStatus,
    StreamEvent,
    StreamEventType,
    TargetConnector,
)
from adapters.windows_process import resolve_binary, spawn_windows_process


class AntigravityAppBridge(ConnectorAdapter):
    """
    Connects to the Antigravity IDE from underneath via shared state,
    hooks.json webhooks, and local MCP bus registration.
    """

    def __init__(self, workspace_path: Optional[str] = None, auto_inject_hooks: bool = True):
        self.workspace_path = workspace_path or os.getcwd()
        self._event_subscribers: List[Callable[[Dict[str, Any]], Any]] = []
        self._recent_events: List[Dict[str, Any]] = []
        if auto_inject_hooks:
            try:
                self.inject_hooks()
            except Exception:
                pass

    @property
    def target(self) -> TargetConnector:
        return TargetConnector.ANTIGRAVITY_APP

    def inject_hooks(self) -> bool:
        """
        Idempotently injects J.A.R.V.I.S. orchestrator webhook handlers into
        ~/.gemini/config/hooks.json across SessionStart, PreToolUse, PostToolUse,
        PostInvocation, and Stop events without overriding existing hooks.
        """
        return inject_antigravity_hooks()

    @property
    def target(self) -> TargetConnector:
        return TargetConnector.ANTIGRAVITY_APP

    def register_event_subscriber(self, callback: Callable[[Dict[str, Any]], Any]):
        self._event_subscribers.append(callback)

    def handle_webhook_event(self, hook_name: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Called when Antigravity IDE fires a hook callback from hooks.json:
        SessionStart, PreToolUse, PostToolUse, PostInvocation, Stop
        """
        event_record = {
            "hook": hook_name,
            "timestamp": time.time(),
            "payload": payload,
        }
        self._recent_events.append(event_record)
        if len(self._recent_events) > 100:
            self._recent_events.pop(0)

        for sub in self._event_subscribers:
            try:
                sub(event_record)
            except Exception:
                pass

        return {"status": "ACK", "hook": hook_name}

    async def health(self) -> ConnectorHealth:
        start = time.perf_counter()
        binary = resolve_binary("agy")

        # Check for Antigravity app workspace or user config directory
        user_home = Path.home()
        antigravity_config = user_home / ".gemini" / "antigravity"
        has_config = antigravity_config.exists()

        latency = (time.perf_counter() - start) * 1000

        if binary and has_config:
            return ConnectorHealth(
                target=self.target,
                status=HealthStatus.ONLINE,
                version="Antigravity IDE Shared State v1.2",
                auth_valid=True,
                auth_type="Google Account / IDE Workspace Session",
                latency_ms=round(latency, 1),
                error_message=None,
                pill_color="#22c55e",
            )
        elif binary or has_config:
            return ConnectorHealth(
                target=self.target,
                status=HealthStatus.DEGRADED,
                version="Antigravity IDE Continuum",
                auth_valid=True,
                auth_type="Partial Config / CLI shim detected",
                latency_ms=round(latency, 1),
                error_message="IDE state detected but workspace hooks not fully initialized.",
                pill_color="#f59e0b",
            )
        else:
            return ConnectorHealth(
                target=self.target,
                status=HealthStatus.OFFLINE,
                auth_valid=False,
                auth_type="None",
                error_message="Antigravity IDE installation or .gemini folder not detected.",
                pill_color="#ef4444",
            )

    async def open_in_ide(self, target_path: Optional[str] = None) -> bool:
        """Summons the Antigravity desktop IDE window to the given project directory."""
        path = target_path or self.workspace_path
        binary = resolve_binary("agy")
        if not binary:
            return False
        try:
            # Invoking `agy --gui <path>` or opening workspace in Antigravity
            proc, _ = await spawn_windows_process(["agy", "--open", path], cwd=path, pipe_stdin=False)
            await asyncio.wait_for(proc.wait(), timeout=5.0)
            return proc.returncode == 0
        except Exception:
            return False

    async def send(
        self,
        prompt: str,
        session_id: Optional[str] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> ConnectorResponse:
        start = time.perf_counter()
        sid = session_id or str(uuid.uuid4())
        # Kick off background turn in shared workspace state
        cmd = ["agy", "-p", prompt, "--output-format", "json"]
        if session_id:
            cmd.extend(["--resume", session_id])

        text_out = ""
        success = True
        err_msg = None
        try:
            proc, _ = await spawn_windows_process(cmd, cwd=self.workspace_path, pipe_stdin=False)
            stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=30.0)
            if proc.returncode == 0 and stdout_b:
                raw = stdout_b.decode("utf-8", errors="replace").strip()
                try:
                    data = json.loads(raw)
                    text_out = data.get("text") or data.get("content") or raw
                except Exception:
                    text_out = raw
            else:
                success = False
                err_msg = stderr_b.decode("utf-8", errors="replace") if stderr_b else "Subprocess failed"
        except Exception as e:
            success = False
            err_msg = str(e)
            text_out = f"Error communicating with Antigravity App continuum: {err_msg}"

        latency = (time.perf_counter() - start) * 1000
        return ConnectorResponse(
            session_id=sid,
            target=self.target,
            text=text_out,
            latency_ms=round(latency, 1),
            success=success,
            error=err_msg,
            metadata={"hooks_received": len(self._recent_events)},
        )

    async def stream(
        self,
        prompt: str,
        session_id: Optional[str] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> AsyncIterator[StreamEvent]:
        sid = session_id or str(uuid.uuid4())
        yield StreamEvent(
            event_type=StreamEventType.STATUS_CHANGE,
            session_id=sid,
            target=self.target,
            text_delta="Bridging into Antigravity IDE shared workspace state...\n",
        )
        # Delegate streaming execution to agy stream
        cmd = ["agy", "-p", prompt, "--output-format", "stream-json"]
        if session_id:
            cmd.extend(["--resume", session_id])

        try:
            proc, _ = await spawn_windows_process(cmd, cwd=self.workspace_path, pipe_stdin=False)
            from adapters.windows_process import read_stream_lines
            async for line in read_stream_lines(proc):
                try:
                    data = json.loads(line)
                    yield StreamEvent(
                        event_type=StreamEventType.TEXT_DELTA,
                        session_id=sid,
                        target=self.target,
                        text_delta=data.get("text_delta") or data.get("text") or "",
                        data=data,
                    )
                except Exception:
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
                text_delta=f"Antigravity IDE bridge error: {str(e)}",
            )

    async def resume(
        self,
        session_id: str,
        prompt: str,
        params: Optional[Dict[str, Any]] = None,
    ) -> AsyncIterator[StreamEvent]:
        async for event in self.stream(prompt=prompt, session_id=session_id, params=params):
            yield event


def inject_antigravity_hooks(hooks_config_path: Optional[Path] = None) -> bool:
    """
    Safely merges J.A.R.V.I.S. orchestrator webhook handlers into ~/.gemini/config/hooks.json.
    Ensures that existing custom user hooks (e.g. policy-guard, tokless) are strictly preserved.
    """
    config_path = hooks_config_path or (Path.home() / ".gemini" / "config" / "hooks.json")
    hooks_dir = config_path.parent / "hooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)

    dispatcher_script = hooks_dir / "jarvis-hook-dispatcher.mjs"
    if not dispatcher_script.exists():
        script_content = """#!/usr/bin/env node
import fs from 'node:fs';

async function dispatch() {
  const hookName = process.argv[2] || 'UnknownHook';
  let payload = {};
  try {
    const raw = fs.readFileSync(0, 'utf-8');
    if (raw && raw.trim()) payload = JSON.parse(raw);
  } catch {}

  const postBody = { hook: hookName, timestamp: Date.now(), payload };
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), 1200);

  try {
    await fetch('http://127.0.0.1:8420/hooks/antigravity', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(postBody),
      signal: controller.signal,
    });
  } catch {} finally {
    clearTimeout(timeoutId);
  }
}

dispatch().finally(() => process.exit(0));
"""
        dispatcher_script.write_text(script_content, encoding="utf-8")

    hooks_data = {}
    if config_path.exists():
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                hooks_data = json.load(f)
        except Exception:
            hooks_data = {}

    script_posix = dispatcher_script.as_posix()
    hook_events = ["SessionStart", "PreToolUse", "PostToolUse", "PostInvocation", "Stop"]

    jarvis_group = {
        "enabled": True,
    }
    for event_name in hook_events:
        jarvis_group[event_name] = [
            {
                "matcher": "",
                "hooks": [
                    {
                        "type": "command",
                        "command": f"node {script_posix} {event_name}",
                        "timeout": 5,
                    }
                ],
            }
        ]

    hooks_data["jarvis-orchestrator-hooks"] = jarvis_group

    try:
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(hooks_data, f, indent=2)
        return True
    except Exception:
        return False


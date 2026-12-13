"""
Windows Subprocess Spawning Hygiene Engine
Provides rock-solid Windows process execution for AI CLI tools:
- Resolves .cmd / .ps1 shims using where.exe against stripped GUI PATHs
- Enforces CREATE_NO_WINDOW (0x08000000) so no console windows flash
- Forces UTF-8 encoding (PYTHONUTF8=1, PYTHONIOENCODING=utf-8) on all pipes
- Implements line-by-line unbuffered streaming without stdin deadlock
"""
import asyncio
import os
import shutil
import subprocess
import sys
from typing import AsyncIterator, Dict, List, Optional, Set, Tuple

# Win32 Process Creation Flag
CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


class ActiveSubprocessRegistry:
    """Tracks live child CLI subprocesses across all connectors for clean lifecycle abort."""

    def __init__(self):
        self._procs: Set[asyncio.subprocess.Process] = set()

    def register(self, proc: asyncio.subprocess.Process):
        self._procs.add(proc)

    def unregister(self, proc: asyncio.subprocess.Process):
        self._procs.discard(proc)

    async def terminate_all(self) -> int:
        killed = 0
        for proc in list(self._procs):
            if proc.returncode is None:
                try:
                    proc.terminate()
                    try:
                        await asyncio.wait_for(proc.wait(), timeout=2.0)
                    except asyncio.TimeoutError:
                        proc.kill()
                    killed += 1
                except Exception:
                    pass
            self._procs.discard(proc)
        return killed


process_registry = ActiveSubprocessRegistry()


def resolve_binary(binary_name: str) -> Optional[str]:
    """
    Resolves the exact absolute path of a binary or shim on Windows.
    Solves the #1 silent failure point where desktop GUI apps inherit a stripped PATH
    and fail to resolve .cmd, .bat, or npm/pnpm shims (e.g. claude.cmd or agy.cmd).
    """
    # 1. Direct shutil.which check
    direct = shutil.which(binary_name)
    if direct and os.path.isabs(direct):
        return direct

    # 2. If on Windows, query where.exe which checks system PATH and extensions
    if sys.platform == "win32":
        try:
            res = subprocess.run(
                ["where.exe", binary_name],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                creationflags=CREATE_NO_WINDOW,
                timeout=3.0,
            )
            if res.returncode == 0 and res.stdout:
                lines = [line.strip() for line in res.stdout.strip().splitlines() if line.strip()]
                # Prefer .exe, .cmd, .bat in that order
                for ext in [".exe", ".cmd", ".bat"]:
                    for candidate in lines:
                        if candidate.lower().endswith(ext):
                            return candidate
                if lines:
                    return lines[0]
        except Exception:
            pass

    # 3. Check common global npm / scoop / cargo / local appdata paths
    app_data = os.getenv("APPDATA", "")
    local_app_data = os.getenv("LOCALAPPDATA", "")
    user_profile = os.getenv("USERPROFILE", "")

    fallback_search_dirs = [
        os.path.join(app_data, "npm"),
        os.path.join(local_app_data, "Programs"),
        os.path.join(user_profile, ".cargo", "bin"),
        os.path.join(user_profile, "scoop", "shims"),
        os.path.join(user_profile, ".gemini", "bin"),
    ]

    for sdir in fallback_search_dirs:
        for ext in ["", ".exe", ".cmd", ".bat", ".ps1"]:
            candidate = os.path.join(sdir, f"{binary_name}{ext}")
            if os.path.isfile(candidate):
                return candidate

    return direct


def prepare_windows_env(extra_env: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    """
    Constructs an environment dictionary with UTF-8 encoding forced,
    preventing Windows default cp1252 decoder crashes on Unicode output.
    """
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["LANG"] = "en_US.UTF-8"
    if extra_env:
        env.update(extra_env)
    return env


async def spawn_windows_process(
    cmd: List[str],
    cwd: Optional[str] = None,
    extra_env: Optional[Dict[str, str]] = None,
    pipe_stdin: bool = True,
) -> Tuple[asyncio.subprocess.Process, str]:
    """
    Spawns an async subprocess on Windows with CREATE_NO_WINDOW flag and UTF-8 env.
    Returns (process, resolved_binary_path).
    """
    binary = cmd[0]
    resolved = resolve_binary(binary)
    if not resolved:
        raise FileNotFoundError(f"Binary '{binary}' could not be resolved on PATH or fallback directories.")

    exec_cmd = [resolved] + cmd[1:]
    env = prepare_windows_env(extra_env)

    stdin_mode = asyncio.subprocess.PIPE if pipe_stdin else None

    proc = await asyncio.create_subprocess_exec(
        *exec_cmd,
        cwd=cwd,
        stdin=stdin_mode,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=env,
        creationflags=CREATE_NO_WINDOW,
    )
    process_registry.register(proc)
    return proc, resolved


async def read_stream_lines(proc: asyncio.subprocess.Process) -> AsyncIterator[str]:
    """
    Reads lines from process stdout asynchronously and yields them as strings.
    Handles decoding with replacement to prevent crashes on malformed bytes.
    """
    if not proc.stdout:
        return

    while True:
        line_bytes = await proc.stdout.readline()
        if not line_bytes:
            break
        line = line_bytes.decode("utf-8", errors="replace").strip()
        if line:
            yield line

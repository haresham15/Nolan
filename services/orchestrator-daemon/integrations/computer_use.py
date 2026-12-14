"""
Hybrid 3-Tier Windows 11 Computer Access Engine
Execution hierarchy for deterministic, low-latency desktop automation:
  - Layer 2 (Scripting Bridges): PowerShell (allowlisted), GlazeWM IPC, Git CLI,
    DaVinci Resolve Python API, and Dia Browser Extension WebSocket DOM RPC.
  - Layer 1 (Windows UIA): Direct UI Automation tree lookup/invoke (< 50ms).
  - Layer 3 (Vision Set-of-Marks + SendInput): Cropped Pillow numbered grid overlay
    with final coordinate/Unicode injection via Win32 SendInput.

Every action passes through PermissionEngine classification (Tier 0-3) first,
and checks the thread-safe kill-switch before every layer and immediately prior
to OS input injection.
"""
from __future__ import annotations

import asyncio
import base64
import contextlib
import ctypes
import inspect
import io
import re
import socket
import subprocess
import sys
import threading
import time
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

from PIL import Image, ImageDraw
from pydantic import BaseModel, Field, model_validator

from contracts.schemas import ComputerUseAction, PermissionResolution, PermissionTier
from integrations.git_engine import git_engine
from integrations.glazewm import glazewm
from integrations.screen_capture import screen_capture
from security.path_sandbox import sandbox
from security.permission_engine import permission_engine

IS_WINDOWS = sys.platform == "win32"

_READ_ONLY_ACTIONS = frozenset({"screenshot", "uia_read", "focus_inspect"})
_SAFE_PS_READ_RE = re.compile(
    r"^(get-process|get-childitem|get-location|get-clipboard|get-date|get-content|select-string|test-path|get-service|get-nettcpconnection)(?:\s|$)",
    re.IGNORECASE,
)
_SAFE_PS_WRITE_RE = re.compile(
    r"^(set-clipboard)(?:\s|$)",
    re.IGNORECASE,
)
_UNSAFE_PS_RE = re.compile(
    r"(remove-item|clear-item|new-item|set-item|rename-item|format-|invoke-expression|invoke-command|start-process|\biex\b|\bicm\b|\breg\b|stop-process|restart-computer|stop-computer|[;|&><`$\r\n\x00])",
    re.IGNORECASE,
)
_PS_RESTRICTED_ENV_OR_PATH_RE = re.compile(
    r"(%(?:windir|systemroot|programfiles(?:\(x86\))?|appdata|localappdata|userprofile)%|\$env:(?:windir|systemroot|appdata|localappdata|userprofile)|(?:c:)?[\\/]+(?:windows|program files(?:\s*\(x86\))?)(?:[\\/]|$)|[\\/]\.ssh(?:[\\/]|$)|[\\/]appdata(?:[\\/]|$)|~[\\/]+(?:appdata|\.ssh))",
    re.IGNORECASE,
)
_WIN_PATH_TOKEN_RE = re.compile(r"['\"]([^'\"]+)['\"]|((?:[A-Za-z]:|~)[\\/][^\s]+)")


class ComputerActionRequest(BaseModel):
    """Unified computer-use request model compatible with ComputerUseAction."""

    action_id: str = Field(default_factory=lambda: f"cu_{uuid.uuid4().hex[:8]}")
    action_type: str = ""
    action: Optional[str] = None
    target_label: str = ""
    window_title: str = ""
    app_bridge: Optional[str] = None
    coordinates: Optional[Dict[str, int]] = None
    text: Optional[str] = None
    payload: Dict[str, Any] = Field(default_factory=dict)
    mark_id: Optional[int] = None
    region: Optional[Dict[str, int]] = None
    dag_id: str = "computer-use-direct"
    thread_id: Optional[str] = None
    triggered_while_away: bool = False
    preferred_mode: Optional[str] = None

    @model_validator(mode="after")
    def _reconcile_action_fields(self) -> "ComputerActionRequest":
        if not self.action_type and self.action:
            self.action_type = self.action
        if not self.action and self.action_type:
            self.action = self.action_type
        return self


def _coerce_action_request(
    action: Union[ComputerActionRequest, ComputerUseAction, Dict[str, Any]]
) -> ComputerActionRequest:
    if isinstance(action, ComputerActionRequest):
        return action
    if isinstance(action, ComputerUseAction):
        payload = dict(action.payload or {})
        text_val = payload.get("text") if isinstance(payload.get("text"), str) else None
        return ComputerActionRequest(
            action_id=action.action_id,
            action_type=action.action_type,
            action=action.action_type,
            target_label=action.target_label,
            window_title=action.window_title,
            app_bridge=action.app_bridge,
            coordinates=action.coordinates,
            text=text_val,
            payload=payload,
            mark_id=payload.get("mark_id"),
            region=payload.get("region"),
            thread_id=action.thread_id,
        )
    if isinstance(action, dict):
        return ComputerActionRequest(**action)
    raise TypeError(f"Unsupported action type: {type(action)!r}")


def _filter_kwargs(fn: Callable[..., Any], kwargs: Dict[str, Any]) -> Dict[str, Any]:
    try:
        sig = inspect.signature(fn)
        params = sig.parameters
        accepts_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())
        return kwargs if accepts_var_kw else {k: v for k, v in kwargs.items() if k in params}
    except (TypeError, ValueError):
        return {}


async def _call_maybe_async(fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """Invoke a sync or async callable, forwarding only kwargs accepted by its signature."""
    filtered_kwargs = _filter_kwargs(fn, kwargs)
    res = fn(*args, **filtered_kwargs)
    if inspect.isawaitable(res):
        return await res
    return res


async def _call_offloaded(fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """Offload synchronous callables to a worker thread so the event loop is never blocked."""
    filtered_kwargs = _filter_kwargs(fn, kwargs)
    if inspect.iscoroutinefunction(fn):
        return await fn(*args, **filtered_kwargs)
    res = await asyncio.to_thread(fn, *args, **filtered_kwargs)
    if inspect.isawaitable(res):
        return await res
    return res


class WindowsUiaBackend:
    """
    Isolated Win32 UIA + ctypes SendInput backend.
    Lazily imports `uiautomation` so headless/non-Win32 hosts degrade cleanly.
    """

    def uia_find_and_invoke(
        self,
        target: str,
        window: str,
        action: str,
        text: Optional[str] = None,
        payload: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        started = time.perf_counter()
        if not IS_WINDOWS:
            return {
                "ok": False,
                "handled": False,
                "reason": "Windows UIA is only available on win32.",
            }
        try:
            import uiautomation as auto  # type: ignore[import-not-found]
        except Exception as exc:
            return {
                "ok": False,
                "handled": False,
                "reason": f"uiautomation unavailable: {exc}",
            }

        initializer = getattr(auto, "UIAutomationInitializerInThread", contextlib.nullcontext)
        try:
            with initializer():
                root = auto.GetRootControl()
                if window:
                    win_ctrl = auto.WindowControl(searchDepth=2, SubName=window)
                    if win_ctrl.Exists(0.03, 0.01):
                        root = win_ctrl

                action_norm = (action or "").strip().lower()
                if action_norm in {"uia_read", "focus_inspect"}:
                    focused = auto.GetFocusedControl()
                    return {
                        "ok": True,
                        "handled": True,
                        "layer": "UIA",
                        "focused_name": getattr(focused, "Name", "") if focused else "",
                        "window_name": getattr(root, "Name", ""),
                        "latency_ms": round((time.perf_counter() - started) * 1000, 2),
                    }

                if action_norm == "screenshot":
                    return {
                        "ok": False,
                        "handled": False,
                        "reason": "screenshot delegates to Layer 3 capture.",
                    }

                if not target:
                    return {"ok": False, "handled": False, "reason": "No target_label for UIA lookup."}

                ctrl = root.Control(searchDepth=8, SubName=target)
                if not ctrl.Exists(0.03, 0.01):
                    return {
                        "ok": False,
                        "handled": False,
                        "reason": f"UIA control '{target}' not found.",
                    }

                if action_norm in {"type", "type_draft"}:
                    value_to_set = text if text is not None else str((payload or {}).get("text", ""))
                    vp = ctrl.GetValuePattern()
                    if vp is not None:
                        vp.SetValue(value_to_set)
                    else:
                        ctrl.SendKeys(value_to_set)
                elif action_norm == "double_click":
                    ctrl.DoubleClick()
                elif action_norm == "right_click":
                    ctrl.RightClick()
                elif action_norm == "focus_window":
                    ctrl.SetFocus()
                else:
                    inv = ctrl.GetInvokePattern()
                    if inv is not None:
                        inv.Invoke()
                    else:
                        ctrl.Click()

                return {
                    "ok": True,
                    "handled": True,
                    "layer": "UIA",
                    "control_name": getattr(ctrl, "Name", target),
                    "latency_ms": round((time.perf_counter() - started) * 1000, 2),
                }
        except Exception as exc:
            return {
                "ok": False,
                "handled": False,
                "reason": f"UIA lookup failed: {exc}",
            }

    def send_input(
        self,
        x: int,
        y: int,
        action: str,
        text: Optional[str] = None,
        payload: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        action_norm = (action or "click").strip().lower()
        if action_norm in _READ_ONLY_ACTIONS:
            return {"ok": False, "error": f"Read-only action '{action_norm}' cannot invoke SendInput."}

        if not IS_WINDOWS or not hasattr(ctypes, "windll"):
            return {"ok": False, "error": "Win32 SendInput is unavailable on this host."}

        try:
            user32 = ctypes.windll.user32
            screen_w = max(1, int(user32.GetSystemMetrics(0)))
            screen_h = max(1, int(user32.GetSystemMetrics(1)))
            abs_x = int(max(0, min(65535, round(int(x) * 65535 / max(1, screen_w - 1)))))
            abs_y = int(max(0, min(65535, round(int(y) * 65535 / max(1, screen_h - 1)))))

            INPUT_MOUSE = 0
            INPUT_KEYBOARD = 1
            MOUSEEVENTF_MOVE = 0x0001
            MOUSEEVENTF_LEFTDOWN = 0x0002
            MOUSEEVENTF_LEFTUP = 0x0004
            MOUSEEVENTF_RIGHTDOWN = 0x0008
            MOUSEEVENTF_RIGHTUP = 0x0010
            MOUSEEVENTF_WHEEL = 0x0800
            MOUSEEVENTF_ABSOLUTE = 0x8000
            KEYEVENTF_UNICODE = 0x0004
            KEYEVENTF_KEYUP = 0x0002

            ULONG_PTR = ctypes.POINTER(ctypes.c_ulong)

            class MOUSEINPUT(ctypes.Structure):
                _fields_ = [
                    ("dx", ctypes.c_long),
                    ("dy", ctypes.c_long),
                    ("mouseData", ctypes.c_ulong),
                    ("dwFlags", ctypes.c_ulong),
                    ("time", ctypes.c_ulong),
                    ("dwExtraInfo", ULONG_PTR),
                ]

            class KEYBDINPUT(ctypes.Structure):
                _fields_ = [
                    ("wVk", ctypes.c_ushort),
                    ("wScan", ctypes.c_ushort),
                    ("dwFlags", ctypes.c_ulong),
                    ("time", ctypes.c_ulong),
                    ("dwExtraInfo", ULONG_PTR),
                ]

            class HARDWAREINPUT(ctypes.Structure):
                _fields_ = [
                    ("uMsg", ctypes.c_ulong),
                    ("wParamL", ctypes.c_ushort),
                    ("wParamH", ctypes.c_ushort),
                ]

            class _INPUTUNION(ctypes.Union):
                _fields_ = [
                    ("mi", MOUSEINPUT),
                    ("ki", KEYBDINPUT),
                    ("hi", HARDWAREINPUT),
                ]

            class INPUT(ctypes.Structure):
                _fields_ = [
                    ("type", ctypes.c_ulong),
                    ("union", _INPUTUNION),
                ]

            def _mouse_event(flags: int, mouse_data: int = 0) -> INPUT:
                inp = INPUT()
                inp.type = INPUT_MOUSE
                inp.union.mi = MOUSEINPUT(
                    dx=abs_x,
                    dy=abs_y,
                    mouseData=mouse_data,
                    dwFlags=flags,
                    time=0,
                    dwExtraInfo=None,
                )
                return inp

            events: List[INPUT] = [_mouse_event(MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE)]
            action_norm = (action or "click").strip().lower()

            if action_norm == "right_click":
                events.extend([
                    _mouse_event(MOUSEEVENTF_RIGHTDOWN | MOUSEEVENTF_ABSOLUTE),
                    _mouse_event(MOUSEEVENTF_RIGHTUP | MOUSEEVENTF_ABSOLUTE),
                ])
            elif action_norm == "double_click":
                events.extend([
                    _mouse_event(MOUSEEVENTF_LEFTDOWN | MOUSEEVENTF_ABSOLUTE),
                    _mouse_event(MOUSEEVENTF_LEFTUP | MOUSEEVENTF_ABSOLUTE),
                    _mouse_event(MOUSEEVENTF_LEFTDOWN | MOUSEEVENTF_ABSOLUTE),
                    _mouse_event(MOUSEEVENTF_LEFTUP | MOUSEEVENTF_ABSOLUTE),
                ])
            elif action_norm == "scroll":
                delta = int((payload or {}).get("delta", -120))
                events.append(_mouse_event(MOUSEEVENTF_WHEEL, mouse_data=delta & 0xFFFFFFFF))
            elif action_norm in {"type", "type_draft"}:
                events.extend([
                    _mouse_event(MOUSEEVENTF_LEFTDOWN | MOUSEEVENTF_ABSOLUTE),
                    _mouse_event(MOUSEEVENTF_LEFTUP | MOUSEEVENTF_ABSOLUTE),
                ])
                text_val = text if text is not None else str((payload or {}).get("text", ""))
                for ch in text_val:
                    code = ord(ch)
                    down = INPUT()
                    down.type = INPUT_KEYBOARD
                    down.union.ki = KEYBDINPUT(0, code, KEYEVENTF_UNICODE, 0, None)
                    up = INPUT()
                    up.type = INPUT_KEYBOARD
                    up.union.ki = KEYBDINPUT(0, code, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, 0, None)
                    events.extend([down, up])
            else:
                events.extend([
                    _mouse_event(MOUSEEVENTF_LEFTDOWN | MOUSEEVENTF_ABSOLUTE),
                    _mouse_event(MOUSEEVENTF_LEFTUP | MOUSEEVENTF_ABSOLUTE),
                ])

            arr = (INPUT * len(events))(*events)
            sent = int(user32.SendInput(len(events), arr, ctypes.sizeof(INPUT)))
            return {
                "ok": sent == len(events),
                "events_sent": sent,
                "events_expected": len(events),
                "coordinates": {"x": int(x), "y": int(y)},
            }
        except Exception as exc:
            return {"ok": False, "error": f"SendInput failed: {exc}"}


class GhostDesktopSession(BaseModel):
    """Tracks isolated Ghost Desktop execution mode and 2 fps PiP streaming state."""

    active: bool = False
    mode: str = "foreground_guarded"
    target_desktop: int = 1
    perimeter_active: bool = False
    fps: int = 2
    window_title: str = "Ghost Desktop"
    paused_by_user: bool = False
    started_at: Optional[float] = None

    def to_status_dict(self) -> Dict[str, Any]:
        return {
            "active": self.active,
            "mode": self.mode,
            "target_desktop": self.target_desktop,
            "desktop_index": self.target_desktop,
            "perimeter_active": self.perimeter_active,
            "fps": self.fps,
            "window_title": self.window_title,
            "paused_by_user": self.paused_by_user,
        }


class HybridComputerUseEngine:
    """
    3-tier Windows 11 execution engine:
      Layer 2 (Scripting Bridges) -> Layer 1 (UIA) -> Layer 3 (Set-of-Marks + SendInput)
    """

    def __init__(
        self,
        backend: Optional[Any] = None,
        permission_eng: Optional[Any] = None,
        capture_bridge: Optional[Any] = None,
        glazewm_bridge: Optional[Any] = None,
        git_bridge: Optional[Any] = None,
        dia_hub: Optional[Any] = None,
        resolve_runner: Optional[Callable[[ComputerActionRequest], Any]] = None,
        powershell_runner: Optional[Callable[[str], Any]] = None,
        register_abort_hook: bool = True,
    ):
        self._backend = backend or WindowsUiaBackend()
        self._permission_engine = permission_eng or permission_engine
        self._screen_capture = capture_bridge if capture_bridge is not None else screen_capture
        self._glazewm = glazewm_bridge if glazewm_bridge is not None else glazewm
        self._git_engine = git_bridge if git_bridge is not None else git_engine
        self._dia_bridge = dia_hub
        self._resolve_runner = resolve_runner
        self._powershell_runner = powershell_runner
        self._abort_event = threading.Event()
        self._broadcast_cb: Optional[Callable[[str, Dict[str, Any]], Any]] = None
        self._ghost_session = GhostDesktopSession()
        self._ghost_lock = threading.Lock()
        self._pip_task: Optional[asyncio.Task[Any]] = None
        self._pip_interval_sec: float = 0.5
        self._pending_status_tasks: set[asyncio.Task[Any]] = set()
        self._cancelling_pip_tasks: set[asyncio.Task[Any]] = set()
        self._pending_gate_actions: Dict[str, Tuple[ComputerActionRequest, Optional[Any]]] = {}

        if register_abort_hook and hasattr(self._permission_engine, "register_abort_hook"):
            self._permission_engine.register_abort_hook(self.abort)

    def bind_broadcast(self, broadcast_fn: Optional[Callable[[str, Dict[str, Any]], Any]]) -> None:
        """Bind WebSocket broadcast callback `(event_type, payload)` for HUD Ghost Desktop telemetry."""
        self._broadcast_cb = broadcast_fn

    def _probe_virtual_desktop(self) -> bool:
        """Probe Windows Virtual Desktop #2 availability via `pyvda` without raising COM errors."""
        if not IS_WINDOWS:
            return False
        try:
            import pyvda  # type: ignore[import-not-found]

            desktops = pyvda.get_virtual_desktops()
            return len(list(desktops)) >= 2
        except Exception:
            return False

    def _probe_rdp_loopback(self) -> bool:
        """Probe localhost RDP loopback session availability cleanly."""
        if not IS_WINDOWS:
            return False
        try:
            with socket.create_connection(("127.0.0.1", 3389), timeout=0.05):
                return True
        except Exception:
            return False

    def _resolve_ghost_mode(
        self,
        preferred_mode: str,
        probe_override: Optional[bool],
    ) -> Tuple[str, int]:
        pref = (preferred_mode or "virtual_desktop").strip().lower()
        if pref == "virtual_desktop":
            available = probe_override if probe_override is not None else self._probe_virtual_desktop()
            return ("virtual_desktop", 2) if available else ("foreground_guarded", 1)
        if pref == "rdp_loopback":
            available = probe_override if probe_override is not None else self._probe_rdp_loopback()
            return ("rdp_loopback", 2) if available else ("foreground_guarded", 1)
        return ("foreground_guarded", 1)

    async def _emit_event(self, event_type: str, payload: Dict[str, Any]) -> None:
        if self._broadcast_cb is None:
            return
        try:
            await _call_maybe_async(self._broadcast_cb, event_type, payload)
        except Exception:
            pass

    async def emit_status(self) -> Dict[str, Any]:
        status = self.get_ghost_status()
        await self._emit_event("computer_use.status", status)
        return status

    def _schedule_status_emit(self) -> None:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        task = loop.create_task(self.emit_status())
        self._pending_status_tasks.add(task)
        task.add_done_callback(self._pending_status_tasks.discard)

    def _cancel_pip_task_sync(self) -> None:
        task = self._pip_task
        self._pip_task = None
        if task is None or task.done():
            return
        self._cancelling_pip_tasks.add(task)
        task.add_done_callback(self._cancelling_pip_tasks.discard)
        try:
            task_loop = task.get_loop()
            if task_loop.is_closed():
                self._cancelling_pip_tasks.discard(task)
                return
            try:
                running_loop = asyncio.get_running_loop()
            except RuntimeError:
                running_loop = None
            if running_loop is task_loop:
                task.cancel()
            else:
                task_loop.call_soon_threadsafe(task.cancel)
        except Exception:
            self._cancelling_pip_tasks.discard(task)

    def _ensure_pip_task_on_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        if not self._ghost_session.active or self.is_aborted():
            return
        existing = self._pip_task
        if existing is not None and not existing.done():
            try:
                if existing.get_loop() is loop:
                    return
                if not existing.get_loop().is_closed():
                    self._cancelling_pip_tasks.add(existing)
                    existing.add_done_callback(self._cancelling_pip_tasks.discard)
                    existing.get_loop().call_soon_threadsafe(existing.cancel)
            except Exception:
                pass
        self._pip_task = loop.create_task(self._pip_stream_loop())

    async def start_pip_stream(self) -> None:
        """Ensure the 2 fps PiP background stream loop is running on the active event loop."""
        self._ensure_pip_task_on_loop(asyncio.get_running_loop())

    async def stop_pip_stream(self) -> None:
        """Cancel the 2 fps PiP stream loop and flush any same-loop status emissions."""
        task = self._pip_task
        self._pip_task = None
        try:
            running_loop = asyncio.get_running_loop()
        except RuntimeError:
            running_loop = None

        tasks_to_drain: List[asyncio.Task[Any]] = []
        if task is not None and not task.done():
            tasks_to_drain.append(task)
        tasks_to_drain.extend(list(self._cancelling_pip_tasks))

        for t in tasks_to_drain:
            if t.done() or running_loop is None:
                continue
            if t.get_loop() is running_loop:
                t.cancel()
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await t
            elif not t.get_loop().is_closed():
                t.get_loop().call_soon_threadsafe(t.cancel)

        if running_loop is not None and self._pending_status_tasks:
            for pending in list(self._pending_status_tasks):
                if not pending.done() and pending.get_loop() is running_loop:
                    with contextlib.suppress(asyncio.CancelledError, Exception):
                        await pending

    async def emit_pip_frame(self) -> Optional[Dict[str, Any]]:
        """Capture and broadcast a single 2 fps PiP frame (`computer_use.frame`)."""
        if not self._ghost_session.active or self.is_aborted():
            return None

        frame: Optional[Dict[str, Any]] = None
        if self._screen_capture is not None and hasattr(self._screen_capture, "capture_pip_frame"):
            frame = await _call_offloaded(self._screen_capture.capture_pip_frame, max_width=640)
        else:
            raw_b64 = await asyncio.to_thread(self._capture_base64_png, self._backend)
            if raw_b64:
                frame = {
                    "success": True,
                    "image_b64": raw_b64,
                    "mime_type": "image/png",
                    "window_title": self._ghost_session.window_title,
                }

        if not self._ghost_session.active or self.is_aborted():
            return None
        if not isinstance(frame, dict):
            return None

        image_b64 = frame.get("image_b64")
        if not isinstance(image_b64, str) or not image_b64 or image_b64.endswith("...[truncated]"):
            return None

        payload = {
            "image_b64": image_b64,
            "fps": 2,
            "window_title": str(frame.get("window_title") or self._ghost_session.window_title),
            "mime_type": str(frame.get("mime_type") or "image/png"),
            "mode": self._ghost_session.mode,
            "target_desktop": self._ghost_session.target_desktop,
        }
        await self._emit_event("computer_use.frame", payload)
        return payload

    async def _pip_stream_loop(self) -> None:
        """Background 2 fps (0.5s interval) PiP frame broadcaster."""
        try:
            while self._ghost_session.active and not self.is_aborted():
                try:
                    await self.emit_pip_frame()
                except asyncio.CancelledError:
                    raise
                except Exception:
                    pass
                if not self._ghost_session.active or self.is_aborted():
                    break
                await asyncio.sleep(self._pip_interval_sec)
        except asyncio.CancelledError:
            return

    def get_ghost_status(self) -> Dict[str, Any]:
        with self._ghost_lock:
            status = self._ghost_session.to_status_dict()
        status["aborted"] = self.is_aborted()
        return status

    def start_ghost_session(
        self,
        preferred_mode: str = "virtual_desktop",
        probe_override: Optional[bool] = None,
        window_title: Optional[str] = None,
        schedule_status: bool = True,
    ) -> Dict[str, Any]:
        """
        Start or refresh a Ghost Desktop session, probing Virtual Desktop #2 / RDP loopback
        and falling back cleanly to `foreground_guarded` when unavailable.
        """
        perm_aborted = bool(
            self._permission_engine is not None
            and hasattr(self._permission_engine, "is_aborted")
            and self._permission_engine.is_aborted()
        )
        with self._ghost_lock:
            if self._ghost_session.paused_by_user and not perm_aborted:
                self._abort_event.clear()

            if perm_aborted or self._abort_event.is_set():
                self._ghost_session.active = False
                self._ghost_session.perimeter_active = False
                status = self._ghost_session.to_status_dict()
                status["aborted"] = True
                return status

            mode, target_desktop = self._resolve_ghost_mode(preferred_mode, probe_override)
            self._ghost_session.active = True
            self._ghost_session.mode = mode
            self._ghost_session.target_desktop = target_desktop
            self._ghost_session.perimeter_active = True
            self._ghost_session.paused_by_user = False
            self._ghost_session.started_at = time.time()
            self._ghost_session.window_title = window_title or f"Ghost Desktop #{target_desktop} ({mode})"
            status = self._ghost_session.to_status_dict()
        status["aborted"] = self.is_aborted()

        if schedule_status:
            self._schedule_status_emit()
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                loop = None
            if loop is not None:
                self._ensure_pip_task_on_loop(loop)

        return status

    def stop_ghost_session(
        self,
        reason: str = "stopped",
        schedule_status: bool = True,
    ) -> Dict[str, Any]:
        """Stop the active Ghost Desktop session, lower perimeter guard, and stop 2 fps PiP."""
        with self._ghost_lock:
            self._ghost_session.active = False
            self._ghost_session.perimeter_active = False
            status = self._ghost_session.to_status_dict()
        self._cancel_pip_task_sync()
        status["aborted"] = self.is_aborted()
        status["reason"] = reason
        if schedule_status:
            self._schedule_status_emit()
        return status

    def take_over(self, schedule_status: bool = True) -> Dict[str, Any]:
        """
        Human Take Over: immediately halt agent OS control, lower perimeter guard,
        and stop the 2 fps PiP stream.
        """
        self._abort_event.set()
        with self._ghost_lock:
            self._ghost_session.active = False
            self._ghost_session.perimeter_active = False
            self._ghost_session.paused_by_user = True
            status = self._ghost_session.to_status_dict()
        self._cancel_pip_task_sync()
        status["aborted"] = self.is_aborted()
        status["taken_over"] = True
        if schedule_status:
            self._schedule_status_emit()
        return status

    async def shutdown(self) -> None:
        """Cleanly stop Ghost Desktop session and background PiP task on daemon shutdown."""
        self.stop_ghost_session(reason="shutdown", schedule_status=False)
        await self.stop_pip_stream()

    def abort(self) -> None:
        """Immediately halt pending or in-flight OS input operations and stop Ghost Desktop."""
        self._abort_event.set()
        self._pending_gate_actions.clear()
        with self._ghost_lock:
            was_active = self._ghost_session.active or self._ghost_session.perimeter_active
            self._ghost_session.active = False
            self._ghost_session.perimeter_active = False
        self._cancel_pip_task_sync()
        if was_active:
            self._schedule_status_emit()

    def reset_abort(self) -> None:
        """Clear local engine abort flag and takeover pause state."""
        self._abort_event.clear()
        with self._ghost_lock:
            self._ghost_session.paused_by_user = False

    def is_aborted(self) -> bool:
        """True if either the engine abort event or global permission_engine abort is active."""
        perm_aborted = bool(
            self._permission_engine is not None
            and hasattr(self._permission_engine, "is_aborted")
            and self._permission_engine.is_aborted()
        )
        return self._abort_event.is_set() or perm_aborted

    @staticmethod
    def _aborted_result(req: ComputerActionRequest, stage: str) -> Dict[str, Any]:
        return {
            "ok": False,
            "aborted": True,
            "stage": stage,
            "action_id": req.action_id,
            "reason": f"Emergency kill-switch abort active ({stage}).",
        }

    def build_set_of_marks_grid(
        self,
        image_b64: Optional[str] = None,
        width: int = 800,
        height: int = 600,
        cols: int = 4,
        rows: int = 3,
        region: Optional[Dict[str, int]] = None,
    ) -> Dict[str, Any]:
        """
        Render a numbered Set-of-Marks coordinate grid overlay using Pillow.
        Returns `{marks: [{id, x, y, bbox}], image_b64, width, height, cols, rows, mime_type}`.
        """
        cols = max(1, int(cols))
        rows = max(1, int(rows))

        img: Optional[Image.Image] = None
        if image_b64 and not image_b64.endswith("...[truncated]"):
            try:
                raw = base64.b64decode(image_b64)
                img = Image.open(io.BytesIO(raw)).convert("RGB")
            except Exception:
                img = None

        if img is None:
            img = Image.new("RGB", (max(1, int(width)), max(1, int(height))), color=(15, 23, 42))

        offset_x = 0
        offset_y = 0
        if region and all(k in region for k in ("x", "y", "width", "height")):
            rx = max(0, int(region["x"]))
            ry = max(0, int(region["y"]))
            rw = max(1, int(region["width"]))
            rh = max(1, int(region["height"]))
            crop_box = (rx, ry, min(img.width, rx + rw), min(img.height, ry + rh))
            if crop_box[2] > crop_box[0] and crop_box[3] > crop_box[1]:
                img = img.crop(crop_box)
                offset_x = rx
                offset_y = ry

        img_w, img_h = img.size
        draw = ImageDraw.Draw(img)
        cell_w = img_w / cols
        cell_h = img_h / rows

        marks: List[Dict[str, Any]] = []
        for r in range(rows):
            for c in range(cols):
                mark_id = r * cols + c + 1
                x1 = int(round(c * cell_w))
                y1 = int(round(r * cell_h))
                x2 = img_w if c == cols - 1 else int(round((c + 1) * cell_w))
                y2 = img_h if r == rows - 1 else int(round((r + 1) * cell_h))

                cx = offset_x + (x1 + x2) // 2
                cy = offset_y + (y1 + y2) // 2
                bbox = [offset_x + x1, offset_y + y1, offset_x + x2, offset_y + y2]

                draw.rectangle([x1, y1, max(x1, x2 - 1), max(y1, y2 - 1)], outline=(56, 189, 248), width=1)
                badge_w = min(28, max(16, (x2 - x1) // 3))
                badge_h = min(18, max(12, (y2 - y1) // 4))
                draw.rectangle([x1 + 2, y1 + 2, x1 + 2 + badge_w, y1 + 2 + badge_h], fill=(14, 165, 233))
                draw.text((x1 + 5, y1 + 3), str(mark_id), fill=(255, 255, 255))

                marks.append({
                    "id": mark_id,
                    "x": cx,
                    "y": cy,
                    "bbox": bbox,
                })

        buf = io.BytesIO()
        img.save(buf, format="PNG")
        out_b64 = base64.b64encode(buf.getvalue()).decode("ascii")

        return {
            "marks": marks,
            "image_b64": out_b64,
            "width": img_w,
            "height": img_h,
            "cols": cols,
            "rows": rows,
            "mime_type": "image/png",
        }

    def effective_payload(self, req: ComputerActionRequest) -> Dict[str, Any]:
        return self._effective_payload(req)

    def _effective_payload(self, req: ComputerActionRequest) -> Dict[str, Any]:
        payload = dict(req.payload or {})
        if req.text is not None:
            payload.setdefault("text", req.text)
        if req.app_bridge is not None:
            payload.setdefault("app_bridge", req.app_bridge)
        if req.coordinates is not None:
            payload.setdefault("coordinates", req.coordinates)
        return payload

    @staticmethod
    def _is_read_only(req: ComputerActionRequest) -> bool:
        return (req.action_type or "").strip().lower() in _READ_ONLY_ACTIONS

    async def _try_scripting_bridge(self, req: ComputerActionRequest) -> Dict[str, Any]:
        """Layer 2: Execute deterministic app/OS scripting bridge without cursor injection."""
        if self.is_aborted():
            return self._aborted_result(req, stage="pre_layer2")

        if not req.app_bridge:
            return {"ok": False, "handled": False}

        bridge = req.app_bridge.strip().lower()
        payload = req.payload or {}
        started = time.perf_counter()

        handlers = {
            "glazewm": self._bridge_glazewm,
            "git": self._bridge_git,
            "git_engine": self._bridge_git,
            "dia": self._bridge_dia,
            "dia_bridge": self._bridge_dia,
            "resolve": self._bridge_resolve,
            "davinci_resolve": self._bridge_resolve,
            "powershell": self._bridge_powershell,
            "pwsh": self._bridge_powershell,
        }
        handler = handlers.get(bridge)
        if handler is None:
            return {"ok": False, "handled": False, "reason": f"Unknown app_bridge '{bridge}'."}

        res = await handler(req, payload)
        if not isinstance(res, dict) or not res.get("handled"):
            return {"ok": False, "handled": False, **(res if isinstance(res, dict) else {})}

        return {
            "ok": bool(res.get("ok", True)),
            "handled": True,
            "layer": "SCRIPTING_BRIDGE",
            "bridge": bridge,
            "action_id": req.action_id,
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
            "result": res,
        }

    async def _bridge_glazewm(self, req: ComputerActionRequest, payload: Dict[str, Any]) -> Dict[str, Any]:
        if self._is_read_only(req):
            return {
                "ok": False,
                "handled": False,
                "rejected": True,
                "reason": "Read-only action cannot invoke mutating GlazeWM bridge.",
            }
        op = str(payload.get("op") or payload.get("command") or req.action_type).strip().lower()
        if op in {"reset", "reset_layout"} and hasattr(self._glazewm, "reset_layout"):
            out = await _call_offloaded(self._glazewm.reset_layout)
            return {"ok": bool(out.get("success", True)), "handled": True, "data": out}
        if hasattr(self._glazewm, "tile_deep_engineering_split"):
            out = await _call_offloaded(self._glazewm.tile_deep_engineering_split)
            return {"ok": bool(out.get("success", True)), "handled": True, "data": out}
        return {"ok": False, "handled": False}

    async def _bridge_git(self, req: ComputerActionRequest, payload: Dict[str, Any]) -> Dict[str, Any]:
        op = str(payload.get("op") or req.action_type).strip().lower()
        read_ops = {"diff", "get_diff", "commits", "log", "get_recent_commits", "uia_read", "focus_inspect", "screenshot"}
        if self._is_read_only(req) and op not in read_ops:
            return {
                "ok": False,
                "handled": False,
                "rejected": True,
                "reason": f"Read-only action cannot invoke mutating git operation '{op}'.",
            }
        if op in {"commits", "log", "get_recent_commits"} and hasattr(self._git_engine, "get_recent_commits"):
            limit = int(payload.get("limit", 5))
            commits = await _call_offloaded(self._git_engine.get_recent_commits, limit=limit)
            return {"ok": True, "handled": True, "commits": commits}
        if op in {"revert", "revert_working_tree"} and hasattr(self._git_engine, "revert_working_tree"):
            out = await _call_offloaded(self._git_engine.revert_working_tree)
            return {"ok": bool(out.get("success", True)), "handled": True, "data": out}
        if op in {"diff", "get_diff", "uia_read", "focus_inspect", "screenshot"} and hasattr(self._git_engine, "get_diff"):
            staged = bool(payload.get("staged_only", False))
            out = await _call_offloaded(self._git_engine.get_diff, staged_only=staged)
            return {"ok": bool(out.get("success", True)), "handled": True, "data": out}
        return {"ok": False, "handled": False}

    async def _bridge_dia(self, req: ComputerActionRequest, payload: Dict[str, Any]) -> Dict[str, Any]:
        hub = self._dia_bridge
        if hub is None:
            try:
                from neon.dia_bridge import dia_bridge
                hub = dia_bridge
            except Exception:
                hub = None
        if not hub or not hasattr(hub, "rpc"):
            return {"ok": False, "handled": False}

        rpc_action = payload.get("rpc_action")
        rpc_params = dict(payload.get("params") or {})
        action_norm = (req.action_type or "").strip().lower()
        is_read_only = self._is_read_only(req)

        if rpc_action:
            rpc_norm = str(rpc_action).strip().upper()
            if is_read_only and rpc_norm not in {"INSPECT_ACTIVE_TAB", "GET_TAB_META"}:
                return {
                    "ok": False,
                    "handled": False,
                    "rejected": True,
                    "reason": f"Read-only action cannot invoke Dia RPC '{rpc_norm}'.",
                }
            # Re-classify explicit non-read RPC overrides via permission_engine
            if not is_read_only:
                mapped_action = {
                    "INSPECT_ACTIVE_TAB": "uia_read",
                    "GET_TAB_META": "focus_inspect",
                    "CLICK_ELEMENT": "click",
                    "HIGHLIGHT_ELEMENTS": "focus_inspect",
                }.get(rpc_norm, rpc_norm)
                recheck = self._permission_engine.classify_computer_action(
                    action_type=mapped_action,
                    target_label=req.target_label,
                    window_title=req.window_title,
                    payload=payload,
                )
                if recheck.get("hard_blocked") or recheck["tier"] == PermissionTier.TIER_3_CRITICAL:
                    return {
                        "ok": False,
                        "handled": False,
                        "rejected": True,
                        "hard_blocked": True,
                        "reason": recheck.get("reason", "Tier-3 hard block."),
                    }
                if recheck["tier"] == PermissionTier.TIER_2_AMBER:
                    return {
                        "ok": False,
                        "handled": False,
                        "rejected": True,
                        "reason": recheck.get("reason", "Dia RPC requires Tier-2 approval."),
                    }
        else:
            if is_read_only:
                rpc_action = "INSPECT_ACTIVE_TAB"
                rpc_params.setdefault("includeScreenshot", action_norm == "screenshot")
            elif action_norm in {"click", "double_click"}:
                rpc_action = "CLICK_ELEMENT"
                nolan_id = payload.get("nolan_id") or payload.get("nolanId") or req.target_label
                rpc_params.setdefault("nolanId", str(nolan_id))
            else:
                return {"ok": False, "handled": False}

        out = await _call_maybe_async(hub.rpc, rpc_action, rpc_params)
        if not isinstance(out, dict) or out.get("connected") is False or out.get("ok") is False:
            return {"ok": False, "handled": False, "data": out}
        return {"ok": True, "handled": True, "data": out}

    async def _bridge_resolve(self, req: ComputerActionRequest, payload: Dict[str, Any]) -> Dict[str, Any]:
        if self._is_read_only(req) and payload.get("op"):
            op_norm = str(payload["op"]).strip().lower()
            if op_norm not in {"status", "inspect", "get_project", "uia_read", "focus_inspect"}:
                return {
                    "ok": False,
                    "handled": False,
                    "rejected": True,
                    "reason": f"Read-only action cannot invoke Resolve operation '{op_norm}'.",
                }
        if self._resolve_runner is not None:
            if self._is_read_only(req) and not payload.get("op"):
                return {
                    "ok": False,
                    "handled": False,
                    "rejected": True,
                    "reason": "Read-only action cannot invoke custom Resolve mutating runner.",
                }
            out = await _call_offloaded(self._resolve_runner, req)
            if isinstance(out, dict) and out.get("handled", out.get("ok", False)):
                return {"ok": bool(out.get("ok", True)), "handled": True, "data": out}
            return {"ok": False, "handled": False}

        if not IS_WINDOWS:
            return {"ok": False, "handled": False, "reason": "DaVinci Resolve scripting requires Windows host."}

        def _inspect_resolve() -> Dict[str, Any]:
            try:
                import DaVinciResolveScript as dvr  # type: ignore[import-not-found]
            except Exception:
                return {"ok": False, "handled": False, "reason": "DaVinciResolveScript module unavailable."}
            resolve = dvr.scriptapp("Resolve")
            if resolve is None:
                return {"ok": False, "handled": False, "reason": "DaVinci Resolve instance not running."}
            pm = resolve.GetProjectManager()
            proj = pm.GetCurrentProject() if pm else None
            return {
                "ok": True,
                "handled": True,
                "project": proj.GetName() if proj else None,
            }

        return await asyncio.to_thread(_inspect_resolve)

    async def _bridge_powershell(self, req: ComputerActionRequest, payload: Dict[str, Any]) -> Dict[str, Any]:
        raw_cmd = str(payload.get("command") or req.target_label or "")
        cmd = raw_cmd.strip()
        if not cmd:
            return {"ok": False, "handled": False, "reason": "No PowerShell command provided."}

        if _PS_RESTRICTED_ENV_OR_PATH_RE.search(raw_cmd.replace("/", "\\")):
            return {
                "ok": False,
                "handled": False,
                "rejected": True,
                "hard_blocked": True,
                "reason": "PowerShell command rejected: path targets a restricted system or credential directory.",
            }

        if any(ch in raw_cmd for ch in ("\r", "\n", "`", "\x00")) or _UNSAFE_PS_RE.search(raw_cmd):
            return {
                "ok": False,
                "handled": False,
                "rejected": True,
                "reason": "PowerShell command rejected by Layer-2 injection/operator guard.",
            }

        for quoted_tok, bare_tok in _WIN_PATH_TOKEN_RE.findall(raw_cmd):
            candidate = (quoted_tok or bare_tok or "").strip()
            if not candidate:
                continue
            if not sandbox.is_path_safe(candidate, is_write=False):
                return {
                    "ok": False,
                    "handled": False,
                    "rejected": True,
                    "hard_blocked": True,
                    "reason": f"PowerShell command rejected: '{candidate}' is outside allowed read boundaries.",
                }

        is_read_only = self._is_read_only(req)
        is_allowed_read = bool(_SAFE_PS_READ_RE.match(cmd))
        is_allowed_write = bool(_SAFE_PS_WRITE_RE.match(cmd))

        if is_read_only and not is_allowed_read:
            return {
                "ok": False,
                "handled": False,
                "rejected": True,
                "reason": "Read-only action only permits allowlisted PowerShell read cmdlets.",
            }
        if not is_read_only and not (is_allowed_read or is_allowed_write):
            return {
                "ok": False,
                "handled": False,
                "rejected": True,
                "reason": "PowerShell command rejected by Layer-2 safe allowlist.",
            }

        if self._powershell_runner is not None:
            out = await _call_offloaded(self._powershell_runner, cmd)
            if isinstance(out, dict) and out.get("handled", out.get("ok", False)):
                return {"ok": bool(out.get("ok", True)), "handled": True, "data": out}
            return {"ok": False, "handled": False}

        if not IS_WINDOWS:
            return {"ok": False, "handled": False, "reason": "PowerShell bridge requires Windows host."}

        try:
            proc = await asyncio.to_thread(
                subprocess.run,
                ["powershell", "-NoProfile", "-Command", cmd],
                capture_output=True,
                text=True,
                timeout=5,
            )
            return {
                "ok": proc.returncode == 0,
                "handled": proc.returncode == 0,
                "stdout": proc.stdout,
                "stderr": proc.stderr,
            }
        except Exception as exc:
            return {"ok": False, "handled": False, "reason": str(exc)}

    async def _try_uia_action(self, req: ComputerActionRequest, backend: Any) -> Dict[str, Any]:
        """Layer 1: Windows UIA tree read/click/text set."""
        if self.is_aborted():
            return self._aborted_result(req, stage="pre_layer1")

        uia_fn = getattr(backend, "uia_find_and_invoke", None)
        if uia_fn is None:
            return {"ok": False, "handled": False, "reason": "Backend has no UIA handler."}

        started = time.perf_counter()
        res = await _call_offloaded(
            uia_fn,
            req.target_label,
            req.window_title,
            req.action_type,
            text=req.text,
            payload=req.payload,
        )
        if not isinstance(res, dict):
            return {"ok": False, "handled": False}

        if res.get("ok") and res.get("handled", True) is not False:
            return {
                "latency_ms": round((time.perf_counter() - started) * 1000, 2),
                **res,
                "ok": True,
                "handled": True,
                "layer": res.get("layer", "UIA"),
                "action_id": req.action_id,
            }
        return {"ok": False, "handled": False, "reason": res.get("reason", "UIA miss")}

    def _capture_base64_png(self, backend: Any) -> Optional[str]:
        if hasattr(backend, "capture_screen"):
            snap = backend.capture_screen()
            if isinstance(snap, dict) and snap.get("image_b64"):
                return str(snap["image_b64"])

        if self._screen_capture is not None and hasattr(self._screen_capture, "capture_active_window"):
            snap = self._screen_capture.capture_active_window()
            if isinstance(snap, dict):
                file_path = snap.get("file_path")
                if file_path:
                    try:
                        with open(file_path, "rb") as f:
                            return base64.b64encode(f.read()).decode("ascii")
                    except OSError:
                        pass
                b64 = snap.get("image_b64")
                if isinstance(b64, str) and not b64.endswith("...[truncated]"):
                    return b64
        return None

    async def _resolve_som_coordinates(
        self,
        req: ComputerActionRequest,
        som: Dict[str, Any],
        backend: Any,
    ) -> Optional[Tuple[int, int]]:
        coords = req.coordinates or req.payload.get("coordinates")
        if isinstance(coords, dict) and "x" in coords and "y" in coords:
            return int(coords["x"]), int(coords["y"])

        mark_id = req.mark_id if req.mark_id is not None else req.payload.get("mark_id")
        if mark_id is not None:
            for mark in som.get("marks", []):
                if mark["id"] == int(mark_id):
                    return int(mark["x"]), int(mark["y"])

        if hasattr(backend, "resolve_vision_target"):
            resolved = await _call_offloaded(backend.resolve_vision_target, req, som)
            if isinstance(resolved, dict) and "x" in resolved and "y" in resolved:
                return int(resolved["x"]), int(resolved["y"])
            if isinstance(resolved, tuple) and len(resolved) == 2:
                return int(resolved[0]), int(resolved[1])
            if isinstance(resolved, int):
                for mark in som.get("marks", []):
                    if mark["id"] == resolved:
                        return int(mark["x"]), int(mark["y"])
        return None

    async def _vision_set_of_marks_fallback(
        self,
        req: ComputerActionRequest,
        backend: Any,
    ) -> Dict[str, Any]:
        """Layer 3: Capture region, overlay numbered Set-of-Marks grid, and call SendInput."""
        if self.is_aborted():
            return self._aborted_result(req, stage="pre_layer3_capture")

        started = time.perf_counter()
        raw_b64 = await asyncio.to_thread(self._capture_base64_png, backend)

        if self.is_aborted():
            return self._aborted_result(req, stage="post_layer3_capture")

        som = self.build_set_of_marks_grid(
            image_b64=raw_b64,
            region=req.region,
        )

        action_norm = (req.action_type or "").strip().lower()
        # Never inject OS input for read-only actions
        if action_norm in _READ_ONLY_ACTIONS:
            if action_norm in {"screenshot", "focus_inspect"}:
                return {
                    "ok": True,
                    "layer": "VISION_SOM",
                    "action_id": req.action_id,
                    "image_b64": som["image_b64"],
                    "raw_image_b64": raw_b64,
                    "som": som,
                    "som_marks_count": len(som["marks"]),
                    "latency_ms": round((time.perf_counter() - started) * 1000, 2),
                }
            return {
                "ok": False,
                "rejected": True,
                "layer": "VISION_SOM",
                "action_id": req.action_id,
                "som": som,
                "som_marks_count": len(som["marks"]),
                "reason": f"Read-only action '{action_norm}' cannot fall back to SendInput.",
            }

        target_xy = await self._resolve_som_coordinates(req, som, backend)
        if target_xy is None:
            return {
                "ok": False,
                "layer": "VISION_SOM",
                "status": "NEEDS_COORDINATES",
                "action_id": req.action_id,
                "som": som,
                "som_marks_count": len(som["marks"]),
                "error": "Target coordinates or mark_id required for SendInput.",
            }

        x, y = target_xy
        # Critical kill-switch guard immediately prior to OS input injection
        if self.is_aborted():
            return self._aborted_result(req, stage="pre_send_input")

        send_fn = getattr(backend, "send_input", None)
        if send_fn is None:
            return {"ok": False, "layer": "VISION_SOM", "error": "Backend has no send_input handler."}

        send_res = await _call_offloaded(
            send_fn,
            x,
            y,
            req.action_type,
            text=req.text,
            payload=req.payload,
        )
        ok_val = bool(send_res.get("ok", True)) if isinstance(send_res, dict) else bool(send_res)
        extra = send_res if isinstance(send_res, dict) else {}

        return {
            **extra,
            "ok": ok_val,
            "layer": "VISION_SOM",
            "action_id": req.action_id,
            "coordinates": {"x": x, "y": y},
            "som_marks_count": len(som["marks"]),
            "image_b64": som["image_b64"],
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        }

    async def execute_action(
        self,
        action: Union[ComputerActionRequest, ComputerUseAction, Dict[str, Any]],
        backend: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """
        Classify and execute a desktop action through the 3-tier fallback stack:
        PermissionEngine Gate -> Layer 2 (Scripting) -> Layer 1 (UIA) -> Layer 3 (SoM + SendInput).
        """
        req = _coerce_action_request(action)
        active_backend = backend or self._backend

        if self.is_aborted():
            return self._aborted_result(req, stage="pre_classify")

        effective_payload = self._effective_payload(req)
        classification = self._permission_engine.classify_computer_action(
            action_type=req.action_type,
            target_label=req.target_label,
            window_title=req.window_title,
            payload=effective_payload,
        )
        tier = classification["tier"]

        if classification.get("hard_blocked") or tier == PermissionTier.TIER_3_CRITICAL:
            return {
                "ok": False,
                "hard_blocked": True,
                "tier": int(PermissionTier.TIER_3_CRITICAL),
                "action_id": req.action_id,
                "reason": classification.get("reason", "Tier-3 hard block."),
            }

        if tier == PermissionTier.TIER_2_AMBER:
            gate_payload = {
                "action_id": req.action_id,
                "target_label": req.target_label,
                "window_title": req.window_title,
                **effective_payload,
            }
            gate = self._permission_engine.create_gate(
                dag_id=req.dag_id,
                tier=PermissionTier.TIER_2_AMBER,
                mcp_server="computer_use",
                tool_name=req.action_type,
                payload=gate_payload,
                explanation=classification.get("reason"),
                triggered_while_away=req.triggered_while_away,
            )
            self._pending_gate_actions[gate.gate_id] = (req, backend)
            return {
                "ok": False,
                "status": "WAITING_APPROVAL",
                "tier": int(PermissionTier.TIER_2_AMBER),
                "gate_id": gate.gate_id,
                "action_id": req.action_id,
                "reason": classification.get("reason", "Tier-2 Amber Gate approval required."),
            }

        return await self._execute_after_tier_check(req, active_backend, tier)

    async def _execute_after_tier_check(
        self,
        req: ComputerActionRequest,
        active_backend: Any,
        tier: PermissionTier,
    ) -> Dict[str, Any]:
        # Layer 2: Deterministic Scripting Bridge (when app_bridge is specified)
        if req.app_bridge:
            if self.is_aborted():
                return self._aborted_result(req, stage="pre_layer2")
            l2_res = await self._try_scripting_bridge(req)
            if l2_res.get("aborted"):
                return l2_res
            if l2_res.get("rejected"):
                return {
                    "ok": False,
                    "rejected": True,
                    "tier": int(tier),
                    "action_id": req.action_id,
                    "reason": l2_res.get("reason", "Layer-2 bridge rejected action."),
                    **({"hard_blocked": True} if l2_res.get("hard_blocked") else {}),
                }
            if l2_res.get("handled"):
                l2_res["tier"] = int(tier)
                return l2_res

        # Layer 1: Windows UIA tree (< 50ms)
        if self.is_aborted():
            return self._aborted_result(req, stage="pre_layer1")
        l1_res = await self._try_uia_action(req, active_backend)
        if l1_res.get("aborted"):
            return l1_res
        if l1_res.get("handled"):
            l1_res["tier"] = int(tier)
            return l1_res

        # Layer 3: Vision Set-of-Marks + SendInput fallback
        if self.is_aborted():
            return self._aborted_result(req, stage="pre_layer3")
        l3_res = await self._vision_set_of_marks_fallback(req, active_backend)
        if not l3_res.get("aborted"):
            l3_res["tier"] = int(tier)
        return l3_res

    async def resume_after_gate(
        self, gate_id: str, resolution: PermissionResolution
    ) -> Optional[Dict[str, Any]]:
        """Execute or reject a paused Tier-2 computer-use action when its permission gate resolves."""
        entry = self._pending_gate_actions.pop(gate_id, None)
        if entry is None:
            return None
        req, stored_backend = entry
        if resolution == PermissionResolution.DENIED:
            return {
                "ok": False,
                "denied": True,
                "gate_id": gate_id,
                "action_id": req.action_id,
            }
        if self.is_aborted():
            return self._aborted_result(req, stage="resume_after_gate")
        return await self._execute_after_tier_check(
            req,
            stored_backend or self._backend,
            PermissionTier.TIER_2_AMBER,
        )

    async def execute(
        self,
        action: Union[ComputerActionRequest, ComputerUseAction, Dict[str, Any]],
        backend: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """Alias for execute_action()."""
        return await self.execute_action(action, backend=backend)


computer_use = HybridComputerUseEngine()

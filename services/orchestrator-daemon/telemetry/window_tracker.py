"""
Active Window & Situational Awareness Telemetry Engine
Monitors the user's current foreground window, active process, and context
using Windows Win32 API (user32.dll via ctypes) and psutil.
"""
import platform
import time
from typing import Dict, Any, List, Optional

if platform.system() == "Windows":
    import ctypes
    import ctypes.wintypes
else:
    ctypes = None

try:
    import psutil
except ImportError:
    psutil = None


class WindowTracker:
    def __init__(self):
        self._last_cached_window: Optional[Dict[str, Any]] = None
        self._last_poll_time: float = 0.0
        self._cache_ttl_sec: float = 0.5  # sub-second freshness

    def _classify_process(self, proc_name: str, title: str) -> str:
        proc_lower = (proc_name or "").lower()
        title_lower = (title or "").lower()

        if any(ide in proc_lower for ide in ["code", "cursor", "idea", "pycharm", "sublime", "antigravity", "devenv"]):
            return "IDE"
        if any(br in proc_lower for br in ["chrome", "msedge", "firefox", "brave", "opera", "safari"]):
            if any(term in title_lower for term in ["canvas", "instructure", "blackboard", "homework", "quiz"]):
                return "ACADEMIC"
            return "BROWSER"
        if any(term in proc_lower for term in ["terminal", "wt", "powershell", "cmd", "bash", "zsh", "alacritty", "wezterm"]):
            return "TERMINAL"
        if any(doc in proc_lower for doc in ["notion", "winword", "acrobat", "acro", "onenote", "obsidian"]):
            return "DOCUMENT"
        if any(media in proc_lower for media in ["spotify", "resolve", "premiere", "vlc", "audacity"]):
            return "MEDIA"
        return "GENERAL"

    def get_active_window(self) -> Dict[str, Any]:
        """Retrieves active foreground window info on Windows with zero-lag caching."""
        now = time.perf_counter()
        if self._last_cached_window and (now - self._last_poll_time < self._cache_ttl_sec):
            return self._last_cached_window

        result = {
            "title": "Desktop / Workspace Command Center",
            "process_name": "J.A.R.V.I.S.",
            "pid": 0,
            "category": "GENERAL",
            "is_dev_environment": False,
            "timestamp_iso": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }

        if platform.system() == "Windows" and ctypes is not None:
            try:
                hwnd = ctypes.windll.user32.GetForegroundWindow()
                if hwnd:
                    length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
                    title = ""
                    if length > 0:
                        buff = ctypes.create_unicode_buffer(length + 1)
                        ctypes.windll.user32.GetWindowTextW(hwnd, buff, length + 1)
                        title = buff.value.strip()

                    pid = ctypes.c_ulong()
                    ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                    proc_name = "Unknown"
                    if psutil and pid.value > 0:
                        try:
                            p = psutil.Process(pid.value)
                            proc_name = p.name()
                        except (psutil.NoSuchProcess, psutil.AccessDenied):
                            pass

                    category = self._classify_process(proc_name, title)
                    is_dev = category in ["IDE", "TERMINAL"]

                    if title or proc_name != "Unknown":
                        result = {
                            "title": title or f"Active ({proc_name})",
                            "process_name": proc_name,
                            "pid": pid.value,
                            "category": category,
                            "is_dev_environment": is_dev,
                            "timestamp_iso": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                        }
            except Exception:
                pass

        self._last_cached_window = result
        self._last_poll_time = now
        return result


window_tracker = WindowTracker()

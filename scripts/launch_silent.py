"""
Project J.A.R.V.I.S. / N.O.L.A.N. — 1-Click Zero-Flicker Desktop Launcher
Boots the FastAPI daemon (:8420) and Next.js HUD (:3000) completely hidden under the veil.
Zero console windows, zero taskbar clutter. The sole visible UI is the Edge Native App window.
"""
import os
import sys
import time
import socket
import subprocess
from pathlib import Path
from typing import Optional

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
LOG_FILE = WORKSPACE_ROOT / "scripts" / "launcher.log"
DAEMON_PID_FILE = WORKSPACE_ROOT / ".jarvis_daemon.pid"
HUD_PID_FILE = WORKSPACE_ROOT / ".hud_frontend.pid"


def log(msg: str):
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{timestamp}] {msg}\n")


def is_port_open(port: int, host: str = "127.0.0.1", timeout: float = 0.3) -> bool:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(timeout)
            return s.connect_ex((host, port)) == 0
    except Exception:
        return False


def get_edge_path() -> Optional[str]:
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    for c in candidates:
        if os.path.isfile(c):
            return c
    return None


def get_tauri_binary_path() -> Optional[str]:
    candidates = [
        WORKSPACE_ROOT / "apps" / "desktop-shell" / "src-tauri" / "target" / "release" / "nolan-desktop-shell.exe",
        WORKSPACE_ROOT / "apps" / "desktop-shell" / "src-tauri" / "target" / "debug" / "nolan-desktop-shell.exe",
        WORKSPACE_ROOT / "target" / "release" / "nolan-desktop-shell.exe",
        WORKSPACE_ROOT / "target" / "debug" / "nolan-desktop-shell.exe",
    ]
    for c in candidates:
        if c.is_file():
            return str(c)
    return None


def main():
    log("=== One-Click Desktop Launch Sequence Initiated ===")

    # 1. Check and start FastAPI Orchestrator Daemon (:8420)
    if not is_port_open(8420):
        log("Starting FastAPI Orchestrator Daemon (:8420)...")
        # Use python.exe or sys.executable
        py_exe = sys.executable.replace("pythonw.exe", "python.exe")
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        daemon_proc = subprocess.Popen(
            [
                py_exe,
                "-m",
                "uvicorn",
                "main:app",
                "--app-dir",
                "services/orchestrator-daemon",
                "--host",
                "127.0.0.1",
                "--port",
                "8420",
            ],
            cwd=str(WORKSPACE_ROOT),
            env=env,
            creationflags=CREATE_NO_WINDOW,
        )
        DAEMON_PID_FILE.write_text(str(daemon_proc.pid), encoding="ascii")
        log(f"Daemon started with PID {daemon_proc.pid}")
    else:
        log("Orchestrator Daemon (:8420) is already running.")

    # 2. Determine target frontend URL (FastAPI embedded static HUD vs Next.js dev server)
    target_url = "http://127.0.0.1:8420"
    if is_port_open(3000):
        target_url = "http://localhost:3000"
        log("Using active Next.js dev server at http://localhost:3000")
    else:
        out_html = WORKSPACE_ROOT / "apps" / "hud-frontend" / "out" / "index.html"
        if out_html.exists():
            target_url = "http://127.0.0.1:8420"
            log(f"Using high-performance production static HUD served by daemon at {target_url}")
        else:
            log("No pre-built HUD found. Starting Next.js HUD Frontend (:3000)...")
            hud_dir = WORKSPACE_ROOT / "apps" / "hud-frontend"
            hud_proc = subprocess.Popen(
                ["cmd.exe", "/c", "npm.cmd", "run", "dev"],
                cwd=str(hud_dir),
                creationflags=CREATE_NO_WINDOW,
            )
            HUD_PID_FILE.write_text(str(hud_proc.pid), encoding="ascii")
            log(f"HUD Frontend started with PID {hud_proc.pid}")

            start_wait = time.perf_counter()
            while time.perf_counter() - start_wait < 15.0:
                if is_port_open(3000):
                    target_url = "http://localhost:3000"
                    log("Next.js dev server is ready at http://localhost:3000")
                    break
                time.sleep(0.3)

    # 3. Ensure FastAPI Orchestrator Daemon is responsive
    start_wait = time.perf_counter()
    while time.perf_counter() - start_wait < 10.0:
        if is_port_open(8420):
            elapsed = round(time.perf_counter() - start_wait, 1)
            log(f"Orchestrator daemon (:8420) is responsive after {elapsed}s.")
            break
        time.sleep(0.2)

    # 4. Bring up the frontend veil in native desktop app window
    tauri_bin = get_tauri_binary_path()
    if tauri_bin:
        log(f"Launching Native Windows 11 Shell ({tauri_bin})...")
        subprocess.Popen([tauri_bin], cwd=str(WORKSPACE_ROOT))
    else:
        edge_exe = get_edge_path()
        if edge_exe:
            log(f"Launching Edge Native App Mode Window at {target_url}...")
            subprocess.Popen(
                [
                    edge_exe,
                    f"--app={target_url}",
                    "--window-size=1440,900",
                ]
            )
        else:
            log(f"Opening default browser to {target_url}...")
            import webbrowser
            webbrowser.open(target_url)

    log("=== Launch Sequence Completed. App is active. ===")


if __name__ == "__main__":
    main()

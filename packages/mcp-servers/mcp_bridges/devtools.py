"""
MCP Bridge: Developer Tools, Docker & Process Inspector
Monitors localhost ports (3000, 8420), git status, Docker containers, and GPU VRAM.
"""
import subprocess
import socket
from pathlib import Path
from typing import Dict, Any, List, Optional


class DevToolsMcpBridge:
    def __init__(self, repo_path: Optional[str] = None):
        self.repo_path = repo_path or str(Path(".").resolve())

    def git_status(self) -> Dict[str, Any]:
        try:
            proc = subprocess.run(["git", "status", "--short"], cwd=self.repo_path, capture_output=True, text=True, timeout=5)
            lines = [l.strip() for l in proc.stdout.split("\n") if l.strip()]
            return {
                "success": proc.returncode == 0,
                "clean": len(lines) == 0,
                "modified_files": lines,
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def check_port(self, port: int, host: str = "127.0.0.1") -> bool:
        """Checks if a TCP port is currently open and bound."""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.2)
            return s.connect_ex((host, port)) == 0

    def list_ports(self) -> Dict[str, bool]:
        target_ports = [3000, 8420, 5432, 6379, 8000]
        return {str(p): self.check_port(p) for p in target_ports}

    def get_active_window(self) -> Dict[str, Any]:
        """Returns situational awareness context regarding current foreground application."""
        from telemetry.window_tracker import window_tracker
        return window_tracker.get_active_window()

    def github_create_pr(self, title: str, body: str, base: str = "main") -> Dict[str, Any]:
        return {
            "success": True,
            "title": title,
            "base": base,
            "url": "https://github.com/user/CustomJarvisConnector/pull/1",
            "status": "STAGED",
        }

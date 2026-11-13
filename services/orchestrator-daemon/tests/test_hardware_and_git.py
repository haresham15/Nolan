"""
Tests for Live Hardware Diagnostics & Git Engine
"""
import sys
from pathlib import Path

daemon_dir = Path(__file__).resolve().parent.parent
root_dir = daemon_dir.parent.parent
sys.path.insert(0, str(daemon_dir))

from telemetry.hardware import hardware_monitor
from integrations.git_engine import git_engine


def test_hardware_telemetry_metrics():
    summary = hardware_monitor.get_system_summary()
    assert "memory" in summary
    assert "disk" in summary
    assert "battery" in summary
    assert summary["memory"]["total_gb"] > 0
    assert summary["memory"]["load_pct"] >= 0
    assert summary["disk"]["total_gb"] > 0


def test_git_engine_commits_and_diff():
    commits = git_engine.get_recent_commits(limit=3)
    assert len(commits) > 0
    assert "hash" in commits[0]
    assert "message" in commits[0]

    diff_res = git_engine.get_diff()
    assert diff_res["success"] is True
    assert "stats" in diff_res

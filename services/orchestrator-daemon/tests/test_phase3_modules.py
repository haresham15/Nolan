"""
Phase 3 Tests: Tempo MCP, Creative Media v2, 5 Domain SKILL.md Playbooks, Starter Hooks & Repo Fleet
"""
import asyncio
import json
import sys
from pathlib import Path

daemon_dir = Path(__file__).resolve().parent.parent
root_dir = daemon_dir.parent.parent
sys.path.insert(0, str(daemon_dir))
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))
sys.path.insert(0, str(root_dir / "packages" / "mcp-servers"))

from mcp.client_pool import mcp_pool
from mcp_bridges.creative_media import CreativeMediaMcpBridge
from mcp_bridges.tempo import TempoMcpBridge
from neon.skill_loader import SkillLoader
from workspace.workspace_service import workspace_service


def test_tempo_mcp_lifecycle(tmp_path):
    tempo = TempoMcpBridge(state_file=tmp_path / "tempo.json")
    listed = tempo.list_tasks()
    assert listed["success"] is True
    assert len(listed["tasks"]) >= 2

    created = tempo.upsert_task("Push Tamil Sangam event update", domain="dev", duration_min=30, priority="high")
    assert created["success"] is True
    tid = created["task"]["id"]

    focused = tempo.start_focus_session(tid, duration_min=30, workspace_layout="DEEP_CODE")
    assert focused["success"] is True
    assert focused["focus_session"]["workspace_layout"] == "DEEP_CODE"

    done = tempo.complete_task(tid)
    assert done["success"] is True
    assert done["task"]["status"] == "DONE"


def test_creative_media_v2_tools(tmp_path):
    media = CreativeMediaMcpBridge()

    proxy = media.dispatch_ffmpeg_proxy(source_dir="D:/Footage/a6100", camera_profile="SONY_A6100")
    assert proxy["success"] is True
    assert proxy["proxy_job"]["worker_node"] == "HOMELAB_QWEN"
    assert "prores_ks" in proxy["proxy_job"]["ffmpeg_template"]

    proj = media.scaffold_davinci_project("Syntinuum_S03_Ep01", base_dir=str(tmp_path / "ResolveProj"))
    assert proj["success"] is True
    spec_path = Path(proj["project_root"]) / "resolve_project_spec.json"
    assert spec_path.exists()
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    assert "1.43:1_IMAX" in spec["timelines"]
    assert (Path(proj["project_root"]) / "02_Proxies").is_dir()

    outreach = media.syntinuum_guest_outreach(season=3, topic_focus="Local AI", max_candidates=2)
    assert outreach["success"] is True
    assert outreach["requires_tier2_approval_to_send"] is True
    assert len(outreach["candidates"]) == 2


def test_mcp_pool_exposes_phase3_tools():
    servers = {s["name"]: s for s in mcp_pool.list_servers()}
    assert "mcp-tempo" in servers
    assert "start_focus_session" in servers["mcp-tempo"]["tools"]
    assert "dispatch_ffmpeg_proxy" in servers["mcp-creative-media"]["tools"]
    assert "syntinuum_guest_outreach" in servers["mcp-creative-media"]["tools"]

    res = asyncio.run(mcp_pool.call_tool("mcp-tempo", "list_tasks", {}))
    assert res["success"] is True


def test_phase3_skills_load_cleanly():
    loader = SkillLoader()
    names = {s["name"] for s in loader.list_metadata()}
    expected = {
        "syntinuum-outreach",
        "tamil-sangam-release",
        "davinci-ingest",
        "commute-quiz",
        "portfolio-sentinel",
    }
    assert expected.issubset(names)

    sentinel = loader.load_full_skill("portfolio-sentinel")
    assert sentinel is not None
    assert "Tier-0" in sentinel.instructions_markdown


def test_registered_repo_fleet():
    fleet = workspace_service.get_registered_repo_fleet()
    names = {r["name"] for r in fleet}
    assert {"Apexis", "OSU Tamil Sangam", "Philocracy", "AetherGate"}.issubset(names)

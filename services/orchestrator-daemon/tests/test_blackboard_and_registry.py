"""
Tests for Shared Blackboard Artifact Vault & Dynamic Agent Capability Registry
"""
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

daemon_dir = Path(__file__).resolve().parent.parent
root_dir = daemon_dir.parent.parent
sys.path.insert(0, str(daemon_dir))
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))

from contracts.schemas import AgentCapabilityManifest
from workspace.blackboard import BlackboardVault
from neon.capability_registry import AgentCapabilityRegistry


def test_blackboard_write_and_read_uri(tmp_path):
    vault = BlackboardVault(root_dir=tmp_path)
    res = vault.write_artifact("job_4410", "ast_slice.json", "ast_slice", {"symbols": ["broker"]})
    assert res["uri"] == "workspace://artifacts/job_4410/ast_slice.json"
    loaded = vault.read_artifact(res["uri"])
    assert loaded["data"]["symbols"] == ["broker"]


def test_blackboard_rejects_path_traversal(tmp_path):
    vault = BlackboardVault(root_dir=tmp_path)
    try:
        vault.read_artifact("workspace://artifacts/../../etc/passwd")
        assert False, "Expected ValueError"
    except ValueError:
        assert True


def test_blackboard_rejects_write_traversal_and_bad_schemes(tmp_path):
    vault = BlackboardVault(root_dir=tmp_path)
    with pytest.raises(ValueError):
        vault.write_artifact("../escape", "evil.txt", "text", "boom")
    with pytest.raises(ValueError):
        vault.write_artifact("job_1", "../../evil.txt", "text", "boom")
    with pytest.raises(ValueError):
        vault.write_artifact("job_1", "/abs/path.txt", "text", "boom")
    with pytest.raises(ValueError):
        vault.read_artifact("file:///etc/passwd")
    with pytest.raises(ValueError):
        vault.read_artifact("workspace://artifacts/only_thread")


def test_blackboard_text_diff_binary_and_listing(tmp_path):
    vault = BlackboardVault(root_dir=tmp_path)

    diff_text = "--- a/app.py\n+++ b/app.py\n@@ -1 +1 @@\n-old\n+new\n"
    diff_res = vault.write_artifact(
        "job_4420",
        "fix.diff",
        "diff",
        diff_text,
        metadata={"author": "claude-code"},
    )
    loaded_diff = vault.read_artifact(diff_res["uri"])
    assert loaded_diff["data"] == diff_text
    assert loaded_diff["artifact_type"] == "diff"
    assert loaded_diff["metadata"]["author"] == "claude-code"

    proxy_res = vault.write_artifact(
        "job_4420",
        "proxy_ref.json",
        "video_proxy",
        {"binary_path": "temp_renders/proxy_1080p.mp4", "duration_sec": 12.4},
    )
    loaded_proxy = vault.read_artifact(proxy_res["uri"])
    assert loaded_proxy["data"]["binary_path"] == "temp_renders/proxy_1080p.mp4"

    raw_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
    png_res = vault.write_artifact("job_4420", "screen.png", "screenshot", raw_png)
    loaded_png = vault.read_artifact(png_res["uri"])
    assert loaded_png["data"] == raw_png
    assert Path(loaded_png["file_path"]).is_relative_to((tmp_path / "artifacts" / "job_4420").resolve())

    listed = vault.list_thread_artifacts("job_4420")
    uris = [item["uri"] for item in listed]
    assert uris == [
        "workspace://artifacts/job_4420/fix.diff",
        "workspace://artifacts/job_4420/proxy_ref.json",
        "workspace://artifacts/job_4420/screen.png",
    ]


def test_capability_registry_discovers_by_skill():
    reg = AgentCapabilityRegistry()
    matches = reg.discover("ast_coding")
    assert matches[0].agent_id in {"homelab-qwen-35b", "claude-code", "agy"}
    browser_matches = reg.discover("dom_extraction")
    assert browser_matches[0].agent_id == "dia-browser"


def test_capability_registry_preseeded_sorting_and_cost_filter():
    reg = AgentCapabilityRegistry()
    all_caps = reg.list_all()
    ids = {c["agent_id"] for c in all_caps}
    assert {
        "gemini-live",
        "homelab-qwen-35b",
        "claude-code",
        "agy",
        "dia-browser",
        "computer-use",
    }.issubset(ids)

    # Register custom agents to verify strict (online desc, cost_tier_rank asc, avg_latency_ms asc)
    reg.register(
        AgentCapabilityManifest(
            agent_id="custom-offline-local",
            display_name="Offline Local",
            skills=["custom_skill"],
            cost_tier="LOCAL_FREE",
            avg_latency_ms=5.0,
            online_status=False,
        )
    )
    reg.register(
        AgentCapabilityManifest(
            agent_id="custom-online-high",
            display_name="Online High",
            skills=["custom_skill"],
            cost_tier="HIGH",
            avg_latency_ms=20.0,
            online_status=True,
        )
    )
    reg.register(
        AgentCapabilityManifest(
            agent_id="custom-online-low-slow",
            display_name="Online Low Slow",
            skills=["custom_skill"],
            cost_tier="LOW",
            avg_latency_ms=200.0,
            online_status=True,
        )
    )
    reg.register(
        AgentCapabilityManifest(
            agent_id="custom-online-low-fast",
            display_name="Online Low Fast",
            skills=["custom_skill"],
            cost_tier="LOW",
            avg_latency_ms=50.0,
            online_status=True,
        )
    )

    ordered = reg.discover("custom_skill")
    assert [m.agent_id for m in ordered] == [
        "custom-online-low-fast",
        "custom-online-low-slow",
        "custom-online-high",
        "custom-offline-local",
    ]

    low_only = reg.discover("custom_skill", max_cost_tier="LOW")
    assert [m.agent_id for m in low_only] == [
        "custom-online-low-fast",
        "custom-online-low-slow",
        "custom-offline-local",
    ]

    # Heartbeat updates online status and latency
    reg.heartbeat("custom-offline-local", latency_ms=12.5, online=True)
    reordered = reg.discover("custom_skill")
    assert reordered[0].agent_id == "custom-offline-local"
    assert reordered[0].avg_latency_ms == 12.5


def test_capability_registry_syncs_homelab_watchdog(monkeypatch):
    from adapters.homelab_watchdog import HomeLabStatusSnapshot, homelab_watchdog

    fake_snap = HomeLabStatusSnapshot(
        online=True,
        endpoint="http://100.64.0.10:8080",
        aethergate_endpoint="http://100.64.0.10:8081",
        active_model="qwen-35b-local",
        latency_ms=24.5,
        ram_used_pct=42.0,
        vram_used_pct=55.0,
        queue_depth=0,
        circuit_open=False,
        circuit_reason=None,
    )
    monkeypatch.setattr(homelab_watchdog, "get_snapshot", lambda: fake_snap)

    reg = AgentCapabilityRegistry()
    matches = reg.discover("ast_coding")
    assert matches[0].agent_id == "homelab-qwen-35b"
    assert matches[0].online_status is True
    assert matches[0].avg_latency_ms == 24.5


def test_blackboard_and_capability_http_endpoints(tmp_path, monkeypatch):
    import main as daemon_main

    temp_vault = BlackboardVault(root_dir=tmp_path)
    monkeypatch.setattr(daemon_main, "blackboard_vault", temp_vault)

    temp_reg = AgentCapabilityRegistry()
    monkeypatch.setattr(daemon_main, "capability_registry", temp_reg)

    with TestClient(daemon_main.app) as client:
        post_res = client.post(
            "/api/v1/artifacts/blackboard",
            json={
                "thread_id": "thread_http_1",
                "name": "plan.json",
                "artifact_type": "plan",
                "content": {"steps": ["slice", "patch"]},
                "metadata": {"agent": "agy"},
            },
        )
        assert post_res.status_code == 200
        body = post_res.json()
        assert body["success"] is True
        assert body["uri"] == "workspace://artifacts/thread_http_1/plan.json"

        list_res = client.get("/api/v1/artifacts/blackboard/thread_http_1")
        assert list_res.status_code == 200
        list_body = list_res.json()
        assert list_body["success"] is True
        assert len(list_body["artifacts"]) == 1
        assert list_body["artifacts"][0]["uri"] == "workspace://artifacts/thread_http_1/plan.json"

        bad_res = client.post(
            "/api/v1/artifacts/blackboard",
            json={
                "thread_id": "../bad",
                "name": "evil.txt",
                "artifact_type": "text",
                "content": "nope",
            },
        )
        assert bad_res.status_code == 400

        caps_res = client.get("/api/v1/agents/capabilities")
        assert caps_res.status_code == 200
        caps_body = caps_res.json()
        assert caps_body["success"] is True
        assert len(caps_body["capabilities"]) >= 6
        assert all("online" in c and "online_status" in c for c in caps_body["capabilities"])

        hb_res = client.post(
            "/api/v1/agents/capabilities/heartbeat",
            json={"agent_id": "agy", "latency_ms": 111.0, "online": True},
        )
        assert hb_res.status_code == 200
        hb_body = hb_res.json()
        assert hb_body["success"] is True
        assert hb_body["capability"]["avg_latency_ms"] == 111.0
        assert hb_body["capability"]["online"] is True

        # Filter by max_cost_tier without skill query parameter
        local_only_res = client.get("/api/v1/agents/capabilities", params={"max_cost_tier": "LOCAL_FREE"})
        assert local_only_res.status_code == 200
        local_caps = local_only_res.json()["capabilities"]
        assert len(local_caps) >= 2
        assert all(c["cost_tier"] == "LOCAL_FREE" for c in local_caps)
        assert {c["agent_id"] for c in local_caps}.issuperset({"dia-browser", "computer-use"})

        low_or_less_res = client.get("/api/v1/agents/capabilities", params={"max_cost_tier": "LOW"})
        assert low_or_less_res.status_code == 200
        low_caps = low_or_less_res.json()["capabilities"]
        assert all(c["cost_tier"] in {"LOCAL_FREE", "LOW"} for c in low_caps)
        assert "gemini-live" in {c["agent_id"] for c in low_caps}
        assert "claude-code" not in {c["agent_id"] for c in low_caps}


def test_blackboard_cold_read_beyond_100_artifacts(tmp_path):
    writer_vault = BlackboardVault(root_dir=tmp_path)
    for i in range(105):
        writer_vault.write_artifact(
            "thread_many",
            f"item_{i:03d}.txt",
            "diff",
            f"diff payload {i}",
            metadata={"index": i},
        )

    cold_vault = BlackboardVault(root_dir=tmp_path)
    assert cold_vault._index == {}
    loaded = cold_vault.read_artifact("workspace://artifacts/thread_many/item_104.txt")
    assert loaded["artifact_type"] == "diff"
    assert loaded["metadata"]["index"] == 104
    assert loaded["data"] == "diff payload 104"
    assert len(cold_vault.list_thread_artifacts("thread_many")) == 105

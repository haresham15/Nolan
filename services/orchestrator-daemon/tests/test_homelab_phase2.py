"""
Phase 2 Tests: Home Lab Qwen Watchdog, Circuit Breaker, Hydrogen Router v3, Schema Migration & API
"""
import asyncio
import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

daemon_dir = Path(__file__).resolve().parent.parent
root_dir = daemon_dir.parent.parent
sys.path.insert(0, str(daemon_dir))
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))
sys.path.insert(0, str(root_dir / "packages" / "hydrogen-router"))
sys.path.insert(0, str(root_dir / "packages" / "voice-pipeline"))
sys.path.insert(0, str(root_dir / "packages" / "mcp-servers"))

from adapters.homelab_watchdog import HomeLabWatchdog, RoutingPolicy
from contracts.schemas import ModelTarget
from database.db import LocalDatabase
from hydrogen_router import HydrogenRouter
from main import app
from neon.hydrogen_runtime import HydrogenProfile, HydrogenWorker


def test_circuit_breaker_thresholds():
    wd = HomeLabWatchdog()
    assert wd.evaluate_circuit_breaker(True, 45.0, 60.0, 2) == (False, None)
    assert wd.evaluate_circuit_breaker(False, 20.0, 20.0, 0) == (True, "HEALTH_PING_FAILED")
    assert wd.evaluate_circuit_breaker(True, 86.0, 40.0, 1) == (True, "MEMORY_PRESSURE_EXCEEDED_85PCT")
    assert wd.evaluate_circuit_breaker(True, 40.0, 90.0, 1) == (True, "MEMORY_PRESSURE_EXCEEDED_85PCT")
    assert wd.evaluate_circuit_breaker(True, 40.0, 40.0, 5) == (True, "QUEUE_DEPTH_EXCEEDED_4")


def test_routing_policy_domain_decisions():
    wd = HomeLabWatchdog()
    wd._snapshot.online = True
    wd._snapshot.circuit_open = False
    wd._snapshot.circuit_reason = None

    wd.set_routing_policy(RoutingPolicy.LOCAL_FIRST)
    assert wd.should_route_to_homelab("engineering")[0] is True
    assert wd.should_route_to_homelab("intel")[0] is True

    wd.set_routing_policy(RoutingPolicy.HYBRID_BALANCED)
    assert wd.should_route_to_homelab("intel")[0] is True
    assert wd.should_route_to_homelab("engineering") == (False, "HYBRID_FRONTIER_DOMAIN")

    wd.set_routing_policy(RoutingPolicy.CLOUD_ONLY)
    assert wd.should_route_to_homelab("intel") == (False, "POLICY_CLOUD_ONLY")


def test_hydrogen_router_local_first_and_fallback():
    r = HydrogenRouter()
    r.set_homelab_state(True, "LOCAL_FIRST")
    res_local = r.triage_intent("Summarize my Canvas syllabus and reading rubric")
    assert res_local["worker_node"] == "HOMELAB_QWEN"
    assert ModelTarget.HOMELAB_QWEN in res_local["recommended_models"]

    r.set_homelab_state(False, "LOCAL_FIRST")
    res_cloud = r.triage_intent("Summarize my Canvas syllabus and reading rubric")
    assert res_cloud["worker_node"] == "CLOUD"
    assert ModelTarget.HOMELAB_QWEN not in res_cloud["recommended_models"]


def test_database_worker_node_and_offload_metrics(tmp_path):
    test_db = LocalDatabase(str(tmp_path / "phase2_test.db"))
    test_db.record_token_usage(
        source="NEON:step_intel",
        model_target="HOMELAB_QWEN",
        tokens_in=400,
        tokens_out=400,
        worker_node="HOMELAB_QWEN",
        cost_usd_saved=0.0024,
    )
    test_db.record_token_usage(
        source="NEON:step_dev",
        model_target="CLAUDE",
        tokens_in=100,
        tokens_out=100,
        worker_node="CLOUD",
        cost_usd_saved=0.0,
    )
    summary = test_db.get_token_budget_summary()
    assert summary["homelab_tokens_used"] == 800
    assert summary["local_offload_ratio_pct"] == 80.0
    assert summary["cost_usd_saved_today"] == 0.0024


def test_homelab_endpoints_and_routing_toggle():
    with TestClient(app) as client:
        st = client.get("/api/v1/homelab/status")
        assert st.status_code == 200
        assert "homelab" in st.json()

        bad = client.post("/api/v1/homelab/routing", json={"policy": "INVALID_MODE"})
        assert bad.status_code == 400

        ok = client.post("/api/v1/homelab/routing", json={"policy": "HYBRID_BALANCED"})
        assert ok.status_code == 200
        assert ok.json()["homelab"]["routing_policy"] == "HYBRID_BALANCED"

        reset = client.post("/api/v1/homelab/routing", json={"policy": "LOCAL_FIRST"})
        assert reset.status_code == 200


def test_local_qwen_worker_json_and_fallback():
    async def _run():
        worker = HydrogenWorker(
            task_id="task_qwen_1",
            profile=HydrogenProfile.LOCAL_QWEN,
            goal="Summarize PR #42 changes in JSON",
            planned_calls=[],
        )
        # When Home Lab is offline (default in test env), worker degrades cleanly to CLOUD
        res_fallback = await worker.run()
        assert res_fallback.status == "COMPLETED"
        assert res_fallback.worker_node == "CLOUD"

        # Simulate Home Lab online + valid JSON response from llama-server
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "choices": [{"message": {"content": json.dumps({"summary": "PR #42 adds Phase 2"})}}],
            "usage": {"total_tokens": 500},
        }
        mock_client = MagicMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_resp)

        with patch("neon.hydrogen_runtime.homelab_watchdog.should_route_to_homelab", return_value=(True, None)), \
             patch("neon.hydrogen_runtime.httpx.AsyncClient", return_value=mock_client):
            res_local = await worker.run()
            assert res_local.status == "COMPLETED"
            assert res_local.worker_node == "HOMELAB_QWEN"
            assert res_local.cost_usd_saved > 0

    asyncio.run(_run())

"""
Tests for Hydrogen Delegation Router & Semantic Vector Cache
"""
import sys
from pathlib import Path

# Add contracts and router to sys.path
root_dir = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))
sys.path.insert(0, str(root_dir / "packages" / "hydrogen-router"))

from hydrogen_router import HydrogenRouter, SemanticVectorCache
from contracts.schemas import ModelTarget, PermissionTier, NodeStatus


def test_semantic_cache_hit():
    cache = SemanticVectorCache()
    res = cache.check("lights off")
    assert res is not None
    assert res["intent"] == "iot_toggle"
    assert res["params"]["is_on"] is False


def test_triage_engineering():
    router = HydrogenRouter()
    triage = router.triage_intent("Refactor the Next.js component to use TypeScript and write tests")
    assert triage["domain"] == "engineering"
    assert triage["complexity"] >= 7
    assert ModelTarget.ARGON in triage["recommended_models"]
    assert ModelTarget.CLAUDE in triage["recommended_models"]


def test_triage_academic():
    router = HydrogenRouter()
    triage = router.triage_intent("Analyze the Canvas syllabus rubric and synthesize lecture readings")
    assert triage["domain"] == "academic"
    assert ModelTarget.GEMINI_PRO in triage["recommended_models"]
    assert ModelTarget.CHATGPT in triage["recommended_models"]


def test_engineering_dag_decomposition():
    router = HydrogenRouter()
    dag = router.decompose_into_dag("Build a new telemetry hook for J.A.R.V.I.S.", "test_session_1")
    assert len(dag.nodes) == 4
    node_ids = [n.node_id for n in dag.nodes]
    assert "eng_01_spec" in node_ids
    assert "eng_02_impl" in node_ids
    assert "eng_03_polish" in node_ids
    assert "eng_04_gate" in node_ids
    # Verify gate is Tier 2 Amber
    gate_node = next(n for n in dag.nodes if n.node_id == "eng_04_gate")
    assert gate_node.permission_tier == PermissionTier.TIER_2_AMBER


def test_academic_dag_decomposition():
    router = HydrogenRouter()
    dag = router.decompose_into_dag("Canvas essay assignment on Russian cinema", "test_session_2")
    assert len(dag.nodes) == 3
    node_ids = [n.node_id for n in dag.nodes]
    assert "acad_01_gemini" in node_ids
    assert "acad_02_chatgpt" in node_ids
    assert "acad_03_synthesis" in node_ids

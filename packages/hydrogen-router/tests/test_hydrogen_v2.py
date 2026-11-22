"""
Unit & Property Tests for Hydrogen v2:
- Two-stage Semantic Cache (exact hash + cosine vector gate + temporal/negation guardrails)
- Multi-line TypeScript & Python AST Slicing + Diff Compression
- Cascade routing & Token-Budget degradation
"""
import sys
from pathlib import Path

root_dir = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))
sys.path.insert(0, str(root_dir / "packages" / "hydrogen-router"))

from hydrogen_router import HydrogenRouter, SemanticVectorCache, ast_slicer
from contracts.schemas import ModelTarget


def test_semantic_cache_exact_and_fuzzy_with_guardrails():
    cache = SemanticVectorCache(similarity_threshold=0.80)
    cache.store("explain how tcp three way handshake works", {"intent": "qa", "answer": "SYN, SYN-ACK, ACK"})

    # Exact hit
    exact = cache.check("explain how tcp three way handshake works")
    assert exact is not None and exact["answer"] == "SYN, SYN-ACK, ACK"

    # Fuzzy hit on close phrasing
    fuzzy = cache.check("explain how tcp three way handshake works please")
    assert fuzzy is not None and fuzzy["answer"] == "SYN, SYN-ACK, ACK"

    # Guardrail: temporal deictic MUST NOT fuzzy-hit
    temporal = cache.check("explain how tcp three way handshake works today")
    assert temporal is None

    # Guardrail: negation flip MUST NOT fuzzy-hit
    negated = cache.check("do not explain how tcp three way handshake works")
    assert negated is None


def test_typescript_multiline_interface_slicing_and_diff_compression():
    ts_code = """
import React from "react";

export interface HookConfig {
  id: string;
  cooldownSec: number;
  onlyWhenAway: boolean;
}

export function renderHeavyComponent() {
  const a = 1;
  const b = 2;
  const c = a + b;
  console.log(c);
  return c;
}
"""
    sliced = ast_slicer.slice_typescript(ts_code)
    assert sliced["success"] is True
    assert "cooldownSec: number;" in sliced["compressed_code"]
    assert "onlyWhenAway: boolean;" in sliced["compressed_code"]
    assert "console.log(c);" not in sliced["compressed_code"]
    assert sliced["compression_ratio_pct"] > 0

    diff = "diff --git a/app.py b/app.py\n--- a/app.py\n+++ b/app.py\n@@ -1,5 +1,5 @@\n unchanged context\n-old_line()\n+new_line()\n"
    comp = ast_slicer.compress_diff(diff)
    assert "+new_line()" in comp
    assert "-old_line()" in comp
    assert "unchanged context" not in comp


def test_cascade_micro_edit_and_budget_degradation():
    router = HydrogenRouter()

    # Small styling fix routes directly to cheap Tier-1 AGY_FLASH (1 node instead of 4)
    micro_dag = router.decompose_into_dag("fix tailwind padding typo in css button", "s-micro")
    assert len(micro_dag.nodes) == 1
    assert micro_dag.nodes[0].model_target == ModelTarget.AGY_FLASH

    # Budget-degraded engineering request downgrades from 4-node Argon/Claude pipeline to 1-node Flash
    degraded_dag = router.decompose_into_dag(
        "Refactor the Next.js component to use TypeScript and write tests",
        "s-budget",
        budget_degraded=True,
    )
    assert len(degraded_dag.nodes) == 1
    assert degraded_dag.nodes[0].model_target == ModelTarget.AGY_FLASH

"""
Phase 4 Tests: Semantic Vector Memory Recall (>=90% recall@5, <80ms on 500+ entries),
1 fps Differential Screen Stream Privacy Toggle, and Voice HITL Tier-2 PIN / Tier-3 Block
"""
import sys
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

daemon_dir = Path(__file__).resolve().parent.parent
root_dir = daemon_dir.parent.parent
sys.path.insert(0, str(daemon_dir))
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))
sys.path.insert(0, str(root_dir / "packages" / "hydrogen-router"))
sys.path.insert(0, str(root_dir / "packages" / "voice-pipeline"))
sys.path.insert(0, str(root_dir / "packages" / "mcp-servers"))

from contracts.schemas import PermissionResolution, PermissionResolveRequest, PermissionTier
from database.db import LocalDatabase
from database.vector_memory import embed_text, rank_semantic_memories
from integrations.screen_capture import ScreenCaptureBridge
from main import app
from security.permission_engine import PermissionEngine


def test_semantic_memory_recall_and_latency_over_500_entries(tmp_path):
    """Verify recall@5 >= 90% and <80ms ranking latency across 500+ episodic memories."""
    test_db = LocalDatabase(str(tmp_path / "phase4_vec.db"))

    # Seed 500 distractor entries quickly in a single transaction
    with test_db._get_connection() as conn:
        for i in range(500):
            fact = f"Routine workstation telemetry snapshot index {i} on local node delta-{i % 17}."
            conn.execute(
                "INSERT INTO episodic_memories (id, namespace, fact_text, embedding_json, confidence_score) VALUES (?, ?, ?, ?, ?)",
                (f"dist-{i}", "SYSTEM", fact, "[]", 0.8),
            )
        conn.commit()

    targets = [
        ("MEDIA", "Smoky Mountains Sony a6100 footage uses Phantom Neutral LUT in DaVinci Resolve", "What LUT did I use on the Smoky Mountains footage?"),
        ("SCHOOL", "CSE 3461 TCP socket lab requires IEEE citation format and Wireshark traces", "What citation format does CSE 3461 require?"),
        ("CODING", "AetherGate semantic cache runs on Go with Redis HNSW vector index", "How does AetherGate cache queries?"),
        ("OPS", "OSU Tamil Sangam links page lives in the website release checklist", "Where is the OSU Tamil Sangam links checklist?"),
        ("FINANCE", "Robinhood portfolio sentinel runs read-only drift checks every Tuesday", "When does portfolio sentinel check drift?"),
        ("PERSONAL", "Syntinuum Season 3 podcast focuses on AI systems and cinematography guests", "What is Syntinuum Season 3 about?"),
        ("CODING", "Philocracy storefront uses Stripe and Shippo for order fulfillment tracking", "Which payment and shipping APIs does Philocracy use?"),
        ("SCHOOL", "NYC summer 2027 NYL TDAV housing prep watcher monitors Manhattan listings", "How do I track NYC NYL housing?"),
        ("SMART_HOME", "Cinema bias lighting sets desk lightbar to 6500K at 18 percent brightness", "What Kelvin is Cinema bias lighting?"),
        ("CODING", "Apexis repository uses isolated git worktrees for Claude Code refactors", "How does Apexis handle Claude refactors?"),
    ]

    target_ids = {}
    for ns, fact, query in targets:
        mid = test_db.add_episodic_memory(ns, fact, confidence=1.0)
        target_ids[query] = mid

    # Pre-populate embeddings once (mirrors steady-state indexed store)
    rows = []
    with test_db._get_connection() as conn:
        for r in conn.execute("SELECT id, namespace, fact_text, confidence_score, updated_at FROM episodic_memories").fetchall():
            rows.append({
                "id": r["id"],
                "namespace": r["namespace"],
                "fact_text": r["fact_text"],
                "confidence_score": r["confidence_score"],
                "updated_at": r["updated_at"],
                "embedding": embed_text(r["fact_text"]),
            })

    hits = 0
    max_latency = 0.0
    for _, _, query in targets:
        res = rank_semantic_memories(query=query, rows=rows, top_k=5)
        max_latency = max(max_latency, res["latency_ms"])
        returned_ids = {item["id"] for item in res["results"]}
        if target_ids[query] in returned_ids:
            hits += 1

    recall_at_5 = hits / len(targets)
    assert recall_at_5 >= 0.90
    assert max_latency < 80.0


def test_differential_screen_stream_privacy_and_dedup(tmp_path):
    cap = ScreenCaptureBridge(output_dir=tmp_path, min_interval_sec=0.0)
    # Disabled by default -> must refuse
    blocked = cap.capture_differential_frame()
    assert blocked["success"] is False
    assert blocked["privacy_blocked"] is True

    cap.set_ambient_stream_enabled(True)
    with patch.object(
        cap,
        "capture_active_window",
        return_value={"success": True, "window_title": "Editor", "image_b64": "FRAME_A"},
    ):
        first = cap.capture_differential_frame()
        assert first["success"] is True
        assert first["changed"] is True

        second = cap.capture_differential_frame()
        assert second["success"] is True
        assert second["changed"] is False
        assert second["skipped"] is True

    with patch.object(
        cap,
        "capture_active_window",
        return_value={"success": True, "window_title": "Editor", "image_b64": "FRAME_B"},
    ):
        third = cap.capture_differential_frame()
        assert third["changed"] is True


def test_voice_hitl_security_regression_tier3_blocked_and_away_tier2_pin():
    engine = PermissionEngine()

    # 1. Tier-3 MUST NEVER be approved via voice, even with master passkey
    t3_gate = engine.create_gate(
        dag_id="dag-sec-1",
        tier=PermissionTier.TIER_3_CRITICAL,
        mcp_server="mcp-devtools",
        tool_name="delete_database",
        payload={"target": "prod"},
    )
    for voice_channel in ("VOICE", "VOICE_CALL", "VOICE_LIVE"):
        res = engine.resolve_gate(
            PermissionResolveRequest(
                gate_id=t3_gate.gate_id,
                resolution=PermissionResolution.APPROVED,
                resolved_by=voice_channel,
                passkey="JARVIS_SECURE_2026",
            )
        )
        assert res["success"] is False
        assert res.get("voice_blocked") is True
        assert t3_gate.gate_id in engine.pending_gates

    # 2. Tier-2 triggered while AWAY requires rotating 4-digit PIN for voice approval
    t2_gate = engine.create_gate(
        dag_id="dag-sec-2",
        tier=PermissionTier.TIER_2_AMBER,
        mcp_server="mcp-workspace",
        tool_name="send_email",
        payload={"to": "guest@example.com"},
        triggered_while_away=True,
    )
    pin_info = engine.rotate_away_pin(ttl_sec=120)

    bad_voice = engine.resolve_gate(
        PermissionResolveRequest(
            gate_id=t2_gate.gate_id,
            resolution=PermissionResolution.APPROVED,
            resolved_by="VOICE_LIVE",
            passkey="0000" if pin_info["pin"] != "0000" else "9999",
        ),
        is_away=True,
    )
    assert bad_voice["success"] is False
    assert bad_voice.get("requires_pin") is True
    assert t2_gate.gate_id in engine.pending_gates

    good_voice = engine.resolve_gate(
        PermissionResolveRequest(
            gate_id=t2_gate.gate_id,
            resolution=PermissionResolution.APPROVED,
            resolved_by="VOICE_LIVE",
            passkey=pin_info["pin"],
        ),
        is_away=True,
    )
    assert good_voice["success"] is True
    assert t2_gate.gate_id not in engine.pending_gates


def test_phase4_api_endpoints():
    with TestClient(app) as client:
        pin_res = client.get("/api/v1/permissions/pin")
        assert pin_res.status_code == 200
        assert len(pin_res.json()["pin"]) == 4

        toggle_on = client.post("/api/v1/context/screen/stream/toggle", json={"enabled": True})
        assert toggle_on.status_code == 200
        assert toggle_on.json()["enabled"] is True

        toggle_off = client.post("/api/v1/context/screen/stream/toggle", json={"enabled": False})
        assert toggle_off.status_code == 200
        assert toggle_off.json()["enabled"] is False

        mem_search = client.get("/api/v1/memories/search", params={"q": "Next.js Zustand", "top_k": 3})
        assert mem_search.status_code == 200
        assert "results" in mem_search.json()
        assert mem_search.json()["latency_ms"] < 80.0

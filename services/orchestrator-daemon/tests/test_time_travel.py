"""
Tests for Agentic Time-Travel, Git Snapshot/Worktree Helpers & Thread Revert API
"""
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

daemon_dir = Path(__file__).resolve().parent.parent
root_dir = daemon_dir.parent.parent
sys.path.insert(0, str(daemon_dir))
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))

from database.db import LocalDatabase
from integrations.git_engine import GitEngine
from security.permission_engine import PermissionEngine
from security.time_travel import ThreadTimeTravelManager


def test_thread_snapshot_and_revert_restores_files(tmp_path):
    f1 = tmp_path / "app.py"
    f1.write_text("v1", encoding="utf-8")
    f_new = tmp_path / "created_by_agent.py"

    test_db = LocalDatabase(str(tmp_path / "tt_basic.db"))
    mgr = ThreadTimeTravelManager(database=test_db, perms=PermissionEngine())
    snap_id = mgr.capture_file_snapshots(
        "thread_99",
        [str(f1), str(f_new)],
        ui_actions=[{"action": "scroll", "delta": -100}],
    )
    assert snap_id

    f1.write_text("v2_broken", encoding="utf-8")
    f_new.write_text("temp", encoding="utf-8")

    res = mgr.revert_thread("thread_99")
    assert res["success"] is True
    assert f1.read_text(encoding="utf-8") == "v1"
    assert not f_new.exists()
    assert str(f1) in res["reverted_files"]
    assert str(f_new) in res["reverted_files"]


def test_reverse_chronological_multi_snapshot_revert(tmp_path):
    f_a = tmp_path / "a.py"
    f_b = tmp_path / "b.py"
    f_c = tmp_path / "c.py"
    f_a.write_text("v1", encoding="utf-8")

    test_db = LocalDatabase(str(tmp_path / "tt_multi.db"))
    mgr = ThreadTimeTravelManager(database=test_db, perms=PermissionEngine())

    # Step 1: a.py existed as v1, b.py did not exist
    s1 = mgr.capture_file_snapshots("thread_multi", [str(f_a), str(f_b)])
    f_a.write_text("v2", encoding="utf-8")
    f_b.write_text("b1", encoding="utf-8")

    # Step 2: a.py was v2, b.py was b1, c.py did not exist
    s2 = mgr.capture_file_snapshots("thread_multi", [str(f_a), str(f_b), str(f_c)])
    assert s1 != s2
    f_a.write_text("v3", encoding="utf-8")
    f_b.write_text("b2", encoding="utf-8")
    f_c.write_text("c1", encoding="utf-8")

    res = mgr.revert_thread("thread_multi")
    assert res["success"] is True
    assert f_a.read_text(encoding="utf-8") == "v1"
    assert not f_b.exists()
    assert not f_c.exists()
    assert res["reverted_snapshot_ids"] == [s2, s1]


def test_binary_safe_snapshot_and_restore(tmp_path):
    bin_file = tmp_path / "frame.bin"
    original_bytes = b"\x89PNG\r\n\x1a\n\x00\xff\xfe\xfd\x80\x01\x02"
    bin_file.write_bytes(original_bytes)

    test_db = LocalDatabase(str(tmp_path / "tt_bin.db"))
    mgr = ThreadTimeTravelManager(database=test_db, perms=PermissionEngine())
    mgr.capture_file_snapshots("thread_bin", [str(bin_file)])

    bin_file.write_bytes(b"corrupted-utf8-text")
    res = mgr.revert_thread("thread_bin")
    assert res["success"] is True
    assert bin_file.read_bytes() == original_bytes


def test_ui_actions_and_permission_undo_stack_entry(tmp_path):
    target = tmp_path / "notes.txt"
    target.write_text("before", encoding="utf-8")

    perms = PermissionEngine()
    mgr = ThreadTimeTravelManager(database=None, perms=perms)
    ui_actions = [
        {"action": "click", "target": "EditorTab"},
        {"action": "type_draft", "text": "draft"},
    ]
    mgr.capture_file_snapshots("thread_ui", [str(target)], ui_actions=ui_actions)
    target.write_text("after", encoding="utf-8")

    broadcast_events = []
    mgr.bind_broadcast(lambda evt, payload: broadcast_events.append((evt, payload)))

    res = mgr.revert_thread("thread_ui")
    assert res["success"] is True
    assert target.read_text(encoding="utf-8") == "before"
    assert len(res["reverted_ui_actions"]) == 2
    assert len(perms.undo_stack) == 1
    entry = perms.undo_stack[-1]
    assert entry["action_id"] == "thread_revert:thread_ui"
    assert entry["revert_payload"]["thread_id"] == "thread_ui"
    assert str(target) in entry["revert_payload"]["reverted_files"]
    assert len(broadcast_events) == 1
    assert broadcast_events[0][0] == "thread.reverted"
    assert broadcast_events[0][1]["thread_id"] == "thread_ui"


def test_already_reverted_and_missing_thread_handling(tmp_path):
    f1 = tmp_path / "file.txt"
    f1.write_text("init", encoding="utf-8")

    test_db = LocalDatabase(str(tmp_path / "tt_once.db"))
    mgr = ThreadTimeTravelManager(database=test_db, perms=PermissionEngine())

    missing_res = mgr.revert_thread("thread_does_not_exist")
    assert missing_res["success"] is False
    assert "error" in missing_res

    mgr.capture_file_snapshots("thread_once", [str(f1)])
    f1.write_text("edited", encoding="utf-8")

    first = mgr.revert_thread("thread_once")
    assert first["success"] is True
    assert f1.read_text(encoding="utf-8") == "init"

    second = mgr.revert_thread("thread_once")
    assert second["success"] is False
    assert "error" in second


def test_git_engine_snapshot_ref_and_temp_worktree(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()

    def _git(*args):
        return subprocess.run(
            ["git", *args],
            cwd=str(repo),
            capture_output=True,
            text=True,
            check=True,
        )

    _git("init")
    _git("config", "user.email", "test@nolan.local")
    _git("config", "user.name", "Nolan Test")

    tracked = repo / "main.py"
    tracked.write_text("base\n", encoding="utf-8")
    _git("add", "main.py")
    _git("commit", "-m", "initial commit")

    # Dirty working tree before agent thread begins
    tracked.write_text("dirty_pre_thread\n", encoding="utf-8")
    ge = GitEngine(str(repo))

    snap = ge.create_snapshot_ref("pre-thread")
    assert snap["success"] is True
    assert snap["has_changes"] is True
    assert snap["ref"]

    # Agent overwrites file
    tracked.write_text("agent_broke_it\n", encoding="utf-8")
    restored = ge.restore_snapshot_ref(snap["ref"])
    assert restored["success"] is True
    assert tracked.read_text(encoding="utf-8") == "dirty_pre_thread\n"

    # Temporary worktree lifecycle
    wt = ge.create_temp_worktree("HEAD")
    assert wt["success"] is True
    wt_path = Path(wt["worktree_path"])
    assert wt_path.exists()
    assert (wt_path / "main.py").read_text(encoding="utf-8") == "base\n"

    removed = ge.remove_temp_worktree(str(wt_path))
    assert removed["success"] is True
    assert not wt_path.exists()


def test_http_thread_snapshots_and_revert_endpoints(tmp_path, monkeypatch):
    import main as daemon_main

    test_db = LocalDatabase(str(tmp_path / "http_tt.db"))
    test_perms = PermissionEngine()
    test_mgr = ThreadTimeTravelManager(database=test_db, perms=test_perms)

    broadcasts = []

    async def fake_broadcast(event_type: str, payload: dict):
        broadcasts.append((event_type, payload))

    test_mgr.bind_broadcast(fake_broadcast)
    monkeypatch.setattr(daemon_main, "time_travel", test_mgr)

    f1 = tmp_path / "service.py"
    f1.write_text("stable = True\n", encoding="utf-8")
    f_created = tmp_path / "scratch_agent.py"

    with TestClient(daemon_main.app) as client:
        snap_resp = client.post(
            "/api/v1/threads/thread_http_1/snapshots",
            json={
                "paths": [str(f1), str(f_created)],
                "ui_actions": [{"action": "glazewm_switch", "workspace": 2}],
            },
        )
        assert snap_resp.status_code == 200
        snap_body = snap_resp.json()
        assert snap_body["success"] is True
        assert snap_body["snapshot_id"]

        list_resp = client.get("/api/v1/threads/thread_http_1/snapshots")
        assert list_resp.status_code == 200
        list_body = list_resp.json()
        assert list_body["success"] is True
        assert list_body["total_count"] == 1
        assert list_body["snapshots"][0]["reverted"] is False

        f1.write_text("stable = False\n", encoding="utf-8")
        f_created.write_text("extra\n", encoding="utf-8")

        rev_resp = client.post("/api/v1/threads/thread_http_1/revert", json={})
        assert rev_resp.status_code == 200
        rev_body = rev_resp.json()
        assert rev_body["success"] is True
        assert str(f1) in rev_body["reverted_files"]
        assert str(f_created) in rev_body["reverted_files"]
        assert len(rev_body["reverted_ui_actions"]) == 1

        assert f1.read_text(encoding="utf-8") == "stable = True\n"
        assert not f_created.exists()

        # Verify WS broadcast
        reverted_events = [b for b in broadcasts if b[0] == "thread.reverted"]
        assert len(reverted_events) == 1
        assert reverted_events[0][1]["thread_id"] == "thread_http_1"
        assert str(f1) in reverted_events[0][1]["reverted_files"]

        # Verify snapshot marked reverted
        list_after = client.get("/api/v1/threads/thread_http_1/snapshots").json()
        assert list_after["snapshots"][0]["reverted"] is True

        # Second revert returns success=False
        rev_again = client.post("/api/v1/threads/thread_http_1/revert")
        assert rev_again.status_code == 200
        assert rev_again.json()["success"] is False

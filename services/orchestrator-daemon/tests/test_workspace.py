"""
Tests for Workspace & Organization Service and Endpoints
"""
import sys
from pathlib import Path

daemon_dir = Path(__file__).resolve().parent.parent
root_dir = daemon_dir.parent.parent
sys.path.insert(0, str(daemon_dir))
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))
sys.path.insert(0, str(root_dir / "packages" / "hydrogen-router"))
sys.path.insert(0, str(root_dir / "packages" / "voice-pipeline"))

import pytest
from fastapi.testclient import TestClient
from main import app
from workspace.workspace_service import workspace_service

client = TestClient(app)


def test_workspace_file_tree():
    tree_data = workspace_service.get_file_tree(max_depth=3)
    assert "tree" in tree_data
    assert "root_name" in tree_data
    tree = tree_data["tree"]
    assert tree["type"] == "directory"
    child_names = [c["name"] for c in tree["children"]]
    assert "apps" in child_names
    assert "packages" in child_names
    assert "docs" in child_names
    # Verify ignored directories are excluded
    assert ".git" not in child_names
    assert "node_modules" not in child_names


def test_workspace_read_file():
    file_info = workspace_service.read_file_content("docs/PRD.md")
    assert file_info["name"] == "PRD.md"
    assert file_info["language"] == "markdown"
    assert file_info["lines"] > 50
    assert "Project J.A.R.V.I.S." in file_info["content"]


def test_workspace_path_traversal_prevention():
    with pytest.raises(PermissionError):
        workspace_service.read_file_content("../../Windows/System32/drivers/etc/hosts")


def test_workspace_artifacts_list():
    artifacts = workspace_service.list_artifacts()
    assert len(artifacts) >= 5
    ids = [a["id"] for a in artifacts]
    assert "art-prd" in ids
    assert "art-tokens" in ids
    assert "art-lab3" in ids
    assert "art-siri" in ids


def test_workspace_academic_courses():
    courses = workspace_service.get_academic_courses()
    assert len(courses) >= 3
    codes = [c["code"] for c in courses]
    assert "CSE 3461" in codes
    assert "CSE 3901" in codes
    assert "HIST 3270" in codes


def test_workspace_smart_home_zones():
    zones = workspace_service.get_smart_home_zones()
    assert len(zones) >= 3
    names = [z["name"] for z in zones]
    assert any("Workstation" in n for n in names)
    assert any("Cinema" in n for n in names)


def test_api_workspace_tree_endpoint():
    res = client.get("/api/v1/workspace/tree")
    assert res.status_code == 200
    data = res.json()
    assert "tree" in data


def test_api_workspace_file_endpoint():
    res = client.get("/api/v1/workspace/file?path=design/tokens.json")
    assert res.status_code == 200
    data = res.json()
    assert data["name"] == "tokens.json"
    assert data["language"] == "json"
    assert "oklch" in data["content"]


def test_api_workspace_file_not_found():
    res = client.get("/api/v1/workspace/file?path=nonexistent_file.xyz")
    assert res.status_code == 404


def test_api_workspace_artifacts_endpoint():
    res = client.get("/api/v1/workspace/artifacts")
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert len(data["artifacts"]) >= 5


def test_api_workspace_task_history_endpoint():
    res = client.get("/api/v1/workspace/tasks/history")
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["total_count"] >= 3
    assert len(data["history"]) >= 3


def test_api_workspace_academic_endpoint():
    res = client.get("/api/v1/workspace/academic")
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert len(data["courses"]) >= 3


def test_api_workspace_zones_endpoint():
    res = client.get("/api/v1/workspace/zones")
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert len(data["zones"]) >= 3

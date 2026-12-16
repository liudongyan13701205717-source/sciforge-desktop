"""project_store CRUD 测试（纯 Python，无 Qt）。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from sessions import project_store  # noqa: E402


@pytest.fixture()
def tmp_projects(monkeypatch, tmp_path):
    d = tmp_path / "projects"
    d.mkdir()
    monkeypatch.setattr(project_store, "_projects_dir", lambda: d)
    return d


def test_create_and_list(tmp_projects):
    pid = project_store.create_project("剪枝综述", topic="pruning")
    projects = project_store.list_projects()
    assert len(projects) == 1
    assert projects[0]["name"] == "剪枝综述"
    assert projects[0]["topic"] == "pruning"
    assert projects[0]["status"] == "planning"
    assert projects[0]["project_id"] == pid


def test_create_empty_name_defaults(tmp_projects):
    pid = project_store.create_project("   ")
    assert project_store.get_project(pid)["name"] == "未命名课题"


def test_get_unknown_returns_none(tmp_projects):
    assert project_store.get_project("deadbeef" * 4) is None
    assert project_store.get_project("../escape") is None  # 非法字符不抛、返回 None


def test_update_fields_and_status_validation(tmp_projects):
    pid = project_store.create_project("课题A")
    project_store.update_project(pid, name="课题A改", status="active")
    doc = project_store.get_project(pid)
    assert doc["name"] == "课题A改"
    assert doc["status"] == "active"
    with pytest.raises(ValueError):
        project_store.update_project(pid, status="bogus")


def test_bind_session_dedup(tmp_projects):
    pid = project_store.create_project("课题B")
    project_store.bind_session(pid, "sess1")
    project_store.bind_session(pid, "sess1")
    project_store.bind_session(pid, "sess2")
    doc = project_store.get_project(pid)
    assert doc["data"]["session_ids"] == ["sess1", "sess2"]


def test_save_roundtrip_and_delete(tmp_projects):
    pid = project_store.create_project("课题C")
    project_store.save_project(pid, {"session_ids": ["s1"], "note": "x"})
    doc = project_store.get_project(pid)
    assert doc["data"] == {"session_ids": ["s1"], "note": "x"}
    assert project_store.delete_project(pid) is True
    assert project_store.get_project(pid) is None
    with pytest.raises(FileNotFoundError):
        project_store.save_project(pid, {})


def test_save_missing_raises(tmp_projects):
    with pytest.raises(FileNotFoundError):
        project_store.save_project("a" * 32, {})

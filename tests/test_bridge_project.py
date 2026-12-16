"""桥的课题工作区测试（T16 Task 3）：CRUD 槽 + 绑定会话 + 时间线。"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from gui import bridge  # noqa: E402
from sessions import project_store, session_store  # noqa: E402

pytest.importorskip("PySide6.QtCore")

from PySide6.QtCore import QCoreApplication  # noqa: E402


class Recorder:
    def __init__(self, backend: Any) -> None:
        self.events: list[dict] = []
        self.projects: list[list] = []
        self.loaded: list[dict] = []
        backend.appendEvent.connect(lambda p: self.events.append(json.loads(p)))
        backend.projectsReady.connect(lambda p: self.projects.append(json.loads(p)))
        backend.projectLoaded.connect(lambda p: self.loaded.append(json.loads(p)))

    def of_kind(self, kind: str) -> list[dict]:
        return [e for e in self.events if e["kind"] == kind]


@pytest.fixture()
def app() -> Any:
    inst = QCoreApplication.instance()
    if inst is None:
        inst = QCoreApplication([])
    return inst


@pytest.fixture()
def backend(app: Any) -> Any:
    return bridge.Backend()


@pytest.fixture()
def rec(backend: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Recorder:
    d = tmp_path / "projects"
    d.mkdir()
    s = tmp_path / "sessions"
    s.mkdir()
    monkeypatch.setattr(project_store, "_projects_dir", lambda: d)
    monkeypatch.setattr(session_store, "_sessions_dir", lambda: s)
    monkeypatch.setattr(bridge.session_store, "_sessions_dir", lambda: s)
    return Recorder(backend)


def _pump(app: Any, backend: Any) -> None:
    backend.wait_for_idle(30000)
    for _ in range(50):
        app.processEvents()


def test_new_project_emits_ready_and_loaded(app, backend, rec):
    backend.newProject("剪枝综述", "pruning survey")
    _pump(app, backend)
    assert rec.projects and len(rec.projects[-1]) == 1
    assert rec.loaded[-1]["name"] == "剪枝综述"
    assert rec.loaded[-1]["topic"] == "pruning survey"
    assert rec.loaded[-1]["data"]["session_ids"] == []


def test_open_project_replays_full_doc(app, backend, rec):
    pid = project_store.create_project("课题X")
    project_store.bind_session(pid, "a" * 32)
    backend.openProject(pid)
    _pump(app, backend)
    payload = rec.loaded[-1]
    assert payload["project_id"] == pid
    assert payload["data"]["session_ids"] == ["a" * 32]


def test_open_unknown_project_emits_error(app, backend, rec):
    backend.openProject("deadbeef" * 4)
    _pump(app, backend)
    errs = [e for e in rec.events if e["kind"] == "error"]
    assert errs and "未找到课题" in errs[0]["text"]


def test_bind_current_session(app, backend, rec, monkeypatch):
    backend.sendMessage("第一条")  # 懒建会话
    _pump(app, backend)
    sessions = session_store.list_sessions()
    assert len(sessions) == 1
    sid = sessions[0]["session_id"]

    backend.newProject("我的课题")
    _pump(app, backend)
    backend.bindCurrentSession()
    _pump(app, backend)
    pid = rec.loaded[-1]["project_id"]
    doc = project_store.get_project(pid)
    assert sid in doc["data"]["session_ids"]
    # projectLoaded 刷新，时间线带出该会话的条目
    assert rec.loaded[-1]["data"].get("timeline_count", 0) >= 1


def test_project_timeline_counts_tool_entries(app, backend, rec, monkeypatch):
    monkeypatch.setattr(bridge.tool_registry, "dispatch",
                        lambda name, args: {"ok": True, "result": {"n": 1}})
    backend.sendMessage("先跑个工具")
    backend.runTool("list_disciplines", "{}")
    _pump(app, backend)
    sid = session_store.list_sessions()[0]["session_id"]

    pid = project_store.create_project("课题T")
    project_store.bind_session(pid, sid)
    backend.openProject(pid)
    _pump(app, backend)
    payload = rec.loaded[-1]
    assert payload["data"]["timeline_count"] >= 1
    assert any(t["t"] == "tool" for t in payload["data"].get("timeline", []))


def test_auto_bind_on_message_when_project_open(app, backend, rec):
    """T17-2：打开课题后发消息 → 新会话自动归入课题。"""
    backend.newProject("自动绑定课题")
    _pump(app, backend)
    pid = rec.loaded[-1]["project_id"]
    backend.sendMessage("第一条绑定消息")
    _pump(app, backend)
    doc = project_store.get_project(pid)
    sessions = session_store.list_sessions()
    assert len(sessions) == 1
    assert sessions[0]["session_id"] in doc["data"]["session_ids"]
    # 时间线来自 chat_log（绑定先于落库 → 本条在绑定后写入文件，重读文件核对）
    doc = project_store.get_project(pid)
    sid = sessions[0]["session_id"]
    msgs = session_store.load_session(sid)["data"]["messages"]
    assert any(m.get("text") == "第一条绑定消息" for m in msgs)
    assert rec.loaded[-1]["data"]["session_ids"] == [sid]


def test_no_project_no_autobind(app, backend, rec):
    """无课题时行为不变（不报错、消息照发）。"""
    backend.sendMessage("无课题消息")
    _pump(app, backend)
    assert rec.of_kind("user") and session_store.list_sessions()
    assert project_store.list_projects() == []


def test_export_project_merges_sessions(app, backend, rec, tmp_path, monkeypatch):
    """T17-3：课题导出 = 元数据封面 + 全部绑定会话分段。"""
    monkeypatch.setattr(Path, "home", lambda: tmp_path, raising=True)
    backend.newProject("导出课题", "topic-x")
    _pump(app, backend)
    pid = rec.loaded[-1]["project_id"]
    backend.sendMessage("课题内消息一")
    _pump(app, backend)
    # 第二个会话也绑进课题
    backend.newSession("第二会话")
    _pump(app, backend)
    backend.sendMessage("课题内消息二")
    _pump(app, backend)

    out = backend.exportProject(pid)
    assert not out.startswith("ERR"), out
    exported = Path(out)
    assert exported.is_file()
    text = exported.read_text(encoding="utf-8")
    assert "导出课题" in text and "topic-x" in text
    assert "课题内消息一" in text
    assert "课题内消息二" in text
    assert "第二会话" in text


def test_export_project_unknown(app, backend, rec):
    out = backend.exportProject("f" * 32)
    assert out.startswith("ERR")

"""bridge 会话生命周期测试（T15 Task 6）。

覆盖：sendMessage 懒建会话（名字取首条消息前 20 字）、user/tool 条目落库、
newSession / loadSession / 未知会话错误事件。会话目录 monkeypatch 到临时路径。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from gui import bridge, tool_registry
from sessions import session_store

pytest.importorskip("PySide6.QtCore")

from PySide6.QtCore import QCoreApplication


class Recorder:
    """收集桥发射的所有信号 payload（含 sessionLoaded）。"""

    def __init__(self, backend: Any) -> None:
        self.events: list[dict] = []
        self.states: list[dict] = []
        self.sessions: list[list] = []
        self.loaded: list[dict] = []
        backend.appendEvent.connect(self._on_event)
        backend.stateChanged.connect(self._on_state)
        backend.sessionsReady.connect(self._on_sessions)
        backend.sessionLoaded.connect(self._on_loaded)

    def _on_event(self, payload: str) -> None:
        self.events.append(json.loads(payload))

    def _on_state(self, payload: str) -> None:
        self.states.append(json.loads(payload))

    def _on_sessions(self, payload: str) -> None:
        self.sessions.append(json.loads(payload))

    def _on_loaded(self, payload: str) -> None:
        self.loaded.append(json.loads(payload))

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
def tmp_sessions(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    d = tmp_path / "sessions"
    d.mkdir()
    monkeypatch.setattr(session_store, "_sessions_dir", lambda: d)
    monkeypatch.setattr(bridge.session_store, "_sessions_dir", lambda: d)
    return d


@pytest.fixture()
def rec(backend: Any, tmp_sessions: Path) -> Recorder:
    return Recorder(backend)


def _pump(app: Any, backend: Any) -> None:
    backend.wait_for_idle(30000)
    for _ in range(50):
        app.processEvents()


def test_send_message_creates_session_and_persists_user_entry(app, backend, rec, tmp_sessions):
    backend.sendMessage("你好，请帮我复现这篇论文的实验")
    _pump(app, backend)

    users = rec.of_kind("user")
    assert len(users) == 1 and users[0]["text"].startswith("你好")
    sessions = session_store.list_sessions()
    assert len(sessions) == 1
    assert sessions[0]["name"] == "你好，请帮我复现这篇论文的实验"[:20]
    doc = session_store.load_session(sessions[0]["session_id"])
    msgs = doc["data"]["messages"]
    assert len(msgs) == 1 and msgs[0]["t"] == "user"


def test_session_name_is_first_20_chars(app, backend, rec, tmp_sessions):
    backend.sendMessage("x" * 40)
    _pump(app, backend)
    sessions = session_store.list_sessions()
    assert sessions[0]["name"] == "x" * 20


def test_second_message_appends_without_new_session(app, backend, rec, tmp_sessions):
    backend.sendMessage("第一条")
    backend.sendMessage("第二条")
    _pump(app, backend)
    assert len(rec.of_kind("user")) == 2
    sessions = session_store.list_sessions()
    assert len(sessions) == 1
    doc = session_store.load_session(sessions[0]["session_id"])
    assert len(doc["data"]["messages"]) == 2


def test_run_tool_persists_tool_entry(app, backend, rec, tmp_sessions, monkeypatch):
    def fake(name, args):
        return {"ok": True, "result": {"n": 1}}

    monkeypatch.setattr(tool_registry, "dispatch", fake)
    backend.runTool("list_disciplines", "{}")
    _pump(app, backend)

    # 工具先行也应懒建会话（种子=工具名）
    sessions = session_store.list_sessions()
    assert len(sessions) == 1
    assert sessions[0]["name"] == "list_disciplines"
    doc = session_store.load_session(sessions[0]["session_id"])
    msgs = doc["data"]["messages"]
    assert len(msgs) == 1
    entry = msgs[0]
    assert entry["t"] == "tool"
    assert entry["name"] == "list_disciplines"
    assert entry["ok"] is True
    assert entry["result"] == {"n": 1}
    assert entry["ts"]


def test_run_tool_error_persists_error_text(app, backend, rec, tmp_sessions, monkeypatch):
    def fake(name, args):
        return {"ok": False, "error": "爆炸了"}

    monkeypatch.setattr(tool_registry, "dispatch", fake)
    backend.runTool("list_disciplines", "{}")
    _pump(app, backend)
    sessions = session_store.list_sessions()
    doc = session_store.load_session(sessions[0]["session_id"])
    entry = doc["data"]["messages"][0]
    assert entry["ok"] is False
    assert entry["result"] == "爆炸了"


def test_new_session_emits_empty_loaded_and_refreshes_sessions(app, backend, rec, tmp_sessions):
    backend.sendMessage("旧会话")
    _pump(app, backend)
    backend.newSession("新对话")
    _pump(app, backend)

    assert rec.loaded[-1]["messages"] == []
    assert rec.loaded[-1]["name"] == "新对话"
    assert len(rec.loaded[-1]["session_id"]) == 32
    # 会话列表刷新过（bootstrap 0 + sendMessage 1 + newSession 1）
    assert len(rec.sessions) >= 2
    # 旧会话文件仍在
    assert len(session_store.list_sessions()) == 2


def test_load_session_replays_full_messages(app, backend, rec, tmp_sessions):
    backend.sendMessage("第一条消息")
    backend.sendMessage("第二条消息")
    _pump(app, backend)
    first = session_store.list_sessions()[0]["session_id"]

    backend.newSession("临时")
    backend.loadSession(first)
    _pump(app, backend)

    payload = rec.loaded[-1]
    assert payload["session_id"] == first
    assert [m["text"] for m in payload["messages"]] == ["第一条消息", "第二条消息"]
    assert all(m["t"] == "user" for m in payload["messages"])


def test_load_unknown_session_emits_error(app, backend, rec, tmp_sessions):
    backend.loadSession("deadbeef" * 4)
    _pump(app, backend)
    errs = rec.of_kind("error")
    assert len(errs) == 1 and "未找到" in errs[0]["text"]


def test_empty_message_is_rejected_without_session(app, backend, rec, tmp_sessions):
    backend.sendMessage("   ")
    _pump(app, backend)
    assert rec.of_kind("user") == []
    assert session_store.list_sessions() == []
    assert len(rec.of_kind("error")) == 1

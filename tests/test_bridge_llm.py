"""桥的 LLM 路由 + 设置（T15 Task 8）：本地模式 / agent 接线 / 审批门 / config.json。"""

from __future__ import annotations

import json
import sys
import threading
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from gui import bridge  # noqa: E402
from sessions import session_store  # noqa: E402

pytest.importorskip("PySide6.QtCore")

from PySide6.QtCore import QCoreApplication  # noqa: E402


class Recorder:
    def __init__(self, backend: Any) -> None:
        self.events: list[dict] = []
        self.states: list[dict] = []
        self.sessions: list[list] = []
        backend.appendEvent.connect(self._on_event)
        backend.stateChanged.connect(self._on_state)
        backend.sessionsReady.connect(self._on_sessions)

    def _on_event(self, payload: str) -> None:
        self.events.append(json.loads(payload))

    def _on_state(self, payload: str) -> None:
        self.states.append(json.loads(payload))

    def _on_sessions(self, payload: str) -> None:
        self.sessions.append(json.loads(payload))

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
    d = tmp_path / "sessions"
    d.mkdir()
    monkeypatch.setattr(bridge.session_store, "_sessions_dir", lambda: d)
    monkeypatch.setattr(bridge, "_config_path", lambda: tmp_path / "config.json")
    return Recorder(backend)


def _pump(app: Any, backend: Any) -> None:
    backend.wait_for_idle(30000)
    for _ in range(50):
        app.processEvents()


def test_local_mode_when_no_config(app, backend, rec):
    backend.sendMessage("你好")
    _pump(app, backend)
    kinds = [e["kind"] for e in rec.events]
    assert kinds[0] == "user"
    assert "notice" in kinds
    notice = rec.of_kind("notice")[0]["text"]
    assert "配置" in notice and "@" in notice
    # 消息照常落库
    sessions = session_store.list_sessions()
    assert len(sessions) == 1
    doc = session_store.load_session(sessions[0]["session_id"])
    assert doc["data"]["messages"][0]["text"] == "你好"


def test_agent_mode_runs_turn_and_emits_assistant(app, backend, rec, monkeypatch):
    def fake_run(cfg, manifest, history, tool_runner, on_event, interrupt, **kw):
        on_event(("delta", {"text": "模型回复"}))
        return [{"t": "assistant", "text": "模型回复"}]

    monkeypatch.setattr(bridge, "run_agent_turn_fn", fake_run)
    backend.saveSettings(json.dumps({
        "provider": "openai", "base_url": "http://127.0.0.1:9/v1",
        "api_key": "sk-x", "model": "m1"}))
    _pump(app, backend)
    backend.sendMessage("问题")
    _pump(app, backend)
    texts = [e for e in rec.events if e["kind"] == "assistant_delta"]
    assert texts and texts[0]["text"] == "模型回复"


def test_agent_mode_tool_event_mapping(app, backend, rec, monkeypatch):
    def fake_run(cfg, manifest, history, tool_runner, on_event, interrupt, **kw):
        on_event(("tool_call", {"id": "c1", "name": "list_disciplines", "args": {}}))
        tool_runner("list_disciplines", {})
        return []

    monkeypatch.setattr(bridge, "run_agent_turn_fn", fake_run)
    monkeypatch.setattr(bridge.tool_registry, "dispatch",
                        lambda name, args: {"ok": True, "result": {"n": 1}})
    backend.saveSettings(json.dumps({
        "provider": "openai", "base_url": "http://127.0.0.1:9/v1",
        "api_key": "sk-x", "model": "m1"}))
    backend.sendMessage("跑工具")
    _pump(app, backend)
    cards = rec.of_kind("tool_card")
    # T25-2：先 running（ok None）后终态，两张卡同 id
    assert len(cards) == 2 and cards[0]["id"] == "c1" and cards[1]["id"] == "c1"
    assert cards[0]["ok"] is None and cards[-1]["ok"] is True
    assert cards[-1]["name"] == "list_disciplines"


def test_needs_approval_gates_via_approval_event(app, backend, rec, monkeypatch):
    def fake_run(cfg, manifest, history, tool_runner, on_event, interrupt, **kw):
        on_event(("tool_call", {"id": "c9", "name": "lean_check", "args": {}}))
        tool_runner("lean_check", {})
        return []

    monkeypatch.setattr(bridge, "run_agent_turn_fn", fake_run)
    monkeypatch.setattr(bridge.tool_registry, "dispatch",
                        lambda name, args: {"ok": True, "result": {"ok": True}})
    backend.saveSettings(json.dumps({
        "provider": "openai", "base_url": "http://127.0.0.1:9/v1",
        "api_key": "sk-x", "model": "m1"}))
    backend.sendMessage("跑审批工具")
    for _ in range(50):
        app.processEvents()
        if rec.of_kind("approval"):
            break
        threading.Event().wait(0.05)
    approvals = rec.of_kind("approval")
    assert approvals and approvals[0]["call_id"] == "c9"
    assert approvals[0]["name"] == "lean_check"
    # 拒绝后工具被跳过（gate 释放前 waitForDone 会卡住，先裁决再排空）
    backend.approve("c9", False)
    _pump(app, backend)
    cards = rec.of_kind("tool_card")
    assert cards and cards[0]["ok"] is False
    assert "拒绝了" in cards[0]["error"] and "勿原样重试" in cards[0]["error"]


def test_settings_roundtrip(app, backend, rec):
    backend.saveSettings(json.dumps({"provider": "anthropic", "model": "m2"}))
    _pump(app, backend)
    path = bridge._config_path()
    assert path.is_file()
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["provider"] == "anthropic"
    # getSettings 读回
    got = json.loads(backend.getSettings())
    assert got["model"] == "m2"


def test_error_event_maps_to_error_kind(app, backend, rec, monkeypatch):
    import urllib.error

    def fake_run(cfg, manifest, history, tool_runner, on_event, interrupt, **kw):
        raise urllib.error.URLError("连接失败")

    monkeypatch.setattr(bridge, "run_agent_turn_fn", fake_run)
    backend.saveSettings(json.dumps({
        "provider": "openai", "base_url": "http://127.0.0.1:9/v1",
        "api_key": "sk-x", "model": "m1"}))
    backend.sendMessage("问题")
    _pump(app, backend)
    errs = rec.of_kind("error")
    assert errs and "连接失败" in errs[0]["text"]


def test_export_session_writes_markdown(app, backend, rec, tmp_path, monkeypatch):
    monkeypatch.setattr(bridge, "_config_path", lambda: tmp_path / "config.json")
    monkeypatch.setattr(Path, "home", lambda: tmp_path, raising=True)
    backend.sendMessage("导出这条")
    _pump(app, backend)
    sid = session_store.list_sessions()[0]["session_id"]
    out = backend.exportSession(sid)
    assert not out.startswith("ERR"), out
    exported = Path(out)
    assert exported.is_file()
    text = exported.read_text(encoding="utf-8")
    assert "## 用户" in text and "导出这条" in text

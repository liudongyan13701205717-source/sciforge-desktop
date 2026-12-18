"""桥的跨会话搜索测试（T19 Task 1）。"""

from __future__ import annotations

import json
import sys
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
        self.searches: list[dict] = []
        backend.appendEvent.connect(lambda p: self.events.append(json.loads(p)))
        backend.searchResults.connect(lambda p: self.searches.append(json.loads(p)))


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
    s = tmp_path / "sessions"
    s.mkdir()
    monkeypatch.setattr(bridge.session_store, "_sessions_dir", lambda: s)
    monkeypatch.setattr(session_store, "_sessions_dir", lambda: s)
    return Recorder(backend)


def _pump(app: Any, backend: Any) -> None:
    backend.wait_for_idle(30000)
    for _ in range(50):
        app.processEvents()


def test_search_finds_user_and_tool_entries(app, backend, rec, monkeypatch):
    def fake_dispatch(name, args):
        return {"ok": True, "result": {"note": "剪枝率 50%"}}

    monkeypatch.setattr(bridge.tool_registry, "dispatch", fake_dispatch)
    backend.sendMessage("研究剪枝方法")
    backend.runTool("list_disciplines", "{}")
    _pump(app, backend)

    backend.searchAll("剪枝")
    _pump(app, backend)
    res = rec.searches[-1]
    assert res["query"] == "剪枝"
    kinds = {h["t"] for h in res["hits"]}
    assert kinds == {"user", "tool"}
    assert all("剪枝" in (h.get("snippet") or "") for h in res["hits"])


def test_search_case_insensitive(app, backend, rec):
    backend.sendMessage("Attention Is All You NEED")
    _pump(app, backend)
    backend.searchAll("attention is all")
    _pump(app, backend)
    res = rec.searches[-1]
    assert len(res["hits"]) == 1


def test_search_empty_query_emits_error(app, backend, rec):
    backend.searchAll("   ")
    _pump(app, backend)
    errs = [e for e in rec.events if e["kind"] == "error"]
    assert errs and "查询为空" in errs[0]["text"]
    assert rec.searches == []


def test_search_cap_50(app, backend, rec):
    for i in range(30):
        backend.sendMessage(f"命中关键词 第{i}条")
    _pump(app, backend)
    backend.searchAll("命中关键词")
    _pump(app, backend)
    res = rec.searches[-1]
    assert len(res["hits"]) <= 50
    # 30 条消息全命中但受 50 上限约束（此处 30 < 50）
    assert res["total"] == 30


def test_long_seed_name_truncation_notice(app, backend, rec):
    """T21-4：会话名截断时 notice 建议 /new 重命名。"""
    backend.sendMessage("这是一个超过二十个字符的很长很长的首条消息用来测试截断提示逻辑")
    _pump(app, backend)
    notices = [e for e in rec.events if e["kind"] == "notice" and "截断" in e["text"]]
    assert notices and "/new" in notices[0]["text"]


def test_short_seed_name_no_notice(app, backend, rec):
    backend.sendMessage("短名")
    _pump(app, backend)
    assert not [e for e in rec.events if e["kind"] == "notice" and "截断" in e["text"]]

"""chat_log 测试（T15 Task 3）。

monkeypatch sessions.session_store._sessions_dir → tmp_path，不碰真实 ~ 目录。
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from sessions import session_store  # noqa: E402
from gui import chat_log  # noqa: E402


@pytest.fixture()
def sid(tmp_path, monkeypatch):
    monkeypatch.setattr(session_store, "_sessions_dir", lambda: tmp_path)
    return session_store.create_session("测试会话")


def test_append_read_roundtrip(sid):
    entry = chat_log.new_entry("user", text="你好，世界")
    chat_log.append(sid, entry)
    got = chat_log.read(sid)
    assert len(got) == 1
    assert got[0]["t"] == "user"
    assert got[0]["text"] == "你好，世界"
    assert got[0]["ts"]


def test_tool_entry_schema(sid):
    entry = chat_log.new_entry("tool", name="list_disciplines",
                               args={"domain": ""}, ok=True, result={"n": 3})
    chat_log.append(sid, entry)
    got = chat_log.read(sid)[0]
    assert got["t"] == "tool"
    assert got["name"] == "list_disciplines"
    assert got["args"] == {"domain": ""}
    assert got["ok"] is True
    assert got["result"] == {"n": 3}
    assert got["ts"]


def test_empty_session_read(sid):
    assert chat_log.read(sid) == []


def test_append_multiple_keeps_order(sid):
    for i in range(3):
        chat_log.append(sid, chat_log.new_entry("user", text=f"m{i}"))
    assert [e["text"] for e in chat_log.read(sid)] == ["m0", "m1", "m2"]


def test_append_missing_session(tmp_path, monkeypatch):
    monkeypatch.setattr(session_store, "_sessions_dir", lambda: tmp_path)
    with pytest.raises(FileNotFoundError):
        chat_log.append("deadbeef", chat_log.new_entry("user", text="x"))


def test_trim_under_cap():
    msgs = [{"i": i} for i in range(5000)]
    kept, truncated = chat_log.trim_messages(msgs)
    assert kept == msgs
    assert truncated is False


def test_trim_over_cap_drops_oldest():
    msgs = [{"i": i} for i in range(5001)]
    kept, truncated = chat_log.trim_messages(msgs)
    assert len(kept) == 5000
    assert truncated is True
    assert kept[0] == {"i": 1}


def test_trim_marks_truncated_flag(sid):
    big = [chat_log.new_entry("user", text=f"m{i}") for i in range(5001)]
    data = session_store.load_session(sid)["data"]
    data["messages"] = big
    kept, truncated = chat_log.trim_messages(data["messages"])
    data["messages"] = kept
    if truncated:
        data["truncated"] = True
    session_store.save_session(sid, data)
    saved = session_store.load_session(sid)["data"]
    assert len(saved["messages"]) == 5000
    assert saved["truncated"] is True

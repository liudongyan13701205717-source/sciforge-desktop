"""会话消息日志（chat_log，T15 Task 3）。

条目 schema v1（契约附录）：
    user/assistant: {"t", "text", "ts"}
    tool: {"t", "name", "args", "ok", "result", "ts"}
存储于 session data["messages"]，save 前截断到 5000 条（丢最旧，
置 data["truncated"]=True）。
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sessions import session_store

MAX_MESSAGES = 5000


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_entry(kind: str, **fields: Any) -> dict:
    """构造一条消息条目并补 ts 时间戳。"""
    entry: dict[str, Any] = {"t": kind, "ts": _now_iso()}
    entry.update(fields)
    return entry


def new_session_id() -> str:
    """生成新 session_id（uuid4 hex，32 位，白名单安全）。"""
    return uuid.uuid4().hex


def trim_messages(messages: list) -> tuple[list, bool]:
    """截断到 MAX_MESSAGES 条；返回 (保留列表, 是否发生截断)。"""
    if len(messages) <= MAX_MESSAGES:
        return messages, False
    return messages[-MAX_MESSAGES:], True


def read(session_id: str) -> list:
    """读取会话消息列表；会话不存在或损坏时返回 []。"""
    loaded = session_store.load_session(session_id)
    if loaded is None:
        return []
    return loaded["data"].get("messages", [])


def append(session_id: str, entry: dict) -> None:
    """追加一条消息（load → messages.append → save，save 前截断）。"""
    loaded = session_store.load_session(session_id)
    if loaded is None:
        raise FileNotFoundError(f"会话不存在: {session_id}")
    data = loaded["data"]
    messages = data.get("messages", [])
    messages.append(entry)
    messages, truncated = trim_messages(messages)
    data["messages"] = messages
    if truncated:
        data["truncated"] = True
    session_store.save_session(session_id, data)

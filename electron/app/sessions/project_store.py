"""研究课题项目存储（T16 Task 3，仿 session_store 的仅标准库实现）。

课题文件：~/.sciforge-desktop/projects/{project_id}.json，
内容 {"project_id", "name", "topic", "status", "created_at", "data"}，
data 内含 session_ids（绑定会话）等。
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_PROJECT_ID_CHARS = frozenset("0123456789abcdefABCDEF-")
VALID_STATUS = ("planning", "active", "paused", "done")


def _projects_dir() -> Path:
    """返回课题存储目录（monkeypatch 目标）。"""
    return Path.home() / ".sciforge-desktop" / "projects"


def _project_path(project_id: str) -> Path:
    """课题文件路径（字符白名单 + resolve 兜底，防路径穿越）。"""
    if not isinstance(project_id, str) or not project_id:
        raise ValueError(f"路径超出允许范围: {project_id}")
    if any(ch not in _PROJECT_ID_CHARS for ch in project_id):
        raise ValueError(f"路径超出允许范围: {project_id}")
    p = _projects_dir() / f"{project_id}.json"
    if _projects_dir().resolve() not in p.resolve().parents:
        raise ValueError(f"路径超出允许范围: {project_id}")
    return p


def new_project_id() -> str:
    return uuid.uuid4().hex


def create_project(name: str, topic: str = "") -> str:
    """新建课题并返回 project_id。"""
    pid = new_project_id()
    now = datetime.now(timezone.utc).isoformat()
    data = {
        "project_id": pid,
        "name": (name or "").strip() or "未命名课题",
        "topic": topic or "",
        "status": "planning",
        "created_at": now,
        "data": {"session_ids": []},
    }
    _projects_dir().mkdir(parents=True, exist_ok=True)
    _project_path(pid).write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return pid


def list_projects() -> list[dict[str, Any]]:
    """列出课题元数据（不含 data）。"""
    d = _projects_dir()
    if not d.exists():
        return []
    out: list[dict[str, Any]] = []
    for p in sorted(d.glob("*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        meta = {k: data.get(k) for k in ("project_id", "name", "topic", "status", "created_at")}
        if meta["project_id"] is None:
            continue
        out.append(meta)
    return out


def get_project(project_id: str) -> dict[str, Any] | None:
    """读取完整课题；不存在/损坏返回 None。"""
    try:
        p = _project_path(project_id)
    except ValueError:
        return None
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def save_project(project_id: str, doc: dict[str, Any]) -> None:
    """覆盖保存课题 data（保留元数据字段）。"""
    path = _project_path(project_id)
    existing = get_project(project_id)
    if existing is None:
        raise FileNotFoundError(f"课题不存在: {project_id}")
    existing["data"] = doc
    path.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")


def update_project(project_id: str, *, name: str | None = None,
                   topic: str | None = None, status: str | None = None) -> None:
    """更新元数据字段（status 仅接受合法值）。"""
    p = _project_path(project_id)
    existing = get_project(project_id)
    if existing is None:
        raise FileNotFoundError(f"课题不存在: {project_id}")
    if name is not None and name.strip():
        existing["name"] = name.strip()
    if topic is not None:
        existing["topic"] = topic
    if status is not None:
        if status not in VALID_STATUS:
            raise ValueError(f"非法状态: {status}（允许 {'/'.join(VALID_STATUS)}）")
        existing["status"] = status
    p.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")


def delete_project(project_id: str) -> bool:
    try:
        p = _project_path(project_id)
    except ValueError:
        return False
    if not p.exists():
        return False
    p.unlink()
    return True


def bind_session(project_id: str, session_id: str) -> None:
    """把会话绑定到课题（去重）。"""
    doc = get_project(project_id)
    if doc is None:
        raise FileNotFoundError(f"课题不存在: {project_id}")
    ids = doc.setdefault("data", {}).setdefault("session_ids", [])
    if session_id not in ids:
        ids.append(session_id)
    save_project(project_id, doc["data"])

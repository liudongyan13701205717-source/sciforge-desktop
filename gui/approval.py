"""审批门（T15 Task 8）：needs_approval 工具在执行前阻塞等待用户裁决。

语义：无超时（用户说了算）；approve/reject 用 call_id 回填；
Esc 中断只弃结果不杀线程（Python 无法安全强杀，设计文档已注明）。
"""

from __future__ import annotations

import threading
from typing import Any


class ApprovalGate:
    """跨线程审批：request 阻塞，approve(approve_id, ok) 放行。"""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._waiters: dict[str, dict[str, Any]] = {}

    def request(self, call_id: str) -> dict:
        """阻塞直至该 call_id 收到裁决。返回 {"approved": bool}。"""
        ev = threading.Event()
        with self._lock:
            self._waiters[call_id] = {"event": ev, "approved": False}
        ev.wait()  # 无超时：用户说了算
        with self._lock:
            state = self._waiters.pop(call_id, {"approved": False})
        return {"approved": bool(state["approved"])}

    def approve(self, call_id: str, ok: bool) -> None:
        """回填裁决；未知 call_id 静默忽略。"""
        with self._lock:
            state = self._waiters.get(call_id)
            if state is None:
                return
            state["approved"] = bool(ok)
        state["event"].set()

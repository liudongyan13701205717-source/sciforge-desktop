"""审批门（T15 Task 8；T25-1 升级 ask/allow/deny + 会话级记忆）。

语义：无超时（用户说了算）；approve/reject 用 call_id 回填；
「本会话都允许」按工具名记忆（reset_session 换会话时清空）；
会话内已允许的工具直接放行（auto）。Esc 中断只弃结果不杀线程。
"""

from __future__ import annotations

import threading
from typing import Any


class ApprovalGate:
    """跨线程审批：request 阻塞，approve(approve_id, ok, always) 放行。"""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._waiters: dict[str, dict[str, Any]] = {}
        self._session_allowed: set[str] = set()

    def request(self, call_id: str, name: str = "") -> dict:
        """阻塞直至该 call_id 收到裁决；本会话已允许该工具则立即放行。

        返回 {"approved": bool, "auto": bool}。
        """
        with self._lock:
            if name and name in self._session_allowed:
                return {"approved": True, "auto": True}
            ev = threading.Event()
            self._waiters[call_id] = {"event": ev, "approved": False, "name": name}
        ev.wait()  # 无超时：用户说了算
        with self._lock:
            state = self._waiters.pop(call_id, {"approved": False, "name": name})
        return {"approved": bool(state["approved"]), "auto": False}

    def approve(self, call_id: str, ok: bool, always: bool = False) -> None:
        """回填裁决；always=True 且 ok 时把该工具记入本会话允许集。"""
        with self._lock:
            state = self._waiters.get(call_id)
            if state is None:
                return
            state["approved"] = bool(ok)
            name = state.get("name", "")
            if ok and always and name:
                self._session_allowed.add(name)
        state["event"].set()

    def request_answer(self, call_id: str) -> str:
        """T28-B2：阻塞等待用户对 question 的文本回答（空串=跳过）。"""
        ev = threading.Event()
        with self._lock:
            self._answers = getattr(self, "_answers", {})
            self._answers[call_id] = {"event": ev, "text": ""}
        ev.wait()
        with self._lock:
            st = self._answers.pop(call_id, {"text": ""})
        return str(st.get("text", ""))

    def save_answer(self, call_id: str, text: str) -> None:
        """回填用户回答；未知 call_id 忽略。"""
        with self._lock:
            st = getattr(self, "_answers", {}).get(call_id)
            if st is None:
                return
            st["text"] = text
        st["event"].set()

    def reset_session(self) -> None:
        """会话切换：清空「本会话都允许」记忆（阻塞中的裁决不受影响）。"""
        with self._lock:
            self._session_allowed.clear()

    def allowed_now(self) -> set[str]:
        """当前会话允许集（诊断/测试用）。"""
        with self._lock:
            return set(self._session_allowed)

"""审批门（ApprovalGate）TDD：阻塞 request + approve/reject 回填。"""

from __future__ import annotations

import sys
import threading
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from gui.approval import ApprovalGate  # noqa: E402


def test_session_allow_memory():
    """T25-1：always=True 记住工具，会话内免询问；reset_session 清空。"""
    gate = ApprovalGate()
    gate.approve("pre", True, always=True)  # 无 waiters：静默忽略（不会误记）
    assert gate.allowed_now() == set()
    import threading
    t = threading.Thread(target=lambda: (gate.request("c1", name="shell"), None))
    t.start()
    import time
    time.sleep(0.05)
    gate.approve("c1", True, always=True)
    t.join()
    assert "shell" in gate.allowed_now()
    assert gate.request("c2", name="shell") == {"approved": True, "auto": True}
    # 未记忆的工具仍会阻塞等裁决（子线程回填）
    results = []

    def ask(cid, name):
        results.append(gate.request(cid, name=name))

    t2 = threading.Thread(target=ask, args=("c3", "write"))
    t2.start()
    time.sleep(0.05)
    gate.approve("c3", True)
    t2.join()
    assert results == [{"approved": True, "auto": False}]
    gate.reset_session()
    assert gate.allowed_now() == set()
    t3 = threading.Thread(target=ask, args=("c4", "shell"))
    t3.start()
    time.sleep(0.05)
    gate.approve("c4", True)
    t3.join()
    assert results[-1] == {"approved": True, "auto": False}  # 会话记忆已清


def test_approve_releases_request_with_approval_flag():
    gate = ApprovalGate()
    results: list[dict] = []

    def ask():
        results.append(gate.request("call-1"))

    t = threading.Thread(target=ask)
    t.start()
    gate.approve("call-1", True)
    t.join(timeout=5)
    assert not t.is_alive()
    assert results == [{"approved": True, "auto": False}]


def test_reject_returns_declined_result():
    gate = ApprovalGate()
    results: list[dict] = []

    def ask():
        results.append(gate.request("call-2"))

    t = threading.Thread(target=ask)
    t.start()
    gate.approve("call-2", False)
    t.join(timeout=5)
    assert results == [{"approved": False, "auto": False}]


def test_request_result_carries_call_id_when_matched():
    gate = ApprovalGate()
    out: list[dict] = []
    t = threading.Thread(target=lambda: out.append(gate.request("c3")))
    t.start()
    gate.approve("c3", True)
    t.join(timeout=5)
    assert out == [{"approved": True, "auto": False}]


def test_unknown_call_id_approve_is_noop():
    gate = ApprovalGate()
    gate.approve("nonexistent", True)  # 不抛异常即可


def test_multiple_pending_calls_independent():
    gate = ApprovalGate()
    out1, out2 = [], []
    t1 = threading.Thread(target=lambda: out1.append(gate.request("a")))
    t2 = threading.Thread(target=lambda: out2.append(gate.request("b")))
    t1.start()
    t2.start()
    gate.approve("b", False)
    gate.approve("a", True)
    t1.join(timeout=5)
    t2.join(timeout=5)
    assert out1 == [{"approved": True, "auto": False}]
    assert out2 == [{"approved": False, "auto": False}]

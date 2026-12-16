"""agent 循环（run_agent_turn）mock TDD：脚本化假适配器 + 假 tool_runner。"""

from __future__ import annotations

import sys
import threading
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from gui.llm import loop as llm_loop  # noqa: E402
from gui.llm.loop import run_agent_turn  # noqa: E402


class FakeAdapter:
    """按脚本逐轮吐事件；记录收到的 messages。"""

    def __init__(self, rounds: list[list[tuple]]) -> None:
        self.rounds = list(rounds)
        self.calls: list[list[dict]] = []

    def stream_chat(self, cfg, system, messages, tools_manifest):
        self.calls.append([dict(m) for m in messages])
        events = self.rounds.pop(0)
        yield from events


def make_adapter(rounds):
    return FakeAdapter(rounds)


TOOL_RUNNER_CALLS: list[tuple] = []


def fake_tool_runner(name, args):
    TOOL_RUNNER_CALLS.append((name, args))
    return {"ok": True, "result": {"n": 1}}


@pytest.fixture(autouse=True)
def _reset_calls():
    TOOL_RUNNER_CALLS.clear()


MANIFEST = {"tools": [{"name": "list_disciplines", "summary": "列学科", "params": []}]}
SYSTEM = llm_loop.build_system_prompt(MANIFEST)


def test_no_tool_round_emits_delta_and_done():
    adapter = make_adapter([
        [("delta", {"text": "你好"}), ("done", {"reason": "end_turn"})],
    ])
    events: list[tuple] = []
    out = run_agent_turn({}, MANIFEST, [{"t": "user", "text": "hi"}],
                         fake_tool_runner, events.append, threading.Event(),
                         adapter=adapter)
    assert [k for k, _ in events] == ["delta", "assistant_text", "done"]
    assert out == [{"t": "assistant", "text": "你好"}]


def test_tool_round_runs_tool_and_continues():
    adapter = make_adapter([
        [("delta", {"text": "查一下"}), ("tool_call", {"id": "c1", "name": "list_disciplines", "args": {}})],
        [("delta", {"text": "共 1538 门"}), ("done", {"reason": "end_turn"})],
    ])
    events = []
    out = run_agent_turn({}, MANIFEST, [{"t": "user", "text": "列学科"}],
                         fake_tool_runner, events.append, threading.Event(),
                         adapter=adapter)
    assert TOOL_RUNNER_CALLS == [("list_disciplines", {})]
    kinds = [k for k, _ in events]
    assert kinds == ["delta", "assistant_text", "tool_call", "delta", "assistant_text", "done"]
    # 第二轮的 messages 应包含工具结果（回填）
    second = adapter.calls[1]
    assert second[-1]["role"] == "tool"
    assert json_contains(second[-1]["content"], {"n": 1})
    # 返回条目：assistant 段 + tool 条目 + assistant 段
    assert [e["t"] for e in out] == ["assistant", "tool", "assistant"]


def json_contains(text: str, obj) -> bool:
    import json
    return obj == json.loads(text)


def test_tool_runner_failure_still_continues():
    def failing_runner(name, args):
        return {"ok": False, "error": "爆炸"}

    adapter = make_adapter([
        [("tool_call", {"id": "c1", "name": "x_tool", "args": {"a": 1}})],
        [("delta", {"text": "已处理失败"}), ("done", {"reason": "end_turn"})],
    ])
    events = []
    out = run_agent_turn({}, MANIFEST, [], failing_runner, events.append, threading.Event(),
                         adapter=adapter)
    kinds = [k for k, _ in events]
    assert kinds == ["tool_call", "delta", "assistant_text", "done"]
    assert out[-1] == {"t": "assistant", "text": "已处理失败"}


def test_max_rounds_fuse_emits_error():
    rounds = [[("tool_call", {"id": f"c{i}", "name": "x_tool", "args": {}})]
              for i in range(25)]
    adapter = make_adapter(rounds)
    events = []
    run_agent_turn({}, MANIFEST, [], fake_tool_runner, events.append,
                   threading.Event(), max_rounds=3, adapter=adapter)
    assert events[-1][0] == "error"
    assert "最大轮数" in events[-1][1]["message"]
    assert len(TOOL_RUNNER_CALLS) == 3


def test_interrupt_exits_cleanly_at_event_boundary():
    adapter = make_adapter([
        [("delta", {"text": "a"}), ("delta", {"text": "b"}), ("delta", {"text": "c"})],
    ])
    interrupt = threading.Event()
    seen: list[tuple] = []

    def on_event(ev):
        seen.append(ev)
        if len(seen) == 2:
            interrupt.set()

    out = run_agent_turn({}, MANIFEST, [], fake_tool_runner, on_event, interrupt,
                         adapter=adapter)
    # 第二个事件边界后停止：恰好 2 个 delta，末尾是 done(interrupted)
    deltas = [ev for ev in seen if ev[0] == "delta"]
    assert [t.get("text") for _, t in deltas] == ["a", "b"]
    assert seen[-1] == ("done", {"reason": "interrupted"})
    assert out == [{"t": "assistant", "text": "ab"}]
    # 中断后再发新消息：状态干净（新的调用不受影响）
    interrupt2 = threading.Event()
    adapter2 = make_adapter([[("delta", {"text": "重新开始"}), ("done", {"reason": "end_turn"})]])
    out2 = run_agent_turn({}, MANIFEST, [], fake_tool_runner,
                          lambda ev: None, interrupt2, adapter=adapter2)
    assert out2 == [{"t": "assistant", "text": "重新开始"}]


def test_adapter_urlerror_becomes_error_event():
    import urllib.error

    class BoomAdapter:
        def stream_chat(self, cfg, system, messages, tools_manifest):
            raise urllib.error.URLError("连接失败")
            yield  # pragma: no cover

    events = []
    out = run_agent_turn({}, MANIFEST, [], fake_tool_runner, events.append,
                         threading.Event(), adapter=BoomAdapter())
    assert events == [("error", {"message": "连接失败"})]
    assert out == []


def test_usage_event_forwarded_once():
    adapter = make_adapter([
        [("usage", {"input": 100, "output": 20}), ("delta", {"text": "ok"}), ("done", {"reason": "end_turn"})],
    ])
    events = []
    run_agent_turn({}, MANIFEST, [], fake_tool_runner, events.append, threading.Event(),
                   adapter=adapter)
    assert ("usage", {"input": 100, "output": 20}) in events


def test_build_system_prompt_lists_tools():
    prompt = SYSTEM
    assert "list_disciplines" in prompt
    assert "列学科" in prompt


def test_estimate_ctx_usage_preferred_over_chars():
    r = llm_loop.estimate_ctx([{"text": "x" * 8000}], {"input": 500, "output": 100})
    assert r["tokens"] == 600
    r2 = llm_loop.estimate_ctx([{"text": "x" * 8000}], None)
    assert r2["tokens"] == 2003  # json 序列化后 8013 chars // 4（含包裹开销）
    assert 0 < r2["pct"] <= 100

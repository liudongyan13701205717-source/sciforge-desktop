"""agent 循环：模型流式事件 → 工具调用 → 结果回填 → 续轮（T15 Task 7）。

StreamEvent 契约（计划附录）：
    ("delta", {"text": str}) | ("tool_call", {"id", "name", "args"})
    | ("usage", {"input", "output"}) | ("done", {"reason": str}) | ("error", {"message": str})

run_agent_turn 返回本次新增的 chat_log 条目（assistant / tool，顺序与产生顺序一致）。
中断用 threading.Event：在下一个事件边界退出（不等待网络），状态可干净重开。
"""

from __future__ import annotations

import json
import threading
import urllib.error
from typing import Any, Callable

CTX_LIMIT = 128 * 1024
CHARS_PER_TOKEN = 4


def build_system_prompt(manifest: dict) -> str:
    """工具清单精简为 system prompt（每工具一行：名字 + 摘要 + 参数名）。"""
    lines = ["你是 sciforge 科研助手。可以调用以下工具：", ""]
    for t in manifest.get("tools", []):
        params = ", ".join(p.get("name", "") for p in t.get("params", []))
        line = f"- {t['name']}({params})"
        if t.get("summary"):
            line += f"：{t['summary']}"
        lines.append(line)
    lines.append("")
    lines.append("需要工具时直接发起调用；不需要则直接回答。结果由系统回填后继续。")
    return "\n".join(lines)


def estimate_ctx(history: list, usage: dict | None) -> dict:
    """上下文占用估算：usage 优先，否则 chars//4。返回 {tokens, limit, pct}。"""
    if usage:
        tokens = int(usage.get("input", 0)) + int(usage.get("output", 0))
    else:
        chars = 0
        for m in history:
            chars += len(json.dumps(m, ensure_ascii=False, default=str))
        tokens = chars // CHARS_PER_TOKEN
    pct = round(tokens * 100.0 / CTX_LIMIT, 1)
    return {"tokens": tokens, "limit": CTX_LIMIT, "pct": min(pct, 100.0)}


def _to_message(entry: dict) -> dict:
    """chat_log 条目 → 模型消息。"""
    if entry.get("t") == "assistant":
        return {"role": "assistant", "content": entry.get("text", "")}
    if entry.get("t") == "tool":
        return {"role": "tool", "tool_call_id": entry.get("name", ""),
                "content": json.dumps(entry.get("result", ""), ensure_ascii=False, default=str)}
    return {"role": "user", "content": entry.get("text", "")}


def run_agent_turn(cfg: dict, tools_manifest: dict, history: list,
                   tool_runner: Callable[[str, dict], dict],
                   on_event: Callable[[tuple], None],
                   interrupt: threading.Event,
                   max_rounds: int = 20,
                   adapter: Any = None) -> list[dict]:
    """跑一轮 agent 对话（可多轮工具调用），返回新增 chat_log 条目。

    adapter 缺省取 gui.llm.openai_adapter.make_adapter(cfg)（Task 8 接线），
    测试可注入脚本化假适配器。
    """
    if adapter is None:
        from gui.llm.openai_adapter import make_adapter
        adapter = make_adapter(cfg)

    system = build_system_prompt(tools_manifest)
    messages = [_to_message(e) for e in history]
    new_entries: list[dict] = []
    pending_text: list[str] = []

    def flush_assistant() -> None:
        if pending_text:
            full = "".join(pending_text)
            new_entries.append({"t": "assistant", "text": full})
            on_event(("assistant_text", {"text": full}))
            pending_text.clear()

    rounds = 0
    try:
        while True:
            if interrupt.is_set():
                flush_assistant()
                on_event(("done", {"reason": "interrupted"}))
                return new_entries
            if rounds >= max_rounds:
                flush_assistant()
                on_event(("error", {"message": f"达到最大轮数（{max_rounds}），已停止"}))
                return new_entries

            events = adapter.stream_chat(cfg, system, messages, tools_manifest)
            tool_calls: list[dict] = []
            for ev in events:
                if interrupt.is_set():
                    flush_assistant()
                    on_event(("done", {"reason": "interrupted"}))
                    return new_entries
                kind, payload = ev
                if kind == "delta":
                    pending_text.append(payload.get("text", ""))
                    on_event(ev)
                elif kind == "tool_call":
                    flush_assistant()
                    on_event(ev)
                    tool_calls.append(payload)
                else:  # usage / done / error 原样转发；done 前先定型 assistant 段
                    if kind == "done":
                        flush_assistant()
                    on_event(ev)

            if not tool_calls:
                flush_assistant()
                return new_entries

            rounds += 1
            for call in tool_calls:
                name = call.get("name", "")
                args = call.get("args") or {}
                res = tool_runner(name, args)
                ok = bool(res.get("ok"))
                result_text = json.dumps(
                    res.get("result") if ok else res.get("error", ""),
                    ensure_ascii=False, default=str)
                new_entries.append({"t": "tool", "name": name, "args": args,
                                    "ok": ok, "result": res.get("result") if ok else res.get("error", "")})
                messages.append({"role": "assistant", "content": json.dumps(
                    {"tool": name, "args": args}, ensure_ascii=False)})
                messages.append({"role": "tool", "tool_call_id": call.get("id", name),
                                 "content": result_text})
    except urllib.error.URLError as e:
        flush_assistant()
        on_event(("error", {"message": str(e.reason) if e.reason else str(e)}))
        return new_entries
    except Exception as e:  # noqa: BLE001 —— 循环层兜底：适配器异常不崩桥
        flush_assistant()
        on_event(("error", {"message": str(e)}))
        return new_entries

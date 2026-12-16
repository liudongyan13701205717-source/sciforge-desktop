"""OpenAI Chat Completions 流式适配器（stdlib urllib + 手写 SSE，零新依赖）。

stream_chat(cfg, system, messages, tools_manifest) -> Iterator[StreamEvent]
"""

from __future__ import annotations

import json
import urllib.request
from typing import Any, Iterator

CONNECT_TIMEOUT = 10


def _endpoint(cfg: dict) -> str:
    base = (cfg.get("base_url") or "https://api.openai.com/v1").rstrip("/")
    return base + "/chat/completions"


def _tools_payload(tools_manifest: dict) -> list[dict]:
    out = []
    for t in tools_manifest.get("tools", []):
        props: dict[str, Any] = {}
        required: list[str] = []
        for p in t.get("params", []):
            ptype = p.get("type", "str")
            json_type = {"str": "string", "int": "integer", "float": "number",
                         "bool": "boolean"}.get(ptype, "object")
            props[p["name"]] = {"type": json_type}
            if p.get("required"):
                required.append(p["name"])
        out.append({"type": "function", "function": {
            "name": t["name"],
            "description": t.get("summary", ""),
            "parameters": {"type": "object", "properties": props, "required": required},
        }})
    return out


def stream_chat(cfg: dict, system: str, messages: list[dict],
                tools_manifest: dict) -> Iterator[tuple]:
    """连接 /chat/completions 流式接口，逐事件 yield StreamEvent。"""
    body = json.dumps({
        "model": cfg.get("model", ""),
        "messages": [{"role": "system", "content": system}] + list(messages),
        "tools": _tools_payload(tools_manifest),
        "stream": True,
    }, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        _endpoint(cfg), data=body, method="POST",
        headers={
            "Authorization": "Bearer " + cfg.get("api_key", ""),
            "Content-Type": "application/json",
        })
    resp = urllib.request.urlopen(req, timeout=CONNECT_TIMEOUT)
    tool_calls: dict[int, dict] = {}
    try:
        for raw in resp:
            line = raw.decode("utf-8", errors="replace").strip()
            if not line or not line.startswith("data:"):
                continue
            payload = line[len("data:"):].strip()
            if payload == "[DONE]":
                break
            try:
                chunk = json.loads(payload)
            except json.JSONDecodeError:
                continue
            choice = (chunk.get("choices") or [{}])[0]
            delta = choice.get("delta") or {}
            if delta.get("content"):
                yield ("delta", {"text": delta["content"]})
            for tc in delta.get("tool_calls") or []:
                idx = tc.get("index", 0)
                slot = tool_calls.setdefault(idx, {"id": "", "name": "", "arguments": ""})
                if tc.get("id"):
                    slot["id"] = tc["id"]
                fn = tc.get("function") or {}
                if fn.get("name"):
                    slot["name"] += fn["name"]
                if fn.get("arguments"):
                    slot["arguments"] += fn["arguments"]
            usage = chunk.get("usage")
            if usage:
                yield ("usage", {"input": usage.get("prompt_tokens", 0),
                                 "output": usage.get("completion_tokens", 0)})
    finally:
        resp.close()
    for idx in sorted(tool_calls):
        slot = tool_calls[idx]
        try:
            args = json.loads(slot["arguments"]) if slot["arguments"] else {}
        except json.JSONDecodeError:
            args = {}
        yield ("tool_call", {"id": slot["id"], "name": slot["name"], "args": args})
    yield ("done", {"reason": "end_turn"})


def make_adapter(cfg: dict):
    """兼容 loop 的 adapter 注入形态（stream_chat 绑定 cfg）。"""

    class _Bound:
        def stream_chat(self, _cfg, system, messages, tools_manifest):
            return stream_chat(cfg, system, messages, tools_manifest)

    return _Bound()

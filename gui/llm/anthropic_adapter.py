"""Anthropic Messages 流式适配器（stdlib urllib + 手写 SSE，零新依赖）。

stream_chat(cfg, system, messages, tools_manifest) -> Iterator[StreamEvent]
"""

from __future__ import annotations

import json
import urllib.request
from typing import Any, Iterator

CONNECT_TIMEOUT = 10
API_VERSION = "2023-06-01"


def _endpoint(cfg: dict) -> str:
    base = (cfg.get("base_url") or "https://api.anthropic.com").rstrip("/")
    return base + "/v1/messages"


def _to_anthropic_messages(messages: list[dict]) -> list[dict]:
    """OpenAI 形态 → Anthropic 形态：tool 结果映射为 user 角色的 tool_result 块。"""
    out: list[dict] = []
    for m in messages:
        role = m.get("role", "user")
        content = m.get("content", "")
        if role == "tool":
            out.append({"role": "user", "content": [{
                "type": "tool_result",
                "tool_use_id": m.get("tool_call_id", ""),
                "content": content,
            }]})
        elif role in ("assistant", "user"):
            out.append({"role": role, "content": content})
        # system 不进 messages（走独立字段）
    return out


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
        out.append({"name": t["name"], "description": t.get("summary", ""),
                    "input_schema": {"type": "object", "properties": props,
                                     "required": required}})
    return out


def stream_chat(cfg: dict, system: str, messages: list[dict],
                tools_manifest: dict) -> Iterator[tuple]:
    body = json.dumps({
        "model": cfg.get("model", ""),
        "system": system,
        "messages": _to_anthropic_messages(messages),
        "tools": _tools_payload(tools_manifest),
        "max_tokens": 8192,
        "stream": True,
    }, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        _endpoint(cfg), data=body, method="POST",
        headers={
            "x-api-key": cfg.get("api_key", ""),
            "anthropic-version": API_VERSION,
            "Content-Type": "application/json",
        })
    resp = urllib.request.urlopen(req, timeout=CONNECT_TIMEOUT)
    tool_uses: dict[int, dict] = {}
    stop_reason = "end_turn"
    usage_out = 0
    try:
        for raw in resp:
            line = raw.decode("utf-8", errors="replace").strip()
            if not line.startswith("data:"):
                continue
            payload = line[len("data:"):].strip()
            try:
                chunk = json.loads(payload)
            except json.JSONDecodeError:
                continue
            ctype = chunk.get("type", "")
            if ctype == "content_block_delta":
                delta = chunk.get("delta") or {}
                if delta.get("type") == "text_delta" and delta.get("text"):
                    yield ("delta", {"text": delta["text"]})
                elif delta.get("type") == "input_json_delta":
                    idx = chunk.get("index", 0)
                    slot = tool_uses.setdefault(idx, {"id": "", "name": "", "json": ""})
                    slot["json"] += delta.get("partial_json", "")
            elif ctype == "content_block_start":
                block = chunk.get("content_block") or {}
                if block.get("type") == "tool_use":
                    idx = chunk.get("index", 0)
                    slot = tool_uses.setdefault(idx, {"id": "", "name": "", "json": ""})
                    slot["id"] = block.get("id", "")
                    slot["name"] = block.get("name", "")
            elif ctype == "message_delta":
                if (chunk.get("delta") or {}).get("stop_reason"):
                    stop_reason = chunk["delta"]["stop_reason"]
                usage = chunk.get("usage") or {}
                usage_out = usage.get("output_tokens", usage_out)
                if usage_out:
                    yield ("usage", {"input": 0, "output": usage_out})
            elif ctype == "message_stop":
                break
    finally:
        resp.close()
    for idx in sorted(tool_uses):
        slot = tool_uses[idx]
        try:
            args = json.loads(slot["json"]) if slot["json"] else {}
        except json.JSONDecodeError:
            args = {}
        yield ("tool_call", {"id": slot["id"], "name": slot["name"], "args": args})
    yield ("done", {"reason": stop_reason})


def make_adapter(cfg: dict):
    class _Bound:
        def stream_chat(self, _cfg, system, messages, tools_manifest):
            return stream_chat(cfg, system, messages, tools_manifest)

    return _Bound()

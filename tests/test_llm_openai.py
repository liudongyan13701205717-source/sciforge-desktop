"""OpenAI 协议适配器 TDD：monkeypatch urlopen → 假 SSE 字节流。"""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from gui.llm import openai_adapter  # noqa: E402

CFG = {"api_key": "sk-test", "base_url": "https://api.example.com/v1",
       "model": "gpt-test"}


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def sse(*chunks: str) -> bytes:
    return "".join(c if c.endswith("\n\n") else c + "\n\n" for c in chunks).encode("utf-8")


def patch_urlopen(monkeypatch: pytest.MonkeyPatch, body: bytes, capture: dict) -> None:
    class Req:
        def __init__(self, url, **kw):
            capture["url"] = url
            capture["kw"] = kw

    def fake_urlopen(req, timeout=0):
        Req(req.full_url if hasattr(req, "full_url") else req,
            **(req.kwargs if hasattr(req, "kwargs") else {}))
        capture["headers"] = req.headers
        capture["data"] = req.data
        return FakeResp(body)

    monkeypatch.setattr(openai_adapter.urllib.request, "urlopen", fake_urlopen)


Deltas = [
    'data: {"choices":[{"delta":{"content":"你"}}]}',
    'data: {"choices":[{"delta":{"content":"好"}}]}',
    'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"c1","function":{"name":"list_disciplines","arguments":"{\\"lim"}}]}}]}',
    'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"function":{"arguments":"it\\": 3}"}}]}}]}',
    'data: {"choices":[{"delta":{}}],"usage":{"prompt_tokens":100,"completion_tokens":7}}',
    "data: [DONE]",
]


def test_stream_chat_parses_deltas_tool_calls_usage(monkeypatch):
    capture: dict[str, Any] = {}
    patch_urlopen(monkeypatch, sse(*Deltas), capture)
    events = list(openai_adapter.stream_chat(
        CFG, "sys", [{"role": "user", "content": "hi"}], {"tools": []}))
    kinds = [k for k, _ in events]
    assert kinds == ["delta", "delta", "usage", "tool_call", "done"]
    assert events[0] == ("delta", {"text": "你"})
    assert events[2] == ("usage", {"input": 100, "output": 7})
    assert events[3] == ("tool_call", {"id": "c1", "name": "list_disciplines",
                                       "args": {"limit": 3}})
    assert events[4] == ("done", {"reason": "end_turn"})


def test_request_body_and_headers(monkeypatch):
    capture: dict[str, Any] = {}
    patch_urlopen(monkeypatch, sse("data: [DONE]"), capture)
    list(openai_adapter.stream_chat(
        CFG, "sys prompt", [{"role": "user", "content": "hi"}],
        {"tools": [{"name": "t1", "summary": "s", "params": []}]}))
    assert capture["url"] == "https://api.example.com/v1/chat/completions"
    assert capture["headers"].get("Authorization") == "Bearer sk-test"
    body = json.loads(capture["data"].decode("utf-8"))
    assert body["model"] == "gpt-test"
    assert body["stream"] is True
    assert body["messages"][0] == {"role": "system", "content": "sys prompt"}
    assert body["tools"] == [{"type": "function", "function": {
        "name": "t1", "description": "s", "parameters": {"type": "object", "properties": {}, "required": []}}}]


def test_sse_lines_split_across_reads(monkeypatch):
    """SSE 分片到 read 边界也要能拼回事件。"""
    body = sse('data: {"choices":[{"delta":{"content":"a"}}]}', "data: [DONE]")
    capture: dict[str, Any] = {}

    class Trickle(io.BytesIO):
        def read(self, n=-1):
            data = super().read(7)  # 每次只给 7 字节
            return data

    def fake_urlopen(req, timeout=0):
        return Trickle(body)

    monkeypatch.setattr(openai_adapter.urllib.request, "urlopen", fake_urlopen)
    events = list(openai_adapter.stream_chat(CFG, "s", [], {"tools": []}))
    assert events[0] == ("delta", {"text": "a"})
    assert events[-1] == ("done", {"reason": "end_turn"})

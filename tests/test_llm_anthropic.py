"""Anthropic Messages 协议适配器 TDD：假 SSE（message_start / content_block / message_delta）。"""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from gui.llm import anthropic_adapter  # noqa: E402

CFG = {"api_key": "ak-test", "base_url": "https://api.anthropic.test",
       "model": "claude-test"}


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def sse(*chunks: str) -> bytes:
    return "".join(c if c.endswith("\n\n") else c + "\n\n" for c in chunks).encode("utf-8")


def patch_urlopen(monkeypatch, body: bytes, capture: dict) -> None:
    def fake_urlopen(req, timeout=0):
        capture["url"] = req.full_url
        capture["headers"] = req.headers
        capture["data"] = req.data
        return FakeResp(body)

    monkeypatch.setattr(anthropic_adapter.urllib.request, "urlopen", fake_urlopen)


CHUNKS = [
    'event: message_start\ndata: {"type":"message_start"}',
    'event: content_block_start\ndata: {"type":"content_block_start","index":0,"content_block":{"type":"text"}}',
    'event: content_block_delta\ndata: {"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"你好"}}',
    'event: content_block_delta\ndata: {"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"呀"}}',
    'event: content_block_start\ndata: {"type":"content_block_start","index":1,"content_block":{"type":"tool_use","id":"tu1","name":"list_disciplines"}}',
    'event: content_block_delta\ndata: {"type":"content_block_delta","index":1,"delta":{"type":"input_json_delta","partial_json":"{\\"lim"}}',
    'event: content_block_delta\ndata: {"type":"content_block_delta","index":1,"delta":{"type":"input_json_delta","partial_json":"it\\": 3}"}}',
    'event: content_block_stop\ndata: {"type":"content_block_stop","index":1}',
    'event: message_delta\ndata: {"type":"message_delta","delta":{"stop_reason":"tool_use"},"usage":{"output_tokens":7}}',
    'event: message_stop\ndata: {"type":"message_stop"}',
]


def test_stream_chat_parses_text_and_tool_use(monkeypatch):
    capture: dict = {}
    patch_urlopen(monkeypatch, sse(*CHUNKS), capture)
    events = list(anthropic_adapter.stream_chat(
        CFG, "sys", [{"role": "user", "content": "hi"}], {"tools": []}))
    kinds = [k for k, _ in events]
    assert kinds == ["delta", "delta", "usage", "tool_call", "done"]
    assert events[0] == ("delta", {"text": "你好"})
    assert events[2] == ("usage", {"input": 0, "output": 7})
    assert events[3] == ("tool_call", {"id": "tu1", "name": "list_disciplines",
                                       "args": {"limit": 3}})
    assert events[4] == ("done", {"reason": "tool_use"})


def test_headers_path_and_tools_payload(monkeypatch):
    capture: dict = {}
    patch_urlopen(monkeypatch, sse('event: message_stop\ndata: {"type":"message_stop"}'), capture)
    list(anthropic_adapter.stream_chat(
        CFG, "sys prompt",
        [{"role": "user", "content": "hi"},
         {"role": "assistant", "content": "prev"},
         {"role": "tool", "tool_call_id": "tu1", "content": "{\"n\":1}"}],
        {"tools": [{"name": "t1", "summary": "s", "params": [
            {"name": "q", "type": "str", "required": True},
            {"name": "n", "type": "int", "required": False}]}]}))
    assert capture["url"] == "https://api.anthropic.test/v1/messages"
    headers = {k.lower(): v for k, v in capture["headers"].items()}
    assert headers.get("x-api-key") == "ak-test"
    assert headers.get("anthropic-version") == "2023-06-01"
    body = json.loads(capture["data"].decode("utf-8"))
    assert body["model"] == "claude-test"
    assert body["system"] == "sys prompt"
    assert body["stream"] is True
    # tool 结果映射为 user 角色 tool_result 块
    assert body["messages"][-1] == {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "tu1", "content": "{\"n\":1}"}]}
    assert body["tools"] == [{"name": "t1", "description": "s", "input_schema": {
        "type": "object", "properties": {"q": {"type": "string"}, "n": {"type": "integer"}},
        "required": ["q"]}}]

"""A minimal MCP server over stdio exposing Bing RSS search. Standard library only.

Protocol: one JSON-RPC 2.0 message per line on stdin, one per line on stdout
(Content-Length framing is not required by current MCP stdio transports).
Anything written to stdout that is not a response would corrupt the stream, so
diagnostics go to stderr.

Run:  python server.py
Test: echo '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{...}}' | python server.py
"""

from __future__ import annotations

import json
import os
import sys
import time
import traceback

# Make the sibling module importable when launched from any working directory.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8")  # Windows console would otherwise default to GBK
sys.stderr.reconfigure(encoding="utf-8")

import bing_search  # noqa: E402

SERVER_INFO = {"name": "bing-rss-search", "version": "1.0.0"}
PROTOCOL = "2025-06-18"

TOOLS = [
    {
        "name": "bing_search",
        "title": "Bing search (RSS)",
        "description": (
            "Search the web with Bing and get titles, URLs and snippets. No API key. "
            "IMPORTANT: Bing's RSS output mostly matches the FIRST word of the query, so send short "
            "English keywords with the most distinctive word first (e.g. 'opencode mcp config', not "
            "'how do I configure mcp in opencode'). Do not write full sentences. Do not add quotes. "
            "Results are for personal, non-commercial use per Microsoft's notice in the feed."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "minLength": 1, "description": "Short English keywords; most distinctive word first."},
                "count": {"type": "integer", "minimum": 1, "maximum": 30, "description": "Number of results to return (default 10, max 30)."},
            },
            "required": ["query"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True},
    }
]


def _result(text: str, is_error: bool = False) -> dict:
    content = [{"type": "text", "text": text}]
    return {"content": content, "isError": True} if is_error else {"content": content}


def handle(msg: dict) -> dict | None:
    method = msg.get("method")
    msg_id = msg.get("id")
    has_id = "id" in msg
    params = msg.get("params") or {}

    # Notifications have no id and must not be answered.
    if not has_id:
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0", "id": msg_id,
            "result": {
                "protocolVersion": (params.get("protocolVersion") or PROTOCOL),
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": SERVER_INFO,
                "instructions": (
                    "Use bing_search for web search. Send short English keywords with the most "
                    "distinctive word first; Bing RSS mostly matches the first word."
                ),
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": TOOLS}}
    if method == "resources/list":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {"resources": []}}
    if method == "prompts/list":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {"prompts": []}}

    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        if name != "bing_search":
            return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32602, "message": f"unknown tool: {name}"}}
        query = args.get("query")
        if not isinstance(query, str) or not query.strip():
            return {"jsonrpc": "2.0", "id": msg_id, "result": _result("query must be a non-empty string", is_error=True)}
        count = args.get("count", 10)
        if not isinstance(count, int) or isinstance(count, bool) or count < 1:
            return {"jsonrpc": "2.0", "id": msg_id, "result": _result("count must be a positive integer", is_error=True)}
        t0 = time.time()
        try:
            results = bing_search.search(query, count)
        except bing_search.SearchError as e:
            return {"jsonrpc": "2.0", "id": msg_id, "result": _result(f"Search failed: {e}", is_error=True)}
        return {"jsonrpc": "2.0", "id": msg_id, "result": _result(bing_search.format_results(query.strip(), results, time.time() - t0))}

    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32601, "message": f"method not found: {method}"}}


def main() -> int:
    for raw in sys.stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            msg = json.loads(raw)
        except json.JSONDecodeError:
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}) + "\n")
            sys.stdout.flush()
            continue
        try:
            reply = handle(msg)
        except Exception:
            # Never let a bug leak a traceback onto stdout; that would break the client's parser.
            sys.stderr.write(traceback.format_exc())
            reply = {"jsonrpc": "2.0", "id": msg.get("id"), "error": {"code": -32603, "message": "internal error"}}
        if reply is not None:
            sys.stdout.write(json.dumps(reply, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

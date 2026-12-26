"""End-to-end test of the bing-rss-search MCP server over stdio, the way an MCP client drives it."""
import json, subprocess, sys, os

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(HERE, "server.py")


def drive(messages, timeout=40):
    p = subprocess.run([sys.executable, "-X", "utf8", SERVER], input="".join(json.dumps(m) + "\n" for m in messages),
                       capture_output=True, text=True, encoding="utf-8", timeout=timeout)
    out = [json.loads(l) for l in p.stdout.splitlines() if l.strip()]
    return p.returncode, out, p.stderr


ok = fail = 0
def check(name, cond, detail=""):
    global ok, fail
    ok += cond; fail += (not cond)
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))


print("== 1. handshake + listing ==")
rc, out, err = drive([
    {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}},
    {"jsonrpc": "2.0", "method": "notifications/initialized"},          # notification: must NOT get a reply
    {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    {"jsonrpc": "2.0", "id": 3, "method": "ping"},
])
check("exit code 0", rc == 0, err[-300:])
check("exactly 3 replies (notification unanswered)", len(out) == 3, f"got {len(out)}")
check("ids echo back in order", [o.get("id") for o in out] == [1, 2, 3])
init = out[0]["result"]
check("protocolVersion echoed", init.get("protocolVersion") == "2025-06-18", str(init)[:200])
check("serverInfo.name", init.get("serverInfo", {}).get("name") == "bing-rss-search")
check("tools/list has 1 tool named bing_search", [t["name"] for t in out[1]["result"]["tools"]] == ["bing_search"])
tool = out[1]["result"]["tools"][0]
check("tool is marked readOnly + non-destructive", tool["annotations"].get("readOnlyHint") is True and tool["annotations"].get("destructiveHint") is False)
check("inputSchema requires query", tool["inputSchema"]["required"] == ["query"])
check("ping -> empty result", out[2]["result"] == {})
check("stderr is clean (no stray output)", err.strip() == "", err[-200:])

print("== 2. a real search ==")
rc, out, err = drive([
    {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}},
    {"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "bing_search", "arguments": {"query": "opencode mcp config", "count": 5}}},
])
res = out[-1]["result"]
text = res["content"][0]["text"]
check("isError is falsy", not res.get("isError"))
check("returns 5 numbered results", all(f"\n{i}. " in "\n" + text or text.startswith(f"{i}. ") for i in range(1, 6)), text[:300])
check("first hit is on topic (opencode)", "opencode.ai" in text.lower(), text[:200])
check("has a URL line", "https://" in text)

print("== 3. bad input is reported as a tool error, not a crash ==")
cases = [
    ("empty query",      {"name": "bing_search", "arguments": {"query": "   "}}),
    ("missing query",    {"name": "bing_search", "arguments": {}}),
    ("count as string",  {"name": "bing_search", "arguments": {"query": "x", "count": "5"}}),
    ("count is bool",    {"name": "bing_search", "arguments": {"query": "x", "count": True}}),
    ("unknown tool",     {"name": "nope", "arguments": {}}),
]
for label, params in cases:
    rc, out, err = drive([
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}},
        {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": params},
    ])
    r = out[-1]
    if label == "unknown tool":
        check(f"{label} -> JSON-RPC error -32602", r.get("error", {}).get("code") == -32602, str(r)[:150])
    else:
        check(f"{label} -> isError result with a reason", r.get("result", {}).get("isError") is True and len(r["result"]["content"][0]["text"]) > 8, str(r)[:150])
    check(f"{label} -> process still exits 0", rc == 0)

print("== 4. garbage on stdin does not kill the server ==")
p = subprocess.run([sys.executable, "-X", "utf8", SERVER], input="this is not json\n" + json.dumps({"jsonrpc": "2.0", "id": 2, "method": "ping"}) + "\n",
                   capture_output=True, text=True, encoding="utf-8", timeout=30)
out = [json.loads(l) for l in p.stdout.splitlines() if l.strip()]
check("parse error reported with code -32700", out[0].get("error", {}).get("code") == -32700, str(out[:1]))
check("server keeps going and answers the next message", out[1].get("id") == 2 and out[1]["result"] == {})

print(f"\n{ok} passed, {fail} failed")
sys.exit(1 if fail else 0)

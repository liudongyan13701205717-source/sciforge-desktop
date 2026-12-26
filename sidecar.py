"""sciforge-desktop Python sidecar：本地 HTTP API（Electron 渲染进程 ← → 内核）。

零依赖 http.server；复用 gui.tool_registry 的 dispatch 与 stores。
端点：
  GET /health                      → {"status": "ok"}
  GET /manifest                    → 工具清单
  POST /dispatch {"name","args"}   → 工具执行
  GET /sessions                    → 会话列表
  GET /session/<id>                → 会话内容
"""
from __future__ import annotations

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

if not getattr(sys, "frozen", False):
    # 开发态：仓库根在两级之上（sidecar.py 位于仓根）
    REPO_ROOT = Path(__file__).resolve().parent
    sys.path.insert(0, str(REPO_ROOT))


def _json_bytes(obj) -> bytes:
    return json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8")


# T43：LLM 对话循环事件流（后台线程跑 run_agent_turn，事件累积供轮询）
_EVENTS: list[dict] = []
_EVENTS_LOCK = threading.Lock()
_AGENT_THREADS: list = []


def _run_chat(message: str) -> None:
    """后台跑一轮 agent 对话，事件追加到 _EVENTS。"""
    from gui import tool_registry as tr

    def _emit(ev):
        with _EVENTS_LOCK:
            _EVENTS.append(ev)

    try:
        cfg_path = Path.home() / ".sciforge-desktop" / "config.json"
        cfg = {}
        if cfg_path.is_file():
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        if not cfg.get("api_key"):
            _emit({"kind": "assistant_text",
                   "text": "（sidecar）未配置 LLM API key。请在 ~/.sciforge-desktop/config.json "
                           "填 provider/base_url/api_key/model 后重启 sidecar。"})
            return
        history = [{"t": "user", "text": message}]
        from gui.llm.loop import run_agent_turn
        new_entries = run_agent_turn(
            cfg, tr.runtime_manifest(), history,
            lambda name, args: tr.dispatch(name, args),
            lambda ev: _emit(ev[1] if len(ev) > 1 else {"kind": str(ev[0])}),
            threading.Event())
        for e in new_entries:
            _emit(e)
    except Exception as e:  # noqa: BLE001
        _emit({"kind": "error", "text": f"{type(e).__name__}: {str(e)[:150]}"})


class Handler(BaseHTTPRequestHandler):
    def _send(self, obj, code: int = 200) -> None:
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(_json_bytes(obj))

    def log_message(self, *args) -> None:  # 静默
        pass

    def do_GET(self) -> None:
        from gui import tool_registry as tr
        from sessions import session_store

        path, _, query = self.path.partition("?")
        try:
            if path == "/health":
                self._send({"status": "ok"})
            elif path == "/manifest":
                self._send(tr.runtime_manifest())
            elif path == "/config":
                from pathlib import Path as _P
                cfg_p = _P.home() / ".sciforge-desktop" / "oc-config.json"
                self._send(json.loads(cfg_p.read_text(encoding="utf-8"))
                           if cfg_p.is_file() else {})
            elif path == "/config" and query.startswith("set="):
                from pathlib import Path as _P
                import urllib.parse as _up
                cfg_p = _P.home() / ".sciforge-desktop" / "oc-config.json"
                cfg_p.parent.mkdir(parents=True, exist_ok=True)
                cfg_p.write_text(_up.unquote(query[4:]), encoding="utf-8")
                self._send({"ok": True})
            elif path == "/events":
                query = self.path.partition("?")[2]
                since = int(query.split("=")[1]) if "since=" in query else 0
                with _EVENTS_LOCK:
                    events = list(_EVENTS[since:])
                self._send({"events": events, "next": since + len(events),
                            "total": len(_EVENTS)})
            elif path == "/sessions":
                self._send({"sessions": session_store.list_sessions()})
            elif path.startswith("/session/"):
                doc = session_store.load_session(path.rsplit("/", 1)[1])
                self._send(doc if doc else {"error": "not found"})
            else:
                self._send({"error": f"unknown path {path}"}, 404)
        except Exception as e:  # noqa: BLE001
            self._send({"error": f"{type(e).__name__}: {e}"}, 500)

    def do_POST(self) -> None:
        from gui import tool_registry as tr

        path = self.path.split("?")[0]
        try:
            n = int(self.headers.get("Content-Length", 0))
            payload = json.loads(self.rfile.read(n) or b"{}")
        except (ValueError, json.JSONDecodeError) as e:
            self._send({"error": f"bad body: {e}"}, 400)
            return
        try:
            if path == "/sessions":
                from sessions import session_store
                sid = str(payload.get("session_id") or "").strip()
                name = str(payload.get("name") or "").strip()
                if not sid:
                    sid = session_store.create_session(name or "新对话")
                data = payload.get("data") or {"messages": payload.get("messages", [])}
                session_store.save_session(sid, {"name": name or sid, "data": data})
                self._send({"ok": True, "session_id": sid})
            elif path == "/chat":
                msg = str(payload.get("message") or "").strip()
                if not msg:
                    self._send({"error": "message 为空"}, 400)
                    return
                t = threading.Thread(target=_run_chat, args=(msg,), daemon=True)
                t.start()
                _AGENT_THREADS.append(t)
                self._send({"ok": True, "poll": "/events"})
            elif path == "/config":
                from pathlib import Path as _P
                cfg_p = _P.home() / ".sciforge-desktop" / "oc-config.json"
                cfg_p.parent.mkdir(parents=True, exist_ok=True)
                cfg_p.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
                self._send({"ok": True})
            elif path == "/dispatch":
                self._send(tr.dispatch(str(payload.get("name", "")),
                                       payload.get("args") or {}))
            else:
                self._send({"error": f"unknown path {path}"}, 404)
        except Exception as e:  # noqa: BLE001
            self._send({"error": f"{type(e).__name__}: {e}"}, 500)


def main() -> None:
    port = 8791
    for i, a in enumerate(sys.argv):
        if a == "--port" and i + 1 < len(sys.argv):
            port = int(sys.argv[i + 1])
    server = HTTPServer(("127.0.0.1", port), Handler)
    print(f"sciforge sidecar on http://127.0.0.1:{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()

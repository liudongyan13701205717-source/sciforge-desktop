"""sciforge 桌面客户端命令行入口。"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence


def _cmd_serve(args: argparse.Namespace) -> int:
    """serve 子命令：本地 HTTP sidecar（Electron 渲染进程 ← → 内核）。"""
    import sidecar as _sidecar_module
    import threading

    port = getattr(args, "port", 8791)
    t = threading.Thread(
        target=lambda: _sidecar_module.main.__wrapped__()
        if hasattr(_sidecar_module.main, "__wrapped__") else _sidecar_module.main(),
        daemon=True)
    # sidecar.main 直接读 sys.argv——改为经其模块级 main(port) 形式：
    import importlib
    sc = importlib.import_module("sidecar")
    t = threading.Thread(
        target=lambda: HTTPServer(("127.0.0.1", port), sc.Handler).serve_forever(),
        daemon=True)
    t.start()
    print(f"sciforge sidecar on http://127.0.0.1:{port}", flush=True)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        return 0


import time  # noqa: E402
from http.server import HTTPServer  # noqa: E402


def _cmd_sessions(args: argparse.Namespace) -> int:
    """sessions 子命令：列出本地会话。"""
    from sessions.session_store import list_sessions

    sessions = list_sessions()
    if not sessions:
        print("（暂无会话）")
        return 0
    for s in sessions:
        print(f"{s['session_id']}\t{s['name']}\t{s['created_at']}")
    return 0


def _cmd_gui(args: argparse.Namespace) -> int:
    """gui 子命令：打开桌面窗口（PySide6 懒加载）。"""
    from gui.main_window import main as gui_main

    return gui_main()


def _cmd_tools(args: argparse.Namespace) -> int:
    """tools 子命令：列出 agent 基础工具。"""
    from agent.tools import TOOL_REGISTRY

    for name, fn in TOOL_REGISTRY.items():
        doc = (fn.__doc__ or "").strip().splitlines()
        print(f"{name}\t{doc[0] if doc else ''}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    """构建命令行参数解析器。"""
    parser = argparse.ArgumentParser(
        prog="sciforge-desktop",
        description="sciforge 桌面客户端",
    )
    sub = parser.add_subparsers(dest="command", required=False)
    p_serve = sub.add_parser("serve", help="启动本地 sidecar HTTP 服务")
    p_serve.add_argument("--port", type=int, default=8791)
    sub.add_parser("sessions", help="列出本地会话")
    sub.add_parser("tools", help="列出 agent 基础工具")
    sub.add_parser("gui", help="打开桌面窗口（默认，无参数启动）")
    parser.set_defaults(command="gui")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """命令行入口，返回进程退出码。"""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "serve":
        return _cmd_serve(args)
    if args.command == "sessions":
        return _cmd_sessions(args)
    if args.command == "tools":
        return _cmd_tools(args)
    if args.command == "gui":
        return _cmd_gui(args)
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
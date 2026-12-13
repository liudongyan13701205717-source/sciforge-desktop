"""QWebChannel 桥：把 registry / chat_log / session_store 暴露给前端（T15 Task 3）。

契约（plans/2026-10-11-t15-codex-ui.md 附录）：
- 信号 manifestReady / sessionsReady / sessionLoaded / appendEvent /
  stateChanged，payload 一律是 json.dumps(..., ensure_ascii=False) 字符串；
- appendEvent.kind: user | assistant_delta | assistant_text | tool_status |
  tool_card | approval | notice（本任务只用 tool_status / tool_card）；
- 槽 bootstrap() / runTool(name, args_json)（本任务范围，其余槽后续任务补）；
- 工具执行跑 QThreadPool，结果一律经信号回主线程，禁止工作线程直调 JS；
- 模块顶层零 PySide6 导入，沿用 main_window 的懒加载模式，
  未安装 PySide6 的环境可安全导入本模块。
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from gui import tool_registry  # noqa: E402
from sessions import session_store  # noqa: E402


def _dumps(payload: Any) -> str:
    """跨桥 payload 统一序列化（ensure_ascii=False，防 GBK 乱码）。"""
    return json.dumps(payload, ensure_ascii=False, default=str)


def _first_line(text: Any) -> str:
    """取字符串首行（错误状态行只显示一行）。"""
    for line in str(text).splitlines():
        if line.strip():
            return line.strip()
    return "失败"


def _create_backend_class() -> type:
    """延迟导入 PySide6 并构造 Backend(QObject)（信号槽桥）。"""
    from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot

    class _ToolRunner(QRunnable):
        """在线程池里跑 dispatch，结果经 appendEvent 信号回主线程。

        信号从工作线程 emit 时 Qt 自动排队到接收者所在线程，
        因此这里不需要、也不能直接操作前端。
        """

        def __init__(self, backend: "Backend", name: str, args: dict) -> None:
            super().__init__()
            self._backend = backend
            self._name = name
            self._args = args

        def run(self) -> None:
            started = time.perf_counter()
            res = tool_registry.dispatch(self._name, self._args)
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            self._backend.emit_tool_done(self._name, self._args, res, elapsed_ms)

    class Backend(QObject):
        """暴露给 QWebChannel 的后端对象（JS 侧 new QWebChannel(...).objects.backend）。"""

        manifestReady = Signal(str)
        sessionsReady = Signal(str)
        sessionLoaded = Signal(str)
        appendEvent = Signal(str)
        stateChanged = Signal(str)

        def __init__(self, parent: Any = None) -> None:
            super().__init__(parent)
            self._pool = QThreadPool(self)
            self._busy = False

        # ---- 内部：事件发射 ----

        def emit_event(self, payload: dict) -> None:
            """发一条 appendEvent（payload 整体序列化）。"""
            self.appendEvent.emit(_dumps(payload))

        def emit_tool_done(self, name: str, args: dict, res: dict,
                           elapsed_ms: int) -> None:
            """工具跑完：先状态行，再工具卡片（可被工作线程调用）。"""
            ok = bool(res.get("ok"))
            status = f"✓ 完成 · {elapsed_ms}ms" if ok else f"✗ {_first_line(res.get('error', ''))}"
            self.emit_event({"kind": "tool_status", "name": name, "status": status})
            card: dict[str, Any] = {
                "kind": "tool_card",
                "name": name,
                "args": args,
                "ok": ok,
                "ms": elapsed_ms,
            }
            if ok:
                card["result"] = res.get("result")
            else:
                card["error"] = res.get("error")
            self.emit_event(card)
            self._set_busy(False)

        def _set_busy(self, value: bool) -> None:
            self._busy = value
            self.stateChanged.emit(_dumps({"busy": value}))

        # ---- 槽 ----

        @Slot()
        def bootstrap(self) -> None:
            """前端加载完成后拉取 manifest 与会话列表。"""
            self.manifestReady.emit(_dumps(tool_registry.load_manifest()))
            self.sessionsReady.emit(_dumps(session_store.list_sessions()))
            self._set_busy(False)

        @Slot(str, str)
        def runTool(self, name: str, args_json: str) -> None:
            """执行工具：args_json 为 JSON 字符串，结果经 appendEvent 异步回传。"""
            try:
                args = json.loads(args_json) if args_json.strip() else {}
                if not isinstance(args, dict):
                    raise ValueError("参数必须是 JSON 对象")
            except (ValueError, TypeError) as e:
                self.emit_event({"kind": "tool_status", "name": name,
                                 "status": f"✗ 参数解析失败: {e}"})
                return
            if tool_registry.tool_entry(name) is None:
                self.emit_event({"kind": "tool_status", "name": name,
                                 "status": f"✗ 未知工具: {name}"})
                return
            self.emit_event({"kind": "tool_status", "name": name,
                             "status": f"Running · {name}"})
            self._set_busy(True)
            self._pool.start(_ToolRunner(self, name, args))

        # ---- 辅助 ----

        def wait_for_idle(self, msec: int = 30000) -> bool:
            """等待线程池排空（测试与关闭前用）。"""
            return self._pool.waitForDone(msec)

        @property
        def busy(self) -> bool:
            """当前是否有工具在跑（状态行用）。"""
            return self._busy

    return Backend


class Backend:
    """桥门面（QObject 子类，PySide6 懒加载）。

    首次实例化时才导入 PySide6 并创建真正的信号槽类，
    因此本模块可在未安装 PySide6 的环境中安全导入。
    """

    _impl: type | None = None

    def __new__(cls, *args: Any, **kwargs: Any) -> Any:
        if cls._impl is None:
            cls._impl = _create_backend_class()
        return cls._impl(*args, **kwargs)

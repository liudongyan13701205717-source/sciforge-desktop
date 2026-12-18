"""sciforge 桌面客户端主窗口（PySide6 + QWebEngineView）。

PySide6 仅 Python 3.12 有可用 wheel；本模块顶层不导入 PySide6，
真正的窗口类在首次实例化时创建，保证未安装 PySide6 的环境
（如 3.14 系统 Python）可安全导入本模块。
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

def _resource_root() -> Path:
    """冻结态=exe 同级的 _internal（PyInstaller add-data 落点）；开发态=gui/。"""
    import sys
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "_internal" / "gui"
    return Path(__file__).resolve().parent


WEB_DIR = _resource_root() / "web"


def _create_main_window_class() -> type:
    """延迟导入 PySide6 并构造主窗口类（QWebEngineView 加载前端）。"""
    from PySide6.QtCore import QUrl
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWidgets import QMainWindow

    class MainWindow(QMainWindow):
        """sciforge 桌面客户端主窗口：全屏 QWebEngineView。"""

        def __init__(self) -> None:
            super().__init__()
            self.setWindowTitle("sciforge 桌面客户端")
            self.resize(1280, 800)
            self.session_id: str | None = None
            self.chat_log: list[dict[str, Any]] = []
            self._build_menu_bar()
            self._build_body()

        def _build_menu_bar(self) -> None:
            """构建 File 菜单栏。"""
            menubar = self.menuBar()
            file_menu = menubar.addMenu("文件(&F)")
            file_menu.addAction("退出(&Q)", self.close)

        def _build_body(self) -> None:
            """QWebEngineView 加载前端 index.html，并接入 QWebChannel bridge。"""
            self.view = QWebEngineView()
            index = WEB_DIR / "index.html"
            self.view.setUrl(QUrl.fromLocalFile(str(index)))
            self.setCentralWidget(self.view)
            self._wire_bridge()

        def _wire_bridge(self) -> None:
            """把 Backend 注册进 QWebChannel（JS 侧经 qt.webChannelTransport 调用）。"""
            from PySide6.QtWebChannel import QWebChannel

            from gui.bridge import Backend

            self.backend = Backend()
            self.channel = QWebChannel(self)
            self.channel.registerObject("backend", self.backend)
            self.view.page().setWebChannel(self.channel)

        def closeEvent(self, event: Any) -> None:
            """关闭前等线程池排空（避免工具线程写坏会话），再保存会话。"""
            backend = getattr(self, "backend", None)
            if backend is not None:
                backend.wait_for_idle(5000)
            if self.session_id is not None and self.chat_log:
                from sessions.session_store import save_session

                save_session(self.session_id, {"chat_log": self.chat_log})
            event.accept()

    return MainWindow


class MainWindow:
    """主窗口门面（QMainWindow 子类，PySide6 懒加载）。

    首次实例化时才导入 PySide6 并创建真正的窗口子类，
    因此本模块可在未安装 PySide6 的环境中安全导入。
    """

    _impl: type | None = None

    def __new__(cls, *args: Any, **kwargs: Any) -> Any:
        if cls._impl is None:
            cls._impl = _create_main_window_class()
        return cls._impl(*args, **kwargs)


def main() -> int:
    """创建 QApplication 并显示主窗口，返回事件循环退出码。"""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts, True)
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

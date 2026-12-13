"""GUI 冒烟：启动主窗口 5 秒，确认进程存活后关闭。

用法：.venv/Scripts/python.exe scripts/smoke_gui.py
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PYTHON = REPO_ROOT / ".venv" / "Scripts" / "python.exe"


def main() -> int:
    """子进程启动 GUI，5 秒后检查存活并终止。"""
    if not PYTHON.exists():
        print(f"未找到虚拟环境 Python：{PYTHON}")
        return 1
    proc = subprocess.Popen(
        [str(PYTHON), "-c", "from gui.main_window import main; raise SystemExit(main())"],
        cwd=REPO_ROOT,
    )
    time.sleep(5)
    if proc.poll() is not None:
        print(f"GUI 进程提前退出，退出码 {proc.returncode}")
        return 1
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
    print("GUI 冒烟通过：窗口存活 5 秒")
    return 0


if __name__ == "__main__":
    sys.exit(main())

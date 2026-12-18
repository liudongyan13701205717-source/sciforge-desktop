# -*- coding: utf-8 -*-
"""PyInstaller onedir 打包（T20 Task 1）。供本机与 CI 共用。

用法：python scripts/build_pyinstaller.py [--dist dist]
产物：dist/sciforge-desktop/（onedir，含 sciforge-desktop.exe）
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
APP_NAME = "sciforge-desktop"
ENTRY = REPO / "cli" / "main.py"

# 显式 hiddenimports：静态分析扫不到的动态导入链
HIDDEN = [
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebChannel",
    "core.formal.lean",
    "core.science.sources",
    "sciforge",
]
# 数据文件：gui/web 全部 + 无（tools_manifest 在 gui/web 内）
DATAS = [
    (str(REPO / "gui" / "web"), "gui/web"),
]
# 排除的模块（减体积，均不在运行链上）
EXCLUDES = [
    "pytest", "setuptools", "pkg_resources", "tkinter",
    "pyinstaller", "distutils",
]


def build(dist_dir: Path) -> int:
    args = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean",
        "--name", APP_NAME,
        "--distpath", str(dist_dir),
        "--workpath", str(REPO / "build" / "pyinstaller"),
        "--specpath", str(REPO / "build"),
        "--windowed",
        "--hidden-import", " --hidden-import ".join(HIDDEN),
    ]
    for src, dst in DATAS:
        args += ["--add-data", f"{src}{os.pathsep}{dst}"]
    for mod in EXCLUDES:
        args += ["--exclude-module", mod]
    args.append(str(ENTRY))
    print("PyInstaller:", " ".join(args[:12]), "…")
    return subprocess.call(args)


def smoke(exe: Path) -> int:
    """启动冒烟：后台起 exe，5 秒后进程仍在即算通过（gui 窗口）。"""
    import time
    proc = subprocess.Popen([str(exe), "gui"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(5)
    alive = proc.poll() is None
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
    print("smoke alive:", alive)
    return 0 if alive else 1


if __name__ == "__main__":
    import os
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", default=str(REPO / "dist"))
    ap.add_argument("--smoke", action="store_true", help="构建后跑启动冒烟")
    ns = ap.parse_args()
    rc = build(Path(ns.dist))
    if rc != 0:
        sys.exit(rc)
    exe = Path(ns.dist) / APP_NAME / f"{APP_NAME}.exe"
    print("built:", exe)
    if ns.smoke and exe.is_file():
        sys.exit(smoke(exe))

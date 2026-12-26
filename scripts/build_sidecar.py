# -*- coding: utf-8 -*-
"""PyInstaller 打包 Python sidecar（Electron 版后端）：sciforge-sidecar.exe。

用法：python scripts/build_sidecar.py [--dist dist/sidecar]
产出：<dist>/sciforge-sidecar.exe（单文件，控制台程序；Electron main.js spawn 它并传 --port）。
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
APP_NAME = "sciforge-sidecar"
ENTRY = REPO / "sidecar_entry.py"

HIDDEN = [
    "core.formal.lean",
    "core.science.sources",
    "sciforge",
]
# sidecar 运行时读 manifest（gui/web/tools_manifest.json）
DATAS = [
    (str(REPO / "gui" / "web" / "tools_manifest.json"), "gui/web"),
]
EXCLUDES = [
    "pytest", "setuptools", "pkg_resources", "tkinter",
    "pyinstaller", "distutils", "PySide6",
]


def build(dist_dir: Path) -> int:
    args = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onefile",
        "--name", APP_NAME,
        "--distpath", str(dist_dir),
        "--workpath", str(REPO / "build" / "pyinstaller-sidecar"),
        "--specpath", str(REPO / "build"),
        "--console",
    ]
    for mod in HIDDEN:
        args += ["--hidden-import", mod]
    for src, dst in DATAS:
        args += ["--add-data", f"{src}{os.pathsep}{dst}"]
    for mod in EXCLUDES:
        args += ["--exclude-module", mod]
    args.append(str(ENTRY))
    print("PyInstaller:", " ".join(args[:10]), "…")
    return subprocess.call(args)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", default=str(REPO / "dist" / "sidecar"))
    a = ap.parse_args()
    dist = Path(a.dist)
    rc = build(dist)
    if rc == 0:
        exe = dist / f"{APP_NAME}.exe"
        size = exe.stat().st_size / 1048576 if exe.is_file() else 0
        print(f"built: {exe} ({size:.0f} MB)")
    return rc


if __name__ == "__main__":
    sys.exit(main())

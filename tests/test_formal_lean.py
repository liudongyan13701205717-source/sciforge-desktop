"""Lean 4 形式化验证模块测试（离线确定性；真实 Lean 校验单独标记）。"""

from __future__ import annotations

import json
from pathlib import Path


from sciforge.formal import lean as lean_mod


def test_find_lean_marker_file(monkeypatch, tmp_path):
    """T20：标记文件 ~/.sciforge-desktop/toolchains/installed.json 点名的 lean 优先。"""
    marker = tmp_path / "installed.json"
    lean_path = tmp_path / "lean-4.36.0" / "bin" / "lean.exe"
    lean_path.parent.mkdir(parents=True)
    lean_path.write_bytes(b"fake")
    marker.write_text(json.dumps({"lean": str(lean_path)}), encoding="utf-8")
    monkeypatch.setattr(lean_mod, "_marker_path", lambda: marker)
    monkeypatch.setattr(lean_mod.shutil, "which", lambda n: None)
    r = lean_mod.find_lean()
    assert r == str(lean_path)


def test_find_lean_no_marker_falls_through(monkeypatch, tmp_path):
    marker = tmp_path / "installed.json"
    monkeypatch.setattr(lean_mod, "_marker_path", lambda: marker)
    monkeypatch.setattr(lean_mod.shutil, "which", lambda n: None)
    monkeypatch.setattr(Path, "home", lambda: tmp_path, raising=True)
    # 无标记、无 elan → None（原 PATH 分支已被 which=None 掐掉）
    assert lean_mod.find_lean() is None

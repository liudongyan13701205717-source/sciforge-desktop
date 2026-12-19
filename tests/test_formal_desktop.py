"""桌面端 Lean4 投影与 manifest 集成测试。"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parent.parent
_MANIFEST = json.loads((_REPO / "gui" / "web" / "tools_manifest.json").read_text(encoding="utf-8"))


def test_core_formal_projected():
    """core/formal 已投影且与源仓逐字节一致。"""
    src = _REPO.parent / "sciforge" / "sciforge" / "formal" / "lean.py"
    dst = _REPO / "core" / "formal" / "lean.py"
    assert dst.is_file()
    if not src.is_file():
        pytest.skip("CI/单仓环境下源仓不在兄弟目录，跳过字节比对")
    def sha(p):
        return hashlib.sha256(p.read_bytes()).hexdigest()
    assert sha(dst) == sha(src)


def test_core_formal_importable_and_dispatchable():
    from core.formal.lean import LEAN_CAPABLE_DISCIPLINES, find_lean, is_lean_capable

    assert isinstance(LEAN_CAPABLE_DISCIPLINES, frozenset)
    assert is_lean_capable("mathematics") is True
    assert find_lean() is None or isinstance(find_lean(), str)


def test_manifest_has_lean_tools():
    names = {t["name"] for t in _MANIFEST["tools"]}
    assert {"lean_check", "lean_scaffold", "lean_capable_disciplines"} <= names
    assert len(_MANIFEST["tools"]) == 124


def test_lean_check_needs_approval():
    t = next(t for t in _MANIFEST["tools"] if t["name"] == "lean_check")
    assert t["needs_approval"] is True
    assert t["group"] == "形式化验证"

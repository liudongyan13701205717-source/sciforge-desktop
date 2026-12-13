"""桌面端 Lean4 投影与 manifest 集成测试。"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

_REPO = Path(__file__).resolve().parent.parent
_MANIFEST = json.loads((_REPO / "gui" / "web" / "tools_manifest.json").read_text(encoding="utf-8"))


def test_core_formal_projected():
    """core/formal 已投影且与源仓逐字节一致。"""
    src = _REPO.parent / "sciforge" / "sciforge" / "formal" / "lean.py"
    dst = _REPO / "core" / "formal" / "lean.py"
    assert dst.is_file() and src.is_file()
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()  # noqa: E731
    assert sha(dst) == sha(src)


def test_core_formal_importable_and_dispatchable():
    from core.formal.lean import LEAN_CAPABLE_DISCIPLINES, find_lean, is_lean_capable

    assert isinstance(LEAN_CAPABLE_DISCIPLINES, frozenset)
    assert is_lean_capable("mathematics") is True
    assert find_lean() is None or isinstance(find_lean(), str)


def test_manifest_has_lean_tools():
    names = {t["name"] for t in _MANIFEST["tools"]}
    assert {"lean_check", "lean_scaffold", "lean_capable_disciplines"} <= names
    assert len(_MANIFEST["tools"]) == 78


def test_lean_check_needs_approval():
    t = next(t for t in _MANIFEST["tools"] if t["name"] == "lean_check")
    assert t["needs_approval"] is True
    assert t["group"] == "形式化验证"

"""桥的论文工作台槽测试（T17 Task 1）：学科校验 + paper_panel 事件。"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from gui import bridge, tool_registry  # noqa: E402

pytest.importorskip("PySide6.QtCore")

from PySide6.QtCore import QCoreApplication  # noqa: E402


class Recorder:
    def __init__(self, backend: Any) -> None:
        self.events: list[dict] = []
        backend.appendEvent.connect(lambda p: self.events.append(json.loads(p)))

    def of_kind(self, kind: str) -> list[dict]:
        return [e for e in self.events if e["kind"] == kind]


@pytest.fixture()
def app() -> Any:
    inst = QCoreApplication.instance()
    if inst is None:
        inst = QCoreApplication([])
    return inst


@pytest.fixture()
def backend(app: Any) -> Any:
    return bridge.Backend()


@pytest.fixture()
def rec(backend: Any, monkeypatch: pytest.MonkeyPatch) -> Recorder:
    return Recorder(backend)


def _pump(app: Any, backend: Any) -> None:
    backend.wait_for_idle(30000)
    for _ in range(50):
        app.processEvents()


FAKE_DISCIPLINE = {
    "name": "mathematics",
    "paper_types": {"research": ["abstract", "introduction", "main content", "conclusion", "references"]},
    "key_venues": ("Annals of Mathematics",),
    "formal_lean": True,
}


def test_open_paper_panel_unknown_discipline(app, backend, rec, monkeypatch):
    monkeypatch.setattr(tool_registry, "dispatch",
                        lambda name, args: {"ok": False, "error": f"未知学科: {args.get('name')}"})
    backend.openPaperPanel("nonexistent_xyz")
    _pump(app, backend)
    errs = rec.of_kind("error")
    assert errs and "未知学科" in errs[0]["text"]
    assert rec.of_kind("paper_panel") == []


def test_open_paper_panel_emits_structured_payload(app, backend, rec, monkeypatch):
    def fake_dispatch(name, args):
        assert name == "get_discipline"
        return {"ok": True, "result": FAKE_DISCIPLINE}

    monkeypatch.setattr(tool_registry, "dispatch", fake_dispatch)
    backend.openPaperPanel("mathematics")
    _pump(app, backend)
    panels = rec.of_kind("paper_panel")
    assert len(panels) == 1
    p = panels[0]
    assert p["discipline"]["name"] == "mathematics"
    assert p["discipline"]["formal_lean"] is True
    assert "research" in p["discipline"]["paper_types"]
    assert p["discipline"]["paper_types"]["research"][0] == "abstract"  # 学科原序，UI 不重排

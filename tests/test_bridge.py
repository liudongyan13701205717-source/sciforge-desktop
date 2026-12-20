"""bridge 测试（T15 Task 3）。

无头环境跑 QCoreApplication + QThreadPool：工作线程 emit 的信号经事件循环
排队回主线程，故断言前必须 pump（wait_for_idle + processEvents）。

dispatch 用 monkeypatch 替身保持快速——真实工具链路由
test_tool_registry / test_sciforge_compat 覆盖。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from gui import bridge, tool_registry

pytest.importorskip("PySide6.QtCore")

from PySide6.QtCore import QCoreApplication


class Recorder:
    """收集桥发射的所有信号 payload。"""

    def __init__(self, backend: Any) -> None:
        self.events: list[dict] = []
        self.states: list[dict] = []
        self.manifests: list[dict] = []
        self.sessions: list[list] = []
        backend.appendEvent.connect(self._on_event)
        backend.stateChanged.connect(self._on_state)
        backend.manifestReady.connect(self._on_manifest)
        backend.sessionsReady.connect(self._on_sessions)

    def _on_event(self, payload: str) -> None:
        self.events.append(json.loads(payload))

    def _on_state(self, payload: str) -> None:
        self.states.append(json.loads(payload))

    def _on_manifest(self, payload: str) -> None:
        self.manifests.append(json.loads(payload))

    def _on_sessions(self, payload: str) -> None:
        self.sessions.append(json.loads(payload))

    def kinds(self) -> list[str]:
        return [e["kind"] for e in self.events]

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
    monkeypatch.setattr(bridge.session_store, "list_sessions", list)
    return Recorder(backend)


def _pump(app: Any, backend: Any) -> None:
    """等线程池排空，并把排队信号投递到主线程。"""
    backend.wait_for_idle(30000)
    for _ in range(50):
        app.processEvents()


def test_bootstrap_emits_manifest_and_sessions(app, backend, rec):
    backend.bootstrap()
    _pump(app, backend)
    assert len(rec.manifests) == 1
    doc = rec.manifests[0]
    # 运行时 manifest = core 158 + 桌面专有 Agent 基建 15
    assert len(doc["tools"]) == 173
    assert "Agent 基建" in {t["group"] for t in doc["tools"]}
    assert doc["source_commit"]
    assert rec.sessions == [[]]
    assert rec.states == [{"busy": False}]


def test_run_tool_running_then_card(app, backend, rec, monkeypatch):
    def fake(name, args):
        assert name == "list_disciplines"
        return {"ok": True, "result": {"disciplines": ["工学", "理学"]}}

    monkeypatch.setattr(tool_registry, "dispatch", fake)
    backend.runTool("list_disciplines", "{}")
    _pump(app, backend)

    assert rec.kinds() == ["tool_status", "tool_status", "tool_card"]
    running, done, card = rec.events
    assert running["status"] == "Running · list_disciplines"
    assert done["status"].startswith("✓ 完成 · ")
    assert card["ok"] is True
    assert card["args"] == {}
    assert card["result"]["disciplines"] == ["工学", "理学"]
    assert rec.states == [{"busy": True}, {"busy": False}]
    assert backend.busy is False


def test_run_tool_error_card(app, backend, rec, monkeypatch):
    monkeypatch.setattr(
        tool_registry, "dispatch",
        lambda name, args: {"ok": False, "error": "ValueError: 第一行\n第二行"},
    )
    backend.runTool("list_disciplines", "{}")
    _pump(app, backend)

    card = rec.of_kind("tool_card")[0]
    assert card["ok"] is False
    assert card["error"] == "ValueError: 第一行\n第二行"
    assert "result" not in card
    status = rec.of_kind("tool_status")[-1]["status"]
    assert status == "✗ ValueError: 第一行"  # 只显示首行


def test_run_tool_bad_json_no_dispatch(app, backend, rec, monkeypatch):
    def boom(name, args):
        raise AssertionError("参数解析失败时不应调用 dispatch")

    monkeypatch.setattr(tool_registry, "dispatch", boom)
    backend.runTool("list_disciplines", "not-json")
    _pump(app, backend)
    assert rec.kinds() == ["tool_status"]
    assert rec.events[0]["status"].startswith("✗ 参数解析失败")


def test_run_tool_non_object_json(app, backend, rec, monkeypatch):
    monkeypatch.setattr(tool_registry, "dispatch",
                        lambda *a: pytest.fail("不应调用 dispatch"))
    backend.runTool("list_disciplines", "[1,2]")
    _pump(app, backend)
    assert rec.events[0]["status"].startswith("✗ 参数解析失败")


def test_run_tool_unknown_no_dispatch(app, backend, rec, monkeypatch):
    monkeypatch.setattr(tool_registry, "dispatch",
                        lambda *a: pytest.fail("不应调用 dispatch"))
    backend.runTool("nope", "{}")
    _pump(app, backend)
    assert rec.kinds() == ["tool_status"]
    assert rec.events[0]["status"] == "✗ 未知工具: nope"


def test_payloads_are_utf8_json_without_escapes(app, backend, rec):
    raw: list[str] = []
    backend.appendEvent.connect(raw.append)
    backend.runTool("list_disciplines", "{}")
    backend.wait_for_idle(30000)
    for _ in range(50):
        app.processEvents()
    assert raw
    payload = raw[0]
    assert json.loads(payload)["kind"] == "tool_status"
    assert any(ord(c) > 127 for c in payload)  # 中文原样，未转义
    assert (chr(92) + "u") not in payload


def test_module_importable_without_pyside6():
    # bridge 顶层零 PySide6 导入：子进程里屏蔽 PySide6 也能 import。
    code = (
        "import sys\n"
        "class Blocker:\n"
        "    def find_module(self, name, path=None):\n"
        "        return self if name.split('.')[0] == 'PySide6' else None\n"
        "    def load_module(self, name):\n"
        "        raise ImportError('PySide6 blocked for test')\n"
        "sys.meta_path.insert(0, Blocker())\n"
        "import gui.bridge as b\n"
        "assert b.Backend._impl is None\n"
        "print('ok')\n"
    )
    import subprocess

    out = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True, text=True, cwd=str(REPO_ROOT), timeout=120,
    )
    assert out.returncode == 0, out.stderr
    assert "ok" in out.stdout

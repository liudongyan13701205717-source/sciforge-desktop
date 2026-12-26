"""Agent 基建（T24 桌面专有）测试：MCP 服务器管理 + Skill 管理 + 注册表注入/路由。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from gui import agent_ext, tool_registry as tr  # noqa: E402


@pytest.fixture()
def ext_home(tmp_path, monkeypatch):
    """把 agent_ext 的存储指到 tmp_path。"""
    monkeypatch.setattr(agent_ext, "_ROOT_DIR", tmp_path)
    monkeypatch.setattr(agent_ext, "_MCP_CONFIG", tmp_path / "mcp_servers.json")
    monkeypatch.setattr(agent_ext, "_SKILLS_DIR", tmp_path / "skills")
    return tmp_path


# ---------- MCP 服务器管理 ----------

def test_mcp_install_list_remove(ext_home):
    r = agent_ext.mcp_server_install("demo-srv", command="python -m demo",
                                     args=["--port", "8300"], env={"K": "v"})
    assert r["ok"] and (ext_home / "mcp_servers.json").is_file()
    doc = json.loads((ext_home / "mcp_servers.json").read_text(encoding="utf-8"))
    assert doc["servers"][0]["name"] == "demo-srv"
    assert doc["servers"][0]["args"] == ["--port", "8300"]
    lst = agent_ext.mcp_server_list()
    assert lst["count"] == 1 and lst["servers"][0]["enabled"] is True
    # 重名拒绝
    assert agent_ext.mcp_server_install("demo-srv", command="x")["ok"] is False
    # 移除后再查
    assert agent_ext.mcp_server_remove("demo-srv")["ok"] is True
    assert agent_ext.mcp_server_list()["count"] == 0
    assert agent_ext.mcp_server_remove("demo-srv")["ok"] is False


def test_mcp_install_validation(ext_home):
    assert agent_ext.mcp_server_install("", command="x")["ok"] is False
    assert agent_ext.mcp_server_install("1bad", command="x")["ok"] is False
    assert agent_ext.mcp_server_install("ok", transport="stdio")["ok"] is False  # 缺 command
    assert agent_ext.mcp_server_install("ok", transport="http")["ok"] is False  # 缺 url
    assert agent_ext.mcp_server_install("ok", transport="ftp", command="x")["ok"] is False
    r = agent_ext.mcp_server_install("ok", transport="http", url="https://mcp.example")
    assert r["ok"] is True


# ---------- Skill 管理 ----------

def test_skill_install_list_read(ext_home):
    r = agent_ext.skill_install("latex-tips", "LaTeX 写作技巧",
                                "# 用法\n1. 用 /latex 预览")
    assert r["ok"] and (ext_home / "skills" / "latex-tips" / "SKILL.md").is_file()
    lst = agent_ext.skill_list()
    assert lst["count"] == 1 and lst["skills"][0]["description"] == "LaTeX 写作技巧"
    rd = agent_ext.skill_read("latex-tips")
    assert rd["ok"] and "frontmatter" not in rd["content"]
    assert "1. 用 /latex 预览" in rd["content"]
    assert rd["content"].startswith("---\nname: latex-tips")
    assert agent_ext.skill_read("nope")["ok"] is False
    assert agent_ext.skill_install("bad name", "d", "c")["ok"] is False
    assert agent_ext.skill_install("ok2", "d", "  ")["ok"] is False


# ---------- 注册表注入 + 路由 ----------

def test_registry_injects_desktop_tools():
    m = tr._manifest()
    assert m["count"] == 219  # 199 core + 20 桌面专有
    infra = [t for t in m["tools"] if t["group"] == "Agent 基建"]
    assert len(infra) == 20
    assert all(t["source_commit"] == "desktop-local" for t in infra)
    approval = {t["name"]: t["needs_approval"] for t in infra}
    assert approval == {"mcp_server_install": True, "mcp_server_list": False,
                        "mcp_server_remove": True, "skill_install": True,
                        "skill_remove": True, "subagent": False,
                        "todo_write": False, "todo_read": False, "question": False,
                        "self_check": False, "notify": False, "context_pack": False, "batch_tools": False, "tool_search": False, "session_summary": False, "health_check": False, "error_history": False, "session_autosave": False, "focus_set": False, "focus_get": False}
    assert len(infra) == 20
    names = {t["name"] for t in infra}
    assert "skill_list" not in names and "skill_read" not in names  # 已升 core


def test_dispatch_routes_core_and_desktop(tmp_path, monkeypatch):
    monkeypatch.setattr(agent_ext, "_ROOT_DIR", tmp_path)
    monkeypatch.setattr(agent_ext, "_MCP_CONFIG", tmp_path / "mcp_servers.json")
    monkeypatch.setattr(agent_ext, "_SKILLS_DIR", tmp_path / "skills")
    # core 路径（tool_impls_gen）
    p = tmp_path / "f.txt"
    assert tr.dispatch("write", {"path": str(p), "content": "x"})["ok"] is True
    assert tr.dispatch("read", {"path": str(p)})["result"]["content"].endswith("1: x")
    # 桌面专有路径（agent_ext）
    r = tr.dispatch("mcp_server_install",
                    {"name": "via-registry", "command": "python -m x"})
    assert r["ok"] is True
    # skill_list/skill_read 走 core（tool_impls_gen）
    r = tr.dispatch("skill_list", {})
    assert r["ok"] is True and "skills" in r["result"]
    # subagent 无 prompt → 结构化报错
    r = tr.dispatch("subagent", {})
    assert r["ok"] is False and "prompt" in r["error"]
    # 参数校验仍生效（缺必填）
    r = tr.dispatch("skill_install", {"name": "n"})
    assert r["ok"] is False and "缺少必填参数" in r["error"]
    # 未知工具
    assert tr.dispatch("definitely_not_a_tool", {})["ok"] is False


def test_write_edit_shell_need_approval_in_manifest():
    """write/edit/shell（core 变更类）已列入审批集。"""
    for name in ("write", "edit", "shell"):
        entry = tr.tool_entry(name)
        assert entry is not None and entry["needs_approval"] is True, name


def test_question_gate_roundtrip():
    """T28-B2：request_answer 阻塞等回答，save_answer 回填。"""
    import threading
    import time

    from gui.approval import ApprovalGate

    gate = ApprovalGate()
    out = []

    def ask():
        out.append(gate.request_answer("q1"))

    t = threading.Thread(target=ask)
    t.start()
    time.sleep(0.05)
    gate.save_answer("q1", "用 ResNet50")
    t.join()
    assert out == ["用 ResNet50"]
    # 跳过（空回答）
    out2 = []
    t2 = threading.Thread(target=lambda: out2.append(gate.request_answer("q2")))
    t2.start()
    time.sleep(0.05)
    gate.save_answer("q2", "")
    t2.join()
    assert out2 == [""]

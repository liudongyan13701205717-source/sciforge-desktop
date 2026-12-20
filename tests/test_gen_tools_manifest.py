"""gen_tools_manifest 测试（T15 Task 2）。

单元：迷你 server 源码 fixture 验证提取 / 导入重写 / 渲染。
集成：源仓 server.py 存在时验证 92 工具、10 组分组、产物可调用。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import gen_tools_manifest as gen

SOURCE_SERVER = REPO_ROOT.parent / "sciforge" / "sciforge" / "server.py"
MANIFEST_OUT = REPO_ROOT / "gui" / "web" / "tools_manifest.json"

MINI_SERVER = '''"""mini server fixture."""
from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from sciforge import __version__

mcp = FastMCP("mini")


@mcp.tool()
def alpha_tool(
    query: str,
    limit: int = 5,
    flag: bool = False,
    tags: list[str] | None = None,
    meta: dict | None = None,
) -> dict:
    """Alpha 摘要行。

    Args:
        query: 查询词。
        limit: 返回条数，默认 5。
        flag: 开关。
        tags: 标签列表，如
            ["a", "b"]。
        meta: 元数据。

    详见 sciforge.core 约定（本行不应触发导入重写）。
    """
    from dataclasses import asdict
    from sciforge.core import get_layout
    from sciforge.reproduce.api import alpha_tool as _impl

    return _impl(query=query, limit=limit, flag=flag, tags=tags, meta=meta,
                 layout=get_layout(), extra=asdict({}))


@mcp.tool()
def beta_tool(pdf_path: str) -> dict:
    """Beta 摘要。"""
    from sciforge.write.api import beta_tool as _impl

    return _impl(pdf_path=pdf_path)


def _helper(x: str) -> dict:
    """非工具 helper，不应被提取。"""
    return {}
'''


def test_extract_tools_mini():
    tools = gen.extract_tools(MINI_SERVER)
    assert [t["name"] for t in tools] == ["alpha_tool", "beta_tool"]
    alpha, beta = tools
    assert alpha["summary"] == "Alpha 摘要行。"
    assert beta["summary"] == "Beta 摘要。"
    params = {p["name"]: p for p in alpha["params"]}
    assert set(params) == {"query", "limit", "flag", "tags", "meta"}
    assert params["query"] == {"name": "query", "type": "str", "required": True,
                               "default": None, "desc": "查询词。"}
    assert params["limit"]["type"] == "int"
    assert params["limit"]["required"] is False
    assert params["limit"]["default"] == 5
    assert params["flag"]["type"] == "bool"
    assert params["flag"]["default"] is False
    assert params["tags"]["type"] == "list"
    assert params["tags"]["default"] is None
    assert params["tags"]["desc"] == '标签列表，如["a", "b"]。'
    assert params["meta"]["type"] == "dict"
    bparams = {p["name"]: p for p in beta["params"]}
    assert bparams["pdf_path"]["required"] is True
    assert bparams["pdf_path"]["desc"] == ""
    assert alpha["needs_approval"] is False
    assert "def alpha_tool(" in alpha["src"]
    assert "@mcp.tool" not in alpha["src"]
    assert "from sciforge.core import get_layout" in alpha["src"]


def test_rewrite_imports():
    fn = (
        'def f() -> dict:\n'
        '    """见 sciforge.core 约定，不改写。"""\n'
        '    from dataclasses import asdict\n'
        '    from sciforge.core import get_layout\n'
        '    from sciforge.reproduce.api import f as _impl\n'
        '    import sciforge.write.api\n'
        '    return _impl(layout=get_layout(), data=asdict({}))\n'
    )
    out = gen.rewrite_imports(fn)
    assert "from core import get_layout" in out
    assert "from core.reproduce.api import f as _impl" in out
    assert "import core.write.api" in out
    assert "from dataclasses import asdict" in out
    assert "见 sciforge.core 约定" in out
    assert "sciforge." not in out.replace("见 sciforge.core 约定", "")


def test_group_assignment():
    tools = [{"name": n} for n in
             ("reproduce_paper", "write_section", "science_x", "unknown_tool")]
    gen.assign_groups(tools)
    assert [t["group"] for t in tools] == [
        "复现闭环", "论文写作", "科研数据连接器", "其他"]


def test_render_manifest_json():
    tools = gen.extract_tools(MINI_SERVER)
    gen.assign_groups(tools)
    doc = json.loads(gen.render_manifest(tools, "abc123"))
    assert doc["count"] == 2
    assert doc["source_commit"] == "abc123"
    entry = doc["tools"][0]
    assert set(entry) == {"name", "group", "summary", "params",
                          "needs_approval", "source_commit"}
    assert set(entry["params"][0]) == {"name", "type", "required",
                                       "default", "desc"}
    assert entry["source_commit"] == "abc123"


def test_render_impls():
    tools = gen.extract_tools(MINI_SERVER)
    gen.assign_groups(tools)
    text = gen.render_impls(tools, gen.extract_helpers(MINI_SERVER, tools), "abc123")
    assert "@generated" in text
    assert "from __future__ import annotations" in text
    assert "def alpha_tool(" in text
    assert "def beta_tool(" in text
    assert "@mcp.tool" not in text
    assert "from sciforge" not in text
    assert "import sciforge" not in text
    assert "from core import get_layout" in text


def test_check_drift_paths(tmp_path):
    m = tmp_path / "m.json"
    i = tmp_path / "i.py"
    assert gen.check_drift("a", "b", m, i)
    m.write_text("a", encoding="utf-8")
    i.write_text("b", encoding="utf-8")
    assert gen.check_drift("a", "b", m, i) == []
    assert gen.check_drift("a2", "b", m, i)
    i.write_text("生成日期：2020-01-01T00:00:00Z", encoding="utf-8")
    assert gen.check_drift("a", "生成日期：2030-12-31T23:59:59Z", m, i) == []


@pytest.mark.skipif(not SOURCE_SERVER.exists(), reason="源仓不可用")
def test_integration_real_server():
    src = SOURCE_SERVER.read_text(encoding="utf-8")
    tools = gen.extract_tools(src)
    gen.assign_groups(tools)
    assert len(tools) == 182
    names = [t["name"] for t in tools]
    assert len(set(names)) == 182
    known = {title for title, _ in gen.GROUPS} | {"其他"}
    assert {t["group"] for t in tools} <= known
    for t in tools:
        assert t["summary"]
        assert isinstance(t["needs_approval"], bool)
        for p in t["params"]:
            assert set(p) == {"name", "type", "required", "default", "desc"}
            assert p["type"] in {"str", "int", "float", "bool", "list",
                                 "dict", "Any"}
            assert isinstance(p["required"], bool)


@pytest.mark.skipif(not SOURCE_SERVER.exists(), reason="源仓不可用")
def test_approval_tools_subset():
    src = SOURCE_SERVER.read_text(encoding="utf-8")
    names = {t["name"] for t in gen.extract_tools(src)}
    assert gen.APPROVAL_TOOLS, "APPROVAL_TOOLS 不能为空（Task 2 步骤 3 人工过目后写死）"
    assert gen.APPROVAL_TOOLS <= names


def test_impls_module_callable():
    if not MANIFEST_OUT.exists():
        pytest.skip("artifacts not generated yet")
    import gui.tool_impls_gen as impls
    doc = json.loads(MANIFEST_OUT.read_text(encoding="utf-8"))
    for entry in doc["tools"]:
        assert callable(getattr(impls, entry["name"], None)), entry["name"]


def test_helpers_carried_into_impls(tmp_path):
    """包装体引用的模块级助手（如 _layout_for）必须随产物搬运且导入改写生效。"""
    import importlib.util
    server_src = (
        "from mcp.server.fastmcp import FastMCP\n"
        "mcp = FastMCP('x')\n"
        "\n"
        "def _layout_for(paper_id):\n"
        "    from sciforge.core import get_layout\n"
        "    lay = get_layout()\n"
        "    lay.ensure()\n"
        "    return lay\n"
        "\n"
        "@mcp.tool()\n"
        "def alpha_tool(paper_id: str) -> dict:\n"
        "    \"\"\"Alpha 摘要行。\"\"\"\n"
        "    return {'paper_id': paper_id, 'layout': bool(_layout_for(paper_id))}\n"
    )
    src = tmp_path / 'server.py'
    src.write_text(server_src, encoding='utf-8')
    tools = gen.extract_tools(server_src)
    helpers = gen.extract_helpers(server_src, tools)
    assert [h['name'] for h in helpers] == ['_layout_for']
    impls = gen.render_impls(tools, helpers, 'deadbeef')
    mod_file = tmp_path / 'impls.py'
    mod_file.write_text(impls, encoding='utf-8')
    spec = importlib.util.spec_from_file_location('impls_test_mod', mod_file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod._layout_for('p1') is not None
    # 导入改写：sciforge.core → core
    assert 'from core import get_layout' in impls

"""cli.main 参数路由测试。"""

from __future__ import annotations

import pytest

from cli.main import build_parser


def test_parse_empty_routes_to_gui():
    """无参数时路由到 gui（原 required=True 会 SystemExit(2)）。"""
    parser = build_parser()
    args = parser.parse_args([])
    assert args.command == "gui"


def test_parse_existing_subcommands_unchanged():
    """原有子命令 serve/sessions/tools 解析行为不变。"""
    parser = build_parser()
    for cmd in ("serve", "sessions", "tools"):
        assert parser.parse_args([cmd]).command == cmd


def test_parse_help_exits_zero():
    """--help 按 argparse 约定 SystemExit(0)。"""
    parser = build_parser()
    with pytest.raises(SystemExit) as exc_info:
        parser.parse_args(["--help"])
    assert exc_info.value.code == 0

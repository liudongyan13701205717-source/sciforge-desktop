#!/usr/bin/env bash
# 一键三验：MCP 协议级 + 全量调用 + 桌面测试（需在桌面仓根运行）
set -e
echo "== 1/3 MCP 安全子集 =="
SCI_FORGE_OFFLINE=1 PYTHONIOENCODING=utf-8 ../sciforge/.venv/Scripts/python.exe scripts/verify_mcp_tools.py 2>&1 | grep -E "发现工具|安全子集" || true
echo "== 2/3 全量逐个调用 =="
SCI_FORGE_OFFLINE=1 PYTHONIOENCODING=utf-8 ../sciforge/.venv/Scripts/python.exe scripts/verify_all_tools.py 2>&1 | grep -E "结构化响应|崩溃" || true
echo "== 3/3 桌面测试 =="
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest -q 2>&1 | tail -1

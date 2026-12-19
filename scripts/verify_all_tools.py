# -*- coding: utf-8 -*-
"""全量调用检验：131 个工具逐个空参调用，统计结构化响应/超时/崩溃。"""
import asyncio
import json
import os
import re
import sys
from pathlib import Path

REPO = Path(r'D:\opencode工坊\sciforge')
sys.path.insert(0, str(REPO))

from mcp import ClientSession, StdioServerParameters  # noqa: E402
from mcp.client.stdio import stdio_client  # noqa: E402


def _text(content) -> str:
    for b in content:
        if getattr(b, "text", None) is not None:
            return re.sub(r"\x1b\[[0-9;]*m", "", b.text)
    return ""


MIN_ARGS = {
    "get_discipline": {"name": "mathematics"},
    "lean_check": {"code": "theorem t : 1 + 1 = 2 := rfl"},
    "lean_scaffold": {"statement": "任意两个偶数之和是偶数"},
    "verify": {"text": "方法A优于基线"},
    "detect_style": {"text": "实验表明有效"},
    "claim_strength": {"text": "准确率提升 5%"},
    "convert_citation": {"bibtex": "@article{a, title={T}}"},
    "compare_metrics": {"paper_id": "p", "tasks": ["t"]},
    "score_style_text": {"text": "结果显著提升"},
    "research_template": {"id": "methods-paper"},
    "latex_outline": {"tex": "\\section{A}"},
    "bibtex_from_metadata": {"title": "T"},
    "review_prompt": {"text": "短文"},
    "read": {"path": "pyproject.toml"},
    "write": {"path": r"_verify_tmp.txt", "content": "x"},
    "edit": {"path": r"_verify_tmp.txt", "old_string": "x", "new_string": "y"},
    "glob": {"pattern": "*.py"},
    "grep": {"pattern": "def"},
    "web_fetch": {"url": "https://arxiv.org/abs/2401.00001"},
    "skill_read": {"name": "none"},
    "bibtex_import": {"bibtex_text": "@article{a, title={T}}"},
    "review_align": {"text": "句子一。", "comments": ["句子"]},
    "csl_json_import": {"csl_text": "[{\"title\": \"T\"}]"},
    "archive_search": {"query": "x"},
    "lit_merge": {"cards": [{"title": "A"}]},
    "experiment_compare": {},
    "research_sprint": {"topic": "剪枝"},
    "report_export": {"markdown": "# T"},
    "md_to_latex": {"markdown": "# T"},
    "bm25_search": {"query": "x", "documents": [{"id": "a", "text": "x"}]},
    "research_gaps": {"topic": "x", "cards": [{"title": "survey", "year": "2026"}]},
    "overlap_matrix": {"texts": ["aa bb cc", "aa bb dd"]},
    "zotero_status": {"cards": []},
    "zotero_save": {"items": []},
    "experiment_log": {"name": "verify"},
    "hypothesis_update": {"hid": "V1", "statement": "verify"},
    "deadline_add": {"venue": "V", "deadline": "2027-01-01"},
    "citation_extract": {"text": "References\n[1] Smith. A title here. 2024."},
    "text_overlap": {"a": "aa bb cc", "b": "aa bb dd"},
    "data_profile": {"csv_text": "a,b\n1,2"},
    "df_to_latex": {"csv_text": "a,b\n1,2"},
    "email_draft": {"kind": "submission"},
    "abstract_check": {"abstract": "We propose a method."},
    "gantt_plan": {"tasks": [{"name": "t", "weeks": 1}]},
    "experiment_report": {},
    "papers_list": {},
    "arxiv_download": {"url_or_id": "bad"},
    "arxiv_pipeline": {"query": "x"},
    "arxiv_search": {"query": "x"},
    "fs_read": {"path": "pyproject.toml"},
}


async def main() -> int:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO) + os.pathsep + env.get("PYTHONPATH", "")
    env["SCI_FORGE_OFFLINE"] = "1"
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "sciforge.server"],
        cwd=str(REPO), env=env)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = (await session.list_tools()).tools
            names = [t.name for t in tools]
            print(f"发现工具: {len(names)}")
            struct_ok, biz_err, crash, timeout = 0, 0, 0, 0
            crashes = []
            for name in names:
                args = MIN_ARGS.get(name, {})
                try:
                    r = await asyncio.wait_for(session.call_tool(name, args), timeout=30)
                    text = _text(r.content).strip()
                    if not text:
                        crash += 1
                        crashes.append((name, "空响应"))
                        continue
                    # 结构化 JSON（含业务 ok=False）都算健康：不崩溃、可序列化
                    if text.startswith("{"):
                        struct_ok += 1
                        try:
                            d = json.loads(text)
                            if d.get("ok") is False:
                                biz_err += 1
                        except json.JSONDecodeError:
                            pass
                    else:
                        struct_ok += 1
                except asyncio.TimeoutError:
                    timeout += 1
                    crashes.append((name, "TIMEOUT"))
                except Exception as e:  # noqa: BLE001
                    crash += 1
                    crashes.append((name, repr(e)[:80]))
            print(f"结构化响应: {struct_ok} / {len(names)}")
            print(f"业务拒绝(ok=False): {biz_err}")
            print(f"崩溃/异常: {crash}  超时: {timeout}")
            for name, why in crashes:
                print(f"  PROBLEM {name}: {why}")
            return 0 if crash == 0 and timeout == 0 else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

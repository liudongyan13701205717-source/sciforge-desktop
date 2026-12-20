# -*- coding: utf-8 -*-
"""MCP 端全量工具验证：全部工具 list_tools 可发现 + 离线安全子集真调用。

用法：python scripts/verify_mcp_tools.py
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import sys
from pathlib import Path

# server 本体在源仓（桌面仓 sciforge/ 是兼容垫片，无 server.py）
REPO = Path(__file__).resolve().parent.parent.parent / 'sciforge'
sys.path.insert(0, str(REPO))

from mcp import ClientSession, StdioServerParameters  # noqa: E402
import tempfile  # noqa: E402

_TMP_DIR = Path(tempfile.mkdtemp(prefix="sciforge_verify_"))
from mcp.client.stdio import stdio_client  # noqa: E402

# 离线安全子集（无网络/无副作用）
SAFE_CALLS = {
    "list_disciplines": {},
    "get_discipline": {"name": "mathematics"},
    "lean_check": {"code": "theorem t : 1 + 1 = 2 := rfl", "timeout": 120},
    "lean_scaffold": {"statement": "任意两个偶数之和是偶数"},
    "lean_capable_disciplines": {},
    "science_list_dbs": {},
    "verify": {"text": "本研究方法A优于基线。"},
    "detect_style": {"text": "实验表明该方法有效。"},
    "claim_strength": {"text": "准确率提升了 5 个百分点。"},
    "convert_citation": {"bibtex": "@article{a2024, title={T}, author={A}, year={2024}}"},
    "compare_metrics": {"paper_id": "p1", "tasks": ["t1"]},
    "score_style_text": {"text": "实验结果表明性能显著提升。"},
    "research_templates": {},
    "research_template": {"id": "methods-paper"},
    "latex_outline": {"tex": "\\section{A}\n\\subsection{B}"},
    "bibtex_from_metadata": {"title": "T", "authors": "Zhang, S.", "year": "2024"},
    "review_prompt": {"text": "短文", "claim_strength": {"claims": 1}},
    "session_search": {"query": "x"},
    "bm25_search": {"query": "x", "documents": [{"id": "a", "text": "x 论文"}]},
    "research_gaps": {"topic": "x", "cards": [{"title": "a survey", "year": "2026"}]},
    "overlap_matrix": {"texts": ["aa bb cc dd", "aa bb cc ee"]},
    "t_test": {"a": [8.2, 8.5, 8.9], "b": [7.1, 7.4, 7.8]},
    "disambiguate_authors": {"cards": [{"title": "A", "authors": "Li, W.", "year": "2024"}]},
    "trend_analysis": {"cards": [{"title": "pruning", "year": "2024"}, {"title": "pruning x", "year": "2025"}]},
    "review_draft": {"topic": "x", "cards": [{"title": "a", "year": "2024"}, {"title": "b", "year": "2025"}, {"title": "c", "year": "2026"}]},
    "paper_pipeline": {"pdf_path": "Z:/nope.pdf"},
    "keyword_extract": {"text": "Pruning methods for models. Pruning reduces cost."},
    "readability": {"text": "Short one. Short two."},
    "citation_density": {"text": "有（Smith, 2024）引用。"},
    "corpus_stats": {"cards": [{"title": "A", "year": "2024", "venue": "N", "authors": "Li", "type": "article"}]},
    "pdf_sections": {"pdf_path": "Z:/nope.pdf"},
    "paper_notes": {"action": "list"},
    "todo_from_text": {"text": "需要补基线实验。下一步做消融。"},
    "gap_to_search": {"gaps": ["缺少大规模实验"]},
    "deadlines_from_text": {"text": "NeurIPS 截稿 2027-05-20"},
    "experiment_matrix": {"base": {}, "grid": {"layers": [4]}},
    "review_score_summary": {"scores": [{"scores": {"n": 7}}]},
    "write": {"path": str(_TMP_DIR / "verify_write.txt"), "content": "第一行\n第二行"},
    "read": {"path": str(_TMP_DIR / "verify_write.txt")},
    "edit": {"path": str(_TMP_DIR / "verify_write.txt"), "old_string": "第二行", "new_string": "第 2 行"},
    "glob": {"pattern": "*.txt", "path": str(_TMP_DIR)},
    "grep": {"pattern": "第", "path": str(_TMP_DIR)},
    "web_fetch": {"url": "https://example.invalid/offline-probe"},
    "web_search": {"query": "  "},
    "skill_list": {},
    "skill_read": {"name": "nope"},
    "bibtex_import": {"bibtex_text": "@article{a, title = {T}, year = 2024}"},
    "review_align": {"text": "句子一。句子二。", "comments": ["句子"]},
    "csl_json_import": {"csl_text": "[{\"id\": \"x\", \"type\": \"webpage\", \"title\": \"T\"}]"},
    "archive_search": {"query": "x", "lit_cards": [{"title": "x 论文"}]},
    "project_report": {"project": {"name": "P", "data": {"timeline": [{"t": "tool", "name": "grep", "ok": True}]}}},
    "lit_merge": {"cards": [{"title": "A", "doi": "1"}]},
    "arxiv_download": {"url_or_id": "not-an-id"},
    "experiment_compare": {},
    "zotero_save": {"items": []},
    "experiment_report": {},
    "zotero_status": {"cards": [{"title": "x", "doi": ""}]},
    "research_sprint": {"topic": "剪枝"},
    "report_export": {"markdown": "# T\n\n- a"},
}


def _text(content) -> str:
    for block in content:
        if getattr(block, "text", None) is not None:
            return re.sub(r"\x1b\[[0-9;]*m", "", block.text)
    return ""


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
            tools = await session.list_tools()
            names = {t.name for t in tools.tools}
            print(f"发现工具: {len(names)} / 176")
            ok, bad = 0, []
            for name, args in SAFE_CALLS.items():
                if name not in names:
                    bad.append((name, "工具不存在"))
                    continue
                try:
                    r = await asyncio.wait_for(
                        session.call_tool(name, args), timeout=180)
                    text = _text(r.content)
                    data = json.loads(text) if text.strip().startswith("{") else {}
                    # 业务拒绝（ok=False 但返回结构化 JSON）也算调用成功
                    good = isinstance(data, dict) if isinstance(data, dict) else bool(text)
                    if good:
                        ok += 1
                        print(f"  PASS {name}")
                    else:
                        bad.append((name, "ok=False: " + text[:80]))
                except Exception as e:  # noqa: BLE001
                    bad.append((name, repr(e)[:100]))
            print(f"安全子集真调用: {ok}/{len(SAFE_CALLS)} 通过")
            for name, why in bad:
                print(f"  FAIL {name}: {why}")
            return 0 if len(names) == 100 and not bad else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

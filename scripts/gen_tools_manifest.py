"""源仓 server.py → tools_manifest.json + gui/tool_impls_gen.py。

T15 Task 2：75 个 MCP 工具的元数据与包装体逐字派生（T13 独立性与 T14 对齐门的桌面侧基建）。
GROUPS 与源仓 scripts/gen_mcp_tools_doc.py 同步维护（10 组 + 前缀匹配规则，逐字照抄）。
用法：
    python scripts/gen_tools_manifest.py            # dry-run：计数/分组直方图/审批候选
    python scripts/gen_tools_manifest.py --write    # 落盘两产物
    python scripts/gen_tools_manifest.py --check    # 与已提交产物 diff，漂移 exit 1
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SOURCE = REPO_ROOT.parent / "sciforge" / "sciforge" / "server.py"
MANIFEST_OUT = REPO_ROOT / "gui" / "web" / "tools_manifest.json"
IMPLS_OUT = REPO_ROOT / "gui" / "tool_impls_gen.py"

# 与源仓 scripts/gen_mcp_tools_doc.py L27-54 同步维护（含前缀匹配规则）
GROUPS = [
    ("复现闭环", ("reproduce_",)),
    ("论文写作", ("write_section", "export_document", "auto_title_abstract",
                 "paper_polish", "revision_coach", "rebuttal_audit",
                 "detect_style", "calibrate_style", "score_style_text",
                 "claim_strength", "paper_metadata", "package_submission")),
    ("研究线与选题", ("ideate_paper", "research_plan", "literature_review",
                    "research_verdict", "inject_results", "check_novelty",
                    "citation_landscape", "project_memory", "scout_",
                    "recommend_papers", "find_code_for_paper",
                    "link_papers_to_code", "rag_answer", "rag_sources")),
    ("评审与质量门", ("peer_review", "review_code", "run_panel",
                    "validate_review_intake", "review_panel_intake",
                    "validate_claims_evidence", "claims_evidence_matrix",
                    "verify", "gate_2_5", "gate_4_5", "run_gates",
                    "request_bypass", "build_passport", "blinded_screening",
                    "screening_audit", "screening_triage")),
    ("引用与文献", ("ref_to_bibtex", "batch_ref_export", "convert_citation",
                   "verify_citation", "verify_claim", "verify_reference_list",
                   "citation_graph", "download_paper_pdf", "journal_fit",
                   "select_reporting_guidelines", "select_guidelines")),
    ("科研数据连接器", ("science_",)),
    ("学科 registry", ("list_disciplines", "get_discipline")),
    ("系统综述", ("prisma_review",)),
    ("证据权重与源约束", ("evidence_grade", "grounded_compose")),
    ("监测与分流", ("retraction_watch", "citation_context", "evidence_alert",
                   "discovery_curve", "credibility_score")),
    ("通用能力", ("read", "write", "edit", "shell", "glob", "grep",
                   "web_fetch", "web_search")),
    ("形式化验证", ("lean_",)),
    ("研究工作台", ("research_templates", "research_template", "latex_outline",
                   "bibtex_from_metadata", "review_prompt", "session_search",
                   "skill_list", "skill_read", "bibtex_import", "review_align",
                   "csl_json_import", "archive_search", "project_report",
                   "lit_merge")),
    ("实验与数据", ("data_profile", "experiment_log", "experiment_list",
                  "df_to_latex", "text_overlap", "citation_extract")),
    ("开题与排期", ("research_pipeline", "gantt_plan", "hypothesis_list",
                  "hypothesis_update", "email_draft", "abstract_check",
                  "deadline_add", "deadline_list")),
    ("真实接入", ("arxiv_search", "zotero_local", "zotero_save", "arxiv_download",
                "experiment_compare", "arxiv_pipeline", "experiment_report",
                "zotero_status")),
    ("交付与冲刺", ("research_sprint", "report_export", "md_to_latex", "perf_stats",
                  "papers_list")),
    ("文献智能", ("bm25_search", "citation_network", "research_gaps", "overlap_matrix")),
    ("统计分析", ("t_test", "disambiguate_authors", "trend_analysis", "review_draft",
                "paper_pipeline")),
    ("审稿辅助", ("claims_extractor", "conflict_check")),
    ("文献智能·深度", ("author_profile", "coauthor_graph", "title_suggest",
                    "bibtex_validate", "doi_validate", "url_check",
                    "word_freq_compare", "paragraph_flow", "limit_check",
                    "author_contributions")),
    ("分析与质检·进阶", ("data_statement", "code_availability", "rebuttal_tracker",
                      "figure_inventory", "acronym_check", "self_citation_rate",
                      "paraphrase_check", "structure_suggest", "pdf_table_extract",
                      "venue_stats", "topic_outline", "polish_suggest")),
    ("阅读与跟踪", ("paper_notes", "todo_from_text", "gap_to_search",
                  "deadlines_from_text", "experiment_matrix", "review_score_summary")),
    ("审稿深检", ("claims_validate", "abstract_structure_check", "keyword_consistency",
                "reference_recency", "writing_progress", "citation_balance")),
    ("统计方法", ("anova_oneway", "correlation_matrix", "effect_size_ci",
                "sample_size_estimator", "multiple_comparison_correction", "power_analysis")),
    ("图表与可视化", ("chart_spec", "figure_caption_draft", "table_to_latex_booktabs")),
    ("文献计量", ("bibliometric_overview", "keyword_trends", "coauthor_metrics")),
    ("科研人员工具", ("thesis_defense_qa", "research_journal_prompt", "lab_meeting_agenda")),
    ("实验设计", ("factorial_design", "randomization_check")),
    ("元分析", ("meta_analysis_pooled", "funnel_plot_data", "heterogeneity_subgroup", "forest_plot_rows")),
    ("贝叶斯统计", ("bayes_factor_t", "credible_interval_estimate", "bayesian_update_beta")),
    ("回归与生存", ("ols_regression", "logistic_regression", "survival_km")),
    ("ML 实验评估", ("classification_report", "cross_validation_scores", "learning_curve_data", "ablation_summary")),
    ("稳健性分析", ("bootstrap_ci", "permutation_test", "sensitivity_analysis")),
    ("数据清洗", ("outlier_detect", "missing_data_plan", "data_normalization")),
    ("可复现性", ("reproducibility_checklist", "environment_lock_summary", "seed_strategy", "notebook_cleanup_guide")),
    ("研究伦理", ("ethics_checklist", "consent_form_draft", "ai_use_disclosure")),
    ("经费与基金", ("budget_draft", "grant_timeline")),
    ("学术翻译", ("academic_translate_check", "terminology_glossary")),
    ("代码与算法", ("pseudocode_to_text", "complexity_estimate", "algorithm_describe")),
    ("时间序列", ("acf_pacf", "stationarity_check", "change_point_detect", "seasonal_profile", "forecast_accuracy")),
    ("空间分析", ("morans_i", "lisa_clusters", "point_pattern_stats")),
    ("ML可解释性", ("permutation_importance_report", "partial_dependence_shape", "error_analysis_slices")),
    ("贝叶斯深化", ("beta_binomial_update", "normal_normal_update", "posterior_predictive_normal")),
    ("生存深化", ("cox_ph_fit", "concordance_index")),
    ("系统综述", ("risk_of_bias_robin2", "prisma_flow_counts")),
    ("开放科学", ("preregistration_checklist", "sequential_analysis_check")),
    ("写作质检", ("keyword_extract", "readability", "citation_density", "corpus_stats",
                "pdf_sections")),
]

# needs_approval 工具集（Task 2 步骤 3：--write 后按 summary 关键词人工过目写死）
# 收编（真副作用）：reproduce_paper 沙箱运行+产出交付物 / export_document 导出
# LaTeX-PDF-docx / package_submission 打包 zip / download_paper_pdf 下载落盘。
# 排除（只读或纯转换）：science_batch_search 并行检索、gate_2_5 门评估、
# batch_ref_export 文本转 BibTeX、screening_audit 返回 dict 不落盘。
APPROVAL_TOOLS: frozenset[str] = frozenset({
    "reproduce_paper", "export_document", "package_submission",
    "download_paper_pdf", "lean_check", "write", "edit", "shell",
})

APPROVAL_HINTS = ("写入", "导出", "打包", "运行", "执行", "下载", "提交", "删除")

_IMPORT_LINE = re.compile(r"^(\s*)(from\s+sciforge|import\s+sciforge)")
_ARG_LINE = re.compile(r"^\s+(\*{0,2}\w+)\s*:\s*(.*)$")
_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}T[\d:.+-]+Z?")


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _iter_tool_nodes(tree: ast.Module):
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef) or not node.decorator_list:
            continue
        if any(isinstance(d, ast.Call) and getattr(d.func, "attr", None) == "tool"
               for d in node.decorator_list):
            yield node


def _parse_arg_descs(doc: str) -> dict[str, str]:
    """docstring Args 段 → {param: desc}；续行无分隔拼接（保路径/列表连续性）。"""
    descs: dict[str, str] = {}
    in_args = False
    args_indent = 0
    last: str | None = None
    for line in doc.splitlines():
        if not in_args:
            if line.strip() == "Args:":
                in_args = True
                args_indent = len(line) - len(line.lstrip())
            continue
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip())
        if indent <= args_indent:
            break
        m = _ARG_LINE.match(line)
        if m:
            last = m.group(1)
            descs[last] = m.group(2).strip()
        elif last is not None:
            descs[last] += line.strip()
    return descs


def _norm_type(ann: str) -> str:
    a = ann.split("|")[0].strip()
    for base in ("list", "dict", "tuple", "set"):
        if a.startswith(base):
            return base
    return a


def extract_tools(server_src: str) -> list[dict]:
    """AST 扫描 server.py：@mcp.tool() 的 FunctionDef → 工具元数据 + 函数体源码。"""
    tree = ast.parse(server_src)
    lines = server_src.splitlines()
    out: list[dict] = []
    for node in _iter_tool_nodes(tree):
        doc = ast.get_docstring(node) or ""
        summary = doc.strip().splitlines()[0].strip() if doc.strip() else ""
        arg_descs = _parse_arg_descs(doc)
        args = [a for a in node.args.args if a.arg not in ("self", "cls")]
        ndef = len(node.args.defaults)
        params = []
        for i, a in enumerate(args):
            ann = ast.unparse(a.annotation) if a.annotation else "Any"
            has_default = i >= len(args) - ndef
            default = None
            if has_default:
                dnode = node.args.defaults[i - (len(args) - ndef)]
                try:
                    default = ast.literal_eval(dnode)
                except (ValueError, SyntaxError):
                    default = None
            params.append({
                "name": a.arg,
                "type": _norm_type(ann),
                "required": not has_default,
                "default": default,
                "desc": arg_descs.get(a.arg, ""),
            })
        out.append({
            "name": node.name,
            "summary": summary,
            "params": params,
            "needs_approval": node.name in APPROVAL_TOOLS,
            "src": "\n".join(lines[node.lineno - 1:node.end_lineno]),
        })
    return out


def extract_helpers(server_src: str, tools: list[dict]) -> list[dict]:
    """提取包装体引用到的模块级非工具函数（如 _layout_for），随产物搬运。

    判定：模块级 FunctionDef、无 @mcp.tool 装饰、名字出现在任一包装体源码中。
    """
    wrapper_src = "\n".join(t["src"] for t in tools)
    tree = ast.parse(server_src)
    lines = server_src.splitlines()
    tool_names = {t["name"] for t in tools}
    out: list[dict] = []
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef) or node.name in tool_names:
            continue
        if any(isinstance(d, ast.Call) for d in node.decorator_list):
            continue  # @mcp.tool() 装饰的已单独处理
        if re.search(r"\bmcp\.", "\n".join(lines[node.lineno - 1:node.end_lineno])):
            continue  # 引用 FastMCP 实例的函数（如 run()）不随产物搬运
        if not re.search(r"\b" + re.escape(node.name) + r"\b", wrapper_src):
            continue
        out.append({
            "name": node.name,
            "src": "\n".join(lines[node.lineno - 1:node.end_lineno]),
        })
    return out


def assign_groups(tools: list[dict]) -> None:
    """按 GROUPS 前缀规则分组（首个命中优先，与源仓文档生成器语义一致）。"""
    for t in tools:
        group = "其他"
        for title, prefixes in GROUPS:
            if any(t["name"].startswith(p) or t["name"] == p for p in prefixes):
                group = title
                break
        t["group"] = group


def rewrite_imports(fn_src: str) -> str:
    """仅重写 from/import 行：sciforge.core→core 扁平，sciforge.<其他>→core.<其他>。

    非导入行（含 docstring 里的 sciforge. 字样）一律不动。
    """
    out = []
    for line in fn_src.splitlines():
        if _IMPORT_LINE.match(line):
            line = line.replace("sciforge.core", "core")
            line = re.sub(r"\bsciforge\.", "core.", line)
            line = re.sub(r"\bfrom sciforge import\b", "from core import", line)
            line = re.sub(r"\bimport sciforge\b(?!\.)", "import core", line)
        out.append(line)
    return "\n".join(out)


def render_manifest(tools: list[dict], source_commit: str) -> str:
    entries = [{
        "name": t["name"],
        "group": t["group"],
        "summary": t["summary"],
        "params": t["params"],
        "needs_approval": t["needs_approval"],
        "source_commit": source_commit,
    } for t in tools]
    doc = {
        "generated_by": "scripts/gen_tools_manifest.py",
        "source_commit": source_commit,
        "generated_at": _now_iso(),
        "count": len(entries),
        "tools": entries,
    }
    return json.dumps(doc, ensure_ascii=False, indent=2) + "\n"


def render_impls(tools: list[dict], helpers: list[dict], source_commit: str) -> str:
    head = "\n".join([
        f'"""工具实现（{len(tools)} 个包装体 + {len(helpers)} 个模块级助手，逐字复用源仓 server.py，@generated）。',
        "",
        "由 scripts/gen_tools_manifest.py 生成，请勿手改。",
        f"源：sciforge/sciforge/server.py @ {source_commit}",
        f"生成日期：{_now_iso()}",
        "重新生成：python scripts/gen_tools_manifest.py --write",
        '"""',
        "",
        "from __future__ import annotations",
        "",
        "",
        "",
    ])
    helper_src = "\n\n\n".join(rewrite_imports(h["src"]) for h in helpers)
    body = "\n\n\n".join(rewrite_imports(t["src"]) for t in tools)
    parts = [p for p in (helper_src, body) if p]
    return head + "\n\n\n".join(parts) + "\n"


def _source_commit(source: Path) -> str:
    repo = source.resolve().parent.parent
    try:
        out = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=10)
        if out.returncode == 0:
            return out.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        pass
    return "unknown"


def _normalize(text: str) -> str:
    return _DATE_RE.sub("<DATE>", text)


def check_drift(manifest_text: str, impls_text: str,
                manifest_path: Path | None = None,
                impls_path: Path | None = None) -> list[str]:
    """与已提交产物比对（生成日期差异归一化后忽略）；返回问题列表。"""
    manifest_path = manifest_path or MANIFEST_OUT
    impls_path = impls_path or IMPLS_OUT
    problems = []
    for path, text in ((manifest_path, manifest_text), (impls_path, impls_text)):
        if not path.exists():
            problems.append(f"missing: {path}")
            continue
        old = path.read_text(encoding="utf-8")
        if _normalize(old) != _normalize(text):
            problems.append(f"drift: {path}")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="server.py → manifest + tool_impls_gen")
    ap.add_argument("--source", type=Path, default=DEFAULT_SOURCE,
                    help="源仓 server.py，默认 ../sciforge/sciforge/server.py")
    ap.add_argument("--write", action="store_true", help="落盘两产物")
    ap.add_argument("--check", action="store_true", help="与已提交产物 diff，漂移 exit 1")
    args = ap.parse_args(argv)

    if not args.source.exists():
        print(f"source not found: {args.source}", file=sys.stderr)
        return 2
    src = args.source.read_text(encoding="utf-8")
    tools = extract_tools(src)
    helpers = extract_helpers(src, tools)
    assign_groups(tools)
    commit = _source_commit(args.source)
    manifest_text = render_manifest(tools, commit)
    impls_text = render_impls(tools, helpers, commit)

    if args.write:
        MANIFEST_OUT.write_text(manifest_text, encoding="utf-8")
        IMPLS_OUT.write_text(impls_text, encoding="utf-8")
        print(f"wrote {MANIFEST_OUT} ({len(tools)} tools)")
        print(f"wrote {IMPLS_OUT}")

    if args.check:
        problems = check_drift(manifest_text, impls_text)
        for p in problems:
            print(p, file=sys.stderr)
        if problems:
            return 1
        print(f"check clean: {len(tools)} tools @ {commit[:12]}")
        return 0

    hist: dict[str, int] = {}
    for t in tools:
        hist[t["group"]] = hist.get(t["group"], 0) + 1
    print(f"static tools: {len(tools)} @ {commit[:12]}")
    for title, _ in GROUPS:
        print(f"  {title}: {hist.get(title, 0)}")
    print(f"  其他: {hist.get('其他', 0)}")
    cands = [t["name"] for t in tools
             if any(h in t["summary"] for h in APPROVAL_HINTS)]
    print(f"approval candidates ({len(cands)}):")
    for name in cands:
        print(f"  {name}")
    print(f"APPROVAL_TOOLS hardcoded ({len(APPROVAL_TOOLS)}): "
          f"{sorted(APPROVAL_TOOLS)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

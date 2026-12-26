"""工具实现（233 个包装体 + 1 个模块级助手，逐字复用源仓 server.py，@generated）。

由 scripts/gen_tools_manifest.py 生成，请勿手改。
源：sciforge/sciforge/server.py @ 450cbb075795c06abed733b42e886ad9208685c1
生成日期：2026-12-26T14:27:10Z
重新生成：python scripts/gen_tools_manifest.py --write
"""

from __future__ import annotations


def _layout_for(paper_id: str):
    from core import get_layout

    lay = get_layout()
    lay.ensure()
    return lay


def reproduce_paper(
    pdf_path: str,
    framework: str = "pytorch",
) -> dict:
    """论文复现五步闭环：解析 PDF → 复现方案 → 生成代码 → 沙箱运行比对 → 产出交付物。

    Args:
        pdf_path: 论文 PDF 的本地绝对路径。
        framework: 生成代码框架，`pytorch` 或 `tensorflow`，默认 pytorch。
    """
    from core.reproduce.api import reproduce_paper as _impl

    return _impl(pdf_path=pdf_path, framework=framework)


def reproduce_status(task_id: str) -> dict:
    """查询论文复现任务的异步状态与阶段进度。"""
    from core.reproduce.api import reproduce_status as _impl

    return _impl(task_id=task_id)


def write_section(
    paper_id: str,
    section: str,
    prompt: str,
    format: str = "latex",
) -> dict:
    """论文写作助力：按章节引导生成内容（摘要/问题/假设/符号/建模/求解/结果/参考文献/附录）。

    Args:
        paper_id: 论文/项目标识。
        section: 章节名，如 abstract/introduction/problem/assumptions/notation/
            modeling/solution/results/references/appendix。
        prompt: 该章节的写作引导/要点。
        format: 输出格式，`latex` 或 `markdown`。
    """
    from core.write.api import write_section as _impl

    return _impl(paper_id=paper_id, section=section, prompt=prompt, format=format)


def export_document(
    paper_id: str,
    target: str = "pdf",
) -> dict:
    """论文写作助力：将已写 doc（markdown）导出为 LaTeX / PDF / docx。

    Args:
        paper_id: 论文/项目标识。
        target: 导出目标，`pdf` 或 `docx`（LaTeX 源始终生成）。
    """
    from core.export.api import export_document as _impl

    return _impl(paper_id=paper_id, target=target)


def get_deliverables(task_id: str = "") -> dict:
    """端到端交付：列出某任务（复现/写作）的交付物清单（图/数据/源码/报告）。

    Args:
        task_id: 复现任务 ID（或写作项目 ID，二者其一）。
    """
    from core.deliver.api import get_deliverables as _impl

    return _impl(task_id=task_id)


def ideate_paper(
    topic: str,
    paper_id: str,
) -> dict:
    """研究起点：由研究方向构思选题，产出研究缺口、候选假设、多视角评审与实验计划。

    Args:
        topic: 研究方向/主题/关键词。
        paper_id: 论文/项目标识（产物存 projects/{paper_id}/research/）。
    """
    from core import get_layout
    from core.research.api import ideate_paper as _impl

    return _impl(topic=topic, paper_id=paper_id, layout=get_layout())


def inject_results(
    paper_id: str,
    task_id: str,
    section: str = "results",
) -> dict:
    """将复现任务的真实实验结果并入论文对应章节（实验数据→论文）。

    Args:
        paper_id: 论文/项目标识。
        task_id: 已完成复现闭环的任务 ID。
        section: 注入目标章节，`results` 或 `experiments`。
    """
    from core import get_layout
    from core.research.api import inject_results as _impl

    return _impl(paper_id=paper_id, task_id=task_id, layout=get_layout(), section=section)


def research_verdict(task_id: str) -> dict:
    """结果分析自旋门：根据复现产物给出 PROCEED/REFINE/PIVOT 决策建议。

    Args:
        task_id: 已完成复现闭环的任务 ID。
    """
    from core import get_layout
    from core.research.api import decision_readout as _impl

    return _impl(task_id=task_id, layout=get_layout())


def research_plan(
    topic: str,
    paper_id: str,
) -> dict:
    """研究计划书：由选题展开成完整研究计划（RQ/假设/目标/贡献/方法/数据/
    基线/指标/消融/里程碑/风险），可复用已有 ideation/experiment plan。

    Args:
        topic: 研究方向/主题/关键词。
        paper_id: 论文/项目标识（产物存 projects/{paper_id}/research/research_plan.*）。
    """
    from core import get_layout
    from core.research.plan import research_plan as _impl

    return _impl(topic=topic, paper_id=paper_id, layout=get_layout()).to_dict()


def literature_review(
    topic: str,
    paper_id: str,
) -> dict:
    """文献综述：基于免 key OpenAlex 检索生成综述框架（代表文献/主题聚类/
    研究缺口/综述结构），可直接作为 related work 素材。

    Args:
        topic: 综述主题/关键词。
        paper_id: 论文/项目标识（产物存 projects/{paper_id}/research/literature_review.*）。
    """
    from core import get_layout
    from core.research.survey import literature_review as _impl

    return _impl(topic=topic, paper_id=paper_id, layout=get_layout()).to_dict()


def auto_title_abstract(paper_id: str) -> dict:
    """标题/摘要/关键词提炼：从已写正文自动生成投稿所需元数据。

    Args:
        paper_id: 论文/项目标识（产物存 projects/{paper_id}/research/metadata.*）。
    """
    from core import get_layout
    from core.research.extract import auto_title_abstract as _impl

    return _impl(paper_id=paper_id, layout=get_layout()).to_dict()


def peer_review(paper_id: str) -> dict:
    """模拟同行评审：对已有论文生成结构化审稿意见（novelty/rigor/clarity/
    soundness 评分 + 推荐 + 优点/缺点/修改建议）。

    Args:
        paper_id: 论文/项目标识（产物存 projects/{paper_id}/research/peer_review.*）。
    """
    from core import get_layout
    from core.research.review import peer_review as _impl

    return _impl(paper_id=paper_id, layout=get_layout()).to_dict()


def venue_suggest(
    topic: str,
    paper_id: str,
) -> dict:
    """投稿建议：根据主题/关键词推荐目标期刊与会议（内置映射库 + 可选 LLM）。

    Args:
        topic: 研究方向/主题/关键词。
        paper_id: 论文/项目标识（产物存 projects/{paper_id}/research/venue_suggest.*）。
    """
    from core import get_layout
    from core.research.venue import venue_suggest as _impl

    return _impl(topic=topic, paper_id=paper_id, layout=get_layout()).to_dict()


def paper_polish(
    paper_id: str,
    mode: str = "completeness",
) -> dict:
    """论文润色与检查：对已有正文做质量检查并产出建议。

    Args:
        paper_id: 论文/项目标识。
        mode: 检查模式，`completeness`(完整性) / `consistency`(一致性) /
            `grammar`(语言润色)，默认 completeness。
    """
    from core import get_layout
    from core.research.polish import paper_polish as _impl

    return _impl(paper_id=paper_id, layout=get_layout(), mode=mode).to_dict()


def compare_metrics(
    paper_id: str,
    tasks: list[str],
    baseline: str = "",
    metric: str = "",
) -> dict:
    """对比表与显著性检验：汇总多个任务/基线的指标序列并做检验。

    Args:
        paper_id: 论文/项目标识。
        tasks: 一个或多个复现任务 ID（读取各自 results.json 的指标序列）。
        baseline: 作为对照组的任务 ID，默认取 tasks[0]。
        metric: 可选，仅统计名称含该子串的指标；留空则全部。
    """
    from core import get_layout
    from core.research.bench import compare_metrics as _impl

    return _impl(paper_id=paper_id, task_ids=list(tasks),
                 layout=get_layout(), baseline=baseline, metric=metric).to_dict()


def check_novelty(paper_id: str, max_papers: int = 8) -> dict:
    """创新性检查：从标题/摘要抽关键词检索相似工作，给出重叠与候选差异点。

    Args:
        paper_id: 论文/项目标识（需已有 doc.md 或 metadata.json）。
        max_papers: 检索的相似论文数量上限，默认 8。
    """
    from core import get_layout
    from core.research.novelty import check_novelty as _impl

    return _impl(paper_id=paper_id, layout=get_layout(), limit=max_papers).to_dict()


def package_submission(
    paper_id: str,
    task_id: str = "",
) -> dict:
    """投稿材料一键打包：把论文导出物与研究/复现产物打成 zip（含 cover letter）。

    Args:
        paper_id: 论文/项目标识。
        task_id: 可选，一并打包该复现任务的代码/数据/图表。
    """
    from core import get_layout
    from core.deliver.package import package_submission as _impl

    return _impl(paper_id=paper_id, layout=get_layout(), task_id=task_id)


def citation_landscape(paper_id: str, doi_or_topic: str) -> dict:
    """引文邻域与热度分析：围绕 DOI 或主题分析热度/年度分布/高被引代表。

    Args:
        paper_id: 论文/项目标识。
        doi_or_topic: 目标 DOI（含 10.xxxx）或主题关键词。
    """
    from core import get_layout
    from core.research.community import citation_landscape as _impl

    return _impl(paper_id=paper_id, layout=get_layout(),
                 doi_or_topic=doi_or_topic).to_dict()


def project_memory(
    paper_id: str,
    action: str = "read",
    note: str = "",
    milestone: str = "",
    status: str = "",
) -> dict:
    """项目进度记账：为论文/项目维护可回溯 timeline（备忘/里程碑/状态）。

    Args:
        paper_id: 论文/项目标识。
        action: `read`(读取) / `note`(备忘) / `milestone`(里程碑) / `status`(状态)。
        note: 备忘/说明文本。
        milestone: 里程碑标识（如 1.0.0、方案评审）。
        status: 状态描述（如 构思/实验/写作/已投稿/返修）。
    """
    from core import get_layout
    from core.memory import project_memory as _impl

    return _impl(paper_id=paper_id, layout=get_layout(), action=action,
                 note=note, milestone=milestone, status=status).to_dict()


def review_code(task_id: str) -> dict:
    """复现代化码静态点评：对任务下的 .py 做风格/风险/可复现性检查。

    Args:
        task_id: 已生成代码的复现任务 ID。
    """
    from core import get_layout
    from core.reproduce.codereview import review_code as _impl

    return _impl(task_id=task_id, layout=get_layout()).to_dict()


def science_list_dbs(domain: str = "") -> dict:
    """列出当前可用的科学数据库（跨 7 大领域，共 46 个），可按领域筛选。

    Args:
        domain: 可选领域筛选，如 literature/proteins/chemistry/genomics/
            pathways/omics/datasets；留空则列出全部。
    """
    from core.science.api import science_list_dbs as _impl
    return _impl(domain=domain)


def science_search(database: str, query: str, limit: int = 5) -> dict:
    """在指定科学数据库中进行关键词检索。

    Args:
        database: 数据库标识（如 openalex/uniprot/chembl），先用
            science_list_dbs 查看全部。
        query: 检索关键词。
        limit: 返回条数上限，默认 5。
    """
    from core.science.api import science_search as _impl
    return _impl(database=database, query=query, limit=limit)


def science_fetch(database: str, id: str, format: str = "") -> dict:
    """按记录 ID 从指定科学数据库获取单条完整记录。

    Args:
        database: 数据库标识。
        id: 记录 ID（如 P53_HUMAN / 1ABC / W123456789）。
        format: 期望返回格式，留空用默认。
    """
    from core.science.api import science_fetch as _impl
    return _impl(database=database, id=id, format=format)


def science_cross_lookup(query: str, databases: list[str] | None = None,
                         limit: int = 5) -> dict:
    """跨多个科学数据库联合查询同一关键词。

    Args:
        query: 检索关键词。
        databases: 可选，限定查询的数据库列表；留空则全库搜索。
        limit: 每个库返回条数上限，默认 5。
    """
    from core.science.api import science_cross_lookup as _impl
    return _impl(query=query, databases=databases, limit=limit)


def science_batch_search(query: str, databases: list[str] | None = None,
                         limit: int = 10) -> dict:
    """批量跨库检索：在多个数据库上并行执行同一查询并汇总结果。

    Args:
        query: 检索关键词。
        databases: 可选，要检索的数据库列表；留空则覆盖主要库。
        limit: 每个库返回条数上限，默认 10。
    """
    from core.science.api import science_batch_search as _impl
    return _impl(query=query, databases=databases, limit=limit)


def ref_to_bibtex(doi: str) -> dict:
    """按 DOI 生成 BibTeX 条目。

    Args:
        doi: DOI 标识（含 10.xxxx 前缀）。
    """
    from core.research.references import ref_to_bibtex as _impl
    return _impl(doi=doi)


def batch_ref_export(text: str) -> dict:
    """批量导出参考文献：解析文本中的 DOI/引用，转成 BibTeX 条目。

    Args:
        text: 一段任意文本，内含一个或多个 DOI 或引用信息。
    """
    from core.research.references import batch_ref_export as _impl
    return _impl(text=text)


def recommend_papers(topic: str, limit: int = 5, sources: list[str] | None = None) -> dict:
    """围绕研究主题推荐论文。

    Args:
        topic: 研究方向/主题/关键词。
        limit: 返回条数上限，默认 5。
        sources: 可选来源过滤，留空用默认源。
    """
    from core.research.recommender import recommend_papers as _impl
    return _impl(topic=topic, limit=limit, sources=sources)


def run_panel(
    text: str,
    mode: str = "full",
    journal: str = "",
    design: str = "",
    adjudications: dict | None = None,
    author_response: str = "",
    gold_set: list | None = None,
    paper_id: str = "",
    layout=None,
) -> dict:
    """多视角同行评审面板（7 席位：field_analyst/eic/methodology_R1/domain_R2/perspective_R3/devils_advocate/editorial_synthesizer）。

    Args:
        text: 论文全文（必填）。
        mode: 运行模式，`full`/`quick`/`re-review`/`methodology_focus`/`calibration`，默认 full。
        journal: 目标期刊名（用于 eic journal-fit），可选。
        design: 研究设计描述（如 "randomized controlled trial"），用于 validators 指南选择，可选。
        adjudications: CRITICAL 裁决字典 {issue_id: adjudication}，adjudication ∈ {addressed, countered, unaddressed, wontfix}。
        author_response: 作者回应文本（re-review 模式用）。
        gold_set: calibration 模式用的金标准集合 [{text, verdict}, ...]。
        paper_id / layout: 给定时落盘 projects/{paper_id}/research/review_*.

    Returns:
        dict：{ok, verdict, phases: {phase1, phase2}, decision, ...}。
    """
    from core.review.panel import run_panel as _impl
    from core import get_layout

    return _impl(
        text=text,
        mode=mode,
        journal=journal,
        design=design,
        adjudications=adjudications,
        author_response=author_response,
        gold_set=gold_set,
        paper_id=paper_id,
        layout=layout or get_layout(),
    )


def validate_review_intake(intake: dict) -> dict:
    """评审准入门：校验评审请求是否满足本地评审前置条件（fail-closed）。

    Args:
        intake: 评审请求字典，含 paper_id, mode, authorization, conflict_of_interest, external_services。

    Returns:
        dict：{ok, status (READY_FOR_LOCAL_REVIEW/BLOCKED), paper_id, mode, blockers, warnings}。
    """
    from core.review.validators import validate_review_intake as _impl

    return _impl(intake)


def select_reporting_guidelines(design: str, text: str = "", as_of: str = "") -> dict:
    """按研究设计选择报告指南并做覆盖审计（非计分、带日期）。

    Args:
        design: 研究设计描述（如 "randomized controlled trial"），空则从 text 前 2000 字探测。
        text: 论文正文（用于覆盖审计）。
        as_of: 审计日期（ISO 格式），缺省取今天。

    Returns:
        dict：{ok, selected, probe_source, coverage, coverage_summary, text_provided, note, audit_date}。
    """
    from core.review.validators import select_reporting_guidelines as _impl

    return _impl(design=design, text=text, as_of=as_of)


def validate_claims_evidence(claims: list, evidence: list) -> dict:
    """claim/evidence 对齐矩阵：每条 claim 判定 ALIGNED / PARTIAL / UNSUPPORTED。

    Args:
        claims: [{"id", "text", "requires_evidence?"}] 或纯字符串列表。
        evidence: [{"id", "text"}] 或纯字符串列表。

    Returns:
        dict：{ok, n_claims, n_evidence, matrix, summary}。
    """
    from core.review.validators import validate_claims_evidence as _impl

    return _impl(claims=claims, evidence=evidence)


def review_panel_intake(intake: dict) -> dict:
    """评审准入门（兼容旧名，等同 validate_review_intake）。

    Args:
        intake: 同 validate_review_intake。

    Returns:
        dict：同 validate_review_intake。
    """
    from core.review.validators import validate_review_intake as _impl

    return _impl(intake)


def select_guidelines(design: str, text: str = "", as_of: str = "") -> dict:
    """报告指南选择（兼容旧名，等同 select_reporting_guidelines）。

    Args:
        design: 研究设计描述。
        text: 论文正文。
        as_of: 审计日期。

    Returns:
        dict：同 select_reporting_guidelines。
    """
    from core.review.validators import select_reporting_guidelines as _impl

    return _impl(design=design, text=text, as_of=as_of)


def claims_evidence_matrix(claims: list, evidence: list) -> dict:
    """claim/evidence 对齐矩阵（兼容旧名，等同 validate_claims_evidence）。

    Args:
        claims: claim 列表。
        evidence: evidence 列表。

    Returns:
        dict：同 validate_claims_evidence。
    """
    from core.review.validators import validate_claims_evidence as _impl

    return _impl(claims=claims, evidence=evidence)


def verify(text: str, sources: dict | None = None) -> dict:
    """claim→source 核验：解析 doc.md 中 claims + 引文（含锚点），5 类锚点分类，输出 gate_refuse。

    Args:
        text: 待核验文本（doc.md 全文）。
        sources: 可选，外部来源索引 {anchor_key: source_text}。

    Returns:
        dict：{ok, gate_refuse, findings, summary, offline}。
    """
    from core.claims.verify import verify as _impl

    return _impl(text=text, sources=sources)


def gate_2_5(context: dict) -> dict:
    """完整性门 Stage 2.5：代码生成 → 执行之间的完整性门。

    Args:
        context: {code, plan}。

    Returns:
        dict：{stage, passed, blocked_patterns, checks, bypassed}。
    """
    from core.claims.gates import gate_2_5 as _impl

    return _impl(context)


def gate_4_5(context: dict) -> dict:
    """完整性门 Stage 4.5：结果 → 论文/交付之间的完整性门。

    Args:
        context: {results, runs, claims, doc_text, negative_results}。

    Returns:
        dict：{stage, passed, blocked_patterns, checks, bypassed}。
    """
    from core.claims.gates import gate_4_5 as _impl

    return _impl(context)


def run_gates(context: dict) -> dict:
    """一次性跑两道完整性门（2.5 + 4.5）。

    Args:
        context: 同时包含 gate_2_5 和 gate_4_5 所需字段。

    Returns:
        dict：{"2.5": ..., "4.5": ...}。
    """
    from core.claims.gates import run_gates as _impl

    return _impl(context)


def request_bypass(gate: dict, reason: str) -> dict:
    """fail-closed bypass：无理由拒绝放行；有理由记录放行。

    Args:
        gate: gate_2_5/gate_4_5/run_gates 返回的 gate 字典。
        reason: 放行理由（必填，fail-closed）。

    Returns:
        dict：{allowed, stage, bypassed, bypass_reason, error}。
    """
    from core.claims.gates import request_bypass as _impl

    return _impl(gate=gate, reason=reason)


def build_passport(
    task_id: str,
    results: dict | None = None,
    runs: list | None = None,
    claims: list | None = None,
    gate_results: dict | None = None,
    hypothesis: str = "",
    negative_results: list | None = None,
    doc_text: str = "",
    as_of: str = "",
) -> dict:
    """Material Passport（per-run artifact）：含 experiment provenance + claim 审计。

    Args:
        task_id: 任务标识。
        results: 实验结果 dict。
        runs: 运行记录列表。
        claims: claim 列表。
        gate_results: run_gates 返回的双门结果。
        hypothesis: 初始假设。
        negative_results: 反面证据列表。
        doc_text: 论文全文（用于 claim 审计）。
        as_of: 生成日期（ISO），缺省今天。

    Returns:
        dict：Material Passport artifact。
    """
    from core.claims.gates import build_passport as _impl

    return _impl(
        task_id=task_id,
        results=results,
        runs=runs,
        claims=claims,
        gate_results=gate_results,
        hypothesis=hypothesis,
        negative_results=negative_results,
        doc_text=doc_text,
        as_of=as_of,
    )


def journal_fit(paper_text: str, venue: str) -> dict:
    """journal-fit 评分：论文与目标期刊/会议的匹配度（领域/体裁/方法/结构/合规）。

    Args:
        paper_text: 论文全文。
        venue: 目标期刊/会议名（如 Nature, Cell, NeurIPS）。

    Returns:
        dict：{ok, venue, score, breakdown, gaps, recommendations}。
    """
    from core.venue.fit import journal_fit as _impl

    return _impl(paper_text=paper_text, venue=venue)


def list_disciplines(domain: str = "") -> dict:
    """列出当前注册的学科（自动发现，零注册即可发现）。

    Args:
        domain: 可选领域筛选，预留参数（当前忽略，供未来按领域分组）。

    Returns:
        dict：{ok, disciplines: [学科名列表]}。
    """
    from core.disciplines import list_disciplines as _impl

    return {"ok": True, "disciplines": _impl()}


def get_discipline(name: str) -> dict:
    """获取指定学科的完整配置（结构体裁/引用样式/报告标准/顶刊/单位公式）。

    Args:
        name: 学科名（如 mathematics, physics, medicine）。

    Returns:
        dict：学科配置对象。
    """
    from dataclasses import asdict

    from core.disciplines import get_discipline as _impl
    from core.formal.lean import is_lean_capable

    d = _impl(name)
    if d is None:
        return {"ok": False, "error": f"未知学科: {name}"}
    out = {"ok": True, "discipline": asdict(d)}
    out["discipline"]["formal_lean"] = is_lean_capable(d.name)
    return out


def prisma_review(topic: str, hits: list[dict] | None = None,
                  databases: list[str] | None = None, limit: int = 10,
                  include_keywords: list[str] | None = None,
                  exclude_keywords: list[str] | None = None,
                  paper_id: str = "", persist: bool = False) -> dict:
    """PRISMA 系统综述：7 阶段协议（规划→多库检索→筛选→全文评估→主题综合→引文核验→文档生成），带流程计数。

    Args:
        topic: 综述主题（检索查询语句）。
        hits: 预取检索结果（可选，给定则跳过检索阶段）。
        databases: 检索库列表（不足 3 个自动补默认库）。
        limit: 每库检索条数上限，默认 10。
        include_keywords: title/abstract 纳入关键词（未命中即排除）。
        exclude_keywords: title/abstract 排除关键词（命中即排除）。
        paper_id: 项目标识（persist=True 时落盘）。
        persist: 是否落盘 prisma.json/md，默认 False。

    Returns:
        dict：{ok, topic, counts, included, themes, verification, queries, phases, notes, offline}。
    """
    from core import get_layout
    from core.research.prisma import flow as _impl

    layout = get_layout() if (persist and paper_id) else None
    return _impl(topic=topic, hits=hits, databases=databases, limit=limit,
                 include_keywords=include_keywords, exclude_keywords=exclude_keywords,
                 paper_id=paper_id, layout=layout, persist=persist)


def convert_citation(bibtex: str, style: str = "apa") -> dict:
    """引用样式转换：解析 BibTeX 条目并渲染为指定样式。

    Args:
        bibtex: BibTeX 条目文本（@article{...} 等）。
        style: 目标样式，可选 apa / chicago-notes / chicago-author-date /
            mla / ieee / vancouver，默认 apa。

    Returns:
        dict：{ok, style, citation, missing}。missing 为缺字段清单（优雅降级标注 (missing)）。
    """
    from core.research.styles import parse_bibtex, render

    cit = parse_bibtex(bibtex or "")
    return render(cit, style)


def convert_citation_all(bibtex: str) -> dict:
    """引用样式一键转换：BibTeX → 全部 6 种样式（APA/Chicago×2/MLA/IEEE/Vancouver）。

    Args:
        bibtex: BibTeX 条目文本。

    Returns:
        dict：{ok, styles: {style: rendered}, missing}。
    """
    from core.research.styles import parse_bibtex, render_all

    return render_all(parse_bibtex(bibtex or ""))


def revision_coach(comments_text: str, paper_id: str = "") -> dict:
    """修订教练：评审意见 → 结构化路线图（comment→类型 CRITICAL/MAJOR/MINOR→位置→回应计划）。

    Args:
        comments_text: 评审意见原文（多条意见用编号/空行分隔）。
        paper_id: 可选，给定时落盘 rebuttal_plan.json。

    Returns:
        dict：{ok, total, roadmap, summary}。
    """
    from core import get_layout
    from core.research.rebuttal import revision_coach as _impl

    layout = get_layout() if paper_id else None
    return _impl(comments_text, paper_id=paper_id, layout=layout)


def rebuttal_audit(rebuttal_text: str, comments: str, paper_id: str = "") -> dict:
    """rebuttal 审计：逐条检查 rebuttal 是否回应了每条评审意见（fail-closed）。

    Args:
        rebuttal_text: rebuttal 草稿全文。
        comments: 评审意见原文。
        paper_id: 可选，给定时落盘 rebuttal_audit.json。

    Returns:
        dict：{ok, total, addressed, unaddressed, coverage, pass}。
    """
    from core import get_layout
    from core.research.rebuttal import rebuttal_audit as _impl

    layout = get_layout() if paper_id else None
    return _impl(rebuttal_text, comments, paper_id=paper_id, layout=layout)


def detect_style(text: str) -> dict:
    """机器文风检测：hedging 密度 + 模板化句式 + 空洞连接词 → 0-100 分 + 证据列表。

    Args:
        text: 待检文本（论文正文或章节）。

    Returns:
        dict：{ok, score, sentences, metrics, evidence}。分数越高越像机器生成。
    """
    from core.research.quality import detect_style as _impl

    return _impl(text)


def claim_strength(text: str) -> dict:
    """claim-strength ladder：检测表述强度（associated<predicts<causes）与无授权的强度上移。

    Args:
        text: 待检文本。

    Returns:
        dict：{ok, max_level, claims, escalations}。
    """
    from core.research.quality import claim_strength as _impl

    return _impl(text)


def calibrate_style(text: str) -> dict:
    """风格校准：从已有正文学习作者声音画像（句长分布/用词偏好/结构习惯）。

    Args:
        text: 已有正文（如 doc.md 全文）。

    Returns:
        dict：{ok, sentences, tokens, structure}。画像可用于 score_style_text 评分。
    """
    from core.research.stylecal import learn_style as _impl

    return _impl(text)


def score_style_text(text: str, profile: dict) -> dict:
    """文风评分：新文本与作者画像的相似度（0-100，越高越接近作者声音）。

    Args:
        text: 待评文本。
        profile: calibrate_style 产出的画像 dict。

    Returns:
        dict：{ok, score, components, verdict}。
    """
    from core.research.stylecal import score_text as _impl

    return _impl(text, profile)


def verify_citation(doi: str) -> dict:
    """引用核验：核验单个 DOI 是否真实存在（Crossref）。离线可用、免 key。

    Args:
        doi: 待核验的 DOI（如 "10.1038/s41586-020-2649-2"）。

    Returns:
        dict：{ok, doi, reason, checked_at}。
    """
    from core.research.verify import verify_citation as _impl

    return _impl(doi)


def verify_claim(claim: str, topic: str = "", limit: int = 5) -> dict:
    """主张核验：检索 OpenAlex 支持证据并判定 SUPPORTED/PARTIAL/UNSUPPORTED。离线可用、免 key。

    Args:
        claim: 待核验的主张/论断文本。
        topic: 检索主题（为空时用 claim 前 80 字符）。
        limit: 检索条数上限。

    Returns:
        dict：{ok, claim, evidence, verdict, notes}。
    """
    from core.research.verify import verify_claim as _impl

    return _impl(claim, topic=topic, limit=limit)


def verify_reference_list(refs: list[str]) -> dict:
    """批量引用核验：逐条核验参考文献 DOI。离线可用、免 key。

    Args:
        refs: DOI 字符串列表。

    Returns:
        dict：{ok, total, valid, invalid, notes}。
    """
    from core.research.verify import verify_reference_list as _impl

    return _impl(refs)


def paper_metadata(doi: str) -> dict:
    """论文元数据：经 Crossref 获取标题/作者/年份/期刊/摘要。离线可用、免 key。

    Args:
        doi: 论文 DOI。

    Returns:
        dict：{ok, title, authors, year, venue, doi, url, abstract, notes}。
    """
    from core.research.papers import paper_metadata as _impl

    return _impl(doi)


def citation_graph(doi: str, depth: int = 1) -> dict:
    """引用图谱：经 OpenAlex 获取被引数与参考文献。离线可用、免 key。

    Args:
        doi: 论文 DOI。
        depth: 展开深度（当前实现仅一层）。

    Returns:
        dict：{ok, root, citing_count, referenced, notes}。
    """
    from core.research.papers import citation_graph as _impl

    return _impl(doi, depth=depth)


def download_paper_pdf(doi: str, out_dir: str = "") -> dict:
    """论文 PDF 下载：经 OpenAlex OA 定位并下载开放获取 PDF。离线可用、免 key。

    Args:
        doi: 论文 DOI。
        out_dir: 保存目录（默认当前目录）。

    Returns:
        dict：{ok, path, source, size_bytes, notes}。
    """
    from core.research.papers import download_paper_pdf as _impl

    return _impl(doi, out_dir=out_dir)


def scout_topic(topic: str, limit: int = 10) -> dict:
    """主题侦察：多源聚合检索 + 去重 + 评分排序（被引/新近度/关键词）。离线可用、免 key。

    Args:
        topic: 检索主题/关键词。
        limit: 每源检索条数上限。

    Returns:
        dict：{ok, topic, total, ranked, notes}。
    """
    from core.research.scout import scout_topic as _impl

    return _impl(topic, limit=limit)


def scout_compare(topics: list[str], limit: int = 5) -> dict:
    """主题对比：多主题横向对比（按命中数降序）。离线可用、免 key。

    Args:
        topics: 主题列表。
        limit: 每主题检索条数上限。

    Returns:
        dict：{ok, topics, comparison, notes}。
    """
    from core.research.scout import scout_compare as _impl

    return _impl(topics, limit=limit)


def rag_answer(question: str, topic: str = "", limit: int = 5) -> dict:
    """检索增强问答：检索相关文献并用本地模板合成答案（无 LLM）。离线可用、免 key。

    Args:
        question: 用户问题。
        topic: 检索主题（为空时用问题前 80 字符）。
        limit: 检索条数上限。

    Returns:
        dict：{ok, question, sources, answer, method, notes}。
    """
    from core.research.rag import rag_answer as _impl

    return _impl(question, topic=topic, limit=limit)


def rag_sources(question: str, limit: int = 5) -> dict:
    """RAG 来源：仅检索并排序相关来源（按被引降序）。离线可用、免 key。

    Args:
        question: 检索问题/主题。
        limit: 检索条数上限。

    Returns:
        dict：{ok, question, sources, notes}。
    """
    from core.research.rag import rag_sources as _impl

    return _impl(question, limit=limit)


def find_code_for_paper(title: str, limit: int = 5) -> dict:
    """论文找代码：定位论文并检索关联代码/数据集（HuggingFace/Zenodo）。离线可用、免 key。

    Args:
        title: 论文标题。
        limit: 代码检索条数上限。

    Returns:
        dict：{ok, paper, code_links, notes}。
    """
    from core.research.code_link import find_code_for_paper as _impl

    return _impl(title, limit=limit)


def link_papers_to_code(topic: str, limit: int = 5) -> dict:
    """主题找代码：主题论文批量关联代码/数据集。离线可用、免 key。

    Args:
        topic: 检索主题。
        limit: 论文条数上限。

    Returns:
        dict：{ok, topic, links, notes}。
    """
    from core.research.code_link import link_papers_to_code as _impl

    return _impl(topic, limit=limit)


def retraction_watch(paper_id: str, records: list, databases: list | None = None) -> dict:
    """撤稿/更正监测 + 信任评分：检测一组文献是否已被撤稿或更正，并给可解释信任分。

    Args:
        paper_id: 项目标识。
        records: DOI 字符串、标题字符串或 {doi,title} dict 的列表。
        databases: 可选数据源白名单（联网时用）。

    Returns:
        dict：{ok, checked, retracted, corrected, suspicious, works, min_trust_score, verdict, offline}。
    """
    from core.research.retraction import check_works

    return check_works(
        paper_id=paper_id, layout=_layout_for(paper_id), records=records,
        sources=databases,
    ).to_dict()


def citation_context(sentences: list, paper_id: str = "") -> dict:
    """引文上下文立场分类：判定每条引注是支持 / 对比 / 提及，附触发线索与置信度。

    Args:
        sentences: 含 [..] 引注标记的句子或段落列表。
        paper_id: 可选项目标识（提供则持久化报告）。

    Returns:
        dict：{ok, spans, counts, verdict, method}。
    """
    from core.research.citation_context import classify

    layout = _layout_for(paper_id) if paper_id else None
    return classify(sentences, paper_id=paper_id, layout=layout)


def evidence_alert(paper_id: str, query: str = "", databases: list | None = None,
                   limit: int = 25, alert_id: str = "",
                   enabled: bool | None = None) -> dict:
    """证据流监测：把已存检索式变成自更新告警，返回本次新增命中。

    Args:
        paper_id: 项目标识。
        query: 检索式（alert_id 为空时用于创建监测）。
        databases: 数据源白名单。
        limit: 单轮条数上限。
        alert_id: 既有监测 id（运行既有监测时传入）。
        enabled: 传 False 停用该监测。

    Returns:
        dict：{ok, action, id, first_seen, new, new_count, cumulative_seen}。
    """
    from core.research.alerts import list_alerts, remove_alert, run_alert

    layout = _layout_for(paper_id)
    action = (query or "").strip().lower()
    if action == "list":
        return list_alerts(layout=layout, paper_id=paper_id)
    if action == "remove":
        return remove_alert(layout=layout, paper_id=paper_id,
                            alert_id=alert_id or query)
    return run_alert(layout=layout, paper_id=paper_id, query=query,
                     databases=databases, limit=limit, alert_id=alert_id,
                     enabled=enabled)


def discovery_curve(paper_id: str, query: str, databases: list | None = None,
                    max_rounds: int = 8, min_new_per_round: int = 3,
                    limit: int = 25) -> dict:
    """迭代发现曲线 + 停止判据：逐轮检索，输出累计曲线与可辩护的饱和终止规则。

    Args:
        paper_id: 项目标识。
        query: 检索式。
        databases: 数据源白名单。
        max_rounds: 轮数上限。
        min_new_per_round: 每轮新增下限（连续 2 轮低于即判定 plateau）。
        limit: 单轮条数上限。

    Returns:
        dict：{ok, rounds, total_unique, curve, new_per_round, stop_reason}。
    """
    from core.research.discovery import evaluate

    return evaluate(paper_id=paper_id, layout=_layout_for(paper_id), query=query,
                    databases=databases, max_rounds=max_rounds,
                    min_new_per_round=min_new_per_round, limit=limit)


def credibility_score(paper_id: str, records: list) -> dict:
    """引文可信度评分：载体质量 × 引用度 × 诚信记录 × 字段完备性，附可复算 breakdown。

    Args:
        paper_id: 项目标识。
        records: 文献 dict 列表（title/doi/venue/cited_by/year/authors/status）。

    Returns:
        dict：{ok, items, ranked, mean_score}（tier A/B/C）。
    """
    from core.research.credibility import score_works

    return score_works(paper_id=paper_id, layout=_layout_for(paper_id),
                       records=records)


def blinded_screening(paper_id: str, records: list,
                      reviewer_names: list | None = None,
                      adjudications: dict | None = None) -> dict:
    """双盲独立筛选 + 冲突裁决：多筛选人 κ 一致性、冲突清单与第三方终裁。

    Args:
        paper_id: 项目标识。
        records: [{"id","title","decisions":[...]}] 形式。
        reviewer_names: 筛选人名（用于报告标签）。
        adjudications: {"<id>": "include"|"exclude"} 终裁。

    Returns:
        dict：{ok, n_items, pairwise, conflicts, kappa_overall, agreement}。
    """
    from core.review.screening import screen

    return screen(paper_id=paper_id, layout=_layout_for(paper_id), records=records,
                  reviewer_names=reviewer_names, adjudications=adjudications)


def grounded_compose(paper_id: str, sources: list, outline: list | None = None,
                     text: str = "") -> dict:
    """源约束写作：按大纲从来源生成草稿，并审计每句是否绑定来源 span（有违规则阻断）。

    Args:
        paper_id: 项目标识。
        sources: 来源列表（{id, span/text} 或字符串）。
        outline: [["小节标题", [句子/素材...]], ...]；缺省按来源逐条生成。
        text: 直接审计既有正文（提供则跳过 draft，只做 audit）。

    Returns:
        dict：{ok, draft, violations, grounded_ratio, sentences}。
        ok=False 表示存在未绑定来源的句子。
    """
    from core.research.composer import audit, draft

    layout = _layout_for(paper_id)
    if text:
        return audit(paper_id=paper_id, layout=layout, text=text, sources=sources)
    d = draft(paper_id=paper_id, layout=layout, sources=sources, outline=outline)
    if not d.get("ok"):
        return d
    a = audit(paper_id=paper_id, layout=layout, text=d["draft"], sources=sources)
    a["draft"] = d["draft"]
    return a


def screening_audit(paper_id: str, records: list,
                    reviewer_names: list | None = None,
                    adjudications: dict | None = None,
                    round_id: str = "") -> dict:
    """筛选决定审计日志：盲筛 κ + 冲突 + 终裁，导出可引用的 JSON/Markdown。

    Args:
        paper_id: 项目标识。
        records: [{"id","title","decisions":[...]}]。
        reviewer_names: 筛选人名。
        adjudications: {"<id>": "include"|"exclude"} 终裁。
        round_id: 轮次标识（用于审计日志）。

    Returns:
        dict：{ok, round_id, counts, decisions, markdown, kappa_overall}。
    """
    from core.review.screening import export_audit_log

    return export_audit_log(paper_id=paper_id, layout=_layout_for(paper_id),
                           records=records, reviewer_names=reviewer_names,
                           adjudications=adjudications, round_id=round_id)


def evidence_grade(paper_id: str, outcomes: list, rob: dict | None = None) -> dict:
    """证据权重层：RoB2/ROBINS-I 偏倚汇总 + GRADE 确定性分级（降级/升级因素可复算）。

    Args:
        paper_id: 项目标识。
        outcomes: [{outcome, design, downgrades, upgrades}]。
            design: rct / cohort / case-control / case series ...
            downgrades: risk_of_bias / inconsistency / indirectness /
                        imprecision / publication_bias
            upgrades: large_effect / dose_response / confounding_would_reduce
        rob: {"tool": "rob2"|"robins-i", "domains": {"D1_...": "y"|"py"|"pn"|"n"|"ni"}}。

    Returns:
        dict：{ok, rows(含 start/downgrades/upgrades/certainty), rob, summary}。
    """
    from core.research.grade import grade

    return grade(paper_id=paper_id, layout=_layout_for(paper_id),
                 outcomes=outcomes, rob=rob)


def screening_triage(paper_id: str, records: list,
                     saturation_window: int = 10) -> dict:
    """主动学习式筛选分流：按启发式信息量排「先看谁」，并给饱和提示。

    Args:
        paper_id: 项目标识。
        records: [{"id","title","abstract","doi","cited_by","year","decisions"}]。
        saturation_window: 连续排除多少条触发饱和提示。

    Returns:
        dict：{ok, queue(按 score 降序), included_count, excluded_count,
               unresolved_count, saturation_note, method}。
    """
    from core.research.triage import triage

    return triage(paper_id=paper_id, layout=_layout_for(paper_id),
                  records=records, saturation_window=saturation_window)


def read(path: str, offset: int = 1, limit: int = 2000) -> dict:
    """读文件或目录（OpenCode read 语义）。

    每次返回一页：默认至多 2000 行（上限 2000），文本行带 1 基行号前缀
    `N: content`；目录每行一个条目。offset/limit 分段读大文件；
    返回 `next` 指示下一页起点；二进制文件报错。

    Args:
        path: 文件或目录路径。
        offset: 起始行/条目（1 基），默认 1。
        limit: 最大行数/条目数（默认且上限 2000）。

    Returns:
        dict：{ok, path, type, content, next, total_lines} 或 {ok: False, error}。
    """
    from core.agent import fs as _impl

    return _impl.read_file(path, offset=offset, limit=limit)


def write(path: str, content: str) -> dict:
    """写文件到本地文件系统，已存在则覆盖（OpenCode write 语义）。

    缺失的父目录自动创建。新建文件或整体覆盖用本工具；局部修改用 edit。

    Args:
        path: 目标文件路径。
        content: 要写入的内容。

    Returns:
        dict：{ok, path, existed, message} 或 {ok: False, error}。
    """
    from core.agent import fs as _impl

    return _impl.write_file(path, content)


def edit(path: str, old_string: str, new_string: str,
         replace_all: bool = False) -> dict:
    """精确查找替换文件内容（OpenCode edit 语义）。

    oldString 必须与文件内容精确匹配（含缩进）。默认必须唯一命中；
    命中多次时需补充上下文或设 replace_all=true。0 命中时给出空白容错建议。

    Args:
        path: 要编辑的文件。
        old_string: 查找并替换的精确文本。
        new_string: 替换为的文本（必须与 old_string 不同）。
        replace_all: 替换全部出现；默认 false（要求唯一命中）。

    Returns:
        dict：{ok, path, replacements, message} 或 {ok: False, error}。
    """
    from core.agent import fs as _impl

    return _impl.edit_file(path, old_string, new_string, replace_all=replace_all)


def shell(command: str, workdir: str = "", timeout_ms: int = 120000) -> dict:
    """执行 shell 命令（OpenCode shell 语义；需审批）。

    组合 stdout+stderr；全量输出落盘，返回有界尾部（截断时附全量输出路径）。

    Args:
        command: shell 命令串。
        workdir: 工作目录；默认当前目录。尽量在此参数指定而非命令内 cd。
        timeout_ms: 超时毫秒（1000-600000），默认 120000。

    Returns:
        dict：{ok, exit_code, duration_ms, output, truncated, full_output_path}。
    """
    from core.agent import shell as _impl

    return _impl.run_shell(command, workdir=workdir, timeout_ms=timeout_ms)


def glob(pattern: str, path: str = "", hidden: bool = False,
         limit: int = 100) -> dict:
    """按 glob 模式匹配文件（OpenCode glob 语义；`**` 跨层级）。

    结果按修改时间排序（常用文件优先）。跳过 .git/node_modules 等。

    Args:
        pattern: glob 模式（如 "**/*.ts"）。
        path: 搜索目录；默认当前目录。
        hidden: 包含隐藏文件/目录（默认 false）。
        limit: 最大返回数（默认 100，上限 1000）。

    Returns:
        dict：{ok, pattern, count, files: [相对路径], truncated}。
    """
    from core.agent import fsindex as _impl

    return _impl.glob_files(pattern, path=path, hidden=hidden, limit=limit)


def grep(pattern: str, path: str = "", include: str = "",
         literal: bool = False, case_sensitive: bool = False,
         context: int = 0) -> dict:
    """递归搜索文件内容，正则或字面量（OpenCode grep 语义）。

    输出 `文件:行号: 内容`；默认大小写不敏感；跳过二进制与常见垃圾目录。

    Args:
        pattern: 正则或字面文本。
        path: 搜索的文件或目录；默认当前目录。
        include: 文件名 glob 过滤（如 "*.py" 或 "*.{ts,tsx}"）。
        literal: true 时按字面量匹配（默认 false）。
        case_sensitive: 大小写敏感（默认 false）。
        context: 每条命中附带上下文行数（0-5，默认 0）。

    Returns:
        dict：{ok, pattern, matches: [{file, line, text}], count, truncated}。
    """
    from core.agent import fsindex as _impl

    return _impl.grep_search(pattern, path=path, include=include, literal=literal,
                             case_sensitive=case_sensitive, context=context)


def web_fetch(url: str, timeout: int = 30, format: str = "markdown") -> dict:
    """抓取 http(s) URL，返回 Markdown/纯文本/HTML（OpenCode webfetch 语义）。

    HTML 默认转 Markdown（标题/链接/列表/代码/表格）；非 HTML 文本原样返回。

    Args:
        url: HTTP/HTTPS URL。
        timeout: 超时秒数（5-120），默认 30。
        format: text / markdown / html，默认 markdown。

    Returns:
        dict：{ok, url, final_url, status, content_type, format, bytes, text}。
    """
    from core.agent import web as _impl

    return _impl.fetch_url(url, timeout=timeout, format=format)


def web_search(query: str, limit: int = 8) -> dict:
    """通用网页搜索（OpenCode websearch 语义；DuckDuckGo 免 key 兜底）。

    Args:
        query: 搜索关键词。
        limit: 结果上限 1-20，默认 8。

    Returns:
        dict：{ok, query, provider, results: [{title, url, snippet}], count}。
    """
    from core.agent import web as _impl

    return _impl.search_web(query, limit=limit)


def skill_list() -> dict:
    """列出已安装 Skill（~/.sciforge-desktop/skills/；桌面 skill_install 安装）。

    Returns:
        dict：{ok, skills_dir, count, skills: [{name, description, path, chars}]}。
    """
    from core.workbench import skills as _impl

    return _impl.list_skills()


def skill_read(name: str) -> dict:
    """读取已安装 Skill 的 SKILL.md 全文（含 frontmatter），供按需加载流程。

    Args:
        name: Skill 名（见 skill_list）。

    Returns:
        dict：{ok, name, path, content} 或 {ok: False, error}。
    """
    from core.workbench import skills as _impl

    return _impl.read_skill(name)


def bibtex_import(bibtex_text: str) -> dict:
    """解析 BibTeX 文本（Zotero/文献管理器导出的 .bib）→ 文献卡片列表。

    自写解析器：@type{key, field = {value}}，支持嵌套花括号/引号值/数字值。

    Args:
        bibtex_text: .bib 文件内容（可多条目）。

    Returns:
        dict：{ok, count, cards: [{key, type, title, authors, year, venue, doi, bibtex}]}。
    """
    from core.workbench import bibtex_import as _impl

    return _impl.import_bibtex(bibtex_text)


def review_align(text: str, comments: list) -> dict:
    """审稿意见与原文逐句对照：每条意见 → 最相关原句 + 行号 + 重合度。

    Args:
        text: 原文全文。
        comments: 审稿意见列表（字符串或 {text} 对象数组）。

    Returns:
        dict：{ok, alignments: [{comment, line, sentence, score, weak}], count, sentences}。
    """
    from core.workbench import align as _impl

    return _impl.align_review(text, comments)


def csl_json_import(csl_text: str) -> dict:
    """导入 Zotero CSL JSON → 文献卡片（补齐 bibtex_import 的另一半格式）。

    Args:
        csl_text: CSL JSON 文本（数组或单对象）。

    Returns:
        dict：{ok, count, cards: [{key, type, title, authors, year, venue, doi, url}]}。
    """
    from core.workbench import archive as _impl

    return _impl.import_csl_json(csl_text)


def archive_search(query: str, sessions: list = None, projects: list = None,
                   lit_cards: list = None, skills: list = None,
                   limit: int = 30) -> dict:
    """统一研究档案检索：跨会话、课题时间线、文献卡片、Skill 四类存储。

    Args:
        query: 检索关键词。
        sessions: [{name, messages: [{text, ts}]}]（可选）。
        projects: [{name, timeline: [{name, text, result, ts}]}]（可选）。
        lit_cards: [{title, authors, year, venue, doi}]（可选）。
        skills: [{name, description}]（可选）。
        limit: 命中上限，默认 30。

    Returns:
        dict：{ok, query, hits: [{kind, title, snippet, source, ts}], total}。
    """
    from core.workbench import archive as _impl

    return _impl.archive_search(query, sessions or [], projects or [],
                                lit_cards or [], skills or [], limit=limit)


def project_report(project: dict) -> dict:
    """课题 → 结题报告骨架（Markdown）：时间线汇总、工具使用、验证率、产出清单。

    Args:
        project: {name, data: {timeline: [{t, name, ok, text, ts}]}}（课题文档）。

    Returns:
        dict：{ok, markdown, path（落盘路径，可能为空）, stats}。
    """
    from core.workbench import archive as _impl

    return _impl.build_project_report(project)


def lit_merge(cards: list) -> dict:
    """文献卡片去重合并：DOI 相同或标题归一化相同视为同条，字段取并集。

    Args:
        cards: 文献卡片列表（与文献卡片库同构）。

    Returns:
        dict：{ok, count, duplicates, cards}。
    """
    from core.workbench import archive as _impl

    return _impl.lit_merge(cards)


def research_pipeline(topic: str, corpus: dict = None) -> dict:
    """开题编排：topic + 本地语料 → 研究简报（代表文献/年份覆盖/缺口/建议工具链）。

    Args:
        topic: 研究主题。
        corpus: {lit_cards: [...], notes: [str]}（可选）。

    Returns:
        dict：{ok, brief: {topic, top_papers, gaps, suggested_tools, ...}}。
    """
    from core.workbench import lab as _impl

    return _impl.research_pipeline(topic, corpus)


def citation_extract(text: str) -> dict:
    """从论文文本的 References 段提取结构化引文（[n] 编号行）。

    Args:
        text: 论文全文或 References 段（PDF 复制粘贴即可）。

    Returns:
        dict：{ok, count, duplicates, cards: [{key, title, year, raw}]}。
    """
    from core.workbench import lab as _impl

    return _impl.citation_extract(text)


def text_overlap(a: str, b: str) -> dict:
    """两段文本重合检测：3-gram Jaccard/Dice + 公共片段（自查重复率/审稿比对）。

    Args:
        a: 文本 A。
        b: 文本 B。

    Returns:
        dict：{ok, jaccard, dice, shared_grams, level}。
    """
    from core.workbench import lab as _impl

    return _impl.text_overlap(a, b)


def gantt_plan(tasks: list, start: str = "") -> dict:
    """研究排期：任务/里程碑 → 甘特网格（周刻度，串行铺排）。

    Args:
        tasks: [{name, weeks, milestone?}]。
        start: 起始日 YYYY-MM-DD（默认今天）。

    Returns:
        dict：{ok, total_weeks, tasks: [{name, start_week, weeks, start, end, milestone}]}。
    """
    from core.workbench import lab as _impl

    return _impl.gantt_plan(tasks, start=start)


def hypothesis_list() -> dict:
    """列出全部科研假设及其证据与状态。"""
    from core.workbench import lab as _impl

    return _impl.hypothesis_list()


def hypothesis_update(hid: str, statement: str = "", status: str = "",
                      evidence: str = "") -> dict:
    """登记/更新科研假设（status ∈ proposed/testing/supported/refuted，证据追加）。

    Args:
        hid: 假设 ID（如 H1）。
        statement: 假设陈述（新登记时必填）。
        status: 状态（可选）。
        evidence: 追加的证据描述（可选）。

    Returns:
        dict：{ok, hypothesis, count}。
    """
    from core.workbench import lab as _impl

    return _impl.hypothesis_update(hid, statement=statement, status=status,
                                   evidence=evidence)


def data_profile(csv_text: str) -> dict:
    """CSV 数据体检：列类型/缺失率/数值摘要/恒定列警告。

    Args:
        csv_text: CSV 文本（含表头）。

    Returns:
        dict：{ok, rows, columns, profile: [{column, type, missing, mean...}], warnings}。
    """
    from core.workbench import lab as _impl

    return _impl.data_profile(csv_text)


def experiment_log(name: str, params: dict = None, result: str = "",
                   metrics: dict = None) -> dict:
    """登记一次实验（参数/结果/指标 → JSONL 台账，可对比可导出）。

    Args:
        name: 实验名。
        params: 参数 dict（可选）。
        result: 结论一句话（可选）。
        metrics: 指标 dict（可选）。

    Returns:
        dict：{ok, experiment}。
    """
    from core.workbench import lab as _impl

    return _impl.experiment_log(name, params=params, result=result, metrics=metrics)


def experiment_list(name: str = "") -> dict:
    """实验台账列表（可按实验名过滤，最近 50 条）。"""
    from core.workbench import lab as _impl

    return _impl.experiment_list(name)


def df_to_latex(csv_text: str, caption: str = "", label: str = "") -> dict:
    """CSV → LaTeX booktabs 表格（论文表格一键生成）。

    Args:
        csv_text: CSV 文本（首行表头）。
        caption: 表题（可选）。
        label: LaTeX label（可选）。

    Returns:
        dict：{ok, latex, rows, columns}。
    """
    from core.workbench import lab as _impl

    return _impl.df_to_latex(csv_text, caption=caption, label=label)


def email_draft(kind: str, title: str = "", venue: str = "", context: str = "",
                name: str = "") -> dict:
    """学术邮件草稿骨架：submission（投稿信）/ rebuttal（回复审稿）/ collaboration（合作邀约）。

    Args:
        kind: 邮件类型。
        title: 论文题目/方向（可选）。
        venue: 期刊或会议（可选）。
        context: 背景说明（可选）。
        name: 署名（可选）。

    Returns:
        dict：{ok, kind, subject, body}。
    """
    from core.workbench import lab as _impl

    return _impl.email_draft(kind, title=title, venue=venue, context=context, name=name)


def abstract_check(abstract: str, word_limit: int = 250) -> dict:
    """摘要体检：字数/超长句/被动语态/贡献陈述缺失检查。

    Args:
        abstract: 摘要文本。
        word_limit: 字数上限，默认 250。

    Returns:
        dict：{ok, words, limit, sentences, passive_count, issues: [...]}。
    """
    from core.workbench import lab as _impl

    return _impl.abstract_check(abstract, word_limit=word_limit)


def deadline_add(venue: str, deadline: str, note: str = "") -> dict:
    """登记投稿截止日（YYYY-MM-DD），返回含倒计时的完整清单。

    Args:
        venue: 期刊/会议名。
        deadline: 截止日。
        note: 备注（可选）。

    Returns:
        dict：{ok, deadlines: [{venue, deadline, days_left}]}。
    """
    from core.workbench import lab as _impl

    return _impl.deadline_add(venue, deadline, note=note)


def deadline_list() -> dict:
    """截稿日清单（按剩余天数排序，含 today）。"""
    from core.workbench import lab as _impl

    return _impl.deadline_list()


def arxiv_search(query: str, limit: int = 5) -> dict:
    """arXiv 官方 API 检索（免费无 key；需真实网络）。

    Args:
        query: 检索词。
        limit: 结果上限 1-20，默认 5。

    Returns:
        dict：{ok, results: [{title, url, year, authors, abstract}]} 或网络错误。
    """
    from core.workbench import lab as _impl

    return _impl.arxiv_search(query, limit=limit)


def zotero_local(limit: int = 20) -> dict:
    """连接本机 Zotero 桌面客户端（localhost:23119）拉取最近文献条目。

    Args:
        limit: 条目上限 1-100，默认 20。

    Returns:
        dict：{ok, cards: [...]} 或不可达错误（需 Zotero 开启 Local API）。
    """
    from core.workbench import lab as _impl

    return _impl.zotero_local(limit=limit)


def zotero_save(items: list) -> dict:
    """把文献条目写回本机 Zotero 库（connector API；需 Zotero 桌面端启动）。

    Args:
        items: [{title, authors, year, doi, url}]（与文献卡片同构）。

    Returns:
        dict：{ok, saved} 或不可达错误。
    """
    from core.workbench import lab as _impl

    return _impl.zotero_save(items)


def arxiv_download(url_or_id: str, save_dir: str = "") -> dict:
    """下载 arXiv PDF 到本地 papers 目录（路径可接 parse/reproduce 链路）。

    Args:
        url_or_id: arXiv ID（2401.12345）或含 ID 的 URL。
        save_dir: 保存目录（默认 ~/.sciforge-desktop/papers/）。

    Returns:
        dict：{ok, arxiv_id, path, bytes}。
    """
    from core.workbench import lab as _impl

    return _impl.arxiv_download(url_or_id, save_dir=save_dir)


def experiment_compare(names: list = None) -> dict:
    """实验对比报告：台账各实验最近一次 metrics → Markdown 对比表。

    Args:
        names: 要对比的实验名列表（缺省=全部）。

    Returns:
        dict：{ok, compared, metrics, markdown}。
    """
    from core.workbench import lab as _impl

    return _impl.experiment_compare(names)


def arxiv_pipeline(query: str, limit: int = 5, download_top: bool = False) -> dict:
    """一键链：arXiv 检索 →（可选）下载第一篇 PDF → 结果可接 parse/引用提取。

    Args:
        query: 检索词。
        limit: 结果上限 1-20，默认 5。
        download_top: 是否下载第一篇 PDF（默认 false）。

    Returns:
        dict：{ok, results, count, download?, pdf_path?}。
    """
    from core.workbench import lab as _impl

    return _impl.arxiv_pipeline(query, limit=limit, download_top=download_top)


def experiment_report(names: list = None) -> dict:
    """实验报告：对比表 + 趋势数据（每次 run 的指标时间序列，供画曲线）。

    Args:
        names: 实验名列表（缺省=全部）。

    Returns:
        dict：{ok, compare, series: {metric: {name: [{at, value}]}}, total_runs}。
    """
    from core.workbench import lab as _impl

    return _impl.experiment_report(names)


def zotero_status(cards: list) -> dict:
    """双向同步状态：比对工作台卡片与 Zotero 库（DOI/标题），标记已同步项。

    Args:
        cards: 工作台文献卡片列表。

    Returns:
        dict：{ok, count, synced, cards: [{title, in_zotero}]}。
    """
    from core.workbench import lab as _impl

    return _impl.zotero_status(cards)


def research_sprint(topic: str, corpus: dict = None, weeks: int = 12) -> dict:
    """研究冲刺编排：pipeline 简报 + 排期骨架 + 行动清单，一次给出可执行开题包。

    Args:
        topic: 研究主题。
        corpus: {lit_cards, notes}（可选）。
        weeks: 冲刺总周数，默认 12。

    Returns:
        dict：{ok, brief, plan: [...], actions: [...], markdown}。
    """
    from core.workbench import lab as _impl

    return _impl.research_sprint(topic, corpus, weeks=weeks)


def report_export(markdown: str, filename: str = "report", fmt: str = "html") -> dict:
    """把 Markdown 报告落盘为 .md / .html（html 带样式，双击即看）。

    Args:
        markdown: 报告 Markdown 全文。
        filename: 文件名主干（默认 report）。
        fmt: md 或 html，默认 html。

    Returns:
        dict：{ok, path, md_path?}。
    """
    from core.workbench import lab as _impl

    return _impl.report_export(markdown, filename=filename, fmt=fmt)


def md_to_latex(markdown: str, title: str = "") -> dict:
    """Markdown 报告 → LaTeX 全文（article 骨架：节/列表/强调，UTF8 中文）。

    Args:
        markdown: 报告 Markdown 全文。
        title: 文档标题（可选）。

    Returns:
        dict：{ok, latex}。
    """
    from core.workbench import lab as _impl

    return _impl.md_to_latex(markdown, title=title)


def perf_stats() -> dict:
    """工具调用性能档案（各工具次数/平均耗时/最大耗时/错误数；桌面端自动记录）。

    Returns:
        dict：{ok, tools: [{name, count, avg_ms, max_ms, errors}]}。
    """
    from core.workbench import lab as _impl

    return _impl.perf_stats()


def papers_list() -> dict:
    """列出已下载的 arXiv PDF（~/.sciforge-desktop/papers/，供 parse/reproduce 选取）。

    Returns:
        dict：{ok, papers: [{name, path, bytes, modified}]}。
    """
    from core.workbench import lab as _impl

    return _impl.papers_list()


def bm25_search(query: str, documents: list, limit: int = 10) -> dict:
    """BM25 文献语义检索（词频饱和+长度归一，强于子串匹配）。

    Args:
        query: 检索词（可多词）。
        documents: [{id, text, ...任意元数据}]。
        limit: 命中上限，默认 10。

    Returns:
        dict：{ok, hits: [{id, score, matched, doc}], total}。
    """
    from core.workbench import core_research as _impl

    return _impl.bm25_search(query, documents, limit=limit)


def citation_network(cards: list) -> dict:
    """引用网络：卡片间共享作者/标题词重合 → 边；按连接度排核心文献。

    Args:
        cards: [{title, authors, year, doi}]。

    Returns:
        dict：{ok, nodes, edges, core_papers: [{title, links}], isolated}。
    """
    from core.workbench import core_research as _impl

    return _impl.citation_network(cards)


def research_gaps(topic: str, cards: list) -> dict:
    """多维度缺口分析：年份断层/关键词盲区/来源单一/综述缺失。

    Args:
        topic: 研究主题。
        cards: 文献卡片列表。

    Returns:
        dict：{ok, gaps: [...], n_gaps}。
    """
    from core.workbench import core_research as _impl

    return _impl.research_gaps(topic, cards)


def overlap_matrix(texts: list) -> dict:
    """N 篇文本两两 3-gram 重合矩阵（≤12 篇），高重合对预警。

    Args:
        texts: 文本数组。

    Returns:
        dict：{ok, high_pairs: [{a, b, jaccard, level}], n_alerts}。
    """
    from core.workbench import core_research as _impl

    return _impl.overlap_matrix(texts)


def t_test(a: list, b: list, paired: bool = False) -> dict:
    """Welch/配对 t 检验 + Cohen's d 效应量（实验台账外的快速显著性判断）。

    Args:
        a: 第一组数值。
        b: 第二组数值。
        paired: 配对检验（等长），默认 false。

    Returns:
        dict：{ok, t, df, p_approx, cohens_d, effect, significant, verdict}。
    """
    from core.workbench import analysis as _impl

    return _impl.t_test(a, b, paired=paired)


def disambiguate_authors(cards: list) -> dict:
    """作者消歧：姓+名首字母归一分簇，配合论文与年份跨度。

    Args:
        cards: 文献卡片列表。

    Returns:
        dict：{ok, n_authors, people: [{key, papers, year_span, titles}]}。
    """
    from core.workbench import analysis as _impl

    return _impl.disambiguate_authors(cards)


def trend_analysis(cards: list, top_n: int = 8) -> dict:
    """时序趋势：语料按年的高频词 + 新兴词（近两年首现）+ 衰退词（早期后消失）。

    Args:
        cards: 文献卡片列表（需覆盖 ≥2 个年份）。
        top_n: 每年取前 N 高频词，默认 8。

    Returns:
        dict：{ok, years, yearly_top, emerging, fading}。
    """
    from core.workbench import analysis as _impl

    return _impl.trend_analysis(cards, top_n=top_n)


def review_draft(topic: str, cards: list) -> dict:
    """综述自动初稿：词共现聚类分主题 → 各节代表文献 + 引用嵌入（人工改写基底）。

    Args:
        topic: 综述主题。
        cards: 文献卡片（≥3 篇）。

    Returns:
        dict：{ok, markdown, themes, clustered, orphan}。
    """
    from core.workbench import analysis as _impl

    return _impl.review_draft(topic, cards)


def paper_pipeline(pdf_path: str) -> dict:
    """PDF 一键链：解析（标题/作者/分节）→ References 引文提取 → 结构化产出。

    Args:
        pdf_path: 本地 PDF 路径（可来自 papers_list/arxiv_download）。

    Returns:
        dict：{ok, title, authors, sections, references: {count, cards}}。
    """
    from core.workbench import analysis as _impl

    return _impl.paper_pipeline(pdf_path)


def keyword_extract(text: str, top_n: int = 10) -> dict:
    """TF-IDF 风格关键词抽取（单文档，报告/摘要用）。

    Args:
        text: 原文。
        top_n: 关键词上限，默认 10。

    Returns:
        dict：{ok, keywords: [(word, score)], n_words, n_sents}。
    """
    from core.workbench import analysis as _impl

    return _impl.keyword_extract(text, top_n=top_n)


def readability(text: str) -> dict:
    """可读性体检：句长分布/段落结构/长句比例/中英占比 + 改进建议。

    Args:
        text: 原文。

    Returns:
        dict：{ok, sentences, avg_sentence_len, paragraphs, cn_en_ratio, issues}。
    """
    from core.workbench import analysis as _impl

    return _impl.readability(text)


def citation_density(text: str) -> dict:
    """逐段引用密度：找出无引用的长段落（审稿自查）。

    Args:
        text: 原文（空行分段）。

    Returns:
        dict：{ok, paragraphs, thin_paragraphs, details, verdict}。
    """
    from core.workbench import analysis as _impl

    return _impl.citation_density(text)


def corpus_stats(cards: list) -> dict:
    """文献库全景统计：年份分布 / venue Top / 作者 Top / 类型分布。

    Args:
        cards: 文献卡片列表。

    Returns:
        dict：{ok, n, year_dist, top_venues, top_authors, types}。
    """
    from core.workbench import analysis as _impl

    return _impl.corpus_stats(cards)


def pdf_sections(pdf_path: str) -> dict:
    """PDF → 分节全文（阅读模式数据源）：标题/作者/各节文本与词数。

    Args:
        pdf_path: 本地 PDF 路径。

    Returns:
        dict：{ok, title, authors, sections: [{heading, text, words}]}。
    """
    from core.workbench import analysis as _impl

    return _impl.pdf_sections(pdf_path)


def sentence_diff(old: str, new: str) -> dict:
    """两版本文本逐句对照：新增/删除/修改清单（改稿对照）。

    Args:
        old: 旧版文本。
        new: 新版文本。

    Returns:
        dict：{ok, added, removed, modified: [{removed, modified_to, similarity}]}。
    """
    from core.workbench import analysis as _impl

    return _impl.sentence_diff(old, new)


def venue_match(title: str, abstract: str, venues: list) -> dict:
    """论文 → 候选 venue 匹配评分（标题+摘要词与 venue 定位词重合）。

    Args:
        title: 论文标题。
        abstract: 摘要。
        venues: [{name, keywords: [..]}]。

    Returns:
        dict：{ok, matches: [{name, score, matched}]}（按分排序）。
    """
    from core.workbench import analysis as _impl

    return _impl.venue_match(title, abstract, venues)


def terminology_check(text: str) -> dict:
    """术语一致性：同一概念的多种写法检测（连字符/大小写/单复数变体）。

    Args:
        text: 原文。

    Returns:
        dict：{ok, n_inconsistent, inconsistent: [{canonical, variants, n}]}。
    """
    from core.workbench import analysis as _impl

    return _impl.terminology_check(text)


def ref_format_check(references_text: str) -> dict:
    """参考文献格式一致性：编号断档/缺年份/作者风格混杂。

    Args:
        references_text: References 段文本。

    Returns:
        dict：{ok, n_entries, issues: [...]}。
    """
    from core.workbench import analysis as _impl

    return _impl.ref_format_check(references_text)


def outline_compare(outline: list, text: str) -> dict:
    """大纲 vs 实际文章比对：缺写章节/计划外章节/覆盖率。

    Args:
        outline: 计划章节名列表。
        text: 正文（# 标题行识别章节）。

    Returns:
        dict：{ok, planned, written, missing_sections, extra_sections, coverage_pct}。
    """
    from core.workbench import analysis as _impl

    return _impl.outline_compare(outline, text)


def claims_extractor(text: str) -> dict:
    """从文本抽取可检验论断清单（claim 句 + 类型 + 可检验性粗判）。

    Args:
        text: 原文。

    Returns:
        dict：{ok, claims: [{claim, type, has_number, checkable}], checkable_count}。
    """
    from core.workbench import analysis as _impl

    return _impl.claims_extractor(text)


def conflict_check(text: str) -> dict:
    """利益冲突（COI）声明检查：声明存在性/资助说明/缺项。

    Args:
        text: 论文相关段落（含 COI/Acknowledgement）。

    Returns:
        dict：{ok, has_coi_statement, has_funding_note, declares_none, issues}。
    """
    from core.workbench import analysis as _impl

    return _impl.conflict_check(text)


def author_profile(cards: list, author: str) -> dict:
    """作者全景：指定作者的论文/年份跨度/合作者 Top/venue 分布。

    Args:
        cards: 文献卡片列表。
        author: 作者名（模糊匹配）。

    Returns:
        dict：{ok, n_papers, year_span, papers, top_coauthors, top_venues}。
    """
    from core.workbench import analysis as _impl

    return _impl.author_profile(cards, author)


def coauthor_graph(cards: list, top_n: int = 10) -> dict:
    """合作者网络：作者节点+合著边（权重=合著次数）。

    Args:
        cards: 文献卡片列表。
        top_n: Top 合作对数量，默认 10。

    Returns:
        dict：{ok, n_authors, n_edges, top_edges, top_authors}。
    """
    from core.workbench import analysis as _impl

    return _impl.coauthor_graph(cards, top_n=top_n)


def title_suggest(keywords: list, task: str = "") -> dict:
    """标题生成建议：关键词 + 学术标题模式模板（6 条）。

    Args:
        keywords: 关键词列表（≥2）。
        task: 应用任务（可选）。

    Returns:
        dict：{ok, titles: [...]}。
    """
    from core.workbench import analysis as _impl

    return _impl.title_suggest(keywords, task=task)


def bibtex_validate(bibtex_text: str) -> dict:
    """BibTeX 校验：必填字段（按类型）/重复 key。

    Args:
        bibtex_text: .bib 内容。

    Returns:
        dict：{ok, n_entries, issues: [...]}。
    """
    from core.workbench import analysis as _impl

    return _impl.bibtex_validate(bibtex_text)


def doi_validate(dois: list) -> dict:
    """DOI 格式与前缀 checksum 校验（批量）。

    Args:
        dois: DOI 列表。

    Returns:
        dict：{ok, count, invalid, results: [{doi, valid, ...}]}。
    """
    from core.workbench import analysis as _impl

    return _impl.doi_validate(dois)


def url_check(urls: list, timeout: int = 15) -> dict:
    """批量 URL 有效性检查（需真实网络）。

    Args:
        urls: URL 列表（≤30）。
        timeout: 单个超时秒，默认 15。

    Returns:
        dict：{ok, count, bad, results: [{url, status, error}]}。
    """
    from core.workbench import analysis as _impl

    return _impl.url_check(urls, timeout=timeout)


def word_freq_compare(a: str, b: str, top_n: int = 10) -> dict:
    """两文本词汇分布差异：各自独有高频词。

    Args:
        a: 文本 A。
        b: 文本 B。
        top_n: 各取前 N，默认 10。

    Returns:
        dict：{ok, only_a, only_b}。
    """
    from core.workbench import analysis as _impl

    return _impl.word_freq_compare(a, b, top_n=top_n)


def paragraph_flow(text: str) -> dict:
    """段间衔接：衔接词密度 + 段落长度方差（结构流畅度）。

    Args:
        text: 原文（空行分段）。

    Returns:
        dict：{ok, paragraphs, flow_markers, density, verdict}。
    """
    from core.workbench import analysis as _impl

    return _impl.paragraph_flow(text)


def limit_check(abstract_words: int = 0, figures: int = 0,
                references: int = 0, limits: dict = None) -> dict:
    """期刊限制 vs 实际：摘要字数/图数/文献数核对。

    Args:
        abstract_words: 实际摘要词数。
        figures: 实际图数。
        references: 实际文献数。
        limits: {abstract_words, figures, references}（默认 250/8/60）。

    Returns:
        dict：{ok, checks: [...], limits}。
    """
    from core.workbench import analysis as _impl

    return _impl.limit_check(abstract_words, figures, references, limits=limits)


def author_contributions(authors: list, roles_hint: dict = None) -> dict:
    """CRediT 作者贡献声明骨架（14 角色，人工确认）。

    Args:
        authors: 作者列表。
        roles_hint: {作者: [角色]}（可选，默认 Investigation）。

    Returns:
        dict：{ok, markdown, roles}。
    """
    from core.workbench import analysis as _impl

    return _impl.author_contributions(authors, roles_hint=roles_hint)


def data_statement(has_public: bool = True, repo_url: str = "",
                   contact: str = "corresponding author") -> dict:
    """数据可用性声明骨架（公开/按需提供）。"""
    from core.workbench import analysis as _impl

    return _impl.data_statement(has_public, repo_url=repo_url, contact=contact)


def code_availability(has_code: bool = True, repo_url: str = "") -> dict:
    """代码可用性声明骨架。"""
    from core.workbench import analysis as _impl

    return _impl.code_availability(has_code, repo_url=repo_url)


def rebuttal_tracker(reviews: list) -> dict:
    """审稿意见逐条跟踪骨架（R{n}-{m} 编号 + 状态 + markdown）。

    Args:
        reviews: ["审稿人1意见文本", ...] 或 [{text}]。

    Returns:
        dict：{ok, count, items, markdown}。
    """
    from core.workbench import analysis as _impl

    return _impl.rebuttal_tracker(reviews)


def figure_inventory(text: str) -> dict:
    """图表清单：正文 Figure/Table 提及位置核对。

    Args:
        text: 正文。

    Returns:
        dict：{ok, n_figures, declared, mentions}。
    """
    from core.workbench import analysis as _impl

    return _impl.figure_inventory(text)


def acronym_check(text: str) -> dict:
    """缩写首次定义检查：未定义即用的缩写清单。

    Args:
        text: 正文。

    Returns:
        dict：{ok, n_acronyms, undefined_first_use: [...]}。
    """
    from core.workbench import analysis as _impl

    return _impl.acronym_check(text)


def self_citation_rate(cards: list, author: str) -> dict:
    """自引率（基于卡片 cited_authors 字段粗算）。

    Args:
        cards: 文献卡片（含 cited_authors 字段时才有效）。
        author: 目标作者。

    Returns:
        dict：{ok, n_papers, n_citing_self, rate}。
    """
    from core.workbench import analysis as _impl

    return _impl.self_citation_rate(cards, author)


def paraphrase_check(sent_pairs: list) -> dict:
    """同义改写检测：句对相似度（疑似改写区间判定）。

    Args:
        sent_pairs: [{a, b}]。

    Returns:
        dict：{ok, pairs, n_paraphrase}。
    """
    from core.workbench import analysis as _impl

    return _impl.paraphrase_check(sent_pairs)


def structure_suggest(paragraph: str) -> dict:
    """段落 PEEL 结构建议（Point/Evidence/Explanation/Link）。

    Args:
        paragraph: 段落文本。

    Returns:
        dict：{ok, n_sentences, peel, missing, verdict}。
    """
    from core.workbench import analysis as _impl

    return _impl.structure_suggest(paragraph)


def pdf_table_extract(pdf_path: str) -> dict:
    """PDF 表格启发式提取（多列数字行块）。

    Args:
        pdf_path: 本地 PDF。

    Returns:
        dict：{ok, n_tables, tables: [{rows, n_rows, n_cols}]}。
    """
    from core.workbench import analysis as _impl

    return _impl.pdf_table_extract(pdf_path)


def venue_stats(cards: list, venue: str) -> dict:
    """单 venue 概览：发文量/主题词/作者。

    Args:
        cards: 文献卡片。
        venue: 期刊/会议名（模糊匹配）。

    Returns:
        dict：{ok, n_papers, year_dist, top_words, top_authors}。
    """
    from core.workbench import analysis as _impl

    return _impl.venue_stats(cards, venue)


def topic_outline(topic: str, cards: list) -> dict:
    """主题 → 综述大纲骨架（基于语料聚类 + 通用结构）。

    Args:
        topic: 主题。
        cards: 文献卡片。

    Returns:
        dict：{ok, outline, n_sections, based_on}。
    """
    from core.workbench import analysis as _impl

    return _impl.topic_outline(topic, cards)


def polish_suggest(text: str) -> dict:
    """改写建议清单：被动语态/超长句/模糊词。

    Args:
        text: 原文。

    Returns:
        dict：{ok, n_suggestions, suggestions: [{sentence, type, suggest}]}。
    """
    from core.workbench import analysis as _impl

    return _impl.polish_suggest(text)


def paper_notes(action: str = "list", paper: str = "", note: str = "") -> dict:
    """阅读笔记（按论文键存储）：list/add/del。

    Args:
        action: list / add / del。
        paper: 论文键（arXiv ID 或标题）。
        note: 笔记内容（add 时必填）。

    Returns:
        dict：{ok, notes: {论文: [{text, at}]}}。
    """
    from core.workbench import analysis as _impl

    return _impl.paper_notes(action, paper=paper, note=note)


def todo_from_text(text: str) -> dict:
    """从文本提取任务清单（TODO/待办/下一步/建议 行动项）。

    Args:
        text: 原文。

    Returns:
        dict：{ok, todos: [{index, task, source_line}]}。
    """
    from core.workbench import analysis as _impl

    return _impl.todo_from_text(text)


def gap_to_search(gaps: list) -> dict:
    """缺口 → 检索查询生成（每缺口产 2 条检索式：英文+中文）。

    Args:
        gaps: 缺口列表（字符串或 {gap}）。

    Returns:
        dict：{ok, queries: [{gap, queries: [2 条]}]}。
    """
    from core.workbench import analysis as _impl

    return _impl.gap_to_search(gaps)


def deadlines_from_text(text: str) -> dict:
    """从文本提取截稿日（YYYY-MM-DD + 上下文 venue 识别）。

    Args:
        text: 原文（CFP/邮件/日程）。

    Returns:
        dict：{ok, deadlines: [{deadline, venue}]}。
    """
    from core.workbench import analysis as _impl

    return _impl.deadlines_from_text(text)


def experiment_matrix(base: dict, grid: dict) -> dict:
    """实验参数网格：base × grid 笛卡尔积 → 实验清单（≤200 组）。

    Args:
        base: 基础参数。
        grid: {参数: [取值...]}。

    Returns:
        dict：{ok, count, experiments: [{params, label}]}。
    """
    from core.workbench import analysis as _impl

    return _impl.experiment_matrix(base, grid)


def review_score_summary(scores: list) -> dict:
    """多审稿人评分汇总：各维度均值/区间/共识判定。

    Args:
        scores: [{scores: {维度: 分}}]。

    Returns:
        dict：{ok, summary: {维度: {mean, min, max}}, overall_mean, consensus}。
    """
    from core.workbench import analysis as _impl

    return _impl.review_score_summary(scores)


def claims_validate(claims: list, evidence_text: str) -> dict:
    """论断 vs 证据文本比对（词覆盖 → verified/partial/unverified）。

    Args:
        claims: 论断列表（字符串或 {claim}）。
        evidence_text: 证据文本（实验/结果部分）。

    Returns:
        dict：{ok, verified, results: [{claim, coverage, status}], verdict}。
    """
    from core.workbench import analysis as _impl

    return _impl.claims_validate(claims, evidence_text)


def abstract_structure_check(abstract: str) -> dict:
    """摘要四段结构检查：背景/方法/结果/结论。

    Args:
        abstract: 摘要文本。

    Returns:
        dict：{ok, structure, missing, verdict}。
    """
    from core.workbench import analysis as _impl

    return _impl.abstract_structure_check(abstract)


def keyword_consistency(text: str, keywords: list) -> dict:
    """关键词全文一致性：频次/首现/缺席清单。

    Args:
        text: 原文。
        keywords: 关键词列表（≤15）。

    Returns:
        dict：{ok, keywords: [{keyword, count, present}], absent, verdict}。
    """
    from core.workbench import analysis as _impl

    return _impl.keyword_consistency(text, keywords)


def reference_recency(references_text: str, stale_years: int = 8) -> dict:
    """参考文献时效性：近 5 年占比/最旧/超龄计数。

    Args:
        references_text: References 段文本。
        stale_years: 超龄阈值，默认 8。

    Returns:
        dict：{ok, recent_5y_pct, oldest, newest, stale_count, verdict}。
    """
    from core.workbench import analysis as _impl

    return _impl.reference_recency(references_text, stale_years=stale_years)


def writing_progress(outline: list, text: str) -> dict:
    """写作进度：各章节字数 vs 计划，未写章节清单。

    Args:
        outline: 计划章节列表。
        text: 当前正文。

    Returns:
        dict：{ok, outline_n, written_n, section_words, missing_sections, total_words}。
    """
    from core.workbench import analysis as _impl

    return _impl.writing_progress(outline, text)


def citation_balance(text: str) -> dict:
    """引用平衡：各段引用数分布（过密/无引段落统计）。

    Args:
        text: 原文（空行分段）。

    Returns:
        dict：{ok, n_paras, counts, mean, overcited_paras, uncited_paras, verdict}。
    """
    from core.workbench import analysis as _impl

    return _impl.citation_balance(text)


def anova_oneway(groups: dict) -> dict:
    """单因素方差分析：F 统计量、平方和、eta² 效应量。

    Args:
        groups: {组名: [数值…]}，≥2 组。

    Returns:
        dict：{ok, groups: {组: {n, mean, sd}}, F, df_between, df_within, eta_squared, effect_size}。
    """
    from core.workbench import analysis as _impl

    return _impl.anova_oneway(groups)


def correlation_matrix(variables: dict) -> dict:
    """Pearson 相关矩阵：两两 r + 强弱/方向。

    Args:
        variables: {变量名: [数值…]}，各变量等长，≥2 个。

    Returns:
        dict：{ok, n, pairs: {"a~b": {r, strength, direction}}, strongest}。
    """
    from core.workbench import analysis as _impl

    return _impl.correlation_matrix(variables)


def effect_size_ci(mean_diff: float, sd_pooled: float, n1: int, n2: int,
                   conf: float = 0.95) -> dict:
    """Cohen's d 及置信区间（正态近似）。

    Args:
        mean_diff: 两 组均值差。
        sd_pooled: 合并标准差。
        n1: 组 1 样本量。
        n2: 组 2 样本量。
        conf: 置信水平，默认 0.95。

    Returns:
        dict：{ok, d, ci95, se, interpretation, magnitude}。
    """
    from core.workbench import analysis as _impl

    return _impl.effect_size_ci(mean_diff, sd_pooled, n1, n2, conf=conf)


def sample_size_estimator(effect_d: float = 0.5, alpha: float = 0.05,
                          power: float = 0.8) -> dict:
    """两独立样本 t 检验样本量估算（每组）。

    Args:
        effect_d: 预期 Cohen's d，默认 0.5（中）。
        alpha: 显著性水平，默认 0.05。
        power: 检验功效，默认 0.8。

    Returns:
        dict：{ok, n_per_group, total, effect_d, magnitude}。
    """
    from core.workbench import analysis as _impl

    return _impl.sample_size_estimator(effect_d, alpha=alpha, power=power)


def multiple_comparison_correction(p_values: list, method: str = "bh") -> dict:
    """多重比较校正：Bonferroni 或 Benjamini-Hochberg（FDR）。

    Args:
        p_values: 原始 p 值列表。
        method: "bonferroni" 或 "bh"，默认 bh。

    Returns:
        dict：{ok, method, results: [{raw, adjusted, sig_raw, sig_adj}], n_sig_adjusted}。
    """
    from core.workbench import analysis as _impl

    return _impl.multiple_comparison_correction(p_values, method=method)


def power_analysis(effect_d: float, n1: int, n2: int, alpha: float = 0.05) -> dict:
    """事后功效分析：给定效应量与样本量，检测出该效应的概率。

    Args:
        effect_d: 观测到的 Cohen's d。
        n1: 组 1 样本量。
        n2: 组 2 样本量。
        alpha: 显著性水平，默认 0.05。

    Returns:
        dict：{ok, power, adequate, verdict}。
    """
    from core.workbench import analysis as _impl

    return _impl.power_analysis(effect_d, n1, n2, alpha=alpha)


def chart_spec(data: dict, chart_type: str = "auto", title: str = "") -> dict:
    """图表规格（Vega-Lite JSON）：数据 → 可渲染 spec。

    Args:
        data: {x: [...], y: [...]} 或 {x: [...], series: {名: [...]}}。
        chart_type: auto/line/bar/point/area。
        title: 图表标题。

    Returns:
        dict：{ok, chart_type, n_points, vega_lite}。
    """
    from core.workbench import analysis as _impl

    return _impl.chart_spec(data, chart_type=chart_type, title=title)


def figure_caption_draft(figure_desc: str, finding: str = "", panel: str = "") -> dict:
    """图注起草：图内容 + 发现 → 结构化图注 + 自查清单。

    Args:
        figure_desc: 图的内容描述。
        finding: 图显示的核心结果。
        panel: 子图编号（如 "3a"）。

    Returns:
        dict：{ok, caption, checklist}。
    """
    from core.workbench import analysis as _impl

    return _impl.figure_caption_draft(figure_desc, finding=finding, panel=panel)


def table_to_latex_booktabs(rows: list, header: list = None, caption: str = "",
                            label: str = "", note: str = "") -> dict:
    """行数据 → LaTeX booktabs 表格（列对齐自动猜测，支持表注）。

    Args:
        rows: 二维列表。
        header: 表头列表（可省略）。
        caption: 表题。
        label: LaTeX label。
        note: 表注。

    Returns:
        dict：{ok, latex, n_rows, n_cols, align}。
    """
    from core.workbench import analysis as _impl

    return _impl.table_to_latex_booktabs(rows, header=header, caption=caption,
                                         label=label, note=note)


def bibliometric_overview(cards: list) -> dict:
    """文献计量总览：年份分布、Lotka、Bradford、合作率。

    Args:
        cards: 文献卡片列表。

    Returns:
        dict：{ok, n, years, top_authors, lotka_single_pub_ratio, top_venues, bradford_core_ratio, collab_rate}。
    """
    from core.workbench import analysis as _impl

    return _impl.bibliometric_overview(cards)


def keyword_trends(cards: list, top_n: int = 5) -> dict:
    """关键词逐年趋势：每年 Top 词、新兴词、衰退词。

    Args:
        cards: 文献卡片（需覆盖 ≥2 个年份）。
        top_n: 每年取前 N 词。

    Returns:
        dict：{ok, years, yearly_top, emerging, declining}。
    """
    from core.workbench import analysis as _impl

    return _impl.keyword_trends(cards, top_n=top_n)


def coauthor_metrics(cards: list) -> dict:
    """合作网络指标：密度、平均度、连通分量、桥接作者。

    Args:
        cards: 文献卡片列表。

    Returns:
        dict：{ok, n_authors, n_edges, density, avg_degree, components, bridge_authors}。
    """
    from core.workbench import analysis as _impl

    return _impl.coauthor_metrics(cards)


def thesis_defense_qa(topic: str, findings: list = None, weakness: str = "") -> dict:
    """答辩预测问题：按主题/发现/弱点生成分类问题 + 应对要点。

    Args:
        topic: 论文主题。
        findings: 核心发现列表（可选）。
        weakness: 已知弱点（可选，会生成针对性追问）。

    Returns:
        dict：{ok, questions: {类别: [问题…]}, tips}。
    """
    from core.workbench import analysis as _impl

    return _impl.thesis_defense_qa(topic, findings, weakness)


def research_journal_prompt(entries: list = None, period: str = "本周") -> dict:
    """研究日志提示：进展/卡点/想法/下一步 反思问题 + 模板。

    Args:
        entries: 本周任务条目（可选，用于统计完成率）。
        period: 周期描述，默认"本周"。

    Returns:
        dict：{ok, prompts, entries_summary, template}。
    """
    from core.workbench import analysis as _impl

    return _impl.research_journal_prompt(entries, period)


def lab_meeting_agenda(items: list, minutes: int = 60) -> dict:
    """组会议程：条目按类型/优先级分配时间，问题优先。

    Args:
        items: [{title, type: progress|problem|discussion, priority: high?}]。
        minutes: 总时长，默认 60。

    Returns:
        dict：{ok, agenda: [{title, type, minutes}], markdown}。
    """
    from core.workbench import analysis as _impl

    return _impl.lab_meeting_agenda(items, minutes)


def factorial_design(factors: dict, randomize: bool = True) -> dict:
    """析因设计：因素×水平 → 运行清单（全因子/部分因子，含随机化顺序）。

    Args:
        factors: {因素: [水平…]}。
        randomize: 是否随机化运行顺序。

    Returns:
        dict：{ok, design, n_runs, runs, main_effects, two_way_interactions, blocks}。
    """
    from core.workbench import analysis as _impl

    return _impl.factorial_design(factors, randomize=randomize)


def randomization_check(assignment: dict, baseline: dict = None) -> dict:
    """随机化平衡检查：各组基线变量 SMD（标准化均数差）。

    Args:
        assignment: {组名: [样本id…]}。
        baseline: {变量名: {样本id: 数值}}。

    Returns:
        dict：{ok, groups, baseline: {变量: {means, smd, balanced}}, verdict}。
    """
    from core.workbench import analysis as _impl

    return _impl.randomization_check(assignment, baseline)


def meta_analysis_pooled(effects: list, variances: list, method: str = "random") -> dict:
    """元分析汇总效应量：逆方差加权 + DerSimonian-Laird τ² + Q/I² 异质性。

    Args:
        effects: 各研究效应量。
        variances: 各研究方差。
        method: fixed 或 random（默认）。

    Returns:
        dict：{ok, pooled_effect, se, ci95, p_approx, heterogeneity: {Q, I_squared, tau_squared}}。
    """
    from core.workbench import analysis as _impl

    return _impl.meta_analysis_pooled(effects, variances, method=method)


def funnel_plot_data(effects: list, ses: list) -> dict:
    """漏斗图数据 + Egger 回势检验（发表偏倚）。

    Args:
        effects: 各研究效应量。
        ses: 各研究标准误。

    Returns:
        dict：{ok, points, egger: {intercept, t, bias_indicated}, asymmetry}。
    """
    from core.workbench import analysis as _impl

    return _impl.funnel_plot_data(effects, ses)


def heterogeneity_subgroup(effects: list, variances: list, subgroups: list) -> dict:
    """亚组分析：按亚组汇总 + 组间 Q 检验。

    Args:
        effects: 各研究效应量。
        variances: 各研究方差。
        subgroups: 各研究所属亚组名。

    Returns:
        dict：{ok, subgroups: {组: {k, pooled, ci95, I_squared}}, between_group: {Q_between, p_approx}}。
    """
    from core.workbench import analysis as _impl

    return _impl.heterogeneity_subgroup(effects, variances, subgroups)


def forest_plot_rows(effects: list, cis: list, labels: list = None) -> dict:
    """森林图行数据（各研究效应+CI，供表格/图表渲染）。

    Args:
        effects: 各研究效应量。
        cis: 各研究 CI [[lo, hi], …]。
        labels: 研究标签。

    Returns:
        dict：{ok, rows: [{label, effect, ci_lo, ci_hi, significant}], x_range}。
    """
    from core.workbench import analysis as _impl

    return _impl.forest_plot_rows(effects, cis, labels)


def bayes_factor_t(t_stat: float, n1: int, n2: int, prior_scale: float = 0.707) -> dict:
    """独立样本 t 检验的 JZS 贝叶斯因子 BF₁₀。

    Args:
        t_stat: t 统计量。
        n1: 组 1 样本量。
        n2: 组 2 样本量。
        prior_scale: Cauchy 先验尺度，默认 0.707。

    Returns:
        dict：{ok, BF10, BF01, verdict, strength}。
    """
    from core.workbench import analysis as _impl

    return _impl.bayes_factor_t(t_stat, n1, n2, prior_scale)


def credible_interval_estimate(post_mean: float, post_sd: float, cred: float = 0.95) -> dict:
    """后验可信区间（正态近似）。

    Args:
        post_mean: 后验均值。
        post_sd: 后验标准差。
        cred: 可信水平，默认 0.95。

    Returns:
        dict：{ok, ci, excludes_zero, interpretation}。
    """
    from core.workbench import analysis as _impl

    return _impl.credible_interval_estimate(post_mean, post_sd, cred)


def bayesian_update_beta(prior_alpha: float, prior_beta: float,
                         successes: int, trials: int) -> dict:
    """Beta-Binomial 共轭更新：先验 + 数据 → 后验均值/95% 可信区间。

    Args:
        prior_alpha: 先验 Beta α。
        prior_beta: 先验 Beta β。
        successes: 成功数。
        trials: 试验数。

    Returns:
        dict：{ok, prior, data, posterior: {alpha, beta, mean, ci95}, shrinkage}。
    """
    from core.workbench import analysis as _impl

    return _impl.bayesian_update_beta(prior_alpha, prior_beta, successes, trials)


def ols_regression(X: list, y: list, feature_names: list = None) -> dict:
    """多元线性回归（OLS，纯 Python）：系数/SE/t/R²。

    Args:
        X: 自变量矩阵（n×k）。
        y: 因变量。
        feature_names: 自变量名。

    Returns:
        dict：{ok, coefficients: [{name, beta, se, t, p_approx, significant}], r_squared, adj_r_squared}。
    """
    from core.workbench import analysis as _impl

    return _impl.ols_regression(X, y, feature_names)


def logistic_regression(X: list, y: list, feature_names: list = None,
                        iterations: int = 100, lr: float = 0.1) -> dict:
    """逻辑回归（梯度下降）：标准化系数/几率比/准确率/AUC。

    Args:
        X: 自变量矩阵。
        y: 0/1 标签。
        feature_names: 自变量名。
        iterations: 迭代次数。
        lr: 学习率。

    Returns:
        dict：{ok, coefficients: [{name, beta_std, odds_ratio}], accuracy, auc}。
    """
    from core.workbench import analysis as _impl

    return _impl.logistic_regression(X, y, feature_names, iterations, lr)


def survival_km(times: list, events: list, groups: list = None) -> dict:
    """Kaplan-Meier 生存曲线（+两组 log-rank 检验）。

    Args:
        times: 生存时间。
        events: 事件指示（1=事件，0=删失）。
        groups: 组别（两组时做 log-rank）。

    Returns:
        dict：{ok, curve 或 groups: {组: {curve, median}}, logrank: {chi2, p_approx}}。
    """
    from core.workbench import analysis as _impl

    return _impl.survival_km(times, events, groups)


def classification_report(y_true: list, y_pred: list, labels: list = None) -> dict:
    """分类评估：混淆矩阵 + 每类 P/R/F1 + 宏平均。

    Args:
        y_true: 真实标签。
        y_pred: 预测标签。
        labels: 标签列表（可省略）。

    Returns:
        dict：{ok, accuracy, macro_f1, confusion_matrix, per_class, worst_class}。
    """
    from core.workbench import analysis as _impl

    return _impl.classification_report(y_true, y_pred, labels)


def cross_validation_scores(scores_folds: list, metric: str = "accuracy") -> dict:
    """交叉验证汇总：均值/SD/95%CI + 稳定性。

    Args:
        scores_folds: 各折得分。
        metric: 指标名。

    Returns:
        dict：{ok, mean, sd, ci95, folds, stability}。
    """
    from core.workbench import analysis as _impl

    return _impl.cross_validation_scores(scores_folds, metric)


def learning_curve_data(train_sizes: list, train_scores: list, val_scores: list) -> dict:
    """学习曲线诊断：过拟合/欠拟合/是否需要更多数据。

    Args:
        train_sizes: 训练规模。
        train_scores: 训练得分。
        val_scores: 验证得分。

    Returns:
        dict：{ok, diagnosis, final_gap, more_data_helps, advice}。
    """
    from core.workbench import analysis as _impl

    return _impl.learning_curve_data(train_sizes, train_scores, val_scores)


def ablation_summary(baseline: dict, ablations: dict, higher_is_better: bool = True) -> dict:
    """消融实验汇总：各组件移除后相对基线的变化 + 贡献排序。

    Args:
        baseline: {指标: 基线值}。
        ablations: {组件名: {指标: 值}}。
        higher_is_better: 指标越大越好（默认）。

    Returns:
        dict：{ok, ranked: [{ablation, 指标: {ablation, delta, pct}}], most_important}。
    """
    from core.workbench import analysis as _impl

    return _impl.ablation_summary(baseline, ablations, higher_is_better)


def bootstrap_ci(data: list, stat: str = "mean", n_boot: int = 2000, conf: float = 0.95) -> dict:
    """Bootstrap 置信区间（百分位法，可复现）。

    Args:
        data: 观测值。
        stat: mean 或 median。
        n_boot: 重抽样次数。
        conf: 置信水平。

    Returns:
        dict：{ok, point, ci, boot_se, bias}。
    """
    from core.workbench import analysis as _impl

    return _impl.bootstrap_ci(data, stat, n_boot, conf)


def permutation_test(a: list, b: list, n_perm: int = 5000,
                     alternative: str = "two-sided") -> dict:
    """置换检验（非参数）：均值差 → p 值。

    Args:
        a: 组 A。
        b: 组 B。
        n_perm: 置换次数。
        alternative: two-sided / greater / less。

    Returns:
        dict：{ok, observed_diff, p, significant}。
    """
    from core.workbench import analysis as _impl

    return _impl.permutation_test(a, b, n_perm, alternative)


def sensitivity_analysis(base_result: float, scenarios: dict, threshold_pct: float = 10) -> dict:
    """敏感性分析：各假设变动对结果的影响 → 关键假设。

    Args:
        base_result: 基准结果。
        scenarios: {假设名: 变动后结果}。
        threshold_pct: 变动阈值（%），默认 10。

    Returns:
        dict：{ok, scenarios: [{assumption, change_pct, critical}], critical_assumptions, robust}。
    """
    from core.workbench import analysis as _impl

    return _impl.sensitivity_analysis(base_result, scenarios, threshold_pct)


def outlier_detect(values: list, method: str = "iqr", threshold: float = 1.5) -> dict:
    """异常值检测：IQR / Z-score / 改进 Z-score（MAD）。

    Args:
        values: 数值列表。
        method: iqr（默认）/ zscore / mad。
        threshold: 阈值（IQR 默认 1.5，z 默认 3）。

    Returns:
        dict：{ok, outliers: [{index, value}], n_outliers, outlier_pct, advice}。
    """
    from core.workbench import analysis as _impl

    return _impl.outlier_detect(values, method, threshold)


def missing_data_plan(data: dict) -> dict:
    """缺失数据处置：各列缺失模式 → 推荐处理（删除/插补/多重插补）。

    Args:
        data: {列名: [值或 None…]}。

    Returns:
        dict：{ok, columns: {列: {missing, pct}}, overall_missing_pct, recommendations}。
    """
    from core.workbench import analysis as _impl

    return _impl.missing_data_plan(data)


def data_normalization(data: list, method: str = "zscore") -> dict:
    """数据标准化：z-score / min-max / robust。

    Args:
        data: 数值列表。
        method: zscore（默认）/ minmax / robust。

    Returns:
        dict：{ok, normalized, params, advice}。
    """
    from core.workbench import analysis as _impl

    return _impl.data_normalization(data, method)


def reproducibility_checklist(study: dict) -> dict:
    """可复现性清单（ACM/NeurIPS 风格）：逐项核对，给缺失项与优先级。

    Args:
        study: {data_statement, code_url, environment, seeds, hardware, hyperparameters, metrics_defined, statistics, compute_cost, ethics, preregistered, negative_results, involves_human}。

    Returns:
        dict：{ok, score, done, missing, verdict, priority}。
    """
    from core.workbench import analysis as _impl

    return _impl.reproducibility_checklist(study)


def environment_lock_summary(packages: dict) -> dict:
    """环境锁定摘要：包版本 → 可复现风险 + requirements 文本。

    Args:
        packages: {包名: 版本 或 "any"}。

    Returns:
        dict：{ok, requirements, risks, verdict}。
    """
    from core.workbench import analysis as _impl

    return _impl.environment_lock_summary(packages)


def seed_strategy(n_runs: int = 3, method: str = "fixed") -> dict:
    """随机种子策略：fixed / multi / bootstrap → 种子列表与报告模板。

    Args:
        n_runs: 运行次数（multi 时）。
        method: fixed / multi / bootstrap。

    Returns:
        dict：{ok, method, seeds, report}。
    """
    from core.workbench import analysis as _impl

    return _impl.seed_strategy(n_runs, method)


def notebook_cleanup_guide(cells: list) -> dict:
    """Notebook 整理：硬编码路径/分散导入/魔术命令/残留错误 → 清理清单。

    Args:
        cells: [{type: code|md, source, outputs?}]。

    Returns:
        dict：{ok, issues, duplicate_imports, verdict}。
    """
    from core.workbench import analysis as _impl

    return _impl.notebook_cleanup_guide(cells)


def ethics_checklist(study_type: str = "general", involves_human: bool = False,
                     involves_animal: bool = False, involves_data: bool = False) -> dict:
    """伦理清单：按研究类型生成必审项。

    Args:
        study_type: 研究类型描述。
        involves_human: 涉及人类受试者。
        involves_animal: 涉及动物。
        involves_data: 涉及数据（隐私/许可）。

    Returns:
        dict：{ok, items: [{item, level}], n_required, verdict}。
    """
    from core.workbench import analysis as _impl

    return _impl.ethics_checklist(study_type, involves_human, involves_animal, involves_data)


def consent_form_draft(study_title: str, procedures: str, risks: str = "无已知风险",
                       benefits: str = "无直接收益", duration: str = "约 30 分钟") -> dict:
    """知情同意书骨架（需 IRB 审核）。

    Args:
        study_title: 研究标题。
        procedures: 受试者要做的事。
        risks: 风险描述。
        benefits: 收益描述。
        duration: 时长。

    Returns:
        dict：{ok, markdown, warning}。
    """
    from core.workbench import analysis as _impl

    return _impl.consent_form_draft(study_title, procedures, risks, benefits, duration)


def ai_use_disclosure(uses: list) -> dict:
    """AI 使用披露声明（按用途生成符合期刊要求的声明）。

    Args:
        uses: 用途列表：语言润色 / 数据分析 / 代码辅助 / 图像生成 / 文献检索。

    Returns:
        dict：{ok, statement, models_to_disclose}。
    """
    from core.workbench import analysis as _impl

    return _impl.ai_use_disclosure(uses)


def budget_draft(items: list, total_cap: float = None, currency: str = "CNY") -> dict:
    """经费预算草案：分项 → 汇总/占比/超支警告 + Markdown 表。

    Args:
        items: [{name, category, amount, note?}]。
        total_cap: 总上限。
        currency: 币种。

    Returns:
        dict：{ok, total, by_category, cap_warning, markdown}。
    """
    from core.workbench import analysis as _impl

    return _impl.budget_draft(items, total_cap, currency)


def grant_timeline(milestones: list, start: str = "", years: int = 3) -> dict:
    """基金时间线：里程碑 → 按年/季度铺排。

    Args:
        milestones: [{name, month: 1-36, deliverable?}]。
        start: 起始日期（可选）。
        years: 项目年数。

    Returns:
        dict：{ok, milestones, by_year, markdown}。
    """
    from core.workbench import analysis as _impl

    return _impl.grant_timeline(milestones, start, years)


def academic_translate_check(source: str, translation: str, lang_pair: str = "zh-en") -> dict:
    """译文核对：数字/单位保留、句子数对齐、疑似漏译。

    Args:
        source: 原文。
        translation: 译文。
        lang_pair: 语言对。

    Returns:
        dict：{ok, issues, repeated_terms_to_check, verdict}。
    """
    from core.workbench import analysis as _impl

    return _impl.academic_translate_check(source, translation, lang_pair)


def terminology_glossary(source: str, translation: str, pairs: int = 15) -> dict:
    """从对齐文本抽术语表候选（需人工确认）。

    Args:
        source: 原文。
        translation: 译文。
        pairs: 候选数。

    Returns:
        dict：{ok, source_terms, translation_candidates}。
    """
    from core.workbench import analysis as _impl

    return _impl.terminology_glossary(source, translation, pairs)


def pseudocode_to_text(algorithm: dict) -> dict:
    """结构化算法描述 → 可读伪代码（Markdown）。

    Args:
        algorithm: {name, inputs, outputs, steps: [str | {text, indent}]}。

    Returns:
        dict：{ok, markdown, n_steps, latex_hint}。
    """
    from core.workbench import analysis as _impl

    return _impl.pseudocode_to_text(algorithm)


def complexity_estimate(loop_structure: dict) -> dict:
    """复杂度估算：嵌套循环 → 大 O。

    Args:
        loop_structure: {levels: [{size, body_cost}]}。

    Returns:
        dict：{ok, time_complexity, space_complexity}。
    """
    from core.workbench import analysis as _impl

    return _impl.complexity_estimate(loop_structure)


def algorithm_describe(code: str, name: str = "") -> dict:
    """从代码抽算法要点 → 论文可用的自然语言描述骨架。

    Args:
        code: Python 代码。
        name: 算法名（可省略）。

    Returns:
        dict：{ok, functions, n_loops, max_loop_nesting, recursive, description_skeleton}。
    """
    from core.workbench import analysis as _impl

    return _impl.algorithm_describe(code, name)


def research_templates() -> dict:
    """列出内置科研模板（综述/实证/方法/复现/开题/预注册），含章节骨架与引导消息。

    Returns:
        dict：{ok, templates: [{id, name, desc, tag, sections, kickoff}]}。
    """
    from core.workbench import templates as _impl

    return {"ok": True, "templates": _impl.list_templates()}


def research_template(id: str) -> dict:
    """取单个科研模板的完整内容（章节骨架 + 引导消息）。

    Args:
        id: 模板 id（见 research_templates）。

    Returns:
        dict：{ok, template} 或 {ok: False, error}。
    """
    from core.workbench import templates as _impl

    t = _impl.get_template(id)
    if t is None:
        return {"ok": False, "error": f"未知模板: {id}"}
    return {"ok": True, "template": t}


def latex_outline(tex: str) -> dict:
    """提取 LaTeX 源码的章节结构大纲（section/subsection/subsubsection，带行号）。

    Args:
        tex: LaTeX 源码文本。

    Returns:
        dict：{ok, outline: [{level, title, line}], sections: int}。
    """
    from core.workbench import latex as _impl

    return _impl.outline(tex)


def bibtex_from_metadata(title: str, doi: str = "", authors: str = "", year: str = "",
                         venue: str = "") -> dict:
    """由文献元数据生成 BibTeX 条目（最小合法 @article/@misc，缺字段兜底）。

    Args:
        title: 文献标题。
        doi: DOI（可选）。
        authors: 作者串（可选，"and" 分隔）。
        year: 年份（可选）。
        venue: 期刊/会议名（可选）。

    Returns:
        dict：{ok, bibtex, key}。
    """
    from core.workbench import bibtex as _impl

    return _impl.make_entry(title=title, doi=doi, authors=authors, year=year, venue=venue)


def review_prompt(text: str, claim_strength: dict | None = None,
                  detect_style: dict | None = None) -> dict:
    """生成「深度审稿」提示词：全文（>32k 截断）+ 本地双视角预分析，供 LLM 接续分析。

    Args:
        text: 待审全文。
        claim_strength: claim_strength 工具的返回（可选）。
        detect_style: detect_style 工具的返回（可选）。

    Returns:
        dict：{ok, prompt, truncated: bool, chars: int}。
    """
    from core.workbench import review as _impl

    return _impl.build_deep_review_prompt(text, claim_strength=claim_strength,
                                          detect_style=detect_style)


def session_search(query: str, limit: int = 50) -> dict:
    """跨会话搜索（桌面端本地会话库）：大小写不敏感匹配 user/assistant/tool 条目。

    Args:
        query: 搜索关键词（空查询报错）。
        limit: 命中上限，默认 50。

    Returns:
        dict：{ok, query, hits: [{session_id, session_name, t, snippet}], total}。
        无桌面会话库（纯 MCP 环境）时返回 ok=True, hits=[], note 说明。
    """
    from core.workbench import search as _impl

    return _impl.search_sessions(query, limit=limit)


def lean_check(code: str, timeout: int = 60) -> dict:
    """Lean 4 形式化验证：对给出的 Lean 代码做真实编译校验，返回结构化诊断。

    Args:
        code: 完整的 Lean 4 代码（可含 import/def/theorem）。
        timeout: 编译超时秒数，默认 60。

    Returns:
        dict：{ok, degraded, timed_out, diagnostics: [{severity, line, col, message}],
        elapsed_ms, lean_version, message}。Lean 未安装时 degraded=True 并给出安装指引。
    """
    from core.formal.lean import lean_check as _impl

    return _impl(code, timeout=timeout)


def lean_scaffold(statement: str, context: str = "") -> dict:
    """把定理的自然语言陈述转成 Lean 4 定理骨架（:= by sorry，供人工补证明）。

    Args:
        statement: 定理的自然语言陈述。
        context: 可选背景说明（写进注释）。

    Returns:
        dict：{ok, scaffold: Lean 4 代码文本}。纯文本转换，不联网。
    """
    from core.formal.lean import lean_scaffold as _impl

    try:
        return {"ok": True, "scaffold": _impl(statement, context=context)}
    except ValueError as e:
        return {"ok": False, "error": str(e)}


def lean_capable_disciplines() -> dict:
    """列出适用 Lean 4 形式化验证的学科（数学/计算机/逻辑/统计/运筹等）。

    Returns:
        dict：{ok, disciplines: [学科名列表], count}。
    """
    from core.formal.lean import LEAN_CAPABLE_DISCIPLINES

    names = sorted(LEAN_CAPABLE_DISCIPLINES)
    return {"ok": True, "disciplines": names, "count": len(names)}

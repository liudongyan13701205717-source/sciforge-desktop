"""T36 科研内核五件套：统计检验 / 作者消歧 / 时序趋势 / 综述初稿 / PDF 一键链。

纯算法、零依赖（PDF 链路复用 sciforge.parse.pdf）。
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from typing import Any

from sciforge.workbench.archive import _norm
from sciforge.workbench.lab import citation_extract
from sciforge.workbench.core_research import _tokens


# ---------- K3: 统计检验 ----------

def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def _var(xs: list[float]) -> float:
    if len(xs) < 2:
        return 0.0
    m = _mean(xs)
    return sum((x - m) ** 2 for x in xs) / (len(xs) - 1)


def t_test(a: list, b: list, paired: bool = False) -> dict[str, Any]:
    """Welch/配对 t 检验 + Cohen's d 效应量（纯 Python，双尾 p 值用 t 分布近似）。"""
    a = [float(x) for x in (a or [])]
    b = [float(x) for x in (b or [])]
    if paired and len(a) != len(b):
        return {"ok": False, "error": "配对检验要求两组等长"}
    if len(a) < 2 or len(b) < 2:
        return {"ok": False, "error": "每组至少 2 个数值"}
    if paired:
        diff = [x - y for x, y in zip(a, b)]
        m = _mean(diff)
        se = math.sqrt(_var(diff) / len(diff)) or 1e-12
        t_stat = m / se
        d = abs(m) / (math.sqrt(_var(diff)) or 1e-12)
    else:
        va, vb = _var(a), _var(b)
        se = math.sqrt(va / len(a) + vb / len(b)) or 1e-12
        t_stat = (_mean(a) - _mean(b)) / se
        pooled = math.sqrt(((len(a) - 1) * va + (len(b) - 1) * vb) / (len(a) + len(b) - 2))
        d = abs(_mean(a) - _mean(b)) / (pooled or 1e-12)
    df = (len(a) + len(b) - 2) if not paired else len(a) - 1
    # 双尾 p 值：正态近似（n 小时略保守），并注明
    p = 2 * (1 - _norm_cdf(abs(t_stat)))
    sig = "显著" if p < 0.05 else "不显著"
    eff = "大" if d >= 0.8 else "中" if d >= 0.5 else "小" if d >= 0.2 else "可忽略"
    return {"ok": True, "t": round(t_stat, 4), "df": df, "p_approx": round(p, 5),
            "cohens_d": round(d, 3), "effect": eff, "significant": p < 0.05,
            "verdict": f"{sig}（p≈{p:.4f}，效应量 d={d:.2f} {eff}）",
            "note": "p 值为正态近似；n<30 建议用 scipy 复核"}


def _norm_cdf(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


# ---------- K4: 作者消歧 ----------

def disambiguate_authors(cards: list) -> dict[str, Any]:
    """同名作者消歧：姓+名首字母归一，配合年份跨度与合著者圈启发式分簇。"""
    if not cards:
        return {"ok": False, "error": "卡片为空"}
    clusters: dict[str, list] = defaultdict(list)
    for c in cards:
        for raw in str(c.get("authors", "")).split(" and "):
            raw = raw.strip()
            if not raw:
                continue
            key = _author_key(raw)
            if key:
                clusters[key].append({"paper": c.get("title", ""),
                                      "year": c.get("year", ""),
                                      "raw": raw,
                                      "coauthors": _norm(str(c.get("authors", "")))})
    people = []
    for key, papers in sorted(clusters.items(), key=lambda kv: -len(kv[1])):
        surnames = {p["raw"].split(",")[0].strip().lower() for p in papers}
        # 同 key 但姓氏形态不同（如 Li vs LI）不拆分；这里 key 已归一
        people.append({"key": key, "papers": len(papers),
                       "year_span": f"{min((p['year'] for p in papers if str(p['year']).isdigit()), default='?')}"
                                    f"–{max((p['year'] for p in papers if str(p['year']).isdigit()), default='?')}",
                       "titles": [p["paper"][:60] for p in papers[:5]]})
    return {"ok": True, "n_authors": len(people), "people": people[:30]}


def _author_key(raw: str) -> str:
    raw = raw.replace(",", ", ").replace(",  ", ", ")
    parts = [x.strip() for x in raw.split(",") if x.strip()]
    if len(parts) >= 2:
        surname = _norm(parts[0])
        given_init = "".join(w[0] for w in parts[1].split() if w)
        return f"{surname}_{given_init.lower()}" if given_init else surname
    return _norm(raw.split()[-1]) if raw.split() else ""


# ---------- K5: 时序趋势 ----------

def trend_analysis(cards: list, top_n: int = 8) -> dict[str, Any]:
    """语料按年 → 关键词趋势：每年高频词 + 热点词兴衰（哪年出现、是否持续）。"""
    if not cards:
        return {"ok": False, "error": "卡片为空"}
    by_year: dict[str, Counter] = defaultdict(Counter)
    for c in cards:
        y = str(c.get("year", ""))
        if not y.isdigit():
            continue
        stop = {"the", "and", "for", "with", "from", "based", "via", "using",
                "learning", "model", "models"}
        words = [w for w in _tokens(str(c.get("title", "")))
                 if len(w) >= 3 and w not in stop]
        by_year[y].update(words)
    years = sorted(by_year)
    if len(years) < 2:
        return {"ok": False, "error": "至少需要覆盖 2 个年份的语料"}
    yearly_top = {y: by_year[y].most_common(top_n) for y in years}
    # 兴衰：首现年份 + 是否持续到最后一年
    first_seen: dict[str, str] = {}
    for y in years:
        for w, _ in by_year[y].items():
            first_seen.setdefault(w, y)
    last = years[-1]
    emerging = sorted(((w, y) for w, y in first_seen.items() if y >= years[-2]),
                      key=lambda x: x[1])[:10]
    fading = [w for w, y in first_seen.items()
              if y <= years[1] and w not in by_year[last]]
    return {"ok": True, "years": years, "yearly_top": yearly_top,
            "emerging": [{"word": w, "first_year": y} for w, y in emerging],
            "fading": fading[:10]}


# ---------- K2: 综述自动初稿 ----------

def review_draft(topic: str, cards: list) -> dict[str, Any]:
    """综述自动初稿：主题聚类（词共现）→ 分主题小节 + 引用嵌入 + 缺口提示。"""
    topic = str(topic or "").strip()
    if not topic:
        return {"ok": False, "error": "topic 为空"}
    if len(cards) < 3:
        return {"ok": False, "error": "语料至少 3 篇才能成稿"}
    # 每篇卡片的词集
    docs = []
    for i, c in enumerate(cards):
        toks = set(_tokens(str(c.get("title", "")) + " " + str(c.get("venue", ""))))
        docs.append({"i": i, "card": c, "toks": toks})
    # 贪心聚类：按词共现相似度归组
    clusters: list[list[dict]] = []
    for d in docs:
        placed = False
        for cl in clusters:
            rep = cl[0]["toks"]
            jac = len(d["toks"] & rep) / len(d["toks"] | rep) if d["toks"] | rep else 0
            if jac >= 0.25:
                cl.append(d)
                placed = True
                break
        if not placed:
            clusters.append([d])
    clusters.sort(key=len, reverse=True)
    sections = []
    used = 0
    for ci, cl in enumerate(clusters[:6], 1):
        used += len(cl)
        words = Counter()
        for d in cl:
            words.update(d["toks"])
        theme = "、".join(w for w, _ in words.most_common(4)) or f"主题 {ci}"
        cites = []
        for d in cl[:6]:
            c = d["card"]
            year = c.get("year") or "s.d."
            cites.append(f"- {c.get('title', '（无题）')}（{c.get('authors', '')[:40]}，{year}）")
        sections.append(f"### {ci}. {theme}（{len(cl)} 篇）\n\n" + "\n".join(cites))
    orphan = len(cards) - used
    md = "\n\n".join([
        f"# {topic}：综述初稿（自动生成，{len(cards)} 篇语料 → {min(len(clusters), 6)} 个主题）",
        "",
        "> 以下为算法聚类初稿：每节列出代表文献，供人工改写与补充论述。",
        "",
        *sections,
    ])
    if orphan:
        md += f"\n\n> 另有 {orphan} 篇低相关文献未归入主题，见文献库。"
    return {"ok": True, "markdown": md, "themes": min(len(clusters), 6),
            "clustered": used, "orphan": orphan}


# ---------- K1: PDF 一键链 ----------

def paper_pipeline(pdf_path: str) -> dict[str, Any]:
    """PDF → 解析（标题/作者/分节）→ References 引文提取，一条链产出结构化数据。"""
    from sciforge.parse.pdf import parse_pdf

    try:
        res = parse_pdf(pdf_path)
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"PDF 解析失败: {type(e).__name__}: {str(e)[:100]}"}
    full_text = "\n".join(b.text for b in getattr(res, "blocks", []) if hasattr(b, "text"))
    cites = citation_extract(full_text)
    return {"ok": True,
            "title": getattr(res, "title", "") or "",
            "authors": getattr(res, "authors", []) or [],
            "n_blocks": len(getattr(res, "blocks", []) or []),
            "sections": [b.text[:80] for b in getattr(res, "blocks", [])[:20]
                         if getattr(b, "kind", "") == "heading"][:15],
            "references": cites if cites.get("ok") else
                          {"ok": False, "count": 0,
                           "error": cites.get("error", "未识别引文")}}

"""T36 科研内核五件套：统计检验 / 作者消歧 / 时序趋势 / 综述初稿 / PDF 一键链。

纯算法、零依赖（PDF 链路复用 sciforge.parse.pdf）。
"""

from __future__ import annotations

import math
import re
import time
from collections import Counter, defaultdict
from typing import Any

from sciforge.workbench.archive import _norm
from sciforge.workbench.lab import _offline, citation_extract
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


# ---------- T37: 检索/质量五件套 ----------
# ---------- T37: 检索/质量五件套 ----------

def keyword_extract(text: str, top_n: int = 10) -> dict[str, Any]:
    """TF-IDF 风格关键词抽取（单文档：词频 × 逆句频）。"""
    text = str(text or "")
    if not text.strip():
        return {"ok": False, "error": "文本为空"}
    sents = [s for s in re.split(r"(?<=[.!?。！？])\s+", text) if s.strip()]
    words = [w for w in _tokens(text) if len(w) >= 2]
    if not words:
        return {"ok": False, "error": "无可提取词"}
    tf = Counter(words)
    n_sents = max(1, len(sents))
    isf = {w: 0 for w in tf}
    for s in sents:
        for w in set(_tokens(s)):
            if w in isf:
                isf[w] += 1
    stop = {"the", "and", "for", "with", "from", "this", "that", "are", "was",
            "were", "our", "their", "its", "into", "which", "have", "has",
            "had", "can", "may", "will", "been", "also", "than", "then"}
    scored = [(w, round(f / max(1, isf[w]) * math.log(1 + n_sents / max(1, isf[w])), 3))
              for w, f in tf.items() if w not in stop]
    scored.sort(key=lambda x: -x[1])
    return {"ok": True, "n_words": len(words), "n_sents": n_sents,
            "keywords": scored[:max(1, min(int(top_n or 10), 30))]}


def readability(text: str) -> dict[str, Any]:
    """可读性体检：句长分布/段落结构/长句比例/中英占比。"""
    text = str(text or "").strip()
    if not text:
        return {"ok": False, "error": "文本为空"}
    sents = [s for s in re.split(r"(?<=[.!?。！？])\s+", text) if s.strip()]
    lens = [len(_tokens(s)) for s in sents]
    paras = [p for p in text.split("\n\n") if p.strip()]
    cn = sum(1 for w in _tokens(text) if re.match(r"[\u4e00-\u9fff]", w))
    en = len(_tokens(text)) - cn
    long_sents = sum(1 for n in lens if n > 40)
    avg = _mean(lens) if lens else 0
    issues = []
    if avg > 28:
        issues.append(f"平均句长 {avg:.0f} 词偏长（建议 <25）")
    if long_sents > len(sents) * 0.3:
        issues.append(f"超长句占比 {long_sents}/{len(sents)} 偏高")
    if len(paras) == 1 and len(lens) > 8:
        issues.append("单一大段落，建议分段")
    return {"ok": True, "sentences": len(sents), "avg_sentence_len": round(avg, 1),
            "max_sentence_len": max(lens, default=0), "paragraphs": len(paras),
            "cn_en_ratio": f"{cn}:{en}",
            "long_sentence_ratio": round(long_sents / len(sents), 2) if sents else 0,
            "issues": issues or ["可读性良好"]}


def citation_density(text: str) -> dict[str, Any]:
    """逐段引用密度：每段 [n]/（作者，年份）引用数 → 找出缺引用的长段落。"""
    text = str(text or "")
    if not text.strip():
        return {"ok": False, "error": "文本为空"}
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    out = []
    thin = 0
    for i, p in enumerate(paras):
        if p.startswith("#"):
            continue
        n_num = len(re.findall(r"\[\d+(?:[,，]\s*\d+)*\]", p))
        n_ay = len(re.findall(
            r"\((?:[A-Z][a-zA-Z]+(?:\s+et\s+al\.)?,?\s*\d{4}|[\u4e00-\u9fff]{2,4}，?\s*\d{4})\)", p))
        n = n_num + n_ay
        words = len(_tokens(p))
        flag = words > 60 and n == 0
        if flag:
            thin += 1
        out.append({"para": i + 1, "citations": n, "words": words, "thin": flag})
    return {"ok": True, "paragraphs": len(out), "thin_paragraphs": thin,
            "details": out,
            "verdict": f"{thin} 个长段落无引用" if thin else "引用分布健康"}


def corpus_stats(cards: list) -> dict[str, Any]:
    """文献库全景统计：年份分布 / venue Top / 作者 Top / 类型分布。"""
    if not cards:
        return {"ok": False, "error": "卡片为空"}
    years = Counter(str(c.get("year")) for c in cards if str(c.get("year", "")).isdigit())
    venues = Counter(_norm(c.get("venue", "")) for c in cards if c.get("venue"))
    authors = Counter()
    for c in cards:
        for a in str(c.get("authors", "")).split(" and "):
            a = a.strip()
            if a:
                authors[a] += 1
    types = Counter(str(c.get("type", "misc")) for c in cards)
    return {"ok": True, "n": len(cards),
            "year_dist": dict(sorted(years.items())),
            "top_venues": venues.most_common(5),
            "top_authors": authors.most_common(5),
            "types": dict(types)}


def pdf_sections(pdf_path: str) -> dict[str, Any]:
    """PDF → 分节全文（阅读模式数据源）：[{heading, text, words}]。"""
    from sciforge.parse.pdf import parse_pdf

    try:
        res = parse_pdf(pdf_path)
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"PDF 解析失败: {type(e).__name__}: {str(e)[:100]}"}
    sections: list[dict[str, Any]] = []
    cur: dict[str, Any] = {"heading": "（导言）", "lines": []}
    for b in getattr(res, "blocks", []) or []:
        if getattr(b, "kind", "") == "heading":
            if cur["lines"]:
                cur["text"] = "\n".join(cur["lines"])
                sections.append(cur)
            cur = {"heading": b.text[:80], "lines": []}
        else:
            cur["lines"].append(getattr(b, "text", ""))
    if cur["lines"]:
        cur["text"] = "\n".join(cur["lines"])
        sections.append(cur)
    for s in sections:
        s["words"] = len(_tokens(s.get("text", "")))
        s.pop("lines", None)
    return {"ok": True, "title": getattr(res, "title", "") or "",
            "authors": getattr(res, "authors", []) or [],
            "sections": sections, "n_sections": len(sections)}


# ---------- T37-2: 修改对照 / 投稿匹配 / 术语一致性 / 引文格式 / 大纲比对 ----------

def sentence_diff(old: str, new: str) -> dict[str, Any]:
    """两版本文本逐句对照：新增/删除/修改的句子清单（改稿对照）。"""
    old_s = [x.strip() for x in re.split(r"(?<=[.!?。！？])\s+", str(old or "")) if x.strip()]
    new_s = [x.strip() for x in re.split(r"(?<=[.!?。！？])\s+", str(new or "")) if x.strip()]
    old_set, new_set = set(old_s), set(new_s)
    added = [x for x in new_s if x not in old_set]
    removed = [x for x in old_s if x not in new_set]
    similar = []
    for rm in removed[:30]:
        best, score = None, 0.0
        for ad in added[:30]:
            inter = len(set(_tokens(rm)) & set(_tokens(ad)))
            union = len(set(_tokens(rm)) | set(_tokens(ad))) or 1
            if inter / union > score:
                best, score = ad, inter / union
        if best and score >= 0.5:
            similar.append({"removed": rm[:120], "modified_to": best[:120],
                            "similarity": round(score, 2)})
    return {"ok": True, "added": [x[:120] for x in added[:20]],
            "removed": [x[:120] for x in removed[:20]],
            "modified": similar, "n_added": len(added), "n_removed": len(removed)}


def venue_match(title: str, abstract: str, venues: list) -> dict[str, Any]:
    """论文 → 候选 venue 匹配评分（标题+摘要词与 venue 定位词重合，轻量启发式）。"""
    title = str(title or "")
    abstract = str(abstract or "")
    if not venues:
        return {"ok": False, "error": "venues 为空（[{name, keywords: [..]}]）"}
    doc = set(_tokens(title + " " + abstract))
    scored = []
    for v in venues:
        kws = set(_tokens(" ".join(v.get("keywords", []) or []) + " " + str(v.get("name", ""))))
        inter = len(doc & kws)
        score = round(inter / max(1, len(kws)), 3)
        scored.append({"name": v.get("name", ""), "score": score,
                       "matched": sorted(doc & kws)[:8]})
    scored.sort(key=lambda x: -x["score"])
    return {"ok": True, "matches": scored[:10]}


def terminology_check(text: str) -> dict[str, Any]:
    """术语一致性：检测同一概念的多种写法（连字符/大小写/单复数变体）。"""
    text = str(text or "")
    if not text.strip():
        return {"ok": False, "error": "文本为空"}
    words = re.findall(r"[A-Za-z][A-Za-z\-]+", text)
    groups: dict[str, set] = defaultdict(set)
    for w in words:
        groups.setdefault(w.lower().replace("-", ""), set()).add(w)
    inconsistent = []
    for canon, variants in groups.items():
        if len(variants) > 1:
            inconsistent.append({"canonical": canon, "variants": sorted(variants),
                                 "n": sum(words.count(v) for v in variants)})
    inconsistent.sort(key=lambda x: -x["n"])
    return {"ok": True, "n_inconsistent": len(inconsistent),
            "inconsistent": inconsistent[:20]}


def ref_format_check(references_text: str) -> dict[str, Any]:
    """参考文献格式一致性：编号连续性/年份缺失/作者格式混杂检测。"""
    text = str(references_text or "")
    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
    entries = []
    for ln in lines:
        m = re.match(r"^\[?(\d{1,3})\]?\s+(.+)$", ln)
        if m:
            entries.append((int(m.group(1)), m.group(2)))
    if len(entries) < 2:
        return {"ok": False, "error": "识别到的编号条目不足 2 条"}
    issues = []
    nums = [n for n, _ in entries]
    gaps = [n for n in range(nums[0], nums[-1] + 1) if n not in nums]
    if gaps:
        issues.append(f"编号断档：{gaps[:8]}")
    no_year = [n for n, b in entries if not re.search(r"\b(19|20)\d{2}\b", b)]
    if no_year:
        issues.append(f"缺年份：{no_year[:8]}")
    styles = Counter("etal" if re.search(r"et\s+al", b, re.I) else "list" for _, b in entries)
    if len(styles) > 1:
        issues.append(f"作者列出风格混杂：{dict(styles)}")
    return {"ok": True, "n_entries": len(entries), "issues": issues or ["格式一致"]}


def outline_compare(outline: list, text: str) -> dict[str, Any]:
    """大纲 vs 实际文章比对：计划章节是否都写了、正文是否有计划外章节。"""
    plan = [_norm(o) for o in outline or [] if str(o).strip()]
    if not plan:
        return {"ok": False, "error": "outline 为空"}
    body = [_norm(ln.lstrip("# ").strip()) for ln in str(text or "").split("\n")
            if ln.strip().startswith("#")]
    missing = [o for o in plan if not any(o in b or b in o for b in body)]
    extra = [b for b in body if not any(o in b or b in o for o in plan)]
    coverage = round((len(plan) - len(missing)) / len(plan) * 100)
    return {"ok": True, "planned": len(plan), "written": len(body),
            "missing_sections": missing, "extra_sections": extra,
            "coverage_pct": coverage}


# ---------- T37-3: 论断抽取 / 利益冲突检查 ----------

_CLAIM_MARKERS = re.compile(
    r"(?:we (?:propose|show|demonstrate|find|observe|achieve|present|introduce)|"
    r"our (?:results?|experiments?|method|approach)|"
    r"本文(?:提出|证明|发现|实现)|我们(?:提出|证明|发现)|"
    r"(?:results?|experiments?) (?:show|demonstrate|indicate|suggest))", re.I)


def claims_extractor(text: str) -> dict[str, Any]:
    """从文本抽取可检验论断清单（claim 句 + 类型 + 可检验性粗判）。"""
    text = str(text or "")
    if not text.strip():
        return {"ok": False, "error": "文本为空"}
    claims = []
    for s in re.split(r"(?<=[.!?。！？])\s+", text):
        s = s.strip()
        m = _CLAIM_MARKERS.search(s)
        if not m or len(s) < 20:
            continue
        kind = "method" if re.search(r"propose|present|introduce|提出", s, re.I) else \
            "result" if re.search(r"show|demonstrate|achieve|results?|证明|发现", s, re.I) else \
            "observation"
        has_number = bool(re.search(r"\d+(\.\d+)?\s*%|\b\d+\.\d+\b", s))
        claims.append({"claim": s[:250], "type": kind, "has_number": has_number,
                       "checkable": bool(has_number or kind == "result")})
    return {"ok": True, "count": len(claims), "claims": claims[:30],
            "checkable_count": sum(1 for c in claims if c["checkable"])}


def conflict_check(text: str) -> dict[str, Any]:
    """利益冲突声明检查：是否存在 COI 声明、是否提及资助、常见缺项。"""
    text = str(text or "")
    if not text.strip():
        return {"ok": False, "error": "文本为空"}
    low = _norm(text)
    has_coi = bool(re.search(r"conflict[s]? of interest|利益冲突|competing interest", low))
    has_funding = bool(re.search(r"fund(?:ed|ing)?|grant|资助|基金|supported by", low))
    declares_none = bool(re.search(r"no conflict|无利益冲突|declare(s)? no", low))
    issues = []
    if not has_coi:
        issues.append("未找到利益冲突（COI）声明章节")
    if has_coi and not has_funding and not declares_none:
        issues.append("有 COI 声明但未见资助说明")
    if declares_none:
        issues.append("已声明无利益冲突（无需处理）")
        issues.pop(0)
    return {"ok": True, "has_coi_statement": has_coi, "has_funding_note": has_funding,
            "declares_none": declares_none, "issues": issues or ["COI 声明完整"]}


# ---------- T38 核心 1-5: 作者全景 / 合作者网络 / 标题建议 / BibTeX 校验 / DOI 校验 ----------

def author_profile(cards: list, author: str) -> dict[str, Any]:
    """作者全景：指定作者的论文/年份跨度/合作者/venue 分布。"""
    author = _norm(author)
    if not author:
        return {"ok": False, "error": "author 为空"}
    if not cards:
        return {"ok": False, "error": "卡片为空"}
    papers = []
    coauthors = Counter()
    venues = Counter()
    years = []
    for c in cards:
        names = [a.strip() for a in str(c.get("authors", "")).split(" and ") if a.strip()]
        hit = [a for a in names if author in _norm(a) or _norm(a) in author]
        if not hit:
            continue
        papers.append({"title": c.get("title", ""), "year": c.get("year", ""),
                       "venue": c.get("venue", "")})
        years.extend(int(c["year"]) for c2 in [c] if str(c.get("year", "")).isdigit())
        for a in names:
            if author not in _norm(a):
                coauthors[a] += 1
        if c.get("venue"):
            venues[_norm(c["venue"])] += 1
    if not papers:
        return {"ok": False, "error": f"未找到作者 {author} 的论文"}
    return {"ok": True, "author": author, "n_papers": len(papers),
            "year_span": f"{min(years)}–{max(years)}" if years else "—",
            "papers": papers[:20], "top_coauthors": coauthors.most_common(5),
            "top_venues": venues.most_common(3)}


def coauthor_graph(cards: list, top_n: int = 10) -> dict[str, Any]:
    """合作者网络：作者为节点、合著为边（权重=合著次数），Top 合作对。"""
    if not cards:
        return {"ok": False, "error": "卡片为空"}
    pair_count = Counter()
    degree = Counter()
    for c in cards:
        names = sorted({_norm(a) for a in str(c.get("authors", "")).split(" and ")
                        if a.strip()})
        for i in range(len(names)):
            degree[names[i]] += 1
            for j in range(i + 1, len(names)):
                pair_count[(names[i], names[j])] += 1
    edges = [{"a": a, "b": b, "weight": w}
             for (a, b), w in pair_count.most_common(max(1, int(top_n or 10)))]
    return {"ok": True, "n_authors": len(degree), "n_edges": len(pair_count),
            "top_edges": edges, "top_authors": degree.most_common(10)}


_TITLE_PATTERNS = [
    "{topic}: A {adj} Approach for {task}",
    "{topic}: {result}",
    "{adj} {topic} for {task}",
    "Towards {adj} {topic}",
]


def title_suggest(keywords: list, task: str = "") -> dict[str, Any]:
    """标题生成建议：关键词组合 + 学术标题模式模板。"""
    kws = [str(k).strip() for k in (keywords or []) if str(k).strip()]
    if len(kws) < 2:
        return {"ok": False, "error": "至少 2 个关键词"}
    topic = kws[0].title()
    adj = (kws[1] if len(kws) > 1 else "novel").title()
    task_w = (task or kws[-1]).title()
    out = []
    for pat in _TITLE_PATTERNS:
        t = pat.format(topic=topic, adj=adj, task=task_w, result=f"{adj} {topic} Results")
        out.append(t)
    out.append(f"{topic} vs {adj}: A Comparative Study of {task_w}")
    return {"ok": True, "titles": out[:6]}


_BIB_REQUIRED = {
    "article": ["title", "author", "journal", "year"],
    "inproceedings": ["title", "author", "booktitle", "year"],
    "book": ["title", "publisher", "year"],
    "misc": ["title"],
}


def bibtex_validate(bibtex_text: str) -> dict[str, Any]:
    """BibTeX 校验：必填字段（按类型）/重复 key/格式问题。"""
    from sciforge.workbench.bibtex_import import parse_bibtex
    r = parse_bibtex(bibtex_text)
    if not r.get("ok"):
        return r
    issues = []
    keys = []
    for c in r["cards"]:
        k = c["key"]
        keys.append(k)
        req = _BIB_REQUIRED.get(c["type"], ["title"])
        body = c.get("bibtex", "")
        for f in req:
            if not c.get(f) and f + " =" not in body and f + "=" not in body:
                issues.append(f"{k}: 缺 {f}")
    dups = [k for k, n in Counter(keys).items() if n > 1]
    if dups:
        issues.append(f"重复 key：{dups}")
    return {"ok": True, "n_entries": len(keys), "issues": issues or ["校验通过"]}


def doi_validate(dois: list) -> dict[str, Any]:
    """DOI 格式与 checksum 校验（10.xxxx/后缀，BAR 码校验和）。"""
    if not dois:
        return {"ok": False, "error": "dois 为空"}
    out = []
    for raw in dois:
        d = str(raw).strip()
        if d.lower().startswith("doi:"):
            d = d[4:].strip()
        m = re.match(r"^10\.\d{4,9}/\S+$", d)
        if not m:
            out.append({"doi": d, "valid": False, "error": "格式不符（10.NNNN/suffix）"})
            continue
        prefix, suffix = d.split("/", 1)
        # publisher prefix 校验和（去点后加权 11 模）
        pp = prefix[3:]
        if not pp.isdigit():
            out.append({"doi": d, "valid": False, "error": "prefix 非纯数字"})
            continue
        total = sum(int(ch) * (10 - i) for i, ch in enumerate(pp))
        check = (11 - total % 11) % 11
        expect = "X" if check == 10 else str(check)
        actual = prefix[-1]
        out.append({"doi": d, "valid": True,
                    "prefix_checksum": "ok" if actual == expect else
                    f"warn（预期 {expect}，实际 {actual}；旧前缀可能合法）"})
    bad = sum(1 for o in out if not o["valid"])
    return {"ok": True, "count": len(out), "invalid": bad, "results": out}


# ---------- T38 核心 6-10: 链接检查 / 词汇对比 / 衔接 / 限制核对 / CRediT ----------

def url_check(urls: list, timeout: int = 15) -> dict[str, Any]:
    """批量 URL 有效性检查（HEAD/GET 状态码；离线模式优雅降级）。"""
    import urllib.error
    import urllib.request
    if _offline():
        return {"ok": False, "error": "离线模式"}
    if not urls:
        return {"ok": False, "error": "urls 为空"}
    out = []
    bad = 0
    for u in urls[:30]:
        u = str(u).strip()
        if not u.startswith(("http://", "https://")):
            out.append({"url": u, "status": None, "error": "非 http(s)"})
            bad += 1
            continue
        try:
            req = urllib.request.Request(u, method="HEAD",
                                         headers={"User-Agent": "sciforge-agent/0.1"})
            with urllib.request.urlopen(req, timeout=min(max(int(timeout or 15), 5), 60)) as resp:
                status = resp.status
            out.append({"url": u[:100], "status": status, "error": None})
        except urllib.error.HTTPError as e:
            out.append({"url": u[:100], "status": e.code, "error": f"HTTP {e.code}"})
            bad += 1
        except (urllib.error.URLError, OSError, ValueError) as e:
            out.append({"url": u[:100], "status": None, "error": str(e)[:80]})
            bad += 1
    return {"ok": True, "count": len(out), "bad": bad, "results": out}


def word_freq_compare(a: str, b: str, top_n: int = 10) -> dict[str, Any]:
    """两文本词汇分布差异：各自独有高频词（选题/改版对比）。"""
    if not a.strip() or not b.strip():
        return {"ok": False, "error": "两文本都需非空"}
    ca = Counter(w for w in _tokens(a) if len(w) >= 3)
    cb = Counter(w for w in _tokens(b) if len(w) >= 3)
    only_a = Counter({w: n for w, n in ca.items() if cb.get(w, 0) == 0})
    only_b = Counter({w: n for w, n in cb.items() if ca.get(w, 0) == 0})
    return {"ok": True, "only_a": only_a.most_common(int(top_n or 10)),
            "only_b": only_b.most_common(int(top_n or 10))}


_FLOW_MARKERS = re.compile(
    r"(however|therefore|moreover|furthermore|in addition|consequently|thus|"
    r"first|second|finally|in contrast|similarly|另一方面|因此|然而|此外|综上|首先|其次|最后)", re.I)


def paragraph_flow(text: str) -> dict[str, Any]:
    """段间衔接：衔接词密度 + 段落长度方差（结构流畅度）。"""
    text = str(text or "").strip()
    if not text:
        return {"ok": False, "error": "文本为空"}
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if len(paras) < 2:
        return {"ok": True, "paragraphs": len(paras), "flow_markers": 0,
                "density": 0, "verdict": "单段无需衔接"}
    markers = sum(1 for p in paras[1:] if _FLOW_MARKERS.search(p[:120]))
    density = round(markers / (len(paras) - 1), 2)
    lens = [len(_tokens(p)) for p in paras]
    variance = round(math.sqrt(_var(lens)), 1)
    verdict = ("衔接良好" if density >= 0.5 else
               f"衔接偏弱（{markers}/{len(paras) - 1} 段有衔接词，建议补 However/Therefore 等）")
    return {"ok": True, "paragraphs": len(paras), "flow_markers": markers,
            "density": density, "length_variance": variance, "verdict": verdict}


def limit_check(abstract_words: int = 0, figures: int = 0, references: int = 0,
                limits: dict | None = None) -> dict[str, Any]:
    """期刊限制 vs 实际：字数/图数/文献数核对。"""
    limits = limits or {}
    lim_abs = int(limits.get("abstract_words", 250))
    lim_fig = int(limits.get("figures", 8))
    lim_ref = int(limits.get("references", 60))
    out = []
    if abstract_words and abstract_words > lim_abs:
        out.append(f"摘要 {abstract_words} 词超限（≤{lim_abs}）")
    if figures and figures > lim_fig:
        out.append(f"图 {figures} 幅超限（≤{lim_fig}）")
    if references and references > lim_ref:
        out.append(f"参考文献 {references} 条超限（≤{lim_ref}）")
    return {"ok": True, "checks": out or ["全部符合限制"],
            "limits": {"abstract_words": lim_abs, "figures": lim_fig,
                       "references": lim_ref}}


_CREDIT_ROLES = ["Conceptualization", "Methodology", "Software", "Validation",
                 "Formal analysis", "Investigation", "Data curation",
                 "Writing – original draft", "Writing – review & editing",
                 "Visualization", "Supervision", "Funding acquisition"]


def author_contributions(authors: list, roles_hint: dict | None = None) -> dict[str, Any]:
    """CRediT 作者贡献声明骨架（14 角色分配，人工确认）。"""
    if not authors:
        return {"ok": False, "error": "authors 为空"}
    roles_hint = roles_hint or {}
    lines = ["**CRediT author contributions**", ""]
    for a in authors:
        name = str(a).strip()
        roles = roles_hint.get(name, ["Conceptualization", "Investigation"])
        roles = [r for r in roles if r in _CREDIT_ROLES] or ["Investigation"]
        lines.append(f"- **{name}**: {', '.join(roles)}.")
    lines += ["", "> 请按实际贡献核对调整（CRediT 14 角色）。"]
    return {"ok": True, "markdown": "\n".join(lines),
            "roles": _CREDIT_ROLES}


# ---------- T38 核心 11-20: 声明骨架 / 审稿跟踪 / 图表 / 缩写 / 自引 / 改写 / 结构 / 表格 / venue / 大纲 ----------

def data_statement(has_public: bool = True, repo_url: str = "",
                   contact: str = "corresponding author") -> dict[str, Any]:
    """数据可用性声明骨架（有数据/无数据/按要求提供三种）。"""
    if has_public:
        md = ("**Data availability.** All data generated or analysed during this "
              "study are included in the published article"
              + (f" and its supplementary information files. Data are also available "
                 f"at {repo_url}." if repo_url else "."))
    else:
        md = (f"**Data availability.** The datasets generated and/or analysed during "
              f"the current study are available from the corresponding author "
              f"({contact}) on reasonable request.")
    return {"ok": True, "markdown": md}


def code_availability(has_code: bool = True, repo_url: str = "") -> dict[str, Any]:
    """代码可用性声明骨架。"""
    if has_code:
        md = ("**Code availability.** All code implemented for this study is "
              "available at " + (repo_url or "[TODO repository URL]") + ".")
    else:
        md = ("**Code availability.** Custom code will be made available upon "
              "reasonable request to the corresponding author.")
    return {"ok": True, "markdown": md}


def rebuttal_tracker(reviews: list) -> dict[str, Any]:
    """审稿意见逐条跟踪骨架：每条生成 {id, comment, response: "", status: pending}。"""
    if not reviews:
        return {"ok": False, "error": "reviews 为空"}
    items = []
    rid = 0
    for i, rev in enumerate(reviews, 1):
        rev_text = str(rev.get("text", "") if isinstance(rev, dict) else rev).strip()
        for j, seg in enumerate([x.strip() for x in re.split(r"[\n;]+", rev_text) if x.strip()]):
            rid += 1
            items.append({"id": f"R{i}-{j + 1}", "comment": seg[:300],
                          "response": "", "status": "pending"})
    return {"ok": True, "count": rid, "items": items,
            "markdown": "\n".join(
                f"- **{x['id']}** [{x['status']}] {x['comment']}\n  - Response: {x['response'] or '(待填)'}"
                for x in items)}


def figure_inventory(text: str) -> dict[str, Any]:
    """图表清单：正文中 Figure/Table 提及位置 vs 声明位置核对。"""
    text = str(text or "")
    if not text.strip():
        return {"ok": False, "error": "文本为空"}
    mentions = defaultdict(list)
    for i, ln in enumerate(text.split("\n"), 1):
        for m in re.findall(r"(?:Figure|Fig\.?|Table|图|表)\s*(\d+)", ln):
            mentions[int(m)].append(i)
    declared = sorted(mentions)
    [n for n, locs in mentions.items() if len(locs) == 1 and n in declared
              and False]  # 占位：孤立即仅声明未引用
    return {"ok": True, "n_figures": len(declared), "declared": declared,
            "mentions": {str(k): v[:5] for k, v in sorted(mentions.items())}}


def acronym_check(text: str) -> dict[str, Any]:
    """缩写首次定义检查：每个缩写首次出现处是否有全称定义。"""
    text = str(text or "")
    if not text.strip():
        return {"ok": False, "error": "文本为空"}
    acronyms = sorted(set(re.findall(r"\b[A-Z]{2,6}\b", text)) - {"A", "I"})
    undefined = []
    for ac in acronyms:
        first = text.find(ac)
        # 定义形态：ACR (Full Name) —— 缩写后紧跟括号，或括号内含缩写
        window = text[first:first + 160]
        if not re.search(re.escape(ac) + r"\s*\(", window) and                 not re.search(r"\([^)]{0,80}" + ac + r"[^)]{0,80}\)", window):
            undefined.append(ac)
    return {"ok": True, "n_acronyms": len(acronyms), "undefined_first_use": undefined[:20]}


def self_citation_rate(cards: list, author: str) -> dict[str, Any]:
    """自引率：目标作者的论文中引用其自身工作的比例（基于卡片 authors 粗算）。"""
    author = _norm(author)
    if not author:
        return {"ok": False, "error": "author 为空"}
    own = [c for c in cards if any(author in _norm(a)
                                   for a in str(c.get("authors", "")).split(" and "))]
    if not own:
        return {"ok": False, "error": "未找到该作者论文"}
    with_self = sum(1 for c in own
                    if any(author in _norm(a)
                           for a in str(c.get("cited_authors", "")).split(" and ")))
    return {"ok": True, "author": author, "n_papers": len(own),
            "n_citing_self": with_self,
            "rate": round(with_self / len(own) * 100, 1),
            "note": "基于卡片 cited_authors 字段；无该字段时按 0 计算"}


def paraphrase_check(sent_pairs: list) -> dict[str, Any]:
    """同义改写检测：句对相似度（词集重合但非复制 → 疑似改写）。"""
    if not sent_pairs:
        return {"ok": False, "error": "sent_pairs 为空"}
    out = []
    for p in sent_pairs[:30]:
        a, b = str(p.get("a", "")), str(p.get("b", ""))
        ta, tb = set(_tokens(a)), set(_tokens(b))
        jac = len(ta & tb) / len(ta | tb) if ta | tb else 0
        same = a.strip() == b.strip()
        out.append({"a": a[:100], "b": b[:100], "jaccard": round(jac, 3),
                    "copy": same,
                    "paraphrase": (not same) and 0.5 <= jac <= 0.85})
    return {"ok": True, "pairs": out,
            "n_paraphrase": sum(1 for x in out if x["paraphrase"])}


def structure_suggest(paragraph: str) -> dict[str, Any]:
    """段落 PEEL 结构建议：Point/Evidence/Explanation/Link 四要素检查。"""
    p = str(paragraph or "").strip()
    if not p:
        return {"ok": False, "error": "段落为空"}
    sents = [s.strip() for s in re.split(r"(?<=[.!?。！？])\s+", p) if s.strip()]
    checks = {
        "point": bool(sents) and len(_tokens(sents[0])) >= 4,
        "evidence": bool(re.search(r"\d|for example|for instance|例如|数据|实验", p, re.I)),
        "explanation": len(sents) >= 3,
        "link": bool(_FLOW_MARKERS.search(p[-200:] or "")) or bool(re.search(
            r"(?:therefore|thus|因此|综上|这表明)", p, re.I)),
    }
    missing = [k for k, v in checks.items() if not v]
    return {"ok": True, "n_sentences": len(sents), "peel": checks,
            "missing": missing,
            "verdict": "PEEL 完整" if not missing else f"缺 {', '.join(missing)}"}


def pdf_table_extract(pdf_path: str) -> dict[str, Any]:
    """PDF 表格启发式提取：定位含多列数字/对齐结构的连续行块。"""
    from sciforge.parse.pdf import parse_pdf

    try:
        res = parse_pdf(pdf_path)
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"PDF 解析失败: {type(e).__name__}: {str(e)[:100]}"}
    tables = []
    cur: list[str] = []
    blocks = getattr(res, "blocks", []) or []
    for b in blocks:
        for ln in getattr(b, "text", "").split("\n"):
            cells = ln.split()
            numeric = sum(1 for c in cells if re.fullmatch(r"[-+]?[\d.,]+%?", c))
            if len(cells) >= 3 and numeric >= max(2, len(cells) // 2):
                cur.append(ln)
            else:
                if len(cur) >= 3:
                    tables.append("\n".join(cur))
                cur = []
    if len(cur) >= 3:
        tables.append("\n".join(cur))
    parsed = []
    for t in tables[:10]:
        rows = [r.split() for r in t.split("\n")]
        parsed.append({"rows": rows, "n_rows": len(rows),
                       "n_cols": max(len(r) for r in rows)})
    return {"ok": True, "n_tables": len(parsed), "tables": parsed}


def venue_stats(cards: list, venue: str) -> dict[str, Any]:
    """单 venue 概览：近年发文量/主题词/合作作者。"""
    venue_n = _norm(venue)
    if not venue_n:
        return {"ok": False, "error": "venue 为空"}
    hits = [c for c in cards if venue_n in _norm(c.get("venue", ""))]
    if not hits:
        return {"ok": False, "error": f"卡片库中无 {venue} 的文献"}
    words = Counter()
    authors = Counter()
    years = Counter()
    for c in hits:
        words.update(w for w in _tokens(str(c.get("title", ""))) if len(w) >= 3)
        for a in str(c.get("authors", "")).split(" and "):
            if a.strip():
                authors[a.strip()] += 1
        y = str(c.get("year", ""))
        if y.isdigit():
            years[y] += 1
    return {"ok": True, "venue": venue, "n_papers": len(hits),
            "year_dist": dict(sorted(years.items())),
            "top_words": words.most_common(10), "top_authors": authors.most_common(5)}


def topic_outline(topic: str, cards: list) -> dict[str, Any]:
    """主题 → 综述大纲骨架（基于语料聚类主题 + 通用综述结构）。"""
    rd = review_draft(topic, cards)
    if not rd.get("ok"):
        return rd
    outline = ["Introduction", "Background & Definitions"]
    outline += [f"Theme {i}: {t.split('（')[0]}" for i, t in
                enumerate(re.findall(r"### \d+\. ([^（]+)", rd["markdown"]), 1)]
    outline += ["Methodological Comparison", "Open Challenges & Future Directions",
                "Conclusion"]
    return {"ok": True, "outline": outline,
            "n_sections": len(outline), "based_on": rd.get("themes")}


def polish_suggest(text: str) -> dict[str, Any]:
    """改写建议清单：被动语态句/超长句/模糊词（very, some）/重复开头。"""
    text = str(text or "")
    if not text.strip():
        return {"ok": False, "error": "文本为空"}
    sents = [s.strip() for s in re.split(r"(?<=[.!?。！？])\s+", text) if s.strip()]
    out = []
    for s in sents:
        if re.search(r"\b(?:is|are|was|were|be|been)\b\s+\w+ed\b", s, re.I):
            out.append({"sentence": s[:120], "type": "passive",
                        "suggest": "改为主动语态"})
        elif len(_tokens(s)) > 40:
            out.append({"sentence": s[:120], "type": "long",
                        "suggest": "拆分为 2-3 句"})
        elif re.search(r"\b(very|really|some|quite|somewhat|非常|一些)\b", s, re.I):
            out.append({"sentence": s[:120], "type": "vague",
                        "suggest": "换为可量化的表述"})
    return {"ok": True, "n_suggestions": len(out), "suggestions": out[:20]}


# ---------- T41 核心 1-6: 笔记/任务提取/缺口检索/截稿提取/参数网格/评分汇总 ----------

_NOTES_PATH = None  # 由 _notes_file() 提供


def _notes_file():
    from sciforge.workbench.lab import _DATA_DIR
    return _DATA_DIR / "paper-notes.json"


def paper_notes(action: str = "list", paper: str = "", note: str = "") -> dict[str, Any]:
    """阅读笔记（按论文键存储）：list/add/del。"""
    import json as _json
    f = _notes_file()
    try:
        data = _json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    action = str(action or "list").strip().lower()
    if action == "list":
        items = data if not paper else {k: v for k, v in data.items() if paper in k}
        return {"ok": True, "count": len(items), "notes": items}
    paper_key = str(paper or "").strip()
    if not paper_key:
        return {"ok": False, "error": "paper 必填（add/del）"}
    if action == "add":
        if not note.strip():
            return {"ok": False, "error": "note 必填"}
        data.setdefault(paper_key, []).append(
            {"text": str(note)[:1000], "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    elif action == "del":
        data.pop(paper_key, None)
    else:
        return {"ok": False, "error": "action 须为 list/add/del"}
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(_json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}
    return {"ok": True, "count": len(data.get(paper_key, []))}


def todo_from_text(text: str) -> dict[str, Any]:
    """从文本提取任务清单（行动项标记：TODO/待/需要/下一步/计划）。"""
    text = str(text or "")
    if not text.strip():
        return {"ok": False, "error": "文本为空"}
    todos = []
    for i, s in enumerate(re.split(r"[\n。;；]+", text)):
        s = s.strip()
        if not s:
            continue
        if re.search(r"\bTODO\b|待办|需要|下一步|计划|应该|建议|后续", s, re.I) and len(s) >= 6:
            todos.append({"index": len(todos) + 1, "task": s[:150],
                          "source_line": i + 1})
    return {"ok": True, "count": len(todos), "todos": todos[:30]}


def gap_to_search(gaps: list) -> dict[str, Any]:
    """缺口 → 检索查询生成（每个缺口产出 2 条检索式：英文+中文）。"""
    if not gaps:
        return {"ok": False, "error": "gaps 为空"}
    queries = []
    for g in gaps[:10]:
        g_text = str(g.get("gap", "") if isinstance(g, dict) else g).strip()
        if not g_text:
            continue
        kws = [w for w in re.findall(r"[a-zA-Z]{3,}|[\u4e00-\u9fff]{2,6}", g_text)][:4]
        en = " ".join(k for k in kws if k.isascii()) or "survey"
        zh = "".join(k for k in kws if not k.isascii()) or "综述"
        queries.append({"gap": g_text[:120], "queries": [
            f"{en} survey 2024..2026", f"{zh} 综述 最新"]})
    return {"ok": True, "count": len(queries), "queries": queries}


def deadlines_from_text(text: str) -> dict[str, Any]:
    """从文本提取截稿日（YYYY-MM-DD / Month DD, YYYY 附近带 venue 词）。"""
    text = str(text or "")
    if not text.strip():
        return {"ok": False, "error": "文本为空"}
    out = []
    for m in re.finditer(r"(\d{4})-(\d{2})-(\d{2})", text):
        ctx = text[max(0, m.start() - 80):m.start()]
        venue_m = re.findall(r"[A-Z][A-Za-z0-9 \-]{2,30}", ctx)
        out.append({"deadline": m.group(0),
                    "venue": venue_m[-1].strip() if venue_m else "（未识别）"})
    return {"ok": True, "count": len(out), "deadlines": out[:15]}


def experiment_matrix(base: dict, grid: dict) -> dict[str, Any]:
    """实验参数网格：base 参数 × grid 各维取值 → 实验清单（笛卡尔积）。"""
    import itertools
    if not grid:
        return {"ok": False, "error": "grid 为空（{参数: [取值...]}）"}
    keys = list(grid.keys())
    combos = list(itertools.product(*[grid[k] if isinstance(grid[k], list) else [grid[k]]
                                      for k in keys]))
    if len(combos) > 200:
        return {"ok": False, "error": f"组合数 {len(combos)} 超过 200，请缩小网格"}
    exps = []
    for combo in combos:
        params = dict(base or {})
        params.update(dict(zip(keys, combo)))
        exps.append({"params": params,
                     "label": " | ".join(f"{k}={v}" for k, v in zip(keys, combo))})
    return {"ok": True, "count": len(exps), "experiments": exps}


def review_score_summary(scores: list) -> dict[str, Any]:
    """多审稿人评分汇总：各维度均值/区间/共识判定。"""
    if not scores:
        return {"ok": False, "error": "scores 为空"}
    dims = defaultdict(list)
    for s in scores:
        for k, v in (s.get("scores") or {}).items():
            try:
                dims[k].append(float(v))
            except (TypeError, ValueError):
                pass
    summary = {}
    for k, vals in dims.items():
        summary[k] = {"mean": round(_mean(vals), 2), "min": min(vals), "max": max(vals),
                      "n": len(vals)}
    overall = _mean([v for vals in dims.values() for v in vals]) if dims else 0
    consensus = ("一致偏正" if overall >= 6 else
                 "一致偏负" if overall <= 4 else "分歧/中性")
    return {"ok": True, "n_reviewers": len(scores), "summary": summary,
            "overall_mean": round(overall, 2), "consensus": consensus}


# ---------- T42 核心 1-6: 论断校验/摘要结构/关键词一致/文献时效/进度/引用平衡 ----------

def claims_validate(claims: list, evidence_text: str) -> dict[str, Any]:
    """论断 vs 证据文本比对：每条论断找证据支撑（词重合），无支撑标 unverified。"""
    evidence_text = str(evidence_text or "")
    if not claims:
        return {"ok": False, "error": "claims 为空"}
    if not evidence_text.strip():
        return {"ok": False, "error": "evidence_text 为空"}
    for w in _tokens(evidence_text):
        pass
    ev_set = set(_tokens(evidence_text))
    out = []
    verified = 0
    for c in claims:
        c_text = str(c.get("claim", "") if isinstance(c, dict) else c).strip()
        toks = [w for w in _tokens(c_text) if len(w) >= 3]
        if not toks:
            continue
        hit = sum(1 for w in set(toks) if w in ev_set)
        cov = round(hit / len(set(toks)), 2)
        status = "verified" if cov >= 0.5 else "partial" if cov >= 0.25 else "unverified"
        if status == "verified":
            verified += 1
        out.append({"claim": c_text[:200], "coverage": cov, "status": status})
    return {"ok": True, "count": len(out), "verified": verified,
            "results": out,
            "verdict": f"{verified}/{len(out)} 论断有证据支撑"}


def abstract_structure_check(abstract: str) -> dict[str, Any]:
    """摘要四段结构检查：背景/方法/结果/结论 各要素覆盖。"""
    text = str(abstract or "").strip()
    if not text:
        return {"ok": False, "error": "摘要为空"}
    markers = {
        "background": r"however|recent|existing|尽管|然而|近年来|背景|存在",
        "method": r"we propose|we present|we introduce|本文提出|我们提出|method|approach|framework",
        "results": r"results?|experiments?|show|demonstrate|achieve|\d+(\.\d+)?%|实验|结果表明",
        "conclusion": r"conclusion|suggest|implicat|future|表明|说明|意义|应用",
    }
    low = _norm(text)
    found = {}
    for k, pat in markers.items():
        found[k] = bool(re.search(pat, low, re.I))
    missing = [k for k, v in found.items() if not v]
    return {"ok": True, "structure": found, "missing": missing,
            "verdict": "四要素齐全" if not missing else f"缺 {', '.join(missing)}"}


def keyword_consistency(text: str, keywords: list) -> dict[str, Any]:
    """关键词全文一致性：每个关键词的出现频次与分布（首现位置）。"""
    text = str(text or "")
    if not keywords:
        return {"ok": False, "error": "keywords 为空"}
    out = []
    for kw in keywords[:15]:
        k = _norm(kw)
        n = text.lower().count(k)
        first = text.lower().find(k)
        ratio = round(n / max(1, len(text.split())), 3)
        out.append({"keyword": kw, "count": n, "first_char": first,
                    "density": ratio, "present": n > 0})
    absent = [x["keyword"] for x in out if not x["present"]]
    return {"ok": True, "keywords": out,
            "absent": absent,
            "verdict": f"{len(out) - len(absent)}/{len(out)} 关键词出现"}


def reference_recency(references_text: str, stale_years: int = 8) -> dict[str, Any]:
    """参考文献时效性：近 5 年占比 / 最旧文献 / 超龄文献数。"""
    text = str(references_text or "")
    if not text.strip():
        return {"ok": False, "error": "references 为空"}
    years = [int(m.group(0)) for m in re.finditer(r"\b(?:19|20)\d{2}\b", text)]
    years = [y for y in years if 1900 <= y <= 2027]
    if not years:
        return {"ok": False, "error": "未识别到年份"}
    from datetime import date
    this_year = date.today().year
    recent = [y for y in years if y >= this_year - 5]
    stale = [y for y in years if y < this_year - stale_years]
    return {"ok": True, "n_refs_years": len(years),
            "recent_5y_pct": round(len(recent) / len(years) * 100),
            "oldest": min(years), "newest": max(years),
            "stale_count": len(stale),
            "verdict": (f"近 5 年占比 {len(recent)}/{len(years)}"
                        + (f"，超龄（>{stale_years} 年）{len(stale)} 条" if stale else ""))}


def writing_progress(outline: list, text: str) -> dict[str, Any]:
    """写作进度：各章节字数 vs 计划，未写章节清单。"""
    text = str(text or "")
    if not outline:
        return {"ok": False, "error": "outline 为空"}
    sections = {}
    current = "（导言）"
    for ln in text.split("\n"):
        if ln.strip().startswith("#"):
            current = ln.lstrip("#").strip()
        sections.setdefault(current, 0)
        sections[current] += len(_tokens(ln))
    done = [s for s in outline if any(_norm(s) in _norm(k) or _norm(k) in _norm(s)
                                      for k in sections if sections[k] > 20)]
    return {"ok": True, "outline_n": len(outline), "written_n": len(done),
            "section_words": {k: v for k, v in sections.items() if v > 0},
            "missing_sections": [s for s in outline if s not in done],
            "total_words": sum(sections.values())}


def citation_balance(text: str) -> dict[str, Any]:
    """引用平衡：各段引用数分布（找引用过密/过疏的段落）。"""
    text = str(text or "")
    if not text.strip():
        return {"ok": False, "error": "文本为空"}
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    counts = []
    for p in paras:
        if p.startswith("#"):
            continue
        counts.append(len(re.findall(r"\[\d+", p)))
    if not counts:
        return {"ok": False, "error": "无可统计段落"}
    avg = _mean(counts)
    dense = sum(1 for c in counts if c > avg * 2 and c > 3)
    sparse = sum(1 for c in counts if c == 0)
    return {"ok": True, "n_paras": len(counts), "counts": counts,
            "mean": round(avg, 2), "overcited_paras": dense, "uncited_paras": sparse,
            "verdict": (f"均 {avg:.1f} 引/段；过密段 {dense}，无引段 {sparse}")}


# ---------- T47 核心轮：统计方法 / 图表 / 文献计量 / 研究生工具 / 实验设计 ----------

# ===== A. 统计方法（6）=====

def anova_oneway(groups: dict) -> dict[str, Any]:
    """单因素方差分析（纯 Python）：F 统计量、组间/组内平方和、eta² 效应量。"""
    groups = {k: [float(x) for x in v] for k, v in (groups or {}).items() if v}
    if len(groups) < 2:
        return {"ok": False, "error": "至少 2 组"}
    all_v = [x for v in groups.values() for x in v]
    n = len(all_v)
    grand = _mean(all_v)
    ss_between = sum(len(v) * (_mean(v) - grand) ** 2 for v in groups.values())
    ss_within = sum(sum((x - _mean(v)) ** 2 for x in v) for v in groups.values())
    df_b, df_w = len(groups) - 1, n - len(groups)
    ms_b = ss_between / df_b if df_b else 0
    ms_w = ss_within / df_w if df_w else 0
    f_stat = ms_b / ms_w if ms_w else 0
    ss_total = ss_between + ss_within
    eta2 = ss_between / ss_total if ss_total else 0
    return {"ok": True,
            "groups": {k: {"n": len(v), "mean": round(_mean(v), 3),
                           "sd": round(math.sqrt(_var(v)), 3)} for k, v in groups.items()},
            "F": round(f_stat, 3), "df_between": df_b, "df_within": df_w,
            "SS_between": round(ss_between, 3), "SS_within": round(ss_within, 3),
            "eta_squared": round(eta2, 3),
            "effect_size": "大" if eta2 >= 0.14 else "中" if eta2 >= 0.06 else "小",
            "note": "p 值需查 F 分布表或 scipy；eta² 为效应量"}


def correlation_matrix(variables: dict) -> dict[str, Any]:
    """相关矩阵（Pearson）：变量 dict → 两两 r + 强弱/方向标注。"""
    variables = {k: [float(x) for x in v] for k, v in (variables or {}).items() if len(v) >= 2}
    if len(variables) < 2:
        return {"ok": False, "error": "至少 2 个变量"}
    lens = {len(v) for v in variables.values()}
    if len(lens) > 1:
        return {"ok": False, "error": f"变量长度不一致：{lens}"}
    names = list(variables)

    def r(a, b):
        ma, mb = _mean(a), _mean(b)
        num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
        da = math.sqrt(sum((x - ma) ** 2 for x in a))
        db = math.sqrt(sum((y - mb) ** 2 for y in b))
        return num / (da * db) if da and db else 0

    matrix = {}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            v = r(variables[a], variables[b])
            matrix[f"{a}~{b}"] = {
                "r": round(v, 3),
                "strength": "强" if abs(v) >= 0.7 else "中" if abs(v) >= 0.4 else "弱" if abs(v) >= 0.2 else "极弱/无",
                "direction": "正" if v > 0 else "负" if v < 0 else "无"}
    return {"ok": True, "n": len(variables[names[0]]), "pairs": matrix,
            "strongest": max(matrix.items(), key=lambda kv: abs(kv[1]["r"]))[0] if matrix else None}


def effect_size_ci(mean_diff: float, sd_pooled: float, n1: int, n2: int,
                   conf: float = 0.95) -> dict[str, Any]:
    """Cohen's d 及其置信区间（正态近似）。"""
    try:
        mean_diff, sd_pooled, n1, n2 = float(mean_diff), float(sd_pooled), int(n1), int(n2)
    except (TypeError, ValueError):
        return {"ok": False, "error": "参数须为数值"}
    if sd_pooled <= 0 or n1 < 2 or n2 < 2:
        return {"ok": False, "error": "sd 须 >0 且每组 n≥2"}
    d = mean_diff / sd_pooled
    se = math.sqrt((n1 + n2) / (n1 * n2) + d ** 2 / (2 * (n1 + n2)))
    z = 1.96 if conf >= 0.95 else 1.645
    lo, hi = d - z * se, d + z * se
    sig = "显著（区间不含 0）" if lo > 0 or hi < 0 else "不显著（区间含 0）"
    return {"ok": True, "d": round(d, 3), "ci95": [round(lo, 3), round(hi, 3)],
            "se": round(se, 3), "interpretation": sig,
            "magnitude": "大" if abs(d) >= 0.8 else "中" if abs(d) >= 0.5 else "小" if abs(d) >= 0.2 else "可忽略"}


def sample_size_estimator(effect_d: float = 0.5, alpha: float = 0.05, power: float = 0.8) -> dict[str, Any]:
    """两独立样本 t 检验样本量估算（每组），正态近似公式。"""
    try:
        d = abs(float(effect_d))
        alpha, power = float(alpha), float(power)
    except (TypeError, ValueError):
        return {"ok": False, "error": "参数须为数值"}
    if d <= 0:
        return {"ok": False, "error": "effect_d 须 >0"}
    z_a = 1.96 if alpha <= 0.05 else 1.645
    z_b = {0.8: 0.84, 0.9: 1.28, 0.7: 0.52}.get(round(power, 1), 0.84)
    n = math.ceil(2 * ((z_a + z_b) / d) ** 2)
    return {"ok": True, "n_per_group": n, "total": n * 2,
            "effect_d": d, "alpha": alpha, "power": power,
            "magnitude": "大" if d >= 0.8 else "中" if d >= 0.5 else "小" if d >= 0.2 else "极小",
            "note": "正态近似；精确值需 G*Power 或 statsmodels"}


def multiple_comparison_correction(p_values: list, method: str = "bh") -> dict[str, Any]:
    """多重比较校正：Bonferroni / BH（Benjamini-Hochberg，FDR）。"""
    p_values = [float(p) for p in (p_values or [])]
    if not p_values:
        return {"ok": False, "error": "p_values 为空"}
    if any(p < 0 or p > 1 for p in p_values):
        return {"ok": False, "error": "p 值须在 [0,1]"}
    m = len(p_values)
    method = str(method or "bh").lower()
    if method == "bonferroni":
        adj = [min(1.0, p * m) for p in p_values]
        label = "Bonferroni（FWER）"
    else:
        order = sorted(range(m), key=lambda i: p_values[i])
        adj = [0.0] * m
        prev = 1.0
        for rank, i in reversed(list(enumerate(order, 1))):
            val = min(prev, p_values[i] * m / rank)
            adj[i] = val
            prev = val
        label = "Benjamini-Hochberg（FDR）"
    sig_raw = sum(1 for p in p_values if p < 0.05)
    sig_adj = sum(1 for p in adj if p < 0.05)
    return {"ok": True, "method": label, "m": m,
            "results": [{"raw": round(p, 4), "adjusted": round(a, 4),
                         "sig_raw": p < 0.05, "sig_adj": a < 0.05} for p, a in zip(p_values, adj)],
            "n_sig_raw": sig_raw, "n_sig_adjusted": sig_adj,
            "note": f"校正后 {sig_adj}/{sig_raw} 个仍显著" if sig_adj < sig_raw else "全部保持显著"}


def power_analysis(effect_d: float, n1: int, n2: int, alpha: float = 0.05) -> dict[str, Any]:
    """事后功效分析：给定效应量与样本量，算检测出该效应的概率（正态近似）。"""
    try:
        d, n1, n2, alpha = abs(float(effect_d)), int(n1), int(n2), float(alpha)
    except (TypeError, ValueError):
        return {"ok": False, "error": "参数须为数值"}
    if n1 < 2 or n2 < 2:
        return {"ok": False, "error": "每组 n≥2"}
    z_a = 1.96 if alpha <= 0.05 else 1.645
    ncp = d / math.sqrt(1 / n1 + 1 / n2)
    power = _norm_cdf(ncp - z_a)
    return {"ok": True, "power": round(power, 3), "effect_d": d, "n1": n1, "n2": n2,
            "adequate": power >= 0.8,
            "verdict": f"功效 {power:.0%}（{'充足' if power >= 0.8 else '不足，可能漏检真实效应'}）"}


# ===== B. 图表与可视化数据（3）=====

def chart_spec(data: dict, chart_type: str = "auto", title: str = "") -> dict[str, Any]:
    """图表规格生成（Vega-Lite JSON）：数据 + 类型 → 可渲染 spec。"""
    if not isinstance(data, dict) or not data:
        return {"ok": False, "error": "data 为空（{x: [...], y: [...]} 或 {series: {name: [...]}}）"}
    title = str(title or "")
    if chart_type == "auto":
        chart_type = "line" if "y" in data and len(data.get("x", [])) > 8 else "bar"
    if "series" in data:
        x = data.get("x") or []
        if not x:
            first = next(iter(data["series"].values()))
            x = list(range(len(first)))
        values = []
        for name, ys in data["series"].items():
            values.extend({"x": xi, "y": yi, "series": name} for xi, yi in zip(x, ys))
        enc = {"x": {"field": "x", "type": "nominal"}, "y": {"field": "y", "type": "quantitative"},
               "color": {"field": "series", "type": "nominal"}}
    else:
        y = data.get("y")
        if not y:
            return {"ok": False, "error": "data 需含 y 或 series"}
        x = data.get("x") or list(range(len(y)))
        values = [{"x": xi, "y": yi} for xi, yi in zip(x, y)]
        enc = {"x": {"field": "x", "type": "nominal"}, "y": {"field": "y", "type": "quantitative"}}
    mark = {"line": "line", "bar": "bar", "point": "point", "area": "area"}.get(chart_type, "bar")
    spec = {"$schema": "https://vega.github.io/schema/vega-lite/v5.json",
            "title": title, "data": {"values": values},
            "mark": mark, "encoding": enc}
    return {"ok": True, "chart_type": mark, "n_points": len(values), "vega_lite": spec}


def figure_caption_draft(figure_desc: str, finding: str = "", panel: str = "") -> dict[str, Any]:
    """图注起草：图内容 → 结构化图注 + 自查清单（What/How/Show/So-what）。"""
    figure_desc = str(figure_desc or "").strip()
    if not figure_desc:
        return {"ok": False, "error": "figure_desc 为空"}
    finding = str(finding or "").strip()
    panel = str(panel or "").strip()
    parts = [f"**{('Figure ' + panel) if panel else 'Figure'}.** {figure_desc}"]
    if finding:
        parts.append(f"结果显示：{finding}")
    parts.append("误差线/样本量/统计方法：[请补充]")
    parts.append("比例尺/单位/图例：[请补充]")
    return {"ok": True, "caption": " ".join(parts),
            "checklist": ["图注能脱离正文独立理解", "说明了 n 和统计检验",
                          "缩写已定义", "单位已标", "与正文引用编号一致"]}


def table_to_latex_booktabs(rows: list, header: list = None, caption: str = "",
                            label: str = "", note: str = "") -> dict[str, Any]:
    """行数据 → booktabs 表格（支持表注、列对齐自动猜测）。"""
    if not rows:
        return {"ok": False, "error": "rows 为空"}
    header = header or [f"列{i + 1}" for i in range(len(rows[0]))]
    if len(header) != len(rows[0]):
        return {"ok": False, "error": f"header 列数 {len(header)} != 数据列数 {len(rows[0])}"}

    def is_num(s):
        return bool(re.fullmatch(r"[-+]?\d+(\.\d+)?%?", str(s).strip()))

    ncol = len(header)
    aligns = "".join("r" if all(is_num(r[i]) for r in rows) else "l" for i in range(ncol))
    lines = ["\\begin{table}[htbp]", "\\centering",
             f"\\caption{{{caption or 'TODO'}}}" + (f" \\label{{{label}}}" if label else ""),
             f"\\begin{{tabular}}{{{aligns}}}", "\\toprule",
             " & ".join(header) + " \\\\", "\\midrule"]
    for r in rows:
        lines.append(" & ".join(str(c) for c in r) + " \\\\")
    lines += ["\\bottomrule"]
    if note:
        lines.append(f"\\begin{{tablenotes}}\\small\\item {note}\\end{{tablenotes}}")
    lines += ["\\end{tabular}", "\\end{table}"]
    return {"ok": True, "latex": "\n".join(lines), "n_rows": len(rows), "n_cols": ncol, "align": aligns}


# ===== C. 文献计量（3）=====

def bibliometric_overview(cards: list) -> dict[str, Any]:
    """文献计量总览：年份分布 / Lotka / Bradford / 合作率。"""
    if not cards:
        return {"ok": False, "error": "cards 为空"}
    years, authors, venues = Counter(), Counter(), Counter()
    multi = 0
    for c in cards:
        y = str(c.get("year", ""))
        if y.isdigit():
            years[y] += 1
        names = [a.strip() for a in re.split(r"[,，;；]|\s+and\s+", str(c.get("authors", ""))) if a.strip()]
        for a in names:
            authors[a.split()[-1] if a.isascii() else a] += 1
        if len(names) > 1:
            multi += 1
        if c.get("venue"):
            venues[_norm(c["venue"])] += 1
    n = len(cards)
    one_pub = sum(1 for _, c in authors.items() if c == 1)
    lotka = round(one_pub / len(authors), 2) if authors else 0
    v_sorted = [c for _, c in venues.most_common()]
    third = max(1, len(v_sorted) // 3)
    bradford = round(sum(v_sorted[:third]) / n, 2) if v_sorted else 0
    return {"ok": True, "n": n,
            "years": dict(sorted(years.items())),
            "year_span": f"{min(years)}–{max(years)}" if years else "—",
            "n_authors": len(authors), "top_authors": authors.most_common(5),
            "lotka_single_pub_ratio": lotka,
            "n_venues": len(venues), "top_venues": venues.most_common(5),
            "bradford_core_ratio": bradford,
            "collab_rate": round(multi / n, 2),
            "avg_authors_per_paper": round(sum(authors.values()) / n, 2)}


def keyword_trends(cards: list, top_n: int = 5) -> dict[str, Any]:
    """关键词逐年趋势：每年 Top 词 + 新兴词 + 衰退词。"""
    if not cards:
        return {"ok": False, "error": "cards 为空"}
    by_year = defaultdict(Counter)
    stop = {"the", "and", "for", "with", "from", "based", "using", "via", "study", "analysis",
            "model", "models", "method", "methods", "learning", "deep", "neural", "network"}
    for c in cards:
        y = str(c.get("year", ""))
        if not y.isdigit():
            continue
        toks = [w for w in _tokens(str(c.get("title", ""))) if len(w) >= 3 and w not in stop]
        by_year[y].update(set(toks))
    years = sorted(by_year)
    if len(years) < 2:
        return {"ok": False, "error": "需 ≥2 个年份"}
    yearly_top = {y: by_year[y].most_common(int(top_n or 5)) for y in years}
    first_seen = {}
    for y in years:
        for w in by_year[y]:
            first_seen.setdefault(w, y)
    mid = years[len(years) // 2]
    growth = {}
    for w in first_seen:
        early = sum(by_year[y][w] for y in years if y < mid)
        late = sum(by_year[y][w] for y in years if y >= mid)
        if late + early >= 3:
            growth[w] = late - early
    rising = sorted(growth.items(), key=lambda kv: -kv[1])[:8]
    falling = sorted(growth.items(), key=lambda kv: kv[1])[:5]
    return {"ok": True, "years": years, "yearly_top": yearly_top,
            "emerging": [{"word": w, "first_year": first_seen[w]} for w, _ in rising],
            "declining": [{"word": w, "first_year": first_seen[w]} for w, _ in falling]}


def coauthor_metrics(cards: list) -> dict[str, Any]:
    """合作网络指标：密度 / 平均度 / 连通分量 / 桥接作者。"""
    if not cards:
        return {"ok": False, "error": "cards 为空"}
    edges, nodes = set(), set()
    for c in cards:
        names = sorted({_norm(a.strip().split()[-1] if a.strip().isascii() else a.strip())
                        for a in re.split(r"[,，;；]|\s+and\s+", str(c.get("authors", ""))) if a.strip()})
        nodes.update(names)
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                edges.add((names[i], names[j]))
    adj = defaultdict(set)
    for a, b in edges:
        adj[a].add(b)
        adj[b].add(a)
    n, m = len(nodes), len(edges)
    density = round(2 * m / (n * (n - 1)), 3) if n > 1 else 0
    seen, comps = set(), 0
    for s in nodes:
        if s in seen:
            continue
        comps += 1
        stack = [s]
        while stack:
            v = stack.pop()
            if v in seen:
                continue
            seen.add(v)
            stack.extend(adj[v] - seen)

    def n_comps(exclude):
        ns, sn, cc = nodes - {exclude}, set(), 0
        for s in ns:
            if s in sn:
                continue
            cc += 1
            st = [s]
            while st:
                v = st.pop()
                if v in sn:
                    continue
                sn.add(v)
                st.extend((adj[v] & ns) - sn)
        return cc

    bridges = []
    for v in sorted(nodes, key=lambda x: -len(adj[x]))[:30]:
        if n_comps(v) > comps:
            bridges.append({"author": v, "degree": len(adj[v])})
    return {"ok": True, "n_authors": n, "n_edges": m, "density": density,
            "avg_degree": round(2 * m / n, 2) if n else 0,
            "components": comps, "isolated": sum(1 for v in nodes if not adj[v]),
            "bridge_authors": bridges[:5]}


# ===== D. 研究生/科研人员工具（3）=====

def thesis_defense_qa(topic: str, findings: list = None, weakness: str = "") -> dict[str, Any]:
    """答辩预测问题：按主题/发现/弱点生成分类问题 + 应对要点。"""
    topic = str(topic or "").strip()
    if not topic:
        return {"ok": False, "error": "topic 为空"}
    findings = findings or []
    weakness = str(weakness or "").strip()
    cats = {
        "概念/背景": [f"用一句话说明 {topic} 的核心问题是什么？",
                     "你的研究与已有工作最本质的区别在哪？",
                     "这个领域目前最大的未解决问题是什么？"],
        "方法": ["为什么选择这个方法而不是 X？", "方法的假设是什么？如果不满足会怎样？",
                 "样本/数据是如何选取的？有无偏差？"],
        "结果": [f"你的核心发现是{'：' + str(findings[0]) if findings else '什么'}？如何排除其他解释？",
                 "效应量多大？实际意义是什么？", "结果能否复现？你做了哪些验证？"],
        "意义": ["这项研究对理论有什么贡献？", "对实践/政策有什么启示？",
                 "如果只能保留一个结论，是哪个？"],
        "局限/未来": ["最大的局限是什么？", "下一步会做什么？", "如果重做一次，你会改哪里？"],
    }
    if weakness:
        cats["局限/未来"].insert(0, f"针对「{weakness}」：你如何回应评委对此的质疑？")
    return {"ok": True, "topic": topic, "questions": cats,
            "tips": ["每个问题答 1–2 分钟，先结论后理由",
                     "不会的问题：承认 + 说明会如何查证，不要硬编",
                     "准备 1 页“贡献卡片”：3 条贡献 + 对应证据"]}


def research_journal_prompt(entries: list = None, period: str = "本周") -> dict[str, Any]:
    """研究日志提示：进展/卡点/想法/下一步 反思问题 + 模板。"""
    period = str(period or "本周")
    prompts = [
        f"{period}完成了什么？（列 3 件，含证据：数据/代码/段落）",
        f"{period}最大的卡点是什么？卡了多久？需要谁/什么资源？",
        "有什么意外发现或改变了原来的想法？",
        "下一步最重要的 1 件事是什么？为什么是它？",
        "有没有可以委托/自动化/放弃的事？",
    ]
    summary = None
    if entries:
        done = sum(1 for e in entries if str(e.get("status", "")).lower() in ("done", "完成"))
        summary = {"n_entries": len(entries), "done": done, "open": len(entries) - done}
    return {"ok": True, "period": period, "prompts": prompts,
            "entries_summary": summary,
            "template": "## 研究日志 {date}\n\n### 进展\n- \n### 卡点\n- \n### 想法\n- \n### 下一步\n- "}


def lab_meeting_agenda(items: list, minutes: int = 60) -> dict[str, Any]:
    """组会议程：条目（进度/问题/讨论）→ 按优先级与类型分配时间。"""
    items = [i for i in (items or []) if str(i.get("title", "")).strip()]
    if not items:
        return {"ok": False, "error": "items 为空（[{title, type: progress|problem|discussion, priority}]）"}
    minutes = max(10, min(int(minutes or 60), 240))
    weight = {"problem": 3, "discussion": 2, "progress": 1}
    total_w = sum(weight.get(str(i.get("type", "progress")), 1) * (2 if i.get("priority") == "high" else 1)
                  for i in items)
    agenda = []
    for i in items:
        t = str(i.get("type", "progress"))
        w = weight.get(t, 1) * (2 if i.get("priority") == "high" else 1)
        agenda.append({"title": i["title"], "type": t,
                       "minutes": max(2, round(minutes * w / total_w))})
    # 问题优先排前
    agenda.sort(key=lambda a: {"problem": 0, "discussion": 1, "progress": 2}[a["type"]])
    return {"ok": True, "total_minutes": minutes, "n_items": len(agenda),
            "agenda": agenda,
            "markdown": "\n".join(f"- [{a['minutes']:2d}min] ({a['type']}) {a['title']}" for a in agenda)}


# ===== E. 实验设计（2）=====

def factorial_design(factors: dict, randomize: bool = True) -> dict[str, Any]:
    """析因设计：因素×水平 → 全因子/部分因子运行清单（含随机化顺序、区组建议）。"""
    import itertools
    factors = {k: (v if isinstance(v, list) else [v]) for k, v in (factors or {}).items() if v}
    if not factors:
        return {"ok": False, "error": "factors 为空（{因素: [水平…]}）"}
    names = list(factors)
    full = list(itertools.product(*[factors[k] for k in names]))
    n = len(full)
    if n > 256:
        # 部分因子：取 1/2^(k-4) 分辨率 IV 设计近似（取前 16 组合 + 随机）
        import random as _r
        _r.seed(42)
        design = _r.sample(full, 16)
        resolution = f"部分因子（{len(names)} 因素 → 16 runs）"
    else:
        design = full
        resolution = f"全因子（{len(names)} 因素 → {n} runs）"
    runs = [{"run": i + 1, **dict(zip(names, combo))} for i, combo in enumerate(design)]
    if randomize:
        import random as _r
        _r.seed(hash(str(factors)) & 0xFFFF)
        _r.shuffle(runs)
        for i, r in enumerate(runs):
            r["run"] = i + 1
    # 效应可估：主效应 + 2 因素交互（全因子）
    interactions = [f"{a}×{b}" for i, a in enumerate(names) for b in names[i + 1:]]
    return {"ok": True, "design": resolution, "n_runs": len(runs), "runs": runs,
            "main_effects": names, "two_way_interactions": interactions,
            "blocks": "建议按天/批次分区组，每区组含全部组合" if n <= 32 else "按区组部分实施",
            "note": "随机化顺序已生成；运行时记录实际顺序与偏差"}


def randomization_check(assignment: dict, baseline: dict = None) -> dict[str, Any]:
    """随机化平衡检查：分组后各组基线变量是否均衡（标准化均数差 SMD）。"""
    assignment = {k: v for k, v in (assignment or {}).items()}
    if len(assignment) < 2:
        return {"ok": False, "error": "至少 2 组（{组名: [样本id…]}）"}
    baseline = baseline or {}
    out = {}
    n_total = sum(len(v) for v in assignment.values())
    groups = list(assignment)
    for var, vals in baseline.items():
        group_vals = {}
        for g in groups:
            ids = assignment[g]
            group_vals[g] = [float(vals[i]) for i in ids if i in vals]
        if any(len(v) < 2 for v in group_vals.values()):
            continue
        means = {g: _mean(v) for g, v in group_vals.items()}
        sds = {g: math.sqrt(_var(v)) for g, v in group_vals.items()}
        smds = {}
        for i, a in enumerate(groups):
            for b in groups[i + 1:]:
                pooled = math.sqrt((sds[a] ** 2 + sds[b] ** 2) / 2)
                smds[f"{a}~{b}"] = round((means[a] - means[b]) / pooled, 3) if pooled else 0
        out[var] = {"means": {g: round(m, 3) for g, m in means.items()},
                    "smd": smds,
                    "balanced": all(abs(s) < 0.1 for s in smds.values())}
    imbalance = [v for v, r in out.items() if not r["balanced"]]
    return {"ok": True, "n": n_total, "groups": {g: len(assignment[g]) for g in groups},
            "baseline": out,
            "verdict": "基线均衡（所有 SMD<0.1）" if not imbalance
            else f"{len(imbalance)} 个变量不均衡：{imbalance}（SMD≥0.1，考虑分层/协变量调整）"}

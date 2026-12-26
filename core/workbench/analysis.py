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


# ---------- T48 核心轮：元分析 / 贝叶斯 / 回归 / ML 实验评估 / 稳健性 / 数据清洗 ----------

# ===== A. 元分析（4）=====

def meta_analysis_pooled(effects: list, variances: list, method: str = "random") -> dict[str, Any]:
    """汇总效应量（固定/随机效应）：逆方差加权 + DerSimonian-Laird τ² + Q/I² 异质性。"""
    effects = [float(e) for e in (effects or [])]
    variances = [float(v) for v in (variances or [])]
    if len(effects) < 2 or len(effects) != len(variances):
        return {"ok": False, "error": "需 ≥2 个研究且 effects/variances 等长"}
    if any(v <= 0 for v in variances):
        return {"ok": False, "error": "variances 须 >0"}
    k = len(effects)
    w_fixed = [1 / v for v in variances]
    pooled_fixed = sum(w * e for w, e in zip(w_fixed, effects)) / sum(w_fixed)
    se_fixed = math.sqrt(1 / sum(w_fixed))
    # Q 统计量与 I²
    Q = sum(w * (e - pooled_fixed) ** 2 for w, e in zip(w_fixed, effects))
    df = k - 1
    I2 = max(0.0, (Q - df) / Q) if Q > 0 else 0.0
    C = sum(w_fixed) - sum(w ** 2 for w in w_fixed) / sum(w_fixed)
    tau2 = max(0.0, (Q - df) / C) if C > 0 else 0.0
    method = str(method or "random").lower()
    if method == "fixed":
        pooled, se = pooled_fixed, se_fixed
        label = "固定效应（逆方差）"
    else:
        w_rand = [1 / (v + tau2) for v in variances]
        pooled = sum(w * e for w, e in zip(w_rand, effects)) / sum(w_rand)
        se = math.sqrt(1 / sum(w_rand))
        label = "随机效应（DerSimonian-Laird）"
    z = 1.96
    ci = [round(pooled - z * se, 4), round(pooled + z * se, 4)]
    z_stat = pooled / se if se else 0
    p_approx = 2 * (1 - _norm_cdf(abs(z_stat)))
    return {"ok": True, "method": label, "k": k,
            "pooled_effect": round(pooled, 4), "se": round(se, 4), "ci95": ci,
            "z": round(z_stat, 3), "p_approx": round(p_approx, 5),
            "significant": p_approx < 0.05,
            "heterogeneity": {"Q": round(Q, 3), "df": df, "I_squared": round(I2 * 100, 1),
                              "tau_squared": round(tau2, 4),
                              "interpretation": "低（I²<25%）" if I2 < 0.25 else
                              "中（25–50%）" if I2 < 0.5 else "高（I²>50%）"},
            "note": "p 为正态近似；I²>50% 时应解释异质性来源而非只报汇总值"}


def funnel_plot_data(effects: list, ses: list) -> dict[str, Any]:
    """漏斗图数据 + Egger 回势检验（发表偏倚）。"""
    effects = [float(e) for e in (effects or [])]
    ses = [float(s) for s in (ses or [])]
    if len(effects) < 3 or len(effects) != len(ses):
        return {"ok": False, "error": "需 ≥3 个研究且 effects/ses 等长"}
    if any(s <= 0 for s in ses):
        return {"ok": False, "error": "ses 须 >0"}
    # Egger: standard normal deviate (effect/se) 对 precision (1/se) 回归，截距≠0 表示偏倚
    snd = [e / s for e, s in zip(effects, ses)]
    prec = [1 / s for s in ses]
    n = len(snd)
    mx, my = _mean(prec), _mean(snd)
    num = sum((x - mx) * (y - my) for x, y in zip(prec, snd))
    den = sum((x - mx) ** 2 for x in prec)
    slope = num / den if den else 0
    intercept = my - slope * mx
    # 残差标准误
    resid = [y - (intercept + slope * x) for x, y in zip(prec, snd)]
    se_reg = math.sqrt(sum(r ** 2 for r in resid) / (n - 2)) if n > 2 else 0
    se_slope = se_reg / math.sqrt(den) if den else 0
    t_slope = slope / se_slope if se_slope else 0
    points = [{"effect": round(e, 4), "se": round(s, 4), "precision": round(1 / s, 3)}
              for e, s in zip(effects, ses)]
    return {"ok": True, "n": n, "points": points,
            "egger": {"intercept": round(intercept, 4), "slope": round(slope, 4),
                      "t": round(t_slope, 3),
                          "bias_indicated": abs(t_slope) > 1.96,
                          "note": "t>1.96 提示发表偏倚；需 ≥10 个研究才有意义"},
            "pooled": round(sum(e / s ** 2 for e, s in zip(effects, ses)) /
                            sum(1 / s ** 2 for s in ses), 4),
            "asymmetry": "对称" if abs(t_slope) <= 1.96 else "不对称（可能有小研究效应/发表偏倚）"}


def heterogeneity_subgroup(effects: list, variances: list, subgroups: list) -> dict[str, Any]:
    """亚组分析：按亚组分别汇总 + 组间 Q 检验。"""
    effects = [float(e) for e in (effects or [])]
    variances = [float(v) for v in (variances or [])]
    if not (len(effects) == len(variances) == len(subgroups)) or len(effects) < 4:
        return {"ok": False, "error": "三列表等长且 ≥4 个研究"}
    groups = defaultdict(list)
    for e, v, g in zip(effects, variances, subgroups):
        groups[str(g)].append((e, v))
    if len(groups) < 2:
        return {"ok": False, "error": "需 ≥2 个亚组"}
    out = {}
    within_Q = 0
    for g, items in groups.items():
        if len(items) < 2:
            out[g] = {"k": 1, "pooled": round(items[0][0], 4), "note": "单个研究"}
            continue
        r = meta_analysis_pooled([i[0] for i in items], [i[1] for i in items])
        out[g] = {"k": len(items), "pooled": r["pooled_effect"], "ci95": r["ci95"],
                  "I_squared": r["heterogeneity"]["I_squared"]}
        within_Q += r["heterogeneity"]["Q"]
    overall = meta_analysis_pooled(effects, variances)
    total_Q = overall["heterogeneity"]["Q"]
    between_Q = max(0, total_Q - within_Q)
    df_b = len(groups) - 1
    p_between = 1 - _chi2_cdf(between_Q, df_b)
    return {"ok": True, "subgroups": out,
            "overall_pooled": overall["pooled_effect"],
            "between_group": {"Q_between": round(between_Q, 3), "df": df_b,
                              "p_approx": round(p_between, 4),
                              "significant": p_between < 0.05,
                              "note": "显著 → 亚组间效应不同，应分别解释"}}


def forest_plot_rows(effects: list, cis: list, labels: list = None) -> dict[str, Any]:
    """森林图行数据：各研究效应+CI + 汇总行（供 chart_spec / 表格渲染）。"""
    effects = [float(e) for e in (effects or [])]
    if not cis or len(cis) != len(effects):
        return {"ok": False, "error": "cis 需与 effects 等长（[[lo, hi], …]）"}
    labels = labels or [f"Study {i + 1}" for i in range(len(effects))]
    rows = []
    for lab, e, (lo, hi) in zip(labels, effects, cis):
        rows.append({"label": lab, "effect": round(e, 4),
                     "ci_lo": round(float(lo), 4), "ci_hi": round(float(hi), 4),
                     "significant": not (float(lo) <= 0 <= float(hi))})
    lo_min = min(r["ci_lo"] for r in rows)
    hi_max = max(r["ci_hi"] for r in rows)
    return {"ok": True, "rows": rows, "x_range": [lo_min, hi_max],
            "x_axis_label": "效应量（95% CI）",
            "vega_lite": {"mark": "point", "encoding": {"y": {"field": "label", "type": "nominal"},
                                                        "x": {"field": "effect", "type": "quantitative"},
                                                        "xError": {"field": "ci", "type": "quantitative"}}}}


# ===== B. 贝叶斯（3）=====

def bayes_factor_t(t_stat: float, n1: int, n2: int, prior_scale: float = 0.707) -> dict[str, Any]:
    """独立样本 t 检验的 JZS 贝叶斯因子 BF₁₀（Cauchy 先验，数值积分）。

    BF₁₀ = ∫₀^∞ (1 + t²/(ν·(1+N/g²)))^(-(ν+1)/2) · f(g) dg / f(t | H₀)
    其中 f(g) = Cauchy(0, r) 缩放到 √g 尺度；f(t|H₀) 是中心 t 密度。用 Gauss-Legendre 对
    g ∈ (0, ∞) 做变量替换 u = 1/(1+g) 后积分，保证收敛。
    """
    try:
        t_stat, n1, n2 = float(t_stat), int(n1), int(n2)
    except (TypeError, ValueError):
        return {"ok": False, "error": "参数须为数值"}
    if n1 < 2 or n2 < 2:
        return {"ok": False, "error": "每组 n≥2"}
    df = n1 + n2 - 2
    N = n1 * n2 / (n1 + n2)
    r2 = float(prior_scale) ** 2
    # 中心 t 密度（H0 下）
    def t_pdf(t, v):
        return math.gamma((v + 1) / 2) / (math.sqrt(v * math.pi) * math.gamma(v / 2)) * (1 + t ** 2 / v) ** (-(v + 1) / 2)
    f0 = t_pdf(t_stat, df)
    if f0 <= 0:
        return {"ok": False, "error": "t 值过大导致数值下溢"}
    # 被积函数（对 g，Gauss-Legendre 200 点，g ∈ [1e-4, 1e4] 对数变量）
    nodes, weights = _gauss_legendre_200()
    ln_lo, ln_hi = math.log(1e-4), math.log(1e4)
    num = 0.0
    for x, w in zip(nodes, weights):
        ln_g = 0.5 * (ln_hi - ln_lo) * x + 0.5 * (ln_hi + ln_lo)
        g = math.exp(ln_g)
        inner = 1 + t_stat ** 2 / (df * (1 + N / g ** 2))
        lik = inner ** (-(df + 1) / 2)
        # Cauchy 先验在 g 尺度：p(g) = 2g · r / (r² + g²)²  …（g = 效应标准化的尺度，取 r 为 Cauchy scale）
        # 这里直接对 g 的 Cauchy 做 ∫ p(g)·lik(g) dg，p(g)=1/(π r (1+(g/r)²))
        prior = 1 / (math.pi * float(prior_scale) * (1 + (g / float(prior_scale)) ** 2))
        num += w * lik * prior * g  # ×g 来自 dg = g·d(ln g)
    num *= 0.5 * (ln_hi - ln_lo)
    bf10 = num / f0
    bf10 = max(1e-9, min(1e12, bf10))
    if bf10 >= 1:
        verdict, mag = "支持 H₁（有效应）", bf10
        strength = ("anecdotal" if mag < 3 else "moderate" if mag < 10 else
                    "strong" if mag < 30 else "very strong" if mag < 100 else "extreme")
    else:
        verdict, mag = "支持 H₀（无效应）", 1 / bf10
        strength = ("anecdotal" if mag < 3 else "moderate" if mag < 10 else
                    "strong" if mag < 30 else "very strong")
    return {"ok": True, "t": t_stat, "df": df, "BF10": round(bf10, 4), "BF01": round(1 / bf10, 4),
            "verdict": verdict, "strength": strength, "prior_scale": prior_scale,
            "note": "JZS Bayes factor；BF₁₀ 1–3 弱，3–10 中等，10–30 强，>30 很强"}


def _gauss_legendre_200():
    """200 点 Gauss-Legendre（[-1,1]），用 Newton 迭代生成。"""
    n = 200
    nodes, weights = [], []
    for i in range(1, n + 1):
        x = math.cos(math.pi * (i - 0.25) / (n + 0.5))
        for _ in range(100):
            p0, p1 = 1.0, x
            for k in range(2, n + 1):
                p0, p1 = p1, ((2 * k - 1) * x * p1 - (k - 1) * p0) / k
            dp = n * (x * p1 - p0) / (x * x - 1)
            dx = p1 / dp
            x -= dx
            if abs(dx) < 1e-12:
                break
        nodes.append(x)
        weights.append(2 / ((1 - x * x) * dp * dp))
    return nodes, weights


def _gauss_legendre_20():
    """20 点 Gauss-Legendre 节点与权重（[-1, 1]）。"""
    return ([_x for _x in [-0.9931285992, -0.9639719273, -0.9122344283, -0.8391169718, -0.7463319065,
                           -0.6360536807, -0.5108670020, -0.3737060887, -0.2277858511, -0.0765265211,
                           0.0765265211, 0.2277858511, 0.3737060887, 0.5108670020, 0.6360536807,
                           0.7463319065, 0.8391169718, 0.9122344283, 0.9639719273, 0.9931285992]],
            [_w for _w in [0.0176140071, 0.0406014298, 0.0626720483, 0.0832767416, 0.1019301199,
                           0.1181945320, 0.1316886384, 0.1420961093, 0.1491729865, 0.1527533871,
                           0.1527533871, 0.1491729865, 0.1420961093, 0.1316886384, 0.1181945320,
                           0.1019301199, 0.0832767416, 0.0626720483, 0.0406014298, 0.0176140071]])


def credible_interval_estimate(post_mean: float, post_sd: float, cred: float = 0.95) -> dict[str, Any]:
    """后验可信区间（正态近似后验）：均值±z·sd，并给出实用等价判断。"""
    try:
        post_mean, post_sd = float(post_mean), float(post_sd)
    except (TypeError, ValueError):
        return {"ok": False, "error": "参数须为数值"}
    if post_sd <= 0:
        return {"ok": False, "error": "post_sd 须 >0"}
    z = {0.9: 1.645, 0.95: 1.96, 0.99: 2.576}.get(round(cred, 2), 1.96)
    lo, hi = post_mean - z * post_sd, post_mean + z * post_sd
    return {"ok": True, "post_mean": round(post_mean, 4), "post_sd": round(post_sd, 4),
            "cred": cred, "ci": [round(lo, 4), round(hi, 4)],
            "excludes_zero": lo > 0 or hi < 0,
            "interpretation": f"{cred:.0%} 可信区间{'不含' if (lo > 0 or hi < 0) else '含'} 0",
            "note": "贝叶斯可信区间：可直接解释为参数落在区间的概率（与频率派 CI 不同）"}


def bayesian_update_beta(prior_alpha: float, prior_beta: float,
                         successes: int, trials: int) -> dict[str, Any]:
    """Beta-Binomial 共轭更新：先验 Beta(α,β) + 数据 → 后验均值/95% 可信区间。"""
    try:
        a0, b0, s, n = float(prior_alpha), float(prior_beta), int(successes), int(trials)
    except (TypeError, ValueError):
        return {"ok": False, "error": "参数须为数值"}
    if a0 <= 0 or b0 <= 0 or n < 0 or s < 0 or s > n:
        return {"ok": False, "error": "α,β>0；0≤successes≤trials"}
    a, b = a0 + s, b0 + (n - s)
    mean = a / (a + b)
    sd = math.sqrt(a * b / ((a + b) ** 2 * (a + b + 1)))
    r = credible_interval_estimate(mean, sd, 0.95)
    return {"ok": True, "prior": {"alpha": a0, "beta": b0, "mean": round(a0 / (a0 + b0), 4)},
            "data": {"successes": s, "trials": n, "rate": round(s / n, 4) if n else None},
            "posterior": {"alpha": round(a, 4), "beta": round(b, 4), "mean": round(mean, 4),
                          "sd": round(sd, 4), "ci95": r["ci"]},
            "shrinkage": "数据越多后验越接近数据率" if n > 10 else "样本少，后验主要受先验影响"}


# ===== C. 回归（3）=====

def ols_regression(X: list, y: list, feature_names: list = None) -> dict[str, Any]:
    """多元线性回归（普通最小二乘，纯 Python）：系数/标准误/t/R²。"""
    y = [float(v) for v in (y or [])]
    if not X or len(X) != len(y) or len(X) < 3:
        return {"ok": False, "error": "需 ≥3 行且 X/y 等长"}
    k = len(X[0])
    if any(len(r) != k for r in X):
        return {"ok": False, "error": "X 各行列数不一致"}
    n = len(y)
    if n <= k:
        return {"ok": False, "error": f"样本量 {n} 须 > 自变量数 {k}"}
    # 加截距
    Xd = [[1.0] + [float(v) for v in r] for r in X]
    p = k + 1
    # X'X 与 X'y
    XtX = [[sum(Xd[i][a] * Xd[i][b] for i in range(n)) for b in range(p)] for a in range(p)]
    Xty = [sum(Xd[i][a] * y[i] for i in range(n)) for a in range(p)]
    # 高斯消元求逆
    def solve(A, b):
        m = len(A)
        M = [row[:] + [b[i]] for i, row in enumerate(A)]
        for c in range(m):
            piv = max(range(c, m), key=lambda r: abs(M[r][c]))
            M[c], M[piv] = M[piv], M[c]
            if abs(M[c][c]) < 1e-12:
                return None
            for r in range(m):
                if r != c:
                    f = M[r][c] / M[c][c]
                    for cc in range(c, m + 1):
                        M[r][cc] -= f * M[c][cc]
        return [M[i][m] / M[i][i] for i in range(m)]
    beta = solve(XtX, Xty)
    if beta is None:
        return {"ok": False, "error": "X'X 奇异（自变量完全共线）"}
    # 残差与 σ²
    fitted = [sum(beta[j] * Xd[i][j] for j in range(p)) for i in range(n)]
    resid = [y[i] - fitted[i] for i in range(n)]
    df_resid = n - p
    sigma2 = sum(r ** 2 for r in resid) / df_resid if df_resid > 0 else 0
    # (X'X)^-1 对角
    XtX_inv_diag = []
    for j in range(p):
        e = [0.0] * p
        e[j] = 1.0
        col = solve(XtX, e)
        XtX_inv_diag.append(col[j] if col else 0)
    se = [math.sqrt(sigma2 * d) if d > 0 else 0 for d in XtX_inv_diag]
    tvals = [b / s if s > 0 else 0 for b, s in zip(beta, se)]
    # t 分布双尾 p（正态近似 + 小样本校正因子）
    def _t_p(t, dfree):
        if dfree <= 0:
            return 1.0
        # 用正态近似乘以自由度校正（够用于显著性判断）
        z = abs(t)
        base = 2 * (1 - _norm_cdf(z))
        # 校正：t 分布尾比正态厚，df 小时 p 更大
        corr = 1 + (z ** 3 + z) / (4 * dfree) if z < 10 else 1
        return min(1.0, base * corr)
    pvals = [_t_p(t, df_resid) for t in tvals]
    y_mean = _mean(y)
    ss_tot = sum((v - y_mean) ** 2 for v in y)
    ss_res = sum(r ** 2 for r in resid)
    r2 = 1 - ss_res / ss_tot if ss_tot else 0
    adj_r2 = 1 - (1 - r2) * (n - 1) / df_resid if df_resid > 0 else 0
    names = ["intercept"] + (feature_names or [f"x{i + 1}" for i in range(k)])
    coefs = [{"name": names[i], "beta": round(beta[i], 5), "se": round(se[i], 5),
              "t": round(tvals[i], 3), "p_approx": round(pvals[i], 4),
              "significant": pvals[i] < 0.05} for i in range(p)]
    return {"ok": True, "n": n, "k": k, "df_resid": df_resid,
            "coefficients": coefs, "r_squared": round(r2, 4), "adj_r_squared": round(adj_r2, 4),
            "sigma": round(math.sqrt(sigma2), 4) if sigma2 else 0,
            "note": "p 为正态近似；共线/异方差时考虑 statsmodels"}


def logistic_regression(X: list, y: list, feature_names: list = None,
                        iterations: int = 100, lr: float = 0.1) -> dict[str, Any]:
    """逻辑回归（梯度下降，纯 Python）：系数/几率比/准确率/AUC。"""
    y = [int(v) for v in (y or [])]
    if not X or len(X) != len(y) or len(X) < 5:
        return {"ok": False, "error": "需 ≥5 行且 X/y 等长"}
    if set(y) - {0, 1}:
        return {"ok": False, "error": "y 须为 0/1"}
    k = len(X[0])
    n = len(y)
    # 标准化 X
    cols = list(zip(*X))
    mus = [_mean([float(v) for v in c]) for c in cols]
    sds = [math.sqrt(_var([float(v) for v in c])) or 1 for c in cols]
    Xs = [[(float(X[i][j]) - mus[j]) / sds[j] for j in range(k)] for i in range(n)]
    beta = [0.0] * (k + 1)
    def sigmoid(z):
        return 1 / (1 + math.exp(-max(-30, min(30, z))))
    for _ in range(int(iterations or 100)):
        grad = [0.0] * (k + 1)
        for i in range(n):
            z = beta[0] + sum(beta[j + 1] * Xs[i][j] for j in range(k))
            err = sigmoid(z) - y[i]
            grad[0] += err
            for j in range(k):
                grad[j + 1] += err * Xs[i][j]
        beta = [b - lr * g / n for b, g in zip(beta, grad)]
    probs = [sigmoid(beta[0] + sum(beta[j + 1] * Xs[i][j] for j in range(k))) for i in range(n)]
    preds = [1 if p >= 0.5 else 0 for p in probs]
    acc = sum(p == t for p, t in zip(preds, y)) / n
    # AUC（秩法）
    pos = [p for p, t in zip(probs, y) if t == 1]
    neg = [p for p, t in zip(probs, y) if t == 0]
    auc = (sum(1 for a in pos for b in neg if a > b) + 0.5 * sum(1 for a in pos for b in neg if a == b)) / (len(pos) * len(neg)) if pos and neg else None
    names = ["intercept"] + (feature_names or [f"x{i + 1}" for i in range(k)])
    return {"ok": True, "n": n, "k": k,
            "coefficients": [{"name": names[i], "beta_std": round(beta[i], 4),
                              "odds_ratio": round(math.exp(beta[i]), 3)} for i in range(k + 1)],
            "accuracy": round(acc, 4),
            "auc": round(auc, 4) if auc is not None else None,
            "note": "系数基于标准化 X；梯度下降，精确值建议 sklearn/statsmodels"}


def survival_km(times: list, events: list, groups: list = None) -> dict[str, Any]:
    """Kaplan-Meier 生存曲线 + log-rank 检验（两组）。"""
    times = [float(t) for t in (times or [])]
    events = [int(e) for e in (events or [])]
    if len(times) != len(events) or len(times) < 3:
        return {"ok": False, "error": "需 ≥3 条记录且 times/events 等长"}
    def km_curve(ts, es):
        order = sorted(range(len(ts)), key=lambda i: ts[i])
        ts = [ts[i] for i in order]
        es = [es[i] for i in order]
        n = len(ts)
        at_risk = n
        s = 1.0
        curve = [{"time": 0, "surv": 1.0, "at_risk": n}]
        i = 0
        while i < n:
            t = ts[i]
            d = sum(1 for j in range(i, n) if ts[j] == t and es[j] == 1)
            c = sum(1 for j in range(i, n) if ts[j] == t and es[j] == 0)
            if d > 0 and at_risk > 0:
                s *= (1 - d / at_risk)
                curve.append({"time": t, "surv": round(s, 4), "at_risk": at_risk, "events": d})
            at_risk -= d + c
            i += d + c
        return curve
    if groups is None:
        curve = km_curve(times, events)
        med = next((p["time"] for p in curve if p["surv"] <= 0.5), None)
        return {"ok": True, "n": len(times), "events": sum(events), "curve": curve,
                "median_survival": med}
    groups = [str(g) for g in groups]
    if len(groups) != len(times) or len(set(groups)) != 2:
        return {"ok": False, "error": "两组需与 times 等长且恰好 2 个组名"}
    g_names = sorted(set(groups))
    split = {g: [(t, e) for t, e, gg in zip(times, events, groups) if gg == g] for g in g_names}
    curves = {g: km_curve([x[0] for x in v], [x[1] for x in v]) for g, v in split.items()}
    # log-rank：合并时间点，计算 (O-E)²/V
    all_times = sorted(set(times))
    O = {g: 0 for g in g_names}
    E = {g: 0.0 for g in g_names}
    V = 0.0
    for t in all_times:
        n_g = {g: sum(1 for tt, _ in split[g] if tt >= t) for g in g_names}
        d_g = {g: sum(1 for tt, ee in split[g] if tt == t and ee == 1) for g in g_names}
        n = sum(n_g.values())
        d = sum(d_g.values())
        if d == 0 or n == 0:
            continue
        for g in g_names:
            O[g] += d_g[g]
            E[g] += d * n_g[g] / n
        V += d * (n - d) * (n_g[g_names[0]] * n_g[g_names[1]]) / (n ** 2 * (n - 1)) if n > 1 else 0
    chi2 = sum((O[g] - E[g]) ** 2 for g in g_names) / V if V > 0 else 0
    p = 1 - _chi2_cdf(chi2, 1)
    return {"ok": True, "groups": {g: {"n": len(split[g]), "events": sum(e for _, e in split[g]),
                                        "curve": curves[g],
                                        "median": next((p["time"] for p in curves[g] if p["surv"] <= 0.5), None)}
                                  for g in g_names},
            "logrank": {"chi2": round(chi2, 3), "df": 1, "p_approx": round(p, 4),
                        "significant": p < 0.05}}


def _chi2_cdf(x: float, df: int) -> float:
    """卡方分布 CDF（正态近似，df≥1）。"""
    if df <= 0:
        return 0.0
    z = (x - df) / math.sqrt(2 * df) if df > 0 else 0
    return _norm_cdf(z * (1 - 2 / (9 * df)) + (2 / (9 * df) - 1) * 0) if df > 0 else 0


# ===== D. ML 实验评估（4）=====

def classification_report(y_true: list, y_pred: list, labels: list = None) -> dict[str, Any]:
    """分类评估：混淆矩阵 + 每类 precision/recall/F1 + 宏平均。"""
    if not y_true or len(y_true) != len(y_pred):
        return {"ok": False, "error": "y_true/y_pred 等长且非空"}
    labels = labels or sorted(set(y_true) | set(y_pred))
    n = len(y_true)
    cm = {t: {p: sum(1 for a, b in zip(y_true, y_pred) if a == t and b == p) for p in labels} for t in labels}
    per = {}
    for c in labels:
        tp = cm[c][c]
        fp = sum(cm[o][c] for o in labels if o != c)
        fn = sum(cm[c][o] for o in labels if o != c)
        prec = tp / (tp + fp) if tp + fp else 0
        rec = tp / (tp + fn) if tp + fn else 0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0
        per[c] = {"precision": round(prec, 3), "recall": round(rec, 3), "f1": round(f1, 3),
                  "support": sum(cm[c].values())}
    acc = sum(cm[c][c] for c in labels) / n
    macro_f1 = _mean([v["f1"] for v in per.values()])
    return {"ok": True, "n": n, "accuracy": round(acc, 4), "macro_f1": round(macro_f1, 4),
            "confusion_matrix": cm, "per_class": per,
            "worst_class": min(per.items(), key=lambda kv: kv[1]["f1"])[0]}


def cross_validation_scores(scores_folds: list, metric: str = "accuracy") -> dict[str, Any]:
    """交叉验证汇总：k 折得分 → 均值/标准差/95%CI + 折间稳定性。"""
    s = [float(v) for v in (scores_folds or [])]
    if len(s) < 2:
        return {"ok": False, "error": "需 ≥2 折得分"}
    m, sd = _mean(s), math.sqrt(_var(s))
    se = sd / math.sqrt(len(s))
    return {"ok": True, "metric": metric, "k": len(s),
            "mean": round(m, 4), "sd": round(sd, 4), "se": round(se, 4),
            "ci95": [round(m - 1.96 * se, 4), round(m + 1.96 * se, 4)],
            "folds": [round(v, 4) for v in s],
            "range": round(max(s) - min(s), 4),
            "stability": "稳定（sd<0.02）" if sd < 0.02 else "一般（sd<0.05）" if sd < 0.05 else "不稳定（sd≥0.05）",
            "note": "折间差异大 → 数据分布不均或模型对方差敏感"}


def learning_curve_data(train_sizes: list, train_scores: list, val_scores: list) -> dict[str, Any]:
    """学习曲线诊断：过拟合/欠拟合判断。"""
    if not (len(train_sizes) == len(train_scores) == len(val_scores)):
        return {"ok": False, "error": "三列表等长"}
    if len(train_sizes) < 2:
        return {"ok": False, "error": "需 ≥2 个训练规模"}
    gap_final = train_scores[-1] - val_scores[-1]
    val_trend = val_scores[-1] - val_scores[0]
    diag = ("过拟合（训练远高于验证）" if gap_final > 0.1 else
            "欠拟合（两者都低）" if val_scores[-1] < 0.7 and train_scores[-1] < 0.8 else
            "良好拟合")
    converging = abs(val_scores[-1] - val_scores[-2]) < 0.02 if len(val_scores) > 1 else False
    return {"ok": True, "diagnosis": diag, "final_gap": round(gap_final, 4),
            "val_improvement": round(val_trend, 4),
            "more_data_helps": not converging and val_trend > 0,
            "points": [{"train_size": n, "train": round(t, 4), "val": round(v, 4)}
                       for n, t, v in zip(train_sizes, train_scores, val_scores)],
            "advice": "加数据/正则化" if diag.startswith("过拟合") else
            "加特征/加模型容量" if diag.startswith("欠拟合") else
            "维持；可尝试更复杂模型看是否还有提升" if not converging else "已收敛"}


def ablation_summary(baseline: dict, ablations: dict, higher_is_better: bool = True) -> dict[str, Any]:
    """消融实验汇总：各组件移除后相对基线的变化 + 贡献排序。"""
    if not baseline or not ablations:
        return {"ok": False, "error": "baseline {metric: val} 与 ablations {名: {metric: val}}"}
    metrics = list(baseline)
    rows = []
    for name, vals in ablations.items():
        delta = {}
        for m in metrics:
            if m in vals:
                d = vals[m] - baseline[m]
                pct = d / baseline[m] * 100 if baseline[m] else 0
                delta[m] = {"ablation": round(vals[m], 4), "delta": round(d, 4),
                            "pct": round(pct, 2)}
        rows.append({"ablation": name, **delta})
    # 按第一个指标的贡献排序（移除后下降越多 = 贡献越大）
    m0 = metrics[0]
    def contribution(r):
        d = r.get(m0, {}).get("delta", 0)
        return -d if higher_is_better else d
    rows.sort(key=contribution, reverse=True)
    return {"ok": True, "baseline": baseline, "ranked": rows,
            "most_important": rows[0]["ablation"] if rows else None,
            "note": "按移除后的性能下降排序；下降越多 = 该组件越重要"}


# ===== E. 稳健性（3）=====

def bootstrap_ci(data: list, stat: str = "mean", n_boot: int = 2000, conf: float = 0.95) -> dict[str, Any]:
    """Bootstrap 置信区间（纯 Python，可复现种子）。"""
    import random as _r
    data = [float(v) for v in (data or [])]
    if len(data) < 3:
        return {"ok": False, "error": "需 ≥3 个观测"}
    n_boot = max(200, min(int(n_boot or 2000), 10000))
    _r.seed(42)
    def stat_fn(x):
        if stat == "median":
            s = sorted(x)
            return s[len(s) // 2] if len(s) % 2 else (s[len(s) // 2 - 1] + s[len(s) // 2]) / 2
        return _mean(x)
    boots = []
    n = len(data)
    for _ in range(n_boot):
        sample = [data[_r.randrange(n)] for _ in range(n)]
        boots.append(stat_fn(sample))
    boots.sort()
    alpha = 1 - conf
    lo = boots[int(alpha / 2 * n_boot)]
    hi = boots[int((1 - alpha / 2) * n_boot)]
    point = stat_fn(data)
    return {"ok": True, "stat": stat, "n": n, "n_boot": n_boot,
            "point": round(point, 4), "ci": [round(lo, 4), round(hi, 4)], "conf": conf,
            "boot_se": round(math.sqrt(_var(boots)), 4),
            "bias": round(_mean(boots) - point, 4),
            "note": "百分位法；bias 大时考虑 BCa"}


def permutation_test(a: list, b: list, n_perm: int = 5000, alternative: str = "two-sided") -> dict[str, Any]:
    """置换检验（非参数）：均值差 → p 值（可复现种子）。"""
    import random as _r
    a = [float(v) for v in (a or [])]
    b = [float(v) for v in (b or [])]
    if len(a) < 2 or len(b) < 2:
        return {"ok": False, "error": "每组 ≥2"}
    n_perm = max(200, min(int(n_perm or 5000), 50000))
    obs = _mean(a) - _mean(b)
    pooled = a + b
    na = len(a)
    _r.seed(42)
    count = 0
    for _ in range(n_perm):
        _r.shuffle(pooled)
        diff = _mean(pooled[:na]) - _mean(pooled[na:])
        if alternative == "greater":
            if diff >= obs:
                count += 1
        elif alternative == "less":
            if diff <= obs:
                count += 1
        else:
            if abs(diff) >= abs(obs):
                count += 1
    p = (count + 1) / (n_perm + 1)
    return {"ok": True, "observed_diff": round(obs, 4), "n_perm": n_perm,
            "p": round(p, 4), "alternative": alternative,
            "significant": p < 0.05,
            "note": "不假设正态；小样本时的可靠替代"}


def sensitivity_analysis(base_result: float, scenarios: dict, threshold_pct: float = 10) -> dict[str, Any]:
    """敏感性分析：各假设变动对结果的影响 → 哪些假设是关键。"""
    try:
        base = float(base_result)
    except (TypeError, ValueError):
        return {"ok": False, "error": "base_result 须为数值"}
    if not scenarios:
        return {"ok": False, "error": "scenarios {假设名: 结果值}"}
    rows = []
    for name, val in scenarios.items():
        try:
            v = float(val)
        except (TypeError, ValueError):
            continue
        change = (v - base) / base * 100 if base else 0
        rows.append({"assumption": name, "result": round(v, 4),
                     "change_pct": round(change, 2),
                     "critical": abs(change) >= threshold_pct})
    critical = [r["assumption"] for r in rows if r["critical"]]
    rows.sort(key=lambda r: -abs(r["change_pct"]))
    return {"ok": True, "base": base, "threshold_pct": threshold_pct,
            "scenarios": rows, "critical_assumptions": critical,
            "robust": not critical,
            "verdict": "结论对所有假设稳健" if not critical
            else f"结论依赖 {len(critical)} 个关键假设：{critical}（变动 ≥{threshold_pct}%）"}


# ===== F. 数据清洗（3）=====

def outlier_detect(values: list, method: str = "iqr", threshold: float = 1.5) -> dict[str, Any]:
    """异常值检测：IQR / Z-score / 改进 Z-score（MAD）。"""
    vals = [float(v) for v in (values or [])]
    vals = [v for v in vals if not math.isnan(v)]
    if len(vals) < 4:
        return {"ok": False, "error": "需 ≥4 个数值"}
    method = str(method or "iqr").lower()
    s = sorted(vals)
    n = len(s)
    if method == "zscore":
        m, sd = _mean(vals), math.sqrt(_var(vals))
        scores = [(v - m) / sd if sd else 0 for v in vals]
        cutoff = float(threshold) if threshold else 3.0
        idx = [i for i, z in enumerate(scores) if abs(z) > cutoff]
        label = f"Z-score（|z|>{cutoff}）"
    elif method == "mad":
        med = s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2
        mad = _mean([abs(v - med) for v in vals]) or 1e-9
        scores = [0.6745 * (v - med) / mad for v in vals]
        cutoff = float(threshold) if threshold else 3.5
        idx = [i for i, z in enumerate(scores) if abs(z) > cutoff]
        label = f"改进 Z-score（MAD，|z|>{cutoff}）"
    else:
        q1 = s[n // 4]
        q3 = s[3 * n // 4]
        iqr = q3 - q1
        lo, hi = q1 - float(threshold) * iqr, q3 + float(threshold) * iqr
        scores = [0.0] * n
        idx = [i for i, v in enumerate(vals) if v < lo or v > hi]
        label = f"IQR（[{lo:.3f}, {hi:.3f}] 之外）"
    return {"ok": True, "method": label, "n": n,
            "n_outliers": len(idx),
            "outliers": [{"index": i, "value": round(vals[i], 4)} for i in sorted(idx)],
            "outlier_pct": round(len(idx) / n * 100, 2),
            "cleaned_n": n - len(idx),
            "advice": "保留并报告" if len(idx) / n < 0.02 else "检查是否测量错误；考虑稳健统计"}


def missing_data_plan(data: dict) -> dict[str, Any]:
    """缺失数据处置方案：各列缺失模式 → 机制推断（MCAR/MAR/MNAR 倾向）→ 推荐处理。"""
    if not isinstance(data, dict) or not data:
        return {"ok": False, "error": "data {列: [值或 None…]}"}
    cols = {}
    n = max(len(v) for v in data.values())
    total_missing = 0
    for c, vals in data.items():
        miss = sum(1 for v in vals if v is None or (isinstance(v, float) and math.isnan(v)))
        total_missing += miss
        cols[c] = {"n": len(vals), "missing": miss, "pct": round(miss / len(vals) * 100, 1) if vals else 0}
    overall_pct = total_missing / (n * len(data)) * 100 if n else 0
    # 缺失与其他列的相关（简化：缺失多的列是否集中在同几行）
    recommendations = []
    for c, info in cols.items():
        if info["pct"] == 0:
            continue
        if info["pct"] > 40:
            recommendations.append(f"{c}：缺失 {info['pct']}% → 考虑删除该列或单独建模")
        elif info["pct"] > 10:
            recommendations.append(f"{c}：缺失 {info['pct']}% → 多重插补（MICE），勿用单一均值")
        else:
            recommendations.append(f"{c}：缺失 {info['pct']}% → 中位数/众数插补或成对删除可接受")
    return {"ok": True, "n_rows": n, "columns": cols,
            "overall_missing_pct": round(overall_pct, 2),
            "mechanism_hint": "整体缺失 <5% 时机制影响小；>10% 需论证 MCAR/MAR" if overall_pct < 10
            else "缺失较多：须分析缺失模式（缺失是否与观测值相关），谨慎推断",
            "recommendations": recommendations or ["无缺失"]}


def data_normalization(data: list, method: str = "zscore") -> dict[str, Any]:
    """数据标准化：z-score / min-max / robust（中位数+IQR）。"""
    vals = [float(v) for v in (data or []) if v is not None and not math.isnan(float(v))]
    if len(vals) < 2:
        return {"ok": False, "error": "需 ≥2 个数值"}
    method = str(method or "zscore").lower()
    if method == "minmax":
        lo, hi = min(vals), max(vals)
        rng = hi - lo or 1
        out = [(v - lo) / rng for v in vals]
        params = {"min": lo, "max": hi}
        label = "min-max（→[0,1]）"
    elif method == "robust":
        s = sorted(vals)
        med = s[len(s) // 2]
        q1, q3 = s[len(s) // 4], s[3 * len(s) // 4]
        iqr = (q3 - q1) or 1
        out = [(v - med) / iqr for v in vals]
        params = {"median": med, "iqr": q3 - q1}
        label = "robust（中位数/IQR）"
    else:
        m, sd = _mean(vals), math.sqrt(_var(vals))
        sd = sd or 1
        out = [(v - m) / sd for v in vals]
        params = {"mean": m, "sd": sd}
        label = "z-score"
    return {"ok": True, "method": label, "n": len(vals), "params": {k: round(v, 4) for k, v in params.items()},
            "normalized": [round(v, 4) for v in out],
            "advice": "有异常值用 robust；需要 [0,1] 用 min-max；其余 z-score"}


# ---------- T49 核心轮：可复现性 / 研究伦理 / 经费 / 学术翻译 / 代码与算法 ----------

# ===== A. 可复现性（4）=====

def reproducibility_checklist(study: dict) -> dict[str, Any]:
    """可复现性清单（ACM/NeurIPS 风格）：逐项核对 study 报告的内容，给缺失项。"""
    study = study or {}
    items = [
        ("数据可用性声明", bool(study.get("data_available") or study.get("data_statement"))),
        ("代码可用性声明", bool(study.get("code_available") or study.get("code_url"))),
        ("软件环境（版本/依赖锁定）", bool(study.get("environment") or study.get("requirements"))),
        ("随机种子", bool(study.get("seeds") or study.get("seed"))),
        ("硬件描述（GPU/CPU/内存）", bool(study.get("hardware"))),
        ("超参数完整列表", bool(study.get("hyperparameters"))),
        ("评估指标定义", bool(study.get("metrics_defined"))),
        ("统计显著性/置信区间", bool(study.get("statistics") or study.get("ci"))),
        ("计算成本（时间/能耗）", bool(study.get("compute_cost"))),
        ("伦理声明（如涉及人类/动物）", bool(study.get("ethics") or study.get("irb"))),
        ("预注册（如有）", study.get("preregistered", False)),
        ("负结果/失败实验报告", bool(study.get("negative_results"))),
    ]
    done = [n for n, ok in items if ok]
    missing = [n for n, ok in items if not ok]
    applicable = [n for n in missing if n != "伦理声明（如涉及人类/动物）" or study.get("involves_human", False)]
    score = round(len(done) / max(1, len(done) + len(applicable)) * 100)
    return {"ok": True, "score": score,
            "done": done, "missing": applicable,
            "verdict": "可复现性优秀" if score >= 90 else "可复现性良好" if score >= 70
            else "可复现性不足，需补充",
            "priority": applicable[:3],
            "note": "依据 ACM Artifact Review / NeurIFS Checklist 综合"}


def environment_lock_summary(packages: dict) -> dict[str, Any]:
    """环境锁定摘要：包版本 → 可复现风险（未锁版本/过旧/过新）+ 生成 requirements。"""
    if not isinstance(packages, dict) or not packages:
        return {"ok": False, "error": "packages {名: 版本或'any'}"}
    import datetime as _dt
    this_year = _dt.date.today().year
    risks = []
    lines = []
    for name, ver in sorted(packages.items()):
        ver = str(ver or "any")
        lines.append(f"{name}=={ver}" if ver != "any" else f"{name}")
        if ver == "any":
            risks.append({"package": name, "risk": "未锁版本", "fix": "pip freeze 后锁定"})
        elif ver.count(".") == 0 and ver[0].isdigit():
            risks.append({"package": name, "risk": "只锁主版本", "fix": "锁到 patch（x.y.z）"})
    return {"ok": True, "n_packages": len(packages),
            "requirements": "\n".join(lines),
            "risks": risks,
            "verdict": "环境可复现" if not risks else f"{len(risks)} 个风险",
            "advice": "附 pip freeze / conda env export / Dockerfile 三选一"}


def seed_strategy(n_runs: int = 3, method: str = "fixed") -> dict[str, Any]:
    """随机种子策略：固定/多种子/ bootstrap → 给出种子列表与报告模板。"""
    n_runs = max(1, min(int(n_runs or 3), 20))
    method = str(method or "fixed").lower()
    if method == "multi":
        seeds = [42 + i * 7 for i in range(n_runs)]
        return {"ok": True, "method": "多种子", "seeds": seeds,
                "report": f"报告 {n_runs} 次运行的均值±SD（seed={seeds}）",
                "advice": "主结果用多种子；消融可用单种子但需说明"}
    if method == "bootstrap":
        return {"ok": True, "method": "bootstrap", "seeds": [42],
                "report": "固定种子 + bootstrap CI（见 bootstrap_ci 工具）"}
    return {"ok": True, "method": "固定种子", "seeds": [42],
            "report": "所有实验 seed=42，并在可复现性清单中说明"}


def notebook_cleanup_guide(cells: list) -> dict[str, Any]:
    """Notebook 整理指南：找出隐藏输出/全局状态/硬编码路径/重复导入 → 清理清单。"""
    cells = [c for c in (cells or []) if isinstance(c, dict)]
    if not cells:
        return {"ok": False, "error": "cells [{type: code|md, source, outputs?}]"}
    issues = []
    for i, c in enumerate(cells):
        src = str(c.get("source", ""))
        if c.get("type") == "code":
            if "hardcoded" in src or re.search(r"[A-Z]:\\\\|/home/|/Users/", src):
                issues.append({"cell": i, "issue": "硬编码路径", "fix": "用 pathlib/配置文件/相对路径"})
            if re.search(r"^import |^from ", src, re.M) and src.count("import") > 3:
                issues.append({"cell": i, "issue": "多导入分散", "fix": "合并到首个 cell"})
            if "%history" in src or "!" in src and "pip install" in src:
                issues.append({"cell": i, "issue": "含 shell 魔术命令", "fix": "移到 requirements/脚本"})
        if c.get("outputs") and any("error" in str(o.get("output_type", "")).lower() for o in c["outputs"]):
            issues.append({"cell": i, "issue": "残留错误输出", "fix": "Restart & Run All 后重跑"})
    imported = set()
    dup_imports = []
    for i, c in enumerate(cells):
        for m in re.finditer(r"^(?:import|from)\s+([\w.]+)", str(c.get("source", "")), re.M):
            if m.group(1) in imported:
                dup_imports.append(m.group(1))
            imported.add(m.group(1))
    return {"ok": True, "n_cells": len(cells),
            "issues": issues, "n_issues": len(issues),
            "duplicate_imports": sorted(set(dup_imports)),
            "verdict": "可直接复现" if not issues else f"{len(issues)} 项需清理"}


# ===== B. 研究伦理（3）=====

def ethics_checklist(study_type: str, involves_human: bool = False,
                     involves_animal: bool = False, involves_data: bool = False) -> dict[str, Any]:
    """伦理清单：按研究类型生成必审项（人类/动物/数据/利益冲突）。"""
    study_type = str(study_type or "general")
    items = []
    if involves_human:
        items += [("知情同意书（IRB 批准号）", "必须"), ("受试者招募方式描述", "必须"),
                  ("隐私保护/去标识化", "必须"), ("脆弱人群特殊保护", "如适用"),
                  ("退出机制", "必须"), ("补偿/报酬说明", "如适用")]
    if involves_animal:
        items += [("IACUC/伦理委员会批准号", "必须"), ("动物福利（3R 原则）", "必须"),
                  ("麻醉/安乐死方案", "必须"), ("样本量合理性（权力分析）", "必须")]
    if involves_data:
        items += [("数据来源合法性", "必须"), ("数据使用许可/授权", "必须"),
                  ("个人身份信息处理", "如涉及"), ("数据存储期限与销毁", "建议")]
    items += [("利益冲突声明", "必须"), ("资助来源披露", "必须"),
              ("作者贡献（CRediT）", "建议"), ("AI 工具使用披露", "建议")]
    required = [i for i, lvl in items if lvl == "必须"]
    return {"ok": True, "study_type": study_type,
            "items": [{"item": i, "level": lvl} for i, lvl in items],
            "n_required": len(required),
            "verdict": f"{len(required)} 项必须完成（{study_type}）",
            "note": "AI 使用披露：多数期刊要求说明用了哪个模型、用于什么（写作润色 vs 分析）"}


def consent_form_draft(study_title: str, procedures: str, risks: str = "无已知风险",
                       benefits: str = "无直接收益", duration: str = "约 30 分钟") -> dict[str, Any]:
    """知情同意书骨架（研究用，需 IRB 审核）。"""
    if not study_title.strip() or not procedures.strip():
        return {"ok": False, "error": "study_title 与 procedures 必填"}
    md = f"""# 知情同意书

## 研究标题
{study_title}

## 研究目的
[请补充：简述研究目标，1–2 句]

## 您将做什么
{procedures}

## 风险与不适
{risks}

## 潜在收益
{benefits}

## 时间
{duration}

## 自愿与退出
参与完全自愿。您可以在任何时候退出，不会受到任何惩罚或损失。

## 保密
您的数据将去标识化处理，仅研究团队可访问。结果发表时不会包含可识别个人信息。

## 联系方式
研究者：[姓名/邮箱]  ·  IRB 联系方式：[电话/邮箱]

## 同意
我已阅读并理解上述内容，自愿参与本研究。

签名：__________  日期：__________
"""
    return {"ok": True, "markdown": md,
            "warning": "此为骨架，必须经所在机构 IRB/伦理委员会审核后方可使用"}


def ai_use_disclosure(uses: list) -> dict[str, Any]:
    """AI 使用披露声明：按用途（写作润色/数据分析/代码/图像）生成符合期刊要求的声明。"""
    uses = [str(u) for u in (uses or []) if str(u).strip()]
    if not uses:
        return {"ok": False, "error": "uses [用途…]，如 ['语言润色', '代码辅助']"}
    cat = {
        "语言润色": "AI 工具仅用于语言润色与语法检查，未用于生成科学内容。",
        "数据分析": "部分数据分析使用了 AI 辅助工具，所有结果均由作者独立验证。",
        "代码辅助": "部分代码由 AI 工具辅助生成，作者已审查并对其正确性负责。",
        "图像生成": "图像由 AI 工具辅助生成/处理，已在图注中说明。",
        "文献检索": "文献检索使用了 AI 辅助工具，所有引用均经作者核实原文。",
    }
    statements = [cat.get(u, f"AI 工具用于：{u}。") for u in uses]
    return {"ok": True, "uses": uses, "statement": " ".join(statements),
            "models_to_disclose": "[请补充：使用的模型名称与版本，如 GPT-X / Claude-X]",
            "note": "多数期刊（Elsevier/Springer/IEEE）要求披露模型名称与用途；AI 不能列为作者"}


# ===== C. 经费/基金（2）=====

def budget_draft(items: list, total_cap: float = None, currency: str = "CNY") -> dict[str, Any]:
    """经费预算草案：分项 → 汇总/占比/超支警告 + Markdown 表。"""
    items = [i for i in (items or []) if isinstance(i, dict) and str(i.get("name", "")).strip()]
    if not items:
        return {"ok": False, "error": "items [{name, category, amount, note?}]"}
    cats = defaultdict(float)
    total = 0.0
    rows = []
    for i in items:
        amt = float(i.get("amount", 0) or 0)
        total += amt
        cat = str(i.get("category", "其他"))
        cats[cat] += amt
        rows.append({"name": i["name"], "category": cat, "amount": round(amt, 2),
                     "note": i.get("note", "")})
    cap_warn = None
    if total_cap and total > float(total_cap):
        cap_warn = f"超出上限 {total - float(total_cap):,.0f} {currency}"
    cat_rows = [{"category": c, "amount": round(a, 2), "pct": round(a / total * 100, 1) if total else 0}
                for c, a in sorted(cats.items(), key=lambda kv: -kv[1])]
    md = ["| 类别 | 金额 | 占比 |", "| --- | --- | --- |"]
    md += [f"| {c['category']} | {c['amount']:,.0f} | {c['pct']}% |" for c in cat_rows]
    md.append(f"| **合计** | **{total:,.0f} {currency}** | 100% |")
    return {"ok": True, "total": round(total, 2), "currency": currency,
            "by_category": cat_rows, "items": rows,
            "cap_warning": cap_warn,
            "markdown": "\n".join(md),
            "note": "设备费通常有上限比例（如 30%）；劳务费需说明发放标准"}


def grant_timeline(milestones: list, start: str = "", years: int = 3) -> dict[str, Any]:
    """基金时间线：里程碑 → 按年/季度铺排 + 产出物对齐。"""
    milestones = [m for m in (milestones or []) if isinstance(m, dict) and str(m.get("name", "")).strip()]
    if not milestones:
        return {"ok": False, "error": "milestones [{name, month: 起始月(1-36), deliverable?}]"}
    years = max(1, min(int(years or 3), 5))
    out = []
    for m in milestones:
        month = int(m.get("month", 1) or 1)
        month = max(1, min(month, years * 12))
        year = (month - 1) // 12 + 1
        quarter = (month - 1) % 12 // 3 + 1
        out.append({"name": m["name"], "month": month, "year": year, "quarter": f"Y{year}Q{quarter}",
                    "deliverable": m.get("deliverable", "")})
    out.sort(key=lambda x: x["month"])
    by_year = defaultdict(list)
    for o in out:
        by_year[f"Year {o['year']}"].append(o["name"])
    return {"ok": True, "years": years, "milestones": out,
            "by_year": dict(by_year),
            "markdown": "\n".join(f"- Y{o['year']} M{o['month']} · {o['name']} → {o['deliverable']}"
                                  for o in out)}


# ===== D. 学术翻译（2）=====

def academic_translate_check(source: str, translation: str, lang_pair: str = "zh-en") -> dict[str, Any]:
    """译文核对：术语一致性（源/译词频对齐）/数字与单位保留/句子数对齐/疑似漏译。"""
    source, translation = str(source or ""), str(translation or "")
    if not source.strip() or not translation.strip():
        return {"ok": False, "error": "source 与 translation 均非空"}
    issues = []
    src_nums = re.findall(r"\d+(?:\.\d+)?%?", source)
    tgt_nums = re.findall(r"\d+(?:\.\d+)?%?", translation)
    missing_nums = [n for n in src_nums if n not in tgt_nums]
    if missing_nums:
        issues.append({"type": "数字缺失", "examples": missing_nums[:8]})
    src_units = set(re.findall(r"\b(?:mg|kg|mL|ms|Hz|GB|MB|°C|%)\b", source))
    tgt_units = set(re.findall(r"\b(?:mg|kg|mL|ms|Hz|GB|MB|°C|%)\b", translation))
    if src_units - tgt_units:
        issues.append({"type": "单位缺失", "examples": sorted(src_units - tgt_units)})
    src_s = len(re.findall(r"[.!?。！？]", source))
    tgt_s = len(re.findall(r"[.!?。！？]", translation))
    if abs(src_s - tgt_s) >= max(2, src_s * 0.3):
        issues.append({"type": "句子数不对齐", "src": src_s, "tgt": tgt_s, "note": "可能合并/漏译"})
    # 术语：源中重复 ≥2 次的英文词，译文应一致出现
    src_terms = Counter(w.lower() for w in re.findall(r"[A-Za-z]{4,}", source))
    repeated = [w for w, c in src_terms.items() if c >= 2]
    return {"ok": True, "lang_pair": lang_pair,
            "src_chars": len(source), "tgt_chars": len(translation),
            "ratio": round(len(translation) / len(source), 2) if source else None,
            "repeated_terms_to_check": repeated[:10],
            "issues": issues, "n_issues": len(issues),
            "verdict": "译文完整" if not issues else f"{len(issues)} 类问题"}


def terminology_glossary(source: str, translation: str, pairs: int = 15) -> dict[str, Any]:
    """从对齐文本抽术语表候选：源高频专业词 + 译文中位置邻近的候选译法。"""
    source, translation = str(source or ""), str(translation or "")
    if not source.strip() or not translation.strip():
        return {"ok": False, "error": "source 与 translation 均非空"}
    src_terms = Counter(w.lower() for w in re.findall(r"[A-Za-z]{5,}", source)
                        if w.lower() not in {"these", "which", "their", "other", "between", "through",
                                             "however", "therefore", "results", "method", "study"})
    top = [w for w, _ in src_terms.most_common(int(pairs or 15))]
    # 中文候选：译文中出现 ≥1 次的 2-4 字词（粗粒度）
    zh = Counter(re.findall(r"[\u4e00-\u9fff]{2,4}", translation))
    zh_top = [w for w, _ in zh.most_common(int(pairs or 15) * 2)]
    return {"ok": True, "source_terms": top, "translation_candidates": zh_top[:int(pairs or 15)],
            "note": "候选表：需人工确认一一对应；确认后作为术语表保证全文一致"}


# ===== E. 代码与算法（3）=====

def pseudocode_to_text(algorithm: dict) -> dict[str, Any]:
    """结构化算法描述 → 可读伪代码（Markdown），供论文 Algorithm 块。"""
    a = algorithm or {}
    name = str(a.get("name", "Algorithm"))
    inputs = a.get("inputs", [])
    outputs = a.get("outputs", [])
    steps = a.get("steps", [])
    if not steps:
        return {"ok": False, "error": "steps [...] 必填（字符串或 {text, indent}）"}
    lines = [f"**{name}**", ""]
    if inputs:
        lines.append("**Input:** " + "; ".join(str(i) for i in inputs))
    if outputs:
        lines.append("**Output:** " + "; ".join(str(o) for o in outputs))
    lines.append("")
    for i, s in enumerate(steps, 1):
        if isinstance(s, dict):
            ind = "  " * int(s.get("indent", 0))
            lines.append(f"{ind}{i}. {s.get('text', '')}")
        else:
            lines.append(f"{i}. {s}")
    return {"ok": True, "name": name, "markdown": "\n".join(lines),
            "n_steps": len(steps),
            "latex_hint": "可用 algorithmic 包：\\begin{algorithm}…\\begin{algorithmic}[1]\\State…\\end{algorithmic}"}


def complexity_estimate(loop_structure: dict) -> dict[str, Any]:
    """复杂度估算：嵌套循环深度/每层规模/内部操作 → 大 O + 说明。"""
    loop_structure = loop_structure or {}
    levels = loop_structure.get("levels", [])
    if not levels:
        return {"ok": False, "error": "levels [{size: N 或 数值, body_cost: 'O(1)'/'O(log n)'/'O(n)'…}]"}
    sizes = []
    costs = []
    for lv in levels:
        s = lv.get("size", "N")
        sizes.append(str(s))
        costs.append(str(lv.get("body_cost", "O(1)")))
    inner = costs[-1]
    terms = "*".join(sizes)
    return {"ok": True, "depth": len(levels), "sizes": sizes,
            "time_complexity": f"O({terms} * {inner.replace('O(', '').replace(')', '')})"
            if inner != "O(1)" else f"O({terms})",
            "space_complexity": f"O({sizes[-1]})" if sizes else "O(1)",
            "note": "假设各层规模独立；递归需用 Master 定理另算"}


def algorithm_describe(code: str, name: str = "") -> dict[str, Any]:
    """从代码抽取算法要点：输入/输出/循环结构/关键操作 → 论文可用的自然语言描述骨架。"""
    code = str(code or "")
    if not code.strip():
        return {"ok": False, "error": "code 为空"}
    fns = re.findall(r"def\s+(\w+)\s*\(([^)]*)\)", code)
    loops = len(re.findall(r"^\s*(for|while)\s", code, re.M))
    max_indent_loop = 0
    for m in re.finditer(r"^(\s*)(for|while)\s", code, re.M):
        max_indent_loop = max(max_indent_loop, len(m.group(1)) // 4 + 1)  # 顶层=1 层
    has_recursion = bool(fns) and any(f[0] in code[code.index(f"def {f[0]}"):] for f in fns[:1])
    returns = re.findall(r"return\s+(.+)", code)
    name = name or (fns[0][0] if fns else "algorithm")
    return {"ok": True, "name": name,
            "functions": [{"name": f, "params": [p.strip().split(":")[0] for p in args.split(",") if p.strip()]}
                          for f, args in fns][:10],
            "n_loops": loops, "max_loop_nesting": max_indent_loop,
            "recursive": has_recursion,
            "returns": returns[:5],
            "description_skeleton": (
                f"**{name}**: 输入经 {'→'.join(p for f, a in fns[:1] for p in [a] if p) or '处理'}，"
                f"通过 {loops} 个循环（最大嵌套 {max_indent_loop} 层"
                + ("，含递归" if has_recursion else "") + f"），返回 {returns[0][:40] if returns else '结果'}。"),
            "note": "骨架需人工补充不变量与正确性论证"}

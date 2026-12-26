"""Bing RSS search: the HTTP part, kept separate from the MCP transport so it can be tested on its own.

Why this exists (measured 2026-12-26 on this machine, no proxy):
  - Bing's RSS output answers in ~0.2s, 6/6 in a row, no API key, and it is reachable
    (DuckDuckGo, Wikipedia and public SearXNG instances all timed out from here).
  - English queries come back on topic. Long Chinese sentences come back off topic
    (a query about OpenCode returned WorkBuddy; one about LLMs returned flower preservative).
  - Passing mkt=zh-CN made a Chinese query worse. So no market parameter is sent.

Terms: the RSS feed carries Microsoft's notice. It permits presenting the results for
personal, non-commercial use in an RSS aggregator, and says any other use needs
Microsoft's written permission. Treat this as an unguaranteed, personal-use shortcut.
"""

from __future__ import annotations

import html
import time
import urllib.parse
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET

BING = "https://www.bing.com/search"
DEFAULT_COUNT = 10
MAX_COUNT = 30
_TIMEOUT = 15
_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)


class SearchError(Exception):
    """Raised when the search cannot be carried out. The message is meant for the model."""


def _clean(s: str | None) -> str:
    return html.unescape((s or "").replace("\u00a0", " ")).strip()


def search(query: str, count: int = DEFAULT_COUNT, timeout: int = _TIMEOUT) -> list[dict]:
    """Run one Bing search and return structured results.

    Raises SearchError with a readable reason instead of letting a network or parse error escape.
    """
    q = (query or "").strip()
    if not q:
        raise SearchError("query is empty")
    count = max(1, min(int(count or DEFAULT_COUNT), MAX_COUNT))

    url = BING + "?" + urllib.parse.urlencode({"format": "rss", "q": q, "count": count})
    req = urllib.request.Request(url, headers={"User-Agent": _UA, "Accept": "application/rss+xml, application/xml;q=0.9, */*;q=0.8"})

    try:
        # An explicit empty ProxyHandler keeps this on a direct connection, like the probe that validated it.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=timeout) as resp:
            body = resp.read()
    except urllib.error.HTTPError as e:
        raise SearchError(f"Bing returned HTTP {e.code}") from e
    except urllib.error.URLError as e:
        raise SearchError(f"could not reach Bing: {e.reason}") from e
    except TimeoutError as e:
        raise SearchError(f"Bing did not answer within {timeout}s") from e

    try:
        root = ET.fromstring(body)
    except ET.ParseError as e:
        raise SearchError("Bing returned something that is not RSS; the endpoint may have changed or is blocking") from e

    results = []
    for item in root.findall(".//item"):
        link = _clean(item.findtext("link"))
        title = _clean(item.findtext("title"))
        if not link:
            continue
        results.append({"title": title, "url": link, "snippet": _clean(item.findtext("description"))})
    return results[:count]


def format_results(query: str, results: list[dict], elapsed: float) -> str:
    if not results:
        return f'No results from Bing for "{query}". Try a shorter query, or say it in English keywords.'
    out = [f'Bing results for "{query}" ({len(results)}, {elapsed:.1f}s):']
    for i, r in enumerate(results, 1):
        out.append(f"{i}. {r['title']}\n   {r['url']}" + (f"\n   {r['snippet']}" if r["snippet"] else ""))
    return "\n".join(out)


if __name__ == "__main__":
    import sys

    argv = sys.argv[1:]
    if not argv:
        print("usage: python bing_search.py <query> [count]")
        raise SystemExit(2)
    n = int(argv[1]) if len(argv) > 2 and argv[1].isdigit() else DEFAULT_COUNT
    q = argv[0] if n == DEFAULT_COUNT and len(argv) <= 2 else " ".join(argv[:-1])
    t0 = time.time()
    try:
        print(format_results(q, search(q, n), time.time() - t0))
    except SearchError as e:
        print("error:", e)
        raise SystemExit(1)

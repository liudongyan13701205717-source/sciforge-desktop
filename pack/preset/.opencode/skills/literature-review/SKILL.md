---
name: literature-review
description: Use when the user wants to survey literature on a topic, build a reference library, find research gaps, or write a related-work section. Chains sci-forge tools (arxiv_search → bibtex_import → lit_merge → research_gaps → citation_network → review_draft).
---

# Literature Review Workflow

Goal: go from "a topic" to "a structured, deduplicated library + gap analysis + draft review" using `sci-forge` MCP tools.

## 1. Search broadly first (3 sources, free, no key)
- `arxiv_search` (query, limit=15) — preprints, fast
- `science_search` (database="openalex", query) — citations + venues
- `recommend_papers` — if user already has 2–3 seed papers

Collect every hit as a card: `{title, authors, year, venue, doi}`.

## 2. Normalize and deduplicate
- `lit_merge` (cards=[...]) — merges by DOI and normalized title; report `duplicates` count
- If user gives a `.bib` / Zotero export: `bibtex_import` or `csl_json_import` first, then merge

## 3. Map the field
- `citation_network` (cards) → `core_papers` are the must-reads; show them first
- `author_profile` / `coauthor_graph` — identify the groups working on this
- `venue_stats` — where this topic gets published

## 4. Find the gaps
- `research_gaps` (topic, cards) → each gap is a potential contribution
- `gap_to_search` (gaps) → targeted queries to fill each gap; run them with `arxiv_search`

## 5. Draft
- `review_draft` (topic, cards) → themed sections with citations (≥3 cards needed)
- Then `abstract_structure_check` / `citation_balance` on the draft
- Export: `report_export` (markdown, filename, fmt="html")

## Rules
- Never fabricate a citation. Every card must come from a tool result.
- Prefer open-access sources (arXiv, OpenAlex, PubMed) — no API keys needed.
- Tell the user the corpus size and year coverage before drafting.

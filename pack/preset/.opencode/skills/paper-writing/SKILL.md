---
name: paper-writing
description: Use when drafting or revising a manuscript section, abstract, title, or LaTeX. Covers structure templates, abstract checks, terminology consistency, reference formatting, and venue limits.
---

# Paper Writing Workflow

## 1. Choose a skeleton
- `research_templates` → pick by genre (literature-review / empirical-study / methods-paper / reproduction-report / proposal / preregistration)
- `get_discipline` (name) → discipline-specific paper types
- `topic_outline` (topic, cards) if it's a review

## 2. Draft section by section
- `write_section` — guided drafting per section
- For methods with numbers: `df_to_latex` (csv_text) for booktabs tables
- For math-heavy: `md_to_latex` for the full document; `latex_outline` to check structure

## 3. Title and abstract (highest leverage)
- `title_suggest` (keywords, task) → 6 candidates
- `abstract_check` (abstract, word_limit=250) → length / long sentences / passive / contribution
- `abstract_structure_check` → background / method / results / conclusion present?

## 4. Consistency pass
- `terminology_check` (text) → inconsistent spellings (e.g. "e-mail" vs "email")
- `acronym_check` (text) → acronyms used before definition
- `keyword_consistency` (text, keywords) → keywords from title actually appear in body

## 5. References
- `ref_format_check` (references_text) → numbering gaps, missing years, mixed styles
- `reference_recency` (references_text) → share from last 5 years, stale refs
- `doi_validate` (dois) → malformed DOIs
- `bibtex_validate` (bibtex_text) → missing required fields per type

## 6. Venue fit
- `venue_match` (title, abstract, venues) → score against candidate venues' keywords
- `limit_check` (abstract_words, figures, references, limits) → hard limits

## Rules
- Always run `abstract_check` before declaring an abstract done.
- Run `claims_extractor` then `claims_validate` against the results section — every claim needs evidence.

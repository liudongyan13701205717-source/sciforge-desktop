---
name: reviewer-response
description: Use when the user received peer reviews and needs to triage comments, draft point-by-point responses, or write a rebuttal letter.
---

# Reviewer Response Workflow

## 1. Triage
- `rebuttal_tracker` (reviews=["Reviewer 1: …", "Reviewer 2: …"]) → numbered items R1-1, R1-2, …
- `review_score_summary` (scores=[{scores:{novelty:7,…}}, …]) → per-dimension mean/range, consensus

## 2. Address each item
For each tracked item decide: fix (edit manuscript) / clarify (explain in response) / push back (with evidence).
- Edits needing evidence: `claims_validate` to confirm the new text is backed by results
- New analyses: `t_test`, `data_profile`

## 3. Draft the letter
- `email_draft` (kind="rebuttal", title, context) → skeleton with Reviewer sections
- Fill each "Response:" with what was changed (line numbers) and why

## 4. Final checks
- `conflict_check` (text) — COI statement present and consistent
- `author_contributions` (authors) → CRediT statement if the journal requires it
- `data_statement` / `code_availability` → availability statements

## Rules
- Never promise an experiment that won't be done.
- Quote the reviewer's exact words above each response.

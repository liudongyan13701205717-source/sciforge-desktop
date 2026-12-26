---
name: data-analysis
description: Use when the user has a CSV/dataset to inspect, clean, compare groups statistically, or turn into a paper table.
---

# Data Analysis Workflow

## 1. Profile before touching anything
- `data_profile` (csv_text) → column types, missing %, min/max/mean, constant-column warnings
- Report a table; flag columns with >30% missing or constant values

## 2. Compare groups
- `t_test` (a=[...], b=[...], paired=False) → Welch t, Cohen's d, verdict
  - `paired=True` only for matched designs (same subjects)
- Always report effect size, not just p

## 3. To paper
- `df_to_latex` (csv_text, caption, label) → booktabs table ready to paste

## Rules
- Ask what the rows and columns mean before interpreting.
- If n < 10 per group, say the test is underpowered rather than reporting a p-value as truth.

---
name: experiment-tracking
description: Use when the user runs experiments and wants to log runs, compare metrics, see trends, or plan a parameter sweep.
---

# Experiment Tracking Workflow

## 1. Plan the sweep
- `experiment_matrix` (base={lr:…}, grid={layers:[4,8], width:[128,256]}) → full factorial list (≤200)

## 2. Log each run
- `experiment_log` (name, params, metrics, result, hid="H1") — append-only JSONL
- Link to a hypothesis with `hid` when the run tests one

## 3. Compare
- `experiment_compare` (names) → markdown table of latest metrics per experiment
- `experiment_report` → table + time series per metric
- `t_test` on repeated runs to check if a difference is real

## 4. Close the loop
- `hypothesis_update` (hid, status=supported|refuted, evidence="…") after decisive runs

## Rules
- Log failures too (metrics={} and result="OOM at batch 64") — negative results are evidence.

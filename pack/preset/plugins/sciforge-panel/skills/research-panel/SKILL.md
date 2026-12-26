---
name: research-panel
description: 科研面板：查看/更新本地科研状态（截稿日历、实验台账、假设看板）。Use when 用户问"我的截稿/实验进展/假设"或要维护科研看板。
---

# 科研面板（SciForge Panel）

科研状态存放在项目根目录 `.sciforge/` 下，由本插件在每个会话开头渲染成面板。

## 状态文件

| 文件 | 格式 | 用途 |
|---|---|---|
| `deadlines.json` | `[{"name": "ACL", "date": "2027-02-01", "venue": "ARR"}]` | 截稿倒计时 |
| `experiments.jsonl` | 每行 `{"name": "exp1", "status": "done", "note": ""}` | 实验台账 |
| `hypotheses.md` | 自由 Markdown | 假设看板 |

## 操作

- **看状态**：面板已自动注入会话开头；要细看直接 read 上述文件。
- **记实验**：优先调 sci-forge MCP 的 `experiment_log` 工具；或直接向 `experiments.jsonl` 追加一行 JSON。
- **记截稿**：编辑 `deadlines.json`（日期 `YYYY-MM-DD`）；也可以调 `deadline_list` 查询内置截稿库。
- **记假设**：编辑 `hypotheses.md`；配套工具 `hypothesis_track`。
- **分析实验**：多轮结果跑完用 sci-forge 的 `t_test` / `effect_size` / `bootstrap_ci` 汇总，把结论写回台账 note。

## 原则

- 台账只追加不删除：失败实验也留着（负结果有价值）。
- 日期一律 `YYYY-MM-DD`，避免时区歧义。
- 敏感数据（未发表结果）不要提交到公开仓库——把 `.sciforge/` 加进 `.gitignore`。

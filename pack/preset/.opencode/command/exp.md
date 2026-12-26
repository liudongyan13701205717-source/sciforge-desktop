---
description: "实验台账：登记实验 / 对比 metrics / 趋势"
---
$ARGUMENTS

- 含参数或指标 → 调用 `experiment_log`（name, params, metrics, hid 可选关联假设），回显登记结果。
- "对比" → `experiment_compare`，输出 Markdown 对比表；再调 `experiment_report` 给趋势。
- "看看实验" → `experiment_list`。

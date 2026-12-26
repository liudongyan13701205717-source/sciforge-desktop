---
description: "假设追踪：登记/更新科研假设与证据（H1/H2…）"
---
$ARGUMENTS

解析用户的意图：
- "登记 H1: 陈述" → 调用 `hypothesis_update`（hid, statement, status=proposed）
- "H1 验证通过，证据…" → `hypothesis_update`（hid, status=supported, evidence）
- "看看假设" → `hypothesis_list`，用四栏泳道（proposed/testing/supported/refuted）展示

---
description: "截稿日：登记 venue 截稿 / 查看倒计时"
---
$ARGUMENTS

- 含 "YYYY-MM-DD" → 调用 `deadline_add`（venue, deadline）。
- 否则 → `deadline_list`，按剩余天数排序，≤7 天的用 🔴 标出。

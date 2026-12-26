---
description: "研究缺口分析：年份断层/关键词盲区/来源单一/综述缺失"
---
对当前文献库做缺口分析。

1. 调用 `lit_merge` 去重当前文献卡片，再调用 `research_gaps`（topic=$ARGUMENTS，cards=文献库）。
2. 每条缺口用 ⚠ 标出，并调用 `gap_to_search` 给出中英文检索式。
3. 问用户是否要用 `arxiv_search` / `science_search` 执行这些检索式补文献。

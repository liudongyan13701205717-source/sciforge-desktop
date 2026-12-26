---
description: "审稿自查：可检验论断 / 摘要结构 / 引用密度 / 术语一致性 / 参考文献"
---
对用户提供的稿件做审稿自查，依次调用：
`claims_extractor` → `abstract_structure_check` → `citation_density` → `terminology_check` → `ref_format_check` → `reference_recency`

输出一节一个问题清单，每条给定位（段号/句）和修改建议。最后调用 `peer_review` 给 4 维评分。

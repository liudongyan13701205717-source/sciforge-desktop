---
description: "科研冲刺开题包：现状简报 + 排期 + 行动清单（一键开题）"
---
用户的研究主题：$ARGUMENTS

请调用 `research_sprint` 工具（topic=用户主题，weeks 默认 12），拿到 brief/plan/actions 后：
1. 用 Markdown 表格输出：代表文献 Top、年份覆盖、研究缺口、4 阶段排期（周数）。
2. 列出 5 步行动清单，每步标注对应工具名（science_search / bibtex_import / hypothesis_update / experiment_log / abstract_check）。
3. 最后问用户：是否要我按清单逐步执行？

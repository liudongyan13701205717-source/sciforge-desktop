---
description: "论文一键链：arXiv 检索 → 下载 → 解析 → 引文提取"
---
$ARGUMENTS

1. 调用 `arxiv_pipeline`（query, download_top=true）。
2. 若有 pdf_path：调用 `paper_pipeline`（pdf_path）得标题/作者/分节/References。
3. References 调用 `lit_merge` 入库，`citation_network` 排核心文献。
4. 输出摘要 + 核心 3 篇 + 建议下一步（`pdf_sections` 阅读 / `reproduce_paper` 复现）。

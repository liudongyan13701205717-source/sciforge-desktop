# sciforge-desktop

**科研工作台桌面版**：一个给人类研究者用的图形界面科研 Agent。下载安装即可用——**不需要安装 Python、不需要安装 MCP server、不需要任何配置**。

> 🔌 **想让 AI（Claude/Cursor/OpenCode）直接用这套科研能力？** 体验 MCP 服务器形态 → **[sci-forge-mcp](https://github.com/liudongyan13701205717-source/sci-forge-mcp)**

[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](./LICENSE)
[![Version](https://img.shields.io/badge/version-0.3.1-blue.svg)](https://github.com/liudongyan13701205717-source/sciforge-desktop/releases)
[![Tools](https://img.shields.io/badge/tools-136-green.svg)](#工具一览)
[![CI](https://img.shields.io/badge/CI-passing-brightgreen.svg)](https://github.com/liudongyan13701205717-source/sciforge-desktop/actions)

> 简体中文 · [English](README_EN.md)

---

## 一分钟上手

1. 打开 [**Releases**](https://github.com/liudongyan13701205717-source/sciforge-desktop/releases)
2. 下载对应平台的安装包：
   - **Windows**：`sciforge-<版本>-setup.exe`（用户级安装，零 UAC 弹窗，无需管理员）
   - **macOS**：`sciforge-desktop.dmg`（拖入 Applications）
3. 启动 → 在设置里填一个 OpenAI 兼容端点（可选，不填则用内置离线模式）→ 开始用

没有安装包需要自己构建？见下方 [开发者构建](#开发者构建)。

## 这是什么

一个科研工作台，覆盖研究的完整周期：

| 阶段 | 你能做什么 |
| --- | --- |
| **选题开题** | 研究冲刺一键开题包（现状/排期/行动清单）、缺口分析、假设追踪看板、排期甘特 |
| **文献** | arXiv 检索与下载、BibTeX/CSL JSON 双格式导入、Zotero 双向同步、BM25 语义检索、引用网络与核心文献排序、文献去重合并 |
| **实验** | CSV 数据体检、实验台账（参数/指标/趋势曲线/metrics 对比）、论文复现五步闭环 |
| **写作** | LaTeX 预览与全文导出、摘要体检、审稿意见与原文逐句对照、模拟同行评审、表格转 LaTeX |
| **投稿** | 模拟投稿评审、期刊匹配、截稿日倒计时提醒、学术邮件草稿（投稿信/rebuttal/合作邀约） |
| **形式化** | Lean 4 定理验证（内置工具链自动发现） |

### 它是一个 Agent，不只是工具箱

内置完整的 Agent 循环：

- **136 个工具**（127 个科研内核 + 9 个 Agent 基建），覆盖上述全部能力
- 你用自然语言下指令，Agent 自己选工具、执行、汇总——例如「帮我调研模型剪枝近两年的进展并写份开题包」
- **审批门**：写文件/执行命令等敏感操作先征求你同意（y 允许 / a 本会话都允许 / n 拒绝），拒绝后 Agent 会收到反馈并调整方案
- **subagent**：把子任务派给受限的子 Agent 并行处理
- **question**：Agent 拿不准时直接向你提问

### 完全本地

会话、课题、文献卡片、实验台账、假设、Skill 全部存在本机（`~/.sciforge-desktop/`）。LLM 接口是你自己的 OpenAI 兼容端点；不配置也能用（离线模式，模板与本地算法驱动）。

## 界面导览

- **三区布局**：左侧会话/课题/文献侧栏 · 中间对话流（Markdown 富渲染 + 工具卡流式状态）· 右侧工具树
- **命令**：`/home` 工作台总览 · `/sprint` 开题包 · `/data` 数据体检 · `/plan` 排期 · `/exp` 实验台账 · `/hypo` 假设看板 · `/dead` 截稿日 · `/papers` 论文库 · `/review` 审稿 · `/latex` 预览 · `/templates` 模板开题 · `/search` 跨会话搜索 · `/settings` 设置 · `/help` 快捷键
- **快捷键**：`Ctrl+K` 快速切换会话/课题/Skill · `Ctrl+Shift+F` 跨会话搜索 · `@` 工具树 · `Ctrl+J` 主题 · `?` 帮助
- **双主题**：暗色/亮色，`g1-g8` 分组色板

## 工具一览

136 个工具分 20 组（完整清单见界面内工具树）：

复现闭环 · 论文写作 · 研究线与选题 · 评审与质量门 · 引用与文献 · 科研数据连接器 · 学科 registry · 系统综述 · 证据权重 · 监测与分流 · **通用能力**（read/write/edit/shell/glob/grep/web_fetch/web_search）· 形式化验证 · 研究工作台 · **Agent 基建**（MCP 服务器管理/Skill 管理/subagent/question/todo）· **实验与数据** · **开题与排期** · **真实接入**（arXiv/Zotero）· **文献智能** · **交付与冲刺** · 评审

## 开发者构建

```bash
git clone https://github.com/liudongyan13701205717-source/sciforge-desktop.git
cd sciforge-desktop
python -m venv .venv && .venv/Scripts/activate   # Windows；macOS/Linux 用 source .venv/bin/activate
pip install -e .[reproduce,dev] pyinstaller
python scripts/build_pyinstaller.py --dist dist   # 打包 + 冒烟测试
# Windows 安装器（需 Inno Setup 6）：ISCC packaging/windows/sciforge.iss
```

测试：`python -m pytest`（195 个测试）。仓库结构、投影契约等开发者细节见 `docs/`。

## 想体验 MCP 版？

同一套科研内核还有 **MCP 服务器形态**：**[sci-forge-mcp](https://github.com/liudongyan13701205717-source/sci-forge-mcp)**——面向 AI 客户端（Claude、Cursor、OpenCode 等）的 131 工具 MCP server，让 AI 直接调用全部科研能力。两者共享内核设计，**互相独立、互不依赖**；安装提示词见 [packaging/MCP_INSTALL_PROMPT.md](packaging/MCP_INSTALL_PROMPT.md)（复制给 AI 即可自动完成配置）。

## 文档

[开发者文档](docs/) · [打包指南](docs/superpowers/plans/2026-12-18-packaging.md) · [CHANGELOG](CHANGELOG.md)

## 许可证

Apache-2.0

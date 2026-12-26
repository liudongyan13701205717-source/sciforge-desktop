# SciForge 预配包（sciforge-pack）

装在官方 OpenCode（桌面版/CLI）之上的科研增强包。不改 upstream 代码。

## 内容
- `preset/opencode.jsonc` — 8 个免 key MCP + 2 插件注册 + 权限（模板，安装时渲染 `{{PYTHON}}` 等占位符）
- `preset/.opencode/skills/` — 13 个科研 Skill
- `preset/.opencode/command/` — 10 个科研斜杠命令
- `preset/plugins/` — superpowers 7.1.0（零依赖）+ sciforge-panel（科研面板，自研）
- `preset/mcp/bing-rss-search/` — 免 key 网页搜索 MCP（纯标准库）
- `install.py` — 安装器：配置深合并（保留用户已有 mcp/permission/plugins），skills/commands/plugins 复制
- `packaging/windows/sciforge-pack.iss` — Inno Setup 6 打包脚本（用户级安装，零 UAC）

## 构建 Windows 安装包
1. 组装 dist-native/sciforge-pack/：
   - python/ = CPython 3.12 基座 + `pip install --break-system-packages "mcp<2" pymupdf numpy`（网络受限时用 `-i https://mirrors.aliyun.com/pypi/simple/` 并清空代理变量）
   - core/ = 源仓的 sciforge 包（sciforge/）
   - preset/、install.py（本目录同名文件）
   - install.bat、README.txt（设 PYTHONIOENCODING=utf-8）
2. `ISCC.exe packaging\windows\sciforge-pack.iss` → dist-native/installer/sciforge-pack-setup-*.exe（约 98MB）

## 验收基线（2026-12-26 实测）
- 临时 HOME 安装：13 Skill + 10 命令 + 2 插件 + 8 MCP 全部落位，已有配置完整保留
- MCP stdio 真实握手：sci-forge 233 工具（含 T49 可复现性/伦理/经费/翻译/代码算法）
- 卸载：可选清除 ~/.sciforge-desktop，OpenCode 配置与用户会话保留

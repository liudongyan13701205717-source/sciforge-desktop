# 桌面端打包（exe/安装器 + macOS .app/.dmg）短设计

2026-12-18 · 用户确认：Windows 用 Inno Setup 安装器；macOS 每次 push 都构建。

## 意图

把 sciforge-desktop 打成普通用户可装的软件：Windows 安装器（开始菜单/桌面快捷方式/卸载项），macOS .app + .dmg（CI artifact，每次 push 可下载验证）。

## 工具裁定

- **PyInstaller onedir**（非 onefile）：QWebEngine 在 onefile 下启动慢且解压临时目录有坑；onedir 启动快、结构清晰。装 PyInstaller 进 dev extras。
- **Inno Setup（Windows）**：业界标准，脚本化（.iss），本机装 Inno Setup 6 后 ISCC.exe 编译。产物 `sciforge-desktop-setup-<ver>.exe`。
- **macOS 走 GitHub Actions `macos-14` runner**：PyInstaller 出 .app → `hdiutil` 打 .dmg → 上传 artifact。每次 push 触发。

## 包内容

- `cli/ gui/ core/ sessions/ sciforge/`（sciforge 兼容垫片）+ `gui/web/`（含 md.js/manifest）作为 data files
- 排除：tests/、scripts/、.venv、docs、__pycache__
- `tools_manifest.json` 经 gui/web 已含

## Lean 工具链内置（2026-12-18 用户裁定：随软件自带，不要求用户自装）

实测（本机 Lean 4.36.0，观测 2026-12-18）：

- 完整工具链 3.2GB，直接打包不现实
- **最小可运行集 2.0GB**：`bin`（lean.exe + libleanshared{,_1,_2}.dll + libInit_shared/libLake_shared/libc++/zlib1，共 220MB——libleanshared_1/2 是隐藏依赖，缺了报 0xC0000135 且无 stderr）+ `lib/lean`（.olean/.ilean/.server/.private 四类文件共 1.8GB——.server/.ilean/.private 缺了会运行时报「failed to open Init.olean.server」，静默无 stderr）
- 压缩后安装包增量约 800MB（zstd 2.5:1 估算）
- 文件清单固化在 `packaging/lean-manifest.json`（8 bin + 10358 lib）
- 正/错定理双例验证通过（rc 0/1 符合预期），间歇性 127 均为删依赖导致，非环境问题

策略：Windows 安装器把最小集装到 `<安装目录>	oolchains\lean-4.36.0`；`find_lean()` 新增
「标记文件 → 包内相对路径」发现顺序；macOS .app 同理带 Resources/toolchains。

## 已知限制（如实）

- LLM API key 仍存 `~/.sciforge-desktop/config.json`（包外，符合既有约定）
- 首版可能含未用 Qt 模块（应用本体 ~200MB+），瘦身作为后续任务
- 安装器总大小 ~1GB（应用 + Lean），下载/安装时间较长——用户已接受（明确要求自动带）

## 验证

- Windows：安装器静默装 → 开始菜单快捷方式启动 → GUI 冒烟（窗口存活 + 一次工具派发）
- macOS：CI 构建 .app/.dmg artifact + PyInstaller 日志无缺模块警告（关键模块显式 hiddenimports）

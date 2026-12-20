# 桌面端打包（Windows 安装器 + macOS .dmg）实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** sciforge-desktop 打成可安装软件：Windows Inno Setup 安装器（本机构建）+ macOS .app/.dmg（GitHub Actions macos-14，每次 push 构建 artifact）。

**Architecture:** PyInstaller onedir 收集应用（cli/gui/core/sessions/sciforge + gui/web 数据文件）→ `scripts/build_pyinstaller.py` 统一驱动；Windows 侧 Inno Setup .iss 打安装器；CI 新增 macos-14 job 产出 .app/.dmg artifact。

**Tech Stack:** PyInstaller、Inno Setup 6（本机 winget 装）、GitHub Actions macos-14 + hdiutil。

**Spec:** `docs/superpowers/specs/2026-12-18-packaging-design.md`

## Global Constraints

- PyInstaller 用 onedir（非 onefile，QWebEngine 启动考虑）。
- 数据文件显式清单：`gui/web/*`（index.html/app.css/app.js/md.js/qwebchannel.js/tools_manifest.json）。
- hiddenimports 显式：`PySide6.QtWebEngineWidgets`、`core.formal.lean`（动态导入链）。
- 打包脚本落在 `scripts/build_pyinstaller.py`，供本机与 CI 共用。
- 排除 tests/scripts/docs/__pycache__。
- 打包后冒烟：exe 启动窗口存活（复用 scripts/smoke_gui.py 思路）。
- 每次 push CI 构建 macOS artifact（不改 Windows 侧本机构建流程）。

## Review Focus

1. **QtWebEngine 资源缺失**（用户双击 exe 白屏）：PyInstaller 需带 QtWebEngineProcess.exe 与 resources；build 后必须跑「启动冒烟」验证而非只看构建成功。
2. **动态导入断链**：`core.formal.lean`、`sciforge` 垫片是运行时 import，PyInstaller 静态分析扫不到 → hiddenimports 显式列出，build 日志 grep 确认收进包。
3. **工作目录假设**：代码里 `Path(__file__)` 定位 gui/web 与数据 → 打包后路径变化（sys._MEIPASS / onedir 目录）；入口需用 `sys.frozen` 分支解析资源根。
4. **安装器卸载残留**：Inno Setup 必须只卸载程序目录，`~/.sciforge-desktop`（用户数据）不删。
5. **CI mac runner Python 版本**：与 pyproject requires-python 一致（3.12），避免 ABI 不匹配。

---

### Task 1: PyInstaller 构建脚本 + 资源路径修正

**Files:**
- Create: `scripts/build_pyinstaller.py`
- Modify: `pyproject.toml`（dev extras 加 pyinstaller）
- Modify: `gui/main_window.py`（若资源路径依赖 __file__，加 sys.frozen 分支）
- Test: 打包产物启动冒烟（本机 PowerShell 跑 exe）

**Interfaces:**
- Produces: `python scripts/build_pyinstaller.py [--dist dir]` → `dist/sciforge-desktop/sciforge-desktop.exe`（onedir）
- Produces: `gui.main_window.resource_root()`（冻结感知的资源根，Task 2 Inno/Task 3 CI 复用）

- [x] Step 1: 实现打包脚本（PyInstaller API：cli/main.py 为入口、onedir、add-data 清单、hiddenimports、exclude tests/scripts/docs；输出 dist/sciforge-desktop）
- [x] Step 2: `uv add --dev pyinstaller`（或 uv pip install -e ".[dev]" 更新）+ 跑构建脚本
- [x] Step 3: 启动冒烟：`dist/sciforge-desktop/sciforge-desktop.exe gui`（后台起 + 5 秒存活检查，仿 smoke_gui.py）
- [x] Step 4: 修 Review Focus 1/2/3 发现的问题（循环到冒烟过）
- [x] Step 5: pytest 全量回归 + 提交 → b595064

### Task 1.5: Lean 最小集进包 + find_lean 发现顺序

**Files:**
- Create: `packaging/lean-manifest.json`（已生成：8 bin + 10358 lib 清单）
- Modify: `core/formal/lean.py`（find_lean 加两处发现点）
- Test: `tests/test_formal_lean.py` 扩展

**Interfaces:**
- Produces: `find_lean()` 新发现顺序：① `~/.sciforge-desktop/toolchains/lean-4.36.0/bin/lean(.exe)`（标记文件点名的共享位置，MCP 与桌面共用）② 包内 `toolchains/lean-4.36.0/bin/`（sys.frozen 感知）③ PATH ④ ~/.elan/bin

- [x] Step 1: 写失败测试：monkeypatch 标记文件 → find_lean 返回标记点名的路径；无标记无 PATH → None
- [x] Step 2: 实现（标记文件 `~/.sciforge-desktop/toolchains/installed.json`：{"lean": "<绝对路径>"}）
- [x] Step 3: 测试过 + 提交 → e846ff8（桌面）/ 47356d4（源仓）

- [x] Step 4: 本机 `~/.sciforge-desktop/toolchains/lean-4.36.0/` 按清单填充（复制最小集），写 installed.json → find_lean 实测返回该路径 → lean_check 真跑一条定理
- [x] Step 5: 提交 `feat: 本机共享工具链落位（桌面与 MCP 共用）` → 并入 e846ff8

### Task 2: Windows Inno Setup 安装器

**Files:**
- Create: `packaging/windows/sciforge.iss`（AppId 固定 GUID、装 Program Files、开始菜单+桌面快捷方式、卸载不删用户数据）
- Create: `packaging/windows/build_installer.ps1`（调 ISCC 编译）
- Test: 静默安装 → 开始菜单快捷方式存在 → 启动冒烟 → 静默卸载 → 程序目录消失、~/.sciforge-desktop 仍在

- [x] Step 1: winget 装 Inno Setup 6（`winget install JRSoftware.InnoSetup`），记录 ISCC 路径
- [x] Step 2: 写 .iss（版本从 pyproject 读或脚本注入；`AppId={{8A7C6D51-...固定}}`；[Files] 含 toolchains/lean-4.36.0 全 10366 文件 → 安装到 {app}	oolchains；装后写 installed.json 到 {userappdata}\sciforge-desktop	oolchains）
- [x] Step 3: 编译安装器 → `/SILENT` 静默装 → 验证快捷方式与启动冒烟 → 卸载验证
- [x] Step 4: pytest 回归 + 提交 `build: Windows Inno Setup 安装器 + Lean 工具链共享位置` → 005cfe8

### Task 3: CI macOS 构建（.app/.dmg artifact）

**Files:**
- Modify: `.github/workflows/ci.yml`（新增 macos job：每次 push）
- Create: `packaging/macos/README.md`（artifact 下载与使用说明）

- [x] Step 1: 写 job：runs-on macos-14、Python 3.12、uv 装 dev extras、跑同一 build_pyinstaller.py、hdiutil 打 dmg（`hdiutil create -volname sciforge-desktop -srcfolder dist/sciforge-desktop.app -ov -format UDZO sciforge-desktop.dmg`）、upload-artifact
- [ ] Step 2: 推送 → 看 CI 绿 + artifact 含 dmg（进行中）
- [x] Step 3: 提交 `build: CI macOS dmg artifact（每次 push）` → 005cfe8

### Task 4: 验收收口

- [x] 全量 pytest/ruff/--check
- [x] Windows 安装器终验（装→用→卸）
- [x] 证据落 notepads/sciforge-v3/t20-evidence/（构建日志、冒烟输出、截图）
- [x] 提交 `build: 打包验收收口` → 并入 005cfe8（T20-evidence README 在 notepads）

## Self-Review

- 覆盖 spec：Windows 安装器（Task 1+2）、macOS 每次 push（Task 3）、冒烟验证（各 Task 内嵌）、Review Focus 5 条各落对应步骤。
- 接口一致：resource_root() 与 build_pyinstaller.py 的输出目录名在 Task 2/3 间一致。

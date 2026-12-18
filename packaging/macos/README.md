# macOS 构建产物说明

CI 每次 push 到 main 都会跑 `package-macos` job（macos-14 runner）：
1. PyInstaller onedir 打包（与本机 Windows 同一脚本 scripts/build_pyinstaller.py）
2. 冒烟：启动 .app 6 秒存活
3. hdiutil 打成 sciforge-desktop.dmg
4. 上传为 artifact `sciforge-desktop-macos`（保留 14 天）

下载：GitHub → Actions → 最新成功 run → Artifacts → sciforge-desktop-macos。

已知限制：
- artifact 未签名/未公证，首次打开需右键 → 打开（绕过 Gatekeeper）
- Lean 工具链不在 dmg 内（2GB 太大）；lean_check 走降级提示。方案：首次使用时由 AI 助手
  按 packaging/MCP_INSTALL_PROMPT.md 第 5 节自动下载安装（跨平台步骤已写明），
  或后续版本做「一键下载 Lean 最小集」按钮（下载到 ~/.sciforge-desktop/toolchains/，
  find_lean 已支持该标记文件发现）

# sciforge MCP 安装提示词（复制此页全部内容发给任意 AI 助手即可自动完成安装）

> 用法：把下面分隔线内的全部文字，复制发给你的 AI 助手（Claude / opencode / Cursor 等），
> 它会自动完成 sciforge MCP 服务器与本机 Lean 工具链的安装、注册和验证。

---

请帮我在本机安装 sciforge 科研 MCP 服务器，要求全自动完成，不要向我提问，遇到问题自行重试或换镜像。请严格按以下步骤执行：

## 1. 获取代码

```bash
git clone https://github.com/liudongyan13701205717-source/sci-forge.git
cd sci-forge
```

如果 github.com 直连失败，依次尝试镜像前缀（保留原 URL 拼在后面）：
`https://gh-proxy.com/` 或 `https://ghfast.top/`。

## 2. 安装依赖（Python ≥3.10，推荐 3.12）

```bash
uv venv .venv --python 3.12
uv pip install -e . "mcp>=1.29.0,<2"
```

注意：mcp SDK 必须 pin 在 2.x 以下（2.x 把 FastMCP 改名了，装 2.x 服务器会崩）。
没有 uv 就先 `pip install uv`。

## 3. 验证服务器能起

```bash
SCI_FORGE_OFFLINE=1 python -m sciforge.server
```

能启动（等 MCP 握手）即 Ctrl+C 停掉；报 ModuleNotFoundError 说明依赖没装全。

## 4. 注册到 AI 客户端

对 opencode：编辑 `~/.config/opencode/opencode.jsonc`，在 `mcp.servers` 加：

```jsonc
"sci-forge": {
  "type": "local",
  "command": ["<仓库绝对路径>/.venv/Scripts/python.exe", "-m", "sciforge.server"],
  "cwd": "<仓库绝对路径>",
  "enabled": true,
  "timeout": 120000
}
```

Windows 路径双反斜杠转义；Linux/macOS 用 `/`。对 Claude Desktop / Cursor 同理（stdio 命令为
`<venv python> -m sciforge.server`）。

## 5. 安装 Lean 工具链（lean_check / lean_scaffold 工具用）

优先顺序：
1. 若本机已有 `~/.elan/bin/lean.exe` 或 PATH 里有 lean → 跳过
2. `winget install Lean.Elan` 然后运行 elan-init；工具链下载超时（国内网络常见）就用镜像：
   `https://gh-proxy.com/https://github.com/leanprover/lean4/releases/download/v4.36.0/lean-4.36.0-windows.tar.zst`
   （macOS 把 windows 换成 osx）下载后解包到 `~/.elan/toolchains/`，再
   `elan toolchain link stable <解包目录>`
3. 装好后写标记文件让 sciforge 优先发现它：
   `~/.sciforge-desktop/toolchains/installed.json`，内容
   `{"lean": "<lean.exe 绝对路径>", "version": "4.36.0"}`

## 6. 最终验证（必须全部通过才算完成）

1. AI 客户端重启/重载后，工具列表里能看到 `sci-forge` 的 78 个工具（含
   list_disciplines / lean_check / lean_scaffold / get_discipline）
2. 调用 `get_discipline {"name": "mathematics"}` → 返回含 `formal_lean: true`
3. 调用 `lean_check {"code": "theorem t : 1 + 1 = 2 := rfl"}` → `ok: true`
4. 调用 `lean_check {"code": "theorem t : 1 + 1 = 3 := rfl"}` → `ok: false` 且有诊断
5. 调用 `list_disciplines` → 约 1538 门学科

全部通过后向用户报告：装了什么、Lean 在哪、怎么用（如在对话里说
「用 lean_check 验证一下这条定理」）。

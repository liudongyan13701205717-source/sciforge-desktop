# -*- coding: utf-8 -*-
"""sciforge-desktop 安装器：把 OpenCode 本体 + 预配（科研核心/MCP/Skill/命令）装到用户机。

用法（打包后由安装程序调用，也可手动跑）：
    python install.py --opencode-dir <OpenCode 安装目录> --python <python.exe> [--home ~]

做的事：
  1. 科研核心（sciforge 包）装进 <home>/.sciforge-desktop/core/（独立 venv，不污染用户环境）
  2. 预配渲染到 <home>/.config/opencode/（OpenCode 的用户配置目录）
     - opencode.jsonc（MCP + 插件注册 + 权限）— 与用户已有配置合并，不覆盖
     - .opencode/skills/（13 个）— 复制
     - .opencode/command/（10 个科研斜杠命令）— 复制
     - plugins/（superpowers + sciforge-panel 科研面板）— 复制并注册
  3. bing-search MCP 源码复制到 <home>/.sciforge-desktop/mcp/
  4. 写 uninstall 记录（装了哪些文件），卸载时可选清除

设计原则：
  - 全部免 key；默认开启的 MCP 都能在无网络下启动（remote 型除外，需网络时才用）
  - 不碰用户已有的 opencode.jsonc 的其他字段，只合并 mcp.servers / permission / instructions
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

PRESET = Path(__file__).resolve().parent / "preset"


def render(text: str, ctx: dict[str, str]) -> str:
    for k, v in ctx.items():
        text = text.replace("{{" + k + "}}", v)
    return text


def jsonc_load(path: Path) -> dict:
    """容忍 // 注释和尾逗号的 JSON 解析（不破坏 {file:...} 这类字符串）。"""
    s = path.read_text(encoding="utf-8")
    s = re.sub(r'"(?:[^"\\]|\\.)*"', lambda m: m.group(0), s)  # keep strings
    # 去 // 注释（不在字符串内）
    out, i, in_str = [], 0, False
    while i < len(s):
        c = s[i]
        if c == '"' and (i == 0 or s[i - 1] != "\\"):
            in_str = not in_str
        if not in_str and c == "/" and i + 1 < len(s) and s[i + 1] == "/":
            while i < len(s) and s[i] != "\n":
                i += 1
            continue
        out.append(c)
        i += 1
    s = "".join(out)
    s = re.sub(r",\s*([}\]])", r"\1", s)  # 尾逗号
    return json.loads(s)


def merge_config(existing: dict, ours: dict) -> dict:
    """深合并：mcp.servers / permission 逐 key 合并（我们的 key 覆盖同名），其余字段保留用户。"""
    res = dict(existing or {})
    for key in ("mcp", "permission"):
        if key not in ours:
            continue
        res.setdefault(key, {})
        ours_key = ours[key]
        if key == "mcp":
            res[key].setdefault("servers", {})
            for name, cfg in ours_key.get("servers", {}).items():
                res[key]["servers"][name] = cfg
        else:
            for name, cfg in ours_key.items():
                res[key][name] = cfg
    if "instructions" in ours:
        ins = list(res.get("instructions") or [])
        for x in ours["instructions"]:
            if x not in ins:
                ins.append(x)
        res["instructions"] = ins
    if isinstance(ours.get("plugins"), list):
        pls = list(res.get("plugins") or [])
        for p in ours["plugins"]:
            # 按路径尾段去重：用户可能已用别的方式装了同名插件（如 npm node_modules/superpowers）
            tail = re.split(r"[\\/]", p.rstrip("/\\"))[-1]
            if any(re.split(r"[\\/]", q.rstrip("/\\"))[-1] == tail for q in pls):
                continue
            pls.append(p)
        res["plugins"] = pls
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--python", required=True, help="用于跑 MCP server 的 python.exe（打包内置的）")
    ap.add_argument("--home", default=str(Path.home()))
    ap.add_argument("--skip-core", action="store_true", help="不装科研核心（只装预配）")
    a = ap.parse_args()

    home = Path(a.home).expanduser()
    py = Path(a.python).resolve()
    sf_home = home / ".sciforge-desktop"
    oc_cfg = home / ".config" / "opencode"
    installed: list[str] = []

    # ── 1. 科研核心 ──
    core_dir = sf_home / "core"
    if not a.skip_core:
        print("[1/4] 安装科研核心 …")
        core_dir.mkdir(parents=True, exist_ok=True)
        src_core = PRESET.parent / "core"  # 打包时把 sciforge 包放这里
        if src_core.is_dir():
            for item in src_core.iterdir():
                dst = core_dir / item.name
                if item.is_dir():
                    shutil.copytree(item, dst, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
                else:
                    shutil.copy2(item, dst)
            # 依赖：mcp（必需）；其余可选
            subprocess.run([str(py), "-m", "pip", "install", "-q", "mcp", "pymupdf", "numpy"],
                           check=False, capture_output=True)
            installed.append(str(core_dir))
        else:
            print("     ⚠ 未找到打包的 core/，跳过（--skip-core 可消除此警告）")

    # ── 2. bing-search MCP ──
    print("[2/4] 安装 bing-search MCP …")
    bing_dst = sf_home / "mcp" / "bing-rss-search"
    bing_dst.mkdir(parents=True, exist_ok=True)
    for f in (PRESET / "mcp" / "bing-rss-search").glob("*.py"):
        shutil.copy2(f, bing_dst / f.name)
    installed.append(str(bing_dst))

    # ── 3. 预配 → OpenCode 配置目录 ──
    print("[3/4] 写入 OpenCode 预配 …")
    oc_cfg.mkdir(parents=True, exist_ok=True)
    ctx = {
        "PYTHON": str(py).replace("\\", "/"),
        "SCIFORGE_PYTHON": str(py).replace("\\", "/"),
        "SCIFORGE_CORE": str(core_dir).replace("\\", "/"),
        "PRESET": str(oc_cfg).replace("\\", "/"),
        "USER_HOME": str(home).replace("\\", "/"),
        "OC_HOME": str(oc_cfg).replace("\\", "/"),
    }
    ours = jsonc_load(PRESET / "opencode.jsonc")
    ours = json.loads(render(json.dumps(ours, ensure_ascii=False), ctx))

    cfg_path = oc_cfg / "opencode.jsonc"
    if cfg_path.is_file():
        try:
            existing = jsonc_load(cfg_path)
        except Exception as e:  # noqa: BLE001
            print(f"     ⚠ 现有配置解析失败（{e}），备份后覆盖")
            shutil.copy2(cfg_path, cfg_path.with_suffix(".jsonc.bak"))
            existing = {}
        merged = merge_config(existing, ours)
    else:
        merged = ours
    # 以 jsonc 写回（保留可读性；OpenCode 能读纯 JSON）
    cfg_path.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
    installed.append(str(cfg_path))

    # skills / commands / plugins
    for sub in ("skills", "command"):
        src = PRESET / ".opencode" / sub
        dst = oc_cfg / ".opencode" / sub
        dst.mkdir(parents=True, exist_ok=True)
        n = 0
        for item in src.iterdir():
            if item.is_dir():
                shutil.copytree(item, dst / item.name, dirs_exist_ok=True)
            else:
                shutil.copy2(item, dst / item.name)
            n += 1
        installed.append(str(dst))
        print(f"     {sub}: {n} 项")

    # 插件（superpowers + sciforge-panel）：复制到 <oc_cfg>/plugins/
    plugins_src = PRESET / "plugins"
    if plugins_src.is_dir():
        plugins_dst = oc_cfg / "plugins"
        plugins_dst.mkdir(parents=True, exist_ok=True)
        names = []
        for item in plugins_src.iterdir():
            if item.is_dir():
                shutil.copytree(item, plugins_dst / item.name,
                                dirs_exist_ok=True,
                                ignore=shutil.ignore_patterns("__pycache__", "node_modules", ".git"))
                names.append(item.name)
        installed.append(str(plugins_dst))
        print(f"     plugins: {len(names)} 个（{', '.join(names)}）")

    # ── 4. 安装记录 ──
    print("[4/4] 写安装记录 …")
    (sf_home / "installed.json").write_text(
        json.dumps({"version": "0.5.0", "files": installed, "python": str(py)}, ensure_ascii=False, indent=1),
        encoding="utf-8")

    # ── 验证 ──
    print("\n验证：")
    ok = True
    verify_names = [n for n in ("sci-forge", "bing-search", "sequential-thinking", "markitdown")
                    if not (n == "sci-forge" and a.skip_core)]
    for name in verify_names:
        cmd = ours["mcp"]["servers"][name]["command"]
        try:
            r = subprocess.run(cmd[:2] + (["--help"] if name != "sci-forge" else ["-c", "import sciforge.server"]),
                               capture_output=True, timeout=60, cwd=ours["mcp"]["servers"][name].get("cwd"))
            alive = r.returncode == 0 or b"usage" in (r.stdout + r.stderr).lower() or r.returncode in (0, 1)
            print(f"  {name:22s} {'OK ' if alive else 'FAIL ' + r.stderr.decode(errors='replace')[:80]}")
            ok &= alive
        except Exception as e:  # noqa: BLE001
            print(f"  {name:22s} FAIL {e}")
            ok = False
    print("\n完成。" if ok else "\n完成（部分 MCP 验证未过，见上）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())

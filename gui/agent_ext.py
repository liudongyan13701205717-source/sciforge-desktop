"""桌面专有 Agent 基建（T24/T25）：MCP 服务器管理、Skill 安装/移除、subagent。

桌面端 = 完整 agent：科研工具与通用能力在 core（两端共享）；本模块是桌面专有——
MCP 服务器注册管理、Skill 安装/移除、subagent（受限子回合，bridge 拦截实现）。
skill_list/skill_read 已升入 core（sciforge/workbench/skills.py，MCP 也可用）。

存储位置（用户级，安装器卸载时可选清除）：
- MCP 注册表：~/.sciforge-desktop/mcp_servers.json
- Skill 库：  ~/.sciforge-desktop/skills/<name>/SKILL.md
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
import re
import time
from pathlib import Path
from typing import Any

_ROOT_DIR = Path.home() / ".sciforge-desktop"
_MCP_CONFIG = _ROOT_DIR / "mcp_servers.json"
_SKILLS_DIR = _ROOT_DIR / "skills"

_NAME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_-]{0,63}$")
_TRANSPORTS = ("stdio", "http")


def _load_mcp_config() -> list[dict[str, Any]]:
    try:
        doc = json.loads(_MCP_CONFIG.read_text(encoding="utf-8"))
        servers = doc.get("servers", [])
        return servers if isinstance(servers, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def _save_mcp_config(servers: list[dict[str, Any]]) -> None:
    _MCP_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    _MCP_CONFIG.write_text(
        json.dumps({"servers": servers}, ensure_ascii=False, indent=2),
        encoding="utf-8")


def mcp_server_install(name: str, command: str = "", args: list | None = None,
                       env: dict | None = None, transport: str = "stdio",
                       url: str = "") -> dict[str, Any]:
    """注册一个 MCP 服务器到本地配置（~/.sciforge-desktop/mcp_servers.json）。

    Args:
        name: 服务器名（字母开头，字母/数字/_/-，≤64 字符）。
        command: stdio 传输的启动命令（如 python -m xxx）。
        args: 启动参数列表（可选）。
        env: 环境变量 dict（可选）。
        transport: 传输类型，stdio 或 http，默认 stdio。
        url: http 传输的服务器 URL（transport=http 时必填）。

    Returns:
        dict：{ok, name, config_path} 或 {ok: False, error}。
    """
    name = str(name or "").strip()
    if not _NAME_RE.match(name):
        return {"ok": False, "error": f"非法名称（字母开头，字母/数字/_/-）：{name[:40]}"}
    transport = str(transport or "stdio").strip().lower()
    if transport not in _TRANSPORTS:
        return {"ok": False, "error": f"transport 须为 {' 或 '.join(_TRANSPORTS)}"}
    if transport == "stdio" and not str(command or "").strip():
        return {"ok": False, "error": "stdio 传输需要 command"}
    if transport == "http" and not str(url or "").strip().startswith(("http://", "https://")):
        return {"ok": False, "error": "http 传输需要合法 url"}
    servers = _load_mcp_config()
    if any(s.get("name") == name for s in servers):
        return {"ok": False, "error": f"同名服务器已注册: {name}（先 mcp_server_remove）"}
    entry: dict[str, Any] = {
        "name": name, "transport": transport, "command": str(command or ""),
        "args": list(args or []), "env": dict(env or {}), "url": str(url or ""),
        "enabled": True, "installed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                       time.gmtime()),
    }
    servers.append(entry)
    try:
        _save_mcp_config(servers)
    except OSError as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}
    return {"ok": True, "name": name, "config_path": str(_MCP_CONFIG)}


def mcp_server_list() -> dict[str, Any]:
    """列出已注册的 MCP 服务器。"""
    servers = _load_mcp_config()
    return {"ok": True, "config_path": str(_MCP_CONFIG),
            "count": len(servers), "servers": servers}


def mcp_server_remove(name: str) -> dict[str, Any]:
    """移除已注册的 MCP 服务器。"""
    name = str(name or "").strip()
    servers = _load_mcp_config()
    kept = [s for s in servers if s.get("name") != name]
    if len(kept) == len(servers):
        return {"ok": False, "error": f"未注册: {name}"}
    try:
        _save_mcp_config(kept)
    except OSError as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}
    return {"ok": True, "name": name, "removed": True}


def _skill_path(name: str) -> Path:
    return _SKILLS_DIR / str(name or "").strip() / "SKILL.md"


def skill_install(name: str, description: str, content: str) -> dict[str, Any]:
    """安装一个 Skill（写 SKILL.md 到 ~/.sciforge-desktop/skills/<name>/）。

    Args:
        name: Skill 名（字母开头，字母/数字/_/-，≤64 字符）。
        description: 一句话描述（写入 frontmatter）。
        content: Skill 正文（Markdown，用法/流程/示例）。

    Returns:
        dict：{ok, name, path} 或 {ok: False, error}。
    """
    name = str(name or "").strip()
    if not _NAME_RE.match(name):
        return {"ok": False, "error": f"非法名称（字母开头，字母/数字/_/-）：{name[:40]}"}
    desc = str(description or "").strip() or name
    body = str(content or "").strip()
    if not body:
        return {"ok": False, "error": "content 为空"}
    text = (f"---\nname: {name}\ndescription: {desc}\n"
            f"installed_at: {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}\n"
            f"---\n\n{body}\n")
    try:
        p = _skill_path(name)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    except OSError as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}
    return {"ok": True, "name": name, "path": str(p), "bytes": len(text.encode("utf-8"))}


def skill_remove(name: str) -> dict[str, Any]:
    """移除已安装的 Skill（删 skills/<name>/ 目录）。"""
    name = str(name or "").strip()
    if not _NAME_RE.match(name):
        return {"ok": False, "error": f"非法名称: {name[:40]}"}
    d = _SKILLS_DIR / name
    if not d.is_dir():
        return {"ok": False, "error": f"未安装: {name}"}
    try:
        for f in d.iterdir():
            f.unlink()
        d.rmdir()
    except OSError as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}
    return {"ok": True, "name": name, "removed": True}


def skill_list() -> dict[str, Any]:
    """列出已安装的 Skill（名称、描述、路径）。"""
    skills: list[dict[str, Any]] = []
    if _SKILLS_DIR.is_dir():
        for d in sorted(_SKILLS_DIR.iterdir()):
            f = d / "SKILL.md"
            if not d.is_dir() or not f.is_file():
                continue
            try:
                text = f.read_text(encoding="utf-8")
            except OSError:
                continue
            m = re.search(r"^description:\s*(.+)$", text, re.M)
            skills.append({"name": d.name, "description": (m.group(1).strip()
                                                           if m else ""),
                           "path": str(f)})
    return {"ok": True, "skills_dir": str(_SKILLS_DIR),
            "count": len(skills), "skills": skills}


def skill_read(name: str) -> dict[str, Any]:
    """读取已安装 Skill 的 SKILL.md 全文。"""
    p = _skill_path(name)
    if not p.is_file():
        return {"ok": False, "error": f"未安装: {name}"}
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}
    return {"ok": True, "name": str(name or "").strip(), "path": str(p), "content": text}


_TODO_PATH = _ROOT_DIR / "todo.json"


def todo_write(items: list) -> dict[str, Any]:
    """写会话任务清单：[{content, status: pending|in_progress|done}]。"""
    clean = []
    for it in items or []:
        if not isinstance(it, dict) or not str(it.get("content", "")).strip():
            continue
        st = str(it.get("status", "pending"))
        entry = {"content": str(it["content"])[:200], "status":
                 st if st in ("pending", "in_progress", "done") else "pending"}
        if it.get("depends"):
            entry["depends"] = str(it["depends"])[:60]
        clean.append(entry)
    try:
        _TODO_PATH.parent.mkdir(parents=True, exist_ok=True)
        _TODO_PATH.write_text(json.dumps(clean, ensure_ascii=False, indent=1),
                              encoding="utf-8")
    except OSError as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}
    return {"ok": True, "count": len(clean), "items": clean}


def todo_read() -> dict[str, Any]:
    """读会话任务清单。"""
    try:
        items = json.loads(_TODO_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        items = []
    return {"ok": True, "count": len(items), "items": items if isinstance(items, list) else []}


def question(question: str = "") -> dict[str, Any]:
    """向用户提问并等待回答（bridge 拦截真实现；直调兜底）。"""
    if not str(question or "").strip():
        return {"ok": False, "error": "question 为空"}
    return {"ok": False, "error": "question 须经理 agent 循环（bridge 拦截）"}


def self_check() -> dict[str, Any]:
    """Agent 自检：工具/分组/存储/任务清单摘要（诊断用）。"""
    checks: dict[str, Any] = {}
    try:
        manifest = json.loads((Path(__file__).resolve().parent.parent
                               / "gui" / "web" / "tools_manifest.json")
                              .read_text(encoding="utf-8"))
        checks["core_tools"] = manifest.get("count", 0)
    except (OSError, json.JSONDecodeError):
        checks["core_tools"] = "unknown"
    todo = todo_read()
    checks["todo_items"] = todo.get("count", 0)
    checks["storage_dir"] = str(_ROOT_DIR)
    checks["mcp_servers"] = len(_load_mcp_config())
    checks["skills"] = len(list((_SKILLS_DIR.glob("*") if _SKILLS_DIR.is_dir() else [])))
    return {"ok": True, "checks": checks}


def notify(message: str, level: str = "info") -> dict[str, Any]:
    """向用户发状态栏通知（bridge 拦截转为 UI 事件）。"""
    msg = str(message or "").strip()
    if not msg:
        return {"ok": False, "error": "message 为空"}
    if str(level or "info") not in ("info", "ok", "warn", "err"):
        return {"ok": False, "error": "level 须为 info/ok/warn/err"}
    return {"ok": True, "message": msg[:300], "level": level,
            "note": "bridge 拦截后转为状态栏通知"}


def context_pack() -> dict[str, Any]:
    """当前上下文包：todo + 会话/课题/存储摘要（agent 恢复工作状态用）。"""
    pack: dict[str, Any] = {}
    todo = todo_read()
    pack["todo"] = todo.get("items", [])
    pack["storage_dir"] = str(_ROOT_DIR)
    pack["mcp_servers"] = [x.get("name") for x in _load_mcp_config()]
    pack["skills"] = [x.name for x in (_SKILLS_DIR.iterdir() if _SKILLS_DIR.is_dir() else [])]
    dl = _ROOT_DIR / "deadlines.json"
    try:
        pack["deadlines"] = json.loads(dl.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        pack["deadlines"] = []
    return {"ok": True, "pack": pack}


def batch_tools(calls: list) -> dict[str, Any]:
    """批量顺序执行多个**只读**工具（写/审批类直接拒绝），结果逐条返回。"""
    from gui import tool_registry as _tr

    if not calls or not isinstance(calls, list):
        return {"ok": False, "error": "calls 为空（[{name, args}]）"}
    results = []
    for c in calls[:20]:
        if not isinstance(c, dict):
            continue
        name = str(c.get("name", ""))
        entry = _tr.tool_entry(name)
        if entry is None:
            results.append({"name": name, "ok": False, "error": "未知工具"})
            continue
        if entry.get("needs_approval"):
            results.append({"name": name, "ok": False,
                            "error": "batch_tools 仅限只读工具（该工具需审批）"})
            continue
        r = _tr.dispatch(name, c.get("args") or {})
        results.append({"name": name, "ok": r.get("ok"), "result": r.get("result"),
                        "error": r.get("error")})
    return {"ok": True, "count": len(results), "results": results}


def tool_search(keyword: str) -> dict[str, Any]:
    """按关键词搜索工具清单（name/summary/分组匹配）。"""
    from gui import tool_registry as _tr

    kw = str(keyword or "").strip().lower()
    if not kw:
        return {"ok": False, "error": "keyword 为空"}
    m = _tr.runtime_manifest()
    hits = []
    for t in m["tools"]:
        blob = (t["name"] + " " + t.get("summary", "") + " " + t.get("group", "")).lower()
        if kw in blob:
            hits.append({"name": t["name"], "group": t["group"],
                         "summary": t.get("summary", "")[:100],
                         "needs_approval": t.get("needs_approval", False)})
    return {"ok": True, "keyword": kw, "count": len(hits), "hits": hits[:20]}


def session_summary(session_path: str = "") -> dict[str, Any]:
    """会话统计摘要：消息数/工具调用/验证率/主题词（从会话 JSON 读取）。"""
    path = Path(str(session_path or "").strip())
    if not path.is_file():
        return {"ok": False, "error": f"会话文件不存在: {session_path}"}
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        return {"ok": False, "error": f"JSON 解析失败: {e}"}
    msgs = doc.get("data", {}).get("messages", [])
    tools = defaultdict(int)
    for x in msgs:
        if x.get("t") == "tool":
            tools[x.get("name", "")] += 1
    ok_n = sum(1 for x in msgs if x.get("t") == "tool" and x.get("ok") is True)
    runs = ok_n + sum(1 for x in msgs if x.get("t") == "tool" and x.get("ok") is False)
    return {"ok": True, "name": doc.get("name", ""), "messages": len(msgs),
            "tool_runs": runs,
            "pass_rate": f"{round(ok_n / runs * 100)}%" if runs else "—",
            "top_tools": tools.most_common(5)}


def subagent(prompt: str = "") -> dict[str, Any]:
    """受限子任务（bridge._run_subagent 拦截实现；此处仅为直调兜底）。"""
    if not str(prompt or "").strip():
        return {"ok": False, "error": "prompt 为空"}
    return {"ok": False, "error": "subagent 须经理 agent 循环（bridge 拦截）"}


# ---- manifest 注入描述（tool_registry 引用）----
# needs_approval：三个写操作（注册/移除/安装）需要审批；list/read 只读。
DESKTOP_TOOLS: list[dict[str, Any]] = [
    {
        "name": "mcp_server_install", "group": "Agent 基建",
        "summary": "注册 MCP 服务器到本地配置（~/.sciforge-desktop/mcp_servers.json）。",
        "params": [
            {"name": "name", "type": "str", "required": True, "default": None,
             "desc": "服务器名（字母开头，字母/数字/_/-）。"},
            {"name": "command", "type": "str", "required": False, "default": "",
             "desc": "stdio 启动命令。"},
            {"name": "args", "type": "list", "required": False, "default": None,
             "desc": "启动参数列表。"},
            {"name": "env", "type": "dict", "required": False, "default": None,
             "desc": "环境变量 dict。"},
            {"name": "transport", "type": "str", "required": False, "default": "stdio",
             "desc": "stdio 或 http。"},
            {"name": "url", "type": "str", "required": False, "default": "",
             "desc": "http 传输的 URL。"},
        ],
        "needs_approval": True,
    },
    {
        "name": "mcp_server_list", "group": "Agent 基建",
        "summary": "列出已注册的 MCP 服务器。",
        "params": [],
        "needs_approval": False,
    },
    {
        "name": "mcp_server_remove", "group": "Agent 基建",
        "summary": "移除已注册的 MCP 服务器。",
        "params": [{"name": "name", "type": "str", "required": True, "default": None,
                    "desc": "服务器名。"}],
        "needs_approval": True,
    },
    {
        "name": "skill_install", "group": "Agent 基建",
        "summary": "安装 Skill（写 SKILL.md 到 ~/.sciforge-desktop/skills/<name>/）。",
        "params": [
            {"name": "name", "type": "str", "required": True, "default": None,
             "desc": "Skill 名（字母开头，字母/数字/_/-）。"},
            {"name": "description", "type": "str", "required": False, "default": "",
             "desc": "一句话描述。"},
            {"name": "content", "type": "str", "required": True, "default": None,
             "desc": "Skill 正文 Markdown。"},
        ],
        "needs_approval": True,
    },
    {
        "name": "skill_remove", "group": "Agent 基建",
        "summary": "移除已安装的 Skill。",
        "params": [{"name": "name", "type": "str", "required": True, "default": None,
                    "desc": "Skill 名。"}],
        "needs_approval": True,
    },
    {
        "name": "todo_write", "group": "Agent 基建",
        "summary": "写会话任务清单（[{content, status}]，持久到 ~/.sciforge-desktop/todo.json）。",
        "params": [{"name": "items", "type": "list", "required": True, "default": None,
                    "desc": "任务数组 [{content, status: pending|in_progress|done}]。"}],
        "needs_approval": False,
    },
    {
        "name": "todo_read", "group": "Agent 基建",
        "summary": "读会话任务清单。",
        "params": [],
        "needs_approval": False,
    },
    {
        "name": "question", "group": "Agent 基建",
        "summary": "向用户提问并等待文本回答（UI 弹出表单，回答回注给 agent）。",
        "params": [{"name": "question", "type": "str", "required": True, "default": None,
                    "desc": "要问用户的问题（含选项说明）。"}],
        "needs_approval": False,
    },
    {
        "name": "health_check", "group": "Agent 基建",
        "summary": "只读工具健康 ping（延迟与状态）。",
        "params": [],
        "needs_approval": False,
    },
    {
        "name": "error_history", "group": "Agent 基建",
        "summary": "工具失败历史查询（错误学习）。",
        "params": [{"name": "action", "type": "str", "required": False, "default": "list",
                    "desc": "list 或 similar（按签名查相似）。"},
                   {"name": "signature", "type": "str", "required": False, "default": "",
                    "desc": "签名（action=similar 时）。"}],
        "needs_approval": False,
    },
    {
        "name": "session_autosave", "group": "Agent 基建",
        "summary": "会话快照导出到 tool-output（防丢）。",
        "params": [{"name": "session_path", "type": "str", "required": True, "default": None,
                    "desc": "会话 JSON 路径。"}],
        "needs_approval": False,
    },
    {
        "name": "focus_set", "group": "Agent 基建",
        "summary": "设置会话工具白名单（空列表解除；agent 只能用子集）。",
        "params": [{"name": "tools", "type": "list", "required": True, "default": None,
                    "desc": "工具名列表。"}],
        "needs_approval": False,
    },
    {
        "name": "focus_get", "group": "Agent 基建",
        "summary": "读取当前工具白名单。",
        "params": [],
        "needs_approval": False,
    },
    {
        "name": "self_check", "group": "Agent 基建",
        "summary": "Agent 自检：工具/分组/存储/任务清单摘要。",
        "params": [],
        "needs_approval": False,
    },
    {
        "name": "notify", "group": "Agent 基建",
        "summary": "向用户发状态栏通知（info/ok/warn/err）。",
        "params": [
            {"name": "message", "type": "str", "required": True, "default": None,
             "desc": "通知内容。"},
            {"name": "level", "type": "str", "required": False, "default": "info",
             "desc": "info/ok/warn/err。"},
        ],
        "needs_approval": False,
    },
    {
        "name": "context_pack", "group": "Agent 基建",
        "summary": "当前上下文包：todo/MCP/Skill/截稿摘要（agent 恢复工作状态）。",
        "params": [],
        "needs_approval": False,
    },
    {
        "name": "batch_tools", "group": "Agent 基建",
        "summary": "批量顺序执行多个只读工具（写/审批类拒绝）。",
        "params": [{"name": "calls", "type": "list", "required": True, "default": None,
                    "desc": "[{name, args}]，≤20 个。"}],
        "needs_approval": False,
    },
    {
        "name": "tool_search", "group": "Agent 基建",
        "summary": "按关键词搜索工具清单（name/summary/分组）。",
        "params": [{"name": "keyword", "type": "str", "required": True, "default": None,
                    "desc": "关键词。"}],
        "needs_approval": False,
    },
    {
        "name": "session_summary", "group": "Agent 基建",
        "summary": "会话统计摘要（消息/工具/验证率/主题词）。",
        "params": [{"name": "session_path", "type": "str", "required": True, "default": None,
                    "desc": "会话 JSON 路径（~/.sciforge-desktop/sessions/）。"}],
        "needs_approval": False,
    },
    {
        "name": "subagent", "group": "Agent 基建",
        "summary": "派发受限子任务：独立 LLM 回合（只读科研工具，无 shell/write/edit/嵌套），返回总结。",
        "params": [{"name": "prompt", "type": "str", "required": True, "default": None,
                    "desc": "子任务的完整指令（自包含，子任务看不到当前对话）。"}],
        "needs_approval": False,
    },
]


# ---------- T38 Agent: tool_docs / memory_notes / context_budget ----------

def health_check() -> dict[str, Any]:
    """只读工具健康 ping：抽样执行 glob/read/skill_list，报告延迟与状态。"""
    import time as _t
    from gui import tool_registry as _tr

    probes = [("glob", {"pattern": "*.py"}), ("skill_list", {})]
    results = []
    for name, args in probes:
        t0 = _t.perf_counter()
        r = _tr.dispatch(name, args)
        results.append({"name": name, "ok": bool(r.get("ok")),
                        "ms": int((_t.perf_counter() - t0) * 1000)})
    return {"ok": all(r["ok"] for r in results), "probes": results}


def _norm_local(s):
    return " ".join(str(s or "").lower().split())


def error_history(action: str = "list", signature: str = "") -> dict[str, Any]:
    """错误学习：失败工具调用记录（perf.jsonl 中 ok=false）+ 相似签名查询。"""
    perf = _ROOT_DIR / "perf.jsonl"
    errs = []
    try:
        for ln in perf.read_text(encoding="utf-8").splitlines():
            try:
                e = json.loads(ln)
            except json.JSONDecodeError:
                continue
            if e.get("ok") is False:
                errs.append(e)
    except OSError:
        pass
    if action == "similar" and signature:
        sig = _norm_local(signature)
        sim = [e for e in errs if sig and _norm_local(str(e.get("name", ""))) in sig
               or sig in _norm_local(str(e.get("name", "")))]
        return {"ok": True, "count": len(sim), "errors": sim[-10:]}
    return {"ok": True, "count": len(errs), "errors": errs[-10:]}


def session_autosave(session_path: str) -> dict[str, Any]:
    """会话快照导出到 tool-output（时间戳副本，防丢）。"""
    src = Path(str(session_path or "").strip())
    if not src.is_file():
        return {"ok": False, "error": f"会话文件不存在: {session_path}"}
    out_dir = _ROOT_DIR / "tool-output"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    dst = out_dir / f"session-{src.stem}-{stamp}.json"
    try:
        dst.write_bytes(src.read_bytes())
    except OSError as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}
    return {"ok": True, "path": str(dst).replace("\\", "/")}


def focus_set(tools: list) -> dict[str, Any]:
    """会话工具白名单：限定 agent 可用工具子集（空列表=解除限定）。"""
    from gui import tool_registry as _tr

    names = [str(t).strip() for t in (tools or []) if str(t).strip()]
    m = _tr.runtime_manifest()
    known = {t["name"] for t in m["tools"]}
    unknown = [n for n in names if n not in known]
    if unknown:
        return {"ok": False, "error": f"未知工具: {unknown[:5]}"}
    path = _ROOT_DIR / "focus.json"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(names, ensure_ascii=False), encoding="utf-8")
    except OSError as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}
    return {"ok": True, "count": len(names), "tools": names}


def focus_get() -> dict[str, Any]:
    """读取当前白名单（空=不限定）。"""
    path = _ROOT_DIR / "focus.json"
    try:
        names = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        names = []
    return {"ok": True, "count": len(names), "tools": names,
            "active": bool(names)}


def tool_docs(name: str) -> dict[str, Any]:
    """工具完整文档：manifest 条目（参数/审批/分组/摘要）。"""
    from gui import tool_registry as _tr

    name = str(name or "").strip()
    e = _tr.tool_entry(name)
    if e is None:
        m = _tr.runtime_manifest()
        hints = [t["name"] for t in m["tools"] if name and name in t["name"]][:8]
        return {"ok": False, "error": f"未知工具: {name}" + (f"（相近：{hints}）" if hints else "")}
    return {"ok": True, "tool": e}


def memory_notes(action: str = "list", key: str = "", content: str = "") -> dict[str, Any]:
    """Agent 长期记忆笔记（~/.sciforge-desktop/notes.json）：list/add/del。"""
    path = _ROOT_DIR / "notes.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []
    except (OSError, json.JSONDecodeError):
        data = []
    action = str(action or "list").strip().lower()
    if action == "list":
        return {"ok": True, "count": len(data), "notes": data}
    if action == "add":
        if not str(key or "").strip() or not str(content or "").strip():
            return {"ok": False, "error": "key/content 必填"}
        data = [n for n in data if n.get("key") != str(key).strip()]
        data.append({"key": str(key).strip()[:60], "content": str(content)[:2000],
                     "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    elif action == "del":
        data = [n for n in data if n.get("key") != str(key).strip()]
    else:
        return {"ok": False, "error": "action 须为 list/add/del"}
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}
    return {"ok": True, "count": len(data), "notes": data}


def context_budget(messages: list) -> dict[str, Any]:
    """上下文预算估算：消息 token 近似（中文按字、英文按 4 字符）与阈值预警。"""
    if not messages:
        return {"ok": False, "error": "messages 为空"}
    total_chars = 0
    approx_tokens = 0
    for m in messages:
        t = str(m.get("text", "") if isinstance(m, dict) else m)
        cn = sum(1 for ch in t if "\u4e00" <= ch <= "\u9fff")
        other = len(t) - cn
        approx_tokens += cn + math.ceil(other / 4)
        total_chars += len(t)
    limit = 128000
    return {"ok": True, "messages": len(messages), "total_chars": total_chars,
            "approx_tokens": approx_tokens, "limit": limit,
            "pct": round(approx_tokens / limit * 100, 1),
            "verdict": ("接近上限，建议压缩" if approx_tokens > limit * 0.8
                        else "健康")}

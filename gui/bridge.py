"""QWebChannel 桥：把 registry / chat_log / session_store 暴露给前端（T15 Task 3）。

契约（plans/2026-10-11-t15-codex-ui.md 附录）：
- 信号 manifestReady / sessionsReady / sessionLoaded / appendEvent /
  stateChanged，payload 一律是 json.dumps(..., ensure_ascii=False) 字符串；
- appendEvent.kind: user | assistant_delta | assistant_text | tool_status |
  tool_card | approval | notice（本任务只用 tool_status / tool_card）；
- 槽 bootstrap() / runTool(name, args_json)（本任务范围，其余槽后续任务补）；
- 工具执行跑 QThreadPool，结果一律经信号回主线程，禁止工作线程直调 JS；
- 模块顶层零 PySide6 导入，沿用 main_window 的懒加载模式，
  未安装 PySide6 的环境可安全导入本模块。
"""

from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from gui import (
    chat_log,
    tool_registry,
)
from gui.approval import ApprovalGate
from sessions import project_store
from sessions import session_store


def _config_path() -> Path:
    """设置文件（monkeypatch 目标）。"""
    return Path.home() / ".sciforge-desktop" / "config.json"


def _load_cfg() -> dict | None:
    try:
        cfg = json.loads(_config_path().read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return cfg if isinstance(cfg, dict) and cfg.get("api_key") else None


def run_agent_turn_fn(cfg, manifest, history, tool_runner, on_event, interrupt, **kw):
    """LLM 循环入口（模块级钩子，测试可替换）。"""
    from gui.llm.loop import run_agent_turn
    return run_agent_turn(cfg, manifest, history, tool_runner, on_event, interrupt, **kw)


def _dumps(payload: Any) -> str:
    """跨桥 payload 统一序列化（ensure_ascii=False，防 GBK 乱码）。"""
    return json.dumps(payload, ensure_ascii=False, default=str)


def _first_line(text: Any) -> str:
    """取字符串首行（错误状态行只显示一行）。"""
    for line in str(text).splitlines():
        if line.strip():
            return line.strip()
    return "失败"


def _create_backend_class() -> type:
    """延迟导入 PySide6 并构造 Backend(QObject)（信号槽桥）。"""
    from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot

    class _ToolRunner(QRunnable):
        """在线程池里跑 dispatch，结果经 appendEvent 信号回主线程。

        信号从工作线程 emit 时 Qt 自动排队到接收者所在线程，
        因此这里不需要、也不能直接操作前端。
        """

        def __init__(self, backend: Backend, name: str, args: dict) -> None:
            super().__init__()
            self._backend = backend
            self._name = name
            self._args = args

        def run(self) -> None:
            started = time.perf_counter()
            res = tool_registry.dispatch(self._name, self._args)
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            self._backend.emit_tool_done(self._name, self._args, res, elapsed_ms)

    class _AgentRunner(QRunnable):
        """线程池里跑 LLM agent 循环（on_event 只 emit 信号）。"""

        def __init__(self, backend: Backend, cfg: dict, history: list) -> None:
            super().__init__()
            self._backend = backend
            self._cfg = cfg
            self._history = history

        def run(self) -> None:
            try:
                run_agent_turn_fn(
                    self._cfg, tool_registry.runtime_manifest(), self._history,
                    self._backend._run_tool_gated,
                    self._backend._on_llm_event,
                    self._backend._interrupt,
                )
            except Exception as e:  # noqa: BLE001 —— 循环外兜底
                self._backend.emit_event({"kind": "error", "text": str(e)})
                self._backend._set_busy(False)

    class Backend(QObject):
        """暴露给 QWebChannel 的后端对象（JS 侧 new QWebChannel(...).objects.backend）。"""

        manifestReady = Signal(str)
        sessionsReady = Signal(str)
        sessionLoaded = Signal(str)
        projectsReady = Signal(str)
        projectLoaded = Signal(str)
        searchResults = Signal(str)
        appendEvent = Signal(str)
        stateChanged = Signal(str)

        def __init__(self, parent: Any = None) -> None:
            super().__init__(parent)
            self._pool = QThreadPool(self)
            self._busy = False
            self._session_id: str | None = None
            self._gate = ApprovalGate()
            self._interrupt = threading.Event()
            self._last_call_id = ""
            self._current_project: str | None = None

        # ---- 内部：会话与事件 ----

        def _ensure_session(self, seed_text: str) -> None:
            """无会话时懒建（名字取种子文本前 20 字），并刷新前端会话列表。"""
            if self._session_id is not None:
                return
            seed = str(seed_text)
            name = seed[:20]
            self._session_id = session_store.create_session(name)
            if len(seed) > 20:
                # 名字被截断：提示可用 /new 重命名（不覆盖内容）
                self.emit_event({
                    "kind": "notice",
                    "text": "会话名已截断为「" + name + "」· 可用 /new 重建并自定义名称",
                })
            self.sessionsReady.emit(_dumps(session_store.list_sessions()))

        def _persist(self, entry: dict) -> None:
            """向当前会话追加一条消息（落库失败不影响前端渲染）。"""
            if self._session_id is None:
                return
            try:
                chat_log.append(self._session_id, entry)
            except (FileNotFoundError, ValueError, OSError):
                pass

        def emit_event(self, payload: dict) -> None:
            """发一条 appendEvent（payload 整体序列化）。"""
            self.appendEvent.emit(_dumps(payload))

        def emit_tool_done(self, name: str, args: dict, res: dict,
                           elapsed_ms: int) -> None:
            """工具跑完：先状态行，再工具卡片，最后落库（可被工作线程调用）。"""
            ok = bool(res.get("ok"))
            status = f"✓ 完成 · {elapsed_ms}ms" if ok else f"✗ {_first_line(res.get('error', ''))}"
            self.emit_event({"kind": "tool_status", "name": name, "status": status})
            card: dict[str, Any] = {
                "kind": "tool_card",
                "name": name,
                "args": args,
                "ok": ok,
                "ms": elapsed_ms,
            }
            if ok:
                card["result"] = res.get("result")
            else:
                card["error"] = res.get("error")
            self.emit_event(card)
            # 落库（delta 不落，成品才落）：成功记 result，失败记 error 文本
            self._ensure_session(name)
            self._persist(chat_log.new_entry(
                "tool", name=name, args=args, ok=ok,
                result=res.get("result") if ok else res.get("error"),
            ))
            self._set_busy(False)

        def _set_busy(self, value: bool) -> None:
            self._busy = value
            self.stateChanged.emit(_dumps({"busy": value}))

        # ---- 槽 ----

        @Slot()
        def bootstrap(self) -> None:
            """前端加载完成后拉取 manifest 与会话列表。"""
            self.manifestReady.emit(_dumps(tool_registry.runtime_manifest()))
            self.sessionsReady.emit(_dumps(session_store.list_sessions()))
            self.projectsReady.emit(_dumps(project_store.list_projects()))
            self._set_busy(False)

        @Slot(str, str)
        def runTool(self, name: str, args_json: str) -> None:
            """执行工具：args_json 为 JSON 字符串，结果经 appendEvent 异步回传。"""
            try:
                args = json.loads(args_json) if args_json.strip() else {}
                if not isinstance(args, dict):
                    raise ValueError("参数必须是 JSON 对象")
            except (ValueError, TypeError) as e:
                self.emit_event({"kind": "tool_status", "name": name,
                                 "status": f"✗ 参数解析失败: {e}"})
                return
            if tool_registry.tool_entry(name) is None:
                self.emit_event({"kind": "tool_status", "name": name,
                                 "status": f"✗ 未知工具: {name}"})
                return
            self.emit_event({"kind": "tool_status", "name": name,
                             "status": f"Running · {name}"})
            self._set_busy(True)
            self._pool.start(_ToolRunner(self, name, args))

        @Slot(str)
        def sendMessage(self, text: str) -> None:
            """用户消息：落库 → 有配置走 LLM 循环，无配置走本地模式提示。"""
            text = (text or "").strip()
            if not text:
                self.emit_event({"kind": "error", "text": "消息为空"})
                return
            self._ensure_session(text)
            # 课题自动绑定（T17-2）：有打开的课题且会话尚未绑定时自动归入
            if self._current_project and self._session_id:
                doc = project_store.get_project(self._current_project)
                if doc is not None and self._session_id not in doc.get("data", {}).get("session_ids", []):
                    try:
                        project_store.bind_session(self._current_project, self._session_id)
                        self._emit_project(self._current_project)
                    except (FileNotFoundError, ValueError, OSError):
                        pass  # 课题已删：不影响对话
            self._persist(chat_log.new_entry("user", text=text))
            self.emit_event({"kind": "user", "text": text})

            cfg = _load_cfg()
            if not cfg:
                self.emit_event({
                    "kind": "notice",
                    "text": "⌃, 配置模型后回车对话 · @ 直接调工具",
                })
                return

            history = self._recent_history()
            self._interrupt.clear()
            self._set_busy(True)
            self._pool.start(_AgentRunner(self, cfg, history))

        def _recent_history(self) -> list[dict]:
            """当前会话最近消息（LLM 上下文，截 100 条）。"""
            if self._session_id is None:
                return []
            msgs = chat_log.read(self._session_id)
            return msgs[-100:]

        def _run_tool_gated(self, name: str, args: dict) -> dict:
            """tool_runner：needs_approval 工具先过审批门（emit approval 事件）。

            T25-1：ask/allow/deny 三选一 + 「本会话都允许」记忆；
            T25-2：派发前先 emit 带 id 的 running tool_card（前端原地更新）；
            T25-3：subagent 由 bridge 拦截跑受限子回合；
            T25-5：拒绝走 CorrectedError 语义——反馈信息回给模型（非裸 declined）。
            """
            if name == "subagent":
                return self._run_subagent(args)
            if name == "question":
                return self._run_question(args)
            if name == "notify":
                msg = str((args or {}).get("message") or "").strip()
                level = str((args or {}).get("level") or "info")
                if msg:
                    self.emit_event({"kind": "tool_status", "name": "notify",
                                     "status": ("⚠ " if level in ("warn", "err") else "● ") + msg[:120]})
                return {"ok": True, "result": {"notified": bool(msg)}}
            # T41：focus 白名单——限定时 agent 只能调白名单内工具
            try:
                focus_p = Path.home() / ".sciforge-desktop" / "focus.json"
                if focus_p.is_file():
                    allowed = json.loads(focus_p.read_text(encoding="utf-8"))
                    if allowed and name not in allowed:
                        return {"ok": False, "error": (
                            f"{name} 不在会话白名单内（focus 限定 {len(allowed)} 个工具）。"
                            "可用 focus_set([]) 解除。")}
            except (OSError, json.JSONDecodeError):
                pass
            call_id = self._last_call_id or f"call-{name}-{int(time.time() * 1000)}"
            entry = tool_registry.tool_entry(name)
            if entry is not None and entry.get("needs_approval"):
                verdict = {"approved": True}
                # T37-16：写自家存储目录免审批（工作台自身数据）
                if name == "write" and ".sciforge-desktop" in str(args.get("path", "")):
                    verdict = {"approved": True, "auto": True}
                elif not self._gate.allowed_now().__contains__(name):
                    self.emit_event({"kind": "approval", "call_id": call_id, "name": name})
                    verdict = self._gate.request(call_id, name=name)
                if not verdict["approved"]:
                    declined = (
                        f"用户拒绝了本次 {name} 调用（审批门）。请勿原样重试同一工具与参数；"
                        "请基于已有信息继续作答，或先向用户说明需要该操作的原因再等待确认。")
                    self.emit_event({"kind": "tool_status", "name": name,
                                     "status": "✗ 已拒绝 · " + name})
                    self.emit_event({"kind": "tool_card", "id": call_id, "name": name,
                                     "args": args, "ok": False, "error": declined})
                    self._persist(chat_log.new_entry(
                        "tool", name=name, args=args, ok=False, result="declined by user"))
                    return {"ok": False, "error": declined}
            # T25-2：running 状态卡（ok: null 前端渲染为「运行中」，按 id 原地更新）
            self.emit_event({"kind": "tool_card", "id": call_id, "name": name,
                             "args": args, "ok": None})
            started = time.perf_counter()
            res = tool_registry.dispatch(name, args)
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            ok = bool(res.get("ok"))
            try:  # T32：性能档案（perf.jsonl，append）
                perf_path = Path.home() / ".sciforge-desktop" / "perf.jsonl"
                perf_path.parent.mkdir(parents=True, exist_ok=True)
                with perf_path.open("a", encoding="utf-8") as pf:
                    pf.write(json.dumps({"name": name, "ms": elapsed_ms,
                                         "ok": ok}) + "\n")
            except OSError:
                pass
            status = f"✓ 完成 · {elapsed_ms}ms" if ok else f"✗ {_first_line(res.get('error', ''))}"
            self.emit_event({"kind": "tool_status", "name": name, "status": status})
            self.emit_event({
                "kind": "tool_card", "id": call_id, "name": name, "args": args,
                "ok": ok, "ms": elapsed_ms,
                **({"result": res.get("result")} if ok else {"error": res.get("error")}),
            })
            self._persist(chat_log.new_entry(
                "tool", name=name, args=args, ok=ok,
                result=res.get("result") if ok else res.get("error"),
            ))
            return res

        def _run_question(self, args: dict) -> dict:
            """T28-B2：question——弹 UI 表单，阻塞等用户文本回答。"""
            q = str((args or {}).get("question") or "").strip()
            if not q:
                return {"ok": False, "error": "question 为空"}
            call_id = f"q-{int(time.time() * 1000)}"
            self.emit_event({"kind": "question", "call_id": call_id, "text": q})
            answer = self._gate.request_answer(call_id)
            self.emit_event({"kind": "tool_status", "name": "question",
                             "status": "✓ 用户已回答" if answer else "✗ 已跳过"})
            return {"ok": bool(answer), "result": {"answer": answer},
                    **({} if answer else {"error": "用户未回答"})}

        def _run_subagent(self, args: dict) -> dict:
            """T25-3：subagent——受限子回合（只读科研工具，无嵌套 subagent）。"""
            prompt = str((args or {}).get("prompt") or "").strip()
            if not prompt:
                return {"ok": False, "error": "prompt 为空"}
            started = time.perf_counter()
            self.emit_event({"kind": "tool_status", "name": "subagent",
                             "status": "● 子任务运行中"})
            child_manifest = {
                "tools": [t for t in tool_registry.runtime_manifest()["tools"]
                          if t["name"] not in ("subagent", "shell", "write", "edit")
                          and not t.get("needs_approval")],
            }
            history = [{"t": "user", "text": prompt}]
            collected: list[str] = []
            try:
                new_entries = run_agent_turn_fn(
                    self._cfg, child_manifest, history,
                    lambda n, a: {"ok": True, "result": tool_registry.dispatch(n, a)},
                    lambda ev: None, threading.Event(), max_rounds=8)
                collected = [e.get("text", "") for e in new_entries
                             if e.get("t") == "assistant"]
            except Exception as e:  # noqa: BLE001 —— 子任务失败转 error 结果
                return {"ok": False, "error": f"subagent 失败: {type(e).__name__}: {str(e)[:120]}"}
            final = "\n".join(t for t in collected if t.strip()).strip() or "（子任务无文本输出）"
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            self.emit_event({"kind": "tool_status", "name": "subagent",
                             "status": f"✓ 子任务完成 · {elapsed_ms}ms"})
            return {"ok": True, "result": {"summary": final[:4000], "ms": elapsed_ms}}

        def _on_llm_event(self, ev: tuple) -> None:
            """StreamEvent → appendEvent 映射（LLM 循环线程安全：只 emit 信号）。"""
            kind, payload = ev
            if kind == "delta":
                self.emit_event({"kind": "assistant_delta", "text": payload.get("text", "")})
            elif kind == "assistant_text":
                self.emit_event({"kind": "assistant_text", "text": payload.get("text", "")})
            elif kind == "tool_call":
                self._last_call_id = payload.get("id", "")
                self.emit_event({"kind": "notice", "text": f"调用工具 {payload.get('name', '')}…"})
            elif kind == "done":
                self.emit_event({"kind": "notice", "text": f"● 完成（{payload.get('reason', '')}）"})
                self._set_busy(False)
            elif kind == "error":
                self.emit_event({"kind": "error", "text": payload.get("message", "未知错误")})
                self._set_busy(False)

        @Slot(str, result=str)
        def exportProject(self, pid: str) -> str:
            """课题导出：元数据封面 + 绑定会话全部分段 → ~/Downloads。"""
            doc = project_store.get_project(pid)
            if doc is None:
                return "ERR: 未找到课题"
            lines = [f"# 课题 · {doc.get('name', '')}", ""]
            if doc.get("topic"):
                lines.append(f"> {doc['topic']}")
                lines.append("")
            lines.append(f"- 状态：{doc.get('status', '')}")
            lines.append(f"- 创建：{doc.get('created_at', '')}")
            lines.append("")
            for sid in doc.get("data", {}).get("session_ids", []):
                sess = session_store.load_session(sid)
                if sess is None:
                    continue
                lines.append(f"## 会话 · {sess.get('name', sid)}")
                lines.append("")
                for m in sess.get("data", {}).get("messages", []):
                    if m.get("t") == "user":
                        lines.append(f"**用户**：{m.get('text', '')}")
                    elif m.get("t") == "assistant":
                        lines.append(f"**助手**：{m.get('text', '')}")
                    elif m.get("t") == "tool":
                        ok = "✓" if m.get("ok") else "✗"
                        lines.append(f"**工具 {m.get('name', '')} {ok}**")
                        lines.append("```json")
                        body = json.dumps({"args": m.get("args"), "result": m.get("result")},
                                          ensure_ascii=False, default=str)
                        bl = body.splitlines()
                        if len(bl) > 400:
                            bl = bl[:400] + [f"…（另有 {len(bl) - 400} 行已截断）"]
                        lines.extend(bl)
                        lines.append("```")
                    lines.append("")
            out_dir = Path.home() / "Downloads"
            try:
                out_dir.mkdir(parents=True, exist_ok=True)
                out = out_dir / f"sciforge-project-{pid}.md"
                out.write_text("\n".join(lines), encoding="utf-8")
                return str(out)
            except OSError as e:
                return f"ERR: {e}"

        @Slot(str, str)
        def answerQuestion(self, call_id: str, text: str) -> None:
            """T28-B2：question 表单回填用户回答。"""
            self._gate.save_answer(call_id, str(text or "").strip())

        @Slot(str, bool, bool)
        def approve(self, call_id: str, ok: bool, always: bool = False) -> None:
            """审批裁决回填（T25-1：y 允许 / a 本会话都允许 / n 拒绝）。"""
            self._gate.approve(call_id, ok, always=always)

        @Slot(str)
        def saveSettings(self, settings_json: str) -> None:
            """设置写 ~/.sciforge-desktop/config.json（不存在则建目录）。"""
            try:
                cfg = json.loads(settings_json)
                if not isinstance(cfg, dict):
                    raise ValueError("settings 必须是 JSON 对象")
            except (ValueError, json.JSONDecodeError) as e:
                self.emit_event({"kind": "error", "text": f"设置解析失败: {e}"})
                return
            path = _config_path()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
            self.emit_event({"kind": "notice", "text": "✓ 设置已保存"})

        # ---- 论文工作台（T17-1）----

        @Slot(str)
        def openPaperPanel(self, discipline: str) -> None:
            """学科 → 论文工作台数据（体裁→章节、顶刊、formal_lean）。"""
            res = tool_registry.dispatch("get_discipline", {"name": discipline})
            if not res.get("ok"):
                self.emit_event({"kind": "error",
                                 "text": _first_line(res.get("error", "学科查询失败"))})
                return
            d = res.get("result") or {}
            self.emit_event({
                "kind": "paper_panel",
                "discipline": {
                    "name": d.get("name", discipline),
                    "paper_types": d.get("paper_types", {}),
                    "key_venues": d.get("key_venues", []),
                    "formal_lean": bool(d.get("formal_lean")),
                },
            })

        # ---- 课题工作区（T16-3）----

        def _emit_project(self, pid: str) -> None:
            """发 projectLoaded（含绑定会话的条目时间线）。"""
            doc = project_store.get_project(pid)
            if doc is None:
                self.emit_event({"kind": "error", "text": f"未找到课题: {pid}"})
                return
            timeline: list[dict] = []
            for sid in doc.get("data", {}).get("session_ids", []):
                try:
                    timeline.extend(chat_log.read(sid))
                except (ValueError, FileNotFoundError, OSError):
                    continue  # 绑定的会话已删/非法：跳过

            doc["data"]["timeline"] = timeline
            doc["data"]["timeline_count"] = len(timeline)
            self.projectsReady.emit(_dumps(project_store.list_projects()))
            self.projectLoaded.emit(_dumps(doc))

        @Slot(str, str)
        def newProject(self, name: str, topic: str = "") -> None:
            pid = project_store.create_project(name, topic=topic)
            self._current_project = pid
            self._emit_project(pid)

        @Slot(str)
        def openProject(self, pid: str) -> None:
            try:
                doc = project_store.get_project(pid)
            except ValueError:
                doc = None
            if doc is None:
                self.emit_event({"kind": "error", "text": f"未找到课题: {pid}"})
                return
            self._current_project = pid
            self._emit_project(pid)

        @Slot()
        def bindCurrentSession(self) -> None:
            if self._current_project and self._session_id:
                project_store.bind_session(self._current_project, self._session_id)
                self._emit_project(self._current_project)

        @Slot(str)
        def updateProject(self, pid: str, status: str = "", name: str = "", topic: str = "") -> None:
            try:
                project_store.update_project(
                    pid, status=status or None, name=name or None, topic=topic or None)
                self._emit_project(pid)
            except (FileNotFoundError, ValueError) as e:
                self.emit_event({"kind": "error", "text": str(e)})

        @Slot(str)
        def searchAll(self, query: str) -> None:
            """跨会话搜索：大小写不敏感匹配 user/assistant/tool 条目，上限 50 命中。"""
            query = (query or "").strip()
            if not query:
                self.emit_event({"kind": "error", "text": "查询为空"})
                return
            q = query.lower()
            hits: list[dict] = []
            total = 0
            for meta in session_store.list_sessions():
                doc = session_store.load_session(meta["session_id"])
                if doc is None:
                    continue
                for m in doc.get("data", {}).get("messages", []):
                    text = (m.get("text") or m.get("result")
                            or json.dumps(m.get("args", ""), ensure_ascii=False, default=str))
                    text = str(text)
                    if q in text.lower():
                        total += 1
                        if len(hits) < 50:
                            pos = text.lower().find(q)
                            snippet = text[max(0, pos - 30):pos + 60].replace("\n", " ")
                            hits.append({
                                "session_id": meta["session_id"],
                                "session_name": meta.get("name", ""),
                                "t": m.get("t", ""),
                                "snippet": ("…" if pos > 30 else "") + snippet + "…",
                            })
            self.searchResults.emit(_dumps({"query": query, "hits": hits, "total": total}))

        @Slot(str, result=str)
        def exportSession(self, session_id: str) -> str:
            """会话导出 Markdown（用户/助手/工具卡参数+结果截 400 行）。

            落盘 ~/Downloads/sciforge-export-<session_id>.md，返回文件路径；
            失败返回 "ERR: <原因>"。
            """
            try:
                doc = session_store.load_session(session_id)
            except ValueError:
                doc = None
            if doc is None:
                return "ERR: 未找到会话"
            lines = [f"# 会话导出 · {doc.get('name', '')}", ""]
            for m in doc.get("data", {}).get("messages", []):
                ts = m.get("ts", "")
                if m.get("t") == "user":
                    lines.append(f"## 用户 · {ts}")
                    lines.append(m.get("text", ""))
                elif m.get("t") == "assistant":
                    lines.append(f"## 助手 · {ts}")
                    lines.append(m.get("text", ""))
                elif m.get("t") == "tool":
                    lines.append(f"### 工具 {m.get('name', '')} · {'✓' if m.get('ok') else '✗'} · {ts}")
                    lines.append("```json")
                    body = json.dumps({"args": m.get("args"), "result": m.get("result")},
                                      ensure_ascii=False, default=str)
                    body_lines = body.splitlines()
                    if len(body_lines) > 400:
                        body_lines = body_lines[:400] + ["…（另有 %d 行已截断）" % (len(body_lines) - 400)]
                    lines.extend(body_lines)
                    lines.append("```")
                lines.append("")
            out_dir = Path.home() / "Downloads"
            try:
                out_dir.mkdir(parents=True, exist_ok=True)
                out = out_dir / f"sciforge-export-{session_id}.md"
                out.write_text("\n".join(lines), encoding="utf-8")
                return str(out)
            except OSError as e:
                return f"ERR: {e}"

        @Slot(result=str)
        def getSettings(self) -> str:
            try:
                cfg = json.loads(_config_path().read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                cfg = {}
            return _dumps(cfg if isinstance(cfg, dict) else {})

        @Slot(str)
        def newSession(self, name: str) -> None:
            """新建会话：切走当前会话，前端清空重放空列表。"""
            self._gate.reset_session()  # T25-1：换会话清「本会话都允许」
            self._session_id = session_store.create_session((name or "").strip()[:20] or "新对话")
            sessions = session_store.list_sessions()
            self.sessionsReady.emit(_dumps(sessions))
            self.sessionLoaded.emit(_dumps({
                "session_id": self._session_id,
                "name": (name or "").strip() or "新对话",
                "messages": [],
            }))

        @Slot(str)
        def loadSession(self, session_id: str) -> None:
            """加载历史会话：全量 messages 发给前端重放（与实时渲染同一函数）。"""
            try:
                doc = session_store.load_session(session_id)
            except ValueError:
                doc = None
            if doc is None:
                self.emit_event({"kind": "error", "text": f"未找到会话: {session_id}"})
                return
            self._gate.reset_session()  # T25-1：换会话清「本会话都允许」
            self._session_id = session_id
            self.sessionsReady.emit(_dumps(session_store.list_sessions()))
            self.sessionLoaded.emit(_dumps({
                "session_id": session_id,
                "name": doc.get("name", ""),
                "messages": doc.get("data", {}).get("messages", []),
            }))

        # ---- 辅助 ----

        def wait_for_idle(self, msec: int = 30000) -> bool:
            """等待线程池排空（测试与关闭前用）。"""
            return self._pool.waitForDone(msec)

        @property
        def busy(self) -> bool:
            """当前是否有工具在跑（状态行用）。"""
            return self._busy

    return Backend


class Backend:
    """桥门面（QObject 子类，PySide6 懒加载）。

    首次实例化时才导入 PySide6 并创建真正的信号槽类，
    因此本模块可在未安装 PySide6 的环境中安全导入。
    """

    _impl: type | None = None

    def __new__(cls, *args: Any, **kwargs: Any) -> Any:
        if cls._impl is None:
            cls._impl = _create_backend_class()
        return cls._impl(*args, **kwargs)

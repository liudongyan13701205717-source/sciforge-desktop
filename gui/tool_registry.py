"""工具注册表：manifest 加载 + 参数校验清洗 + dispatch（T15 Task 3）。

dispatch 契约：{"ok": True, "result": Any} | {"ok": False, "error": str}。
- 未知工具 / 缺必填参 / 类型不符 → ok False，error 恒为 str；
- 工具函数抛异常 → error 为 "ExcName: message"；
- 返回不可 JSON 序列化对象 → result 回落 repr 字符串，仍 ok True；
- 可序列化结果回环为纯 JSON 结构（dataclass/Path/set/Enum 均先转换），
  保证下游 QWebChannel 信号与 json.dumps 能安全搬运；
- 参数按 manifest 清洗：未知参数丢弃，缺省参数由实现侧默认值补齐。
"""

from __future__ import annotations

import dataclasses
import enum
import json
import sys
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from gui import agent_ext
from gui import tool_impls_gen as impls

_DESKTOP_SOURCE = "desktop-local"


def _resource_root() -> Path:
    """资源根：开发态=仓库根；冻结态=exe 同级的 _internal（add-data 落点）。"""
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", ""))  # onefile 解压根
        if base.is_dir():
            return base
        return Path(sys.executable).resolve().parent / "_internal"  # onedir
    return REPO_ROOT


DEFAULT_MANIFEST = _resource_root() / "gui" / "web" / "tools_manifest.json"

_PY_TYPES: dict[str, tuple[type, ...]] = {
    "str": (str,),
    "int": (int,),
    "float": (int, float),
    "bool": (bool,),
    "list": (list,),
    "dict": (dict,),
    "Any": (object,),
}

_manifest_cache: dict | None = None
_cache_store: dict = {}  # T37-15：只读工具结果缓存 {key: (ts, result)}
_UNCACHEABLE = {"web_fetch", "web_search", "read", "fs_read", "time", "random"}


def load_manifest(path: Path | None = None) -> dict:
    """加载 tools_manifest.json（默认仓内 gui/web/ 下）。"""
    p = path or DEFAULT_MANIFEST
    return json.loads(p.read_text(encoding="utf-8"))


def _manifest() -> dict:
    """加载 manifest（进程内缓存）+ 注入桌面专有 Agent 基建工具。"""
    global _manifest_cache
    if _manifest_cache is None:
        doc = load_manifest()
        names = {t["name"] for t in doc["tools"]}
        injected = [
            {**t, "source_commit": _DESKTOP_SOURCE}
            for t in agent_ext.DESKTOP_TOOLS if t["name"] not in names
        ]
        doc["tools"] = doc["tools"] + injected
        doc["count"] = len(doc["tools"])
        _manifest_cache = doc
    return _manifest_cache


def runtime_manifest() -> dict:
    """运行时 manifest（core + 桌面专有注入）。bridge 发给前端与 agent 循环用这份。"""
    return _manifest()


def tool_entry(name: str) -> dict | None:
    """按名字取 manifest 条目；不存在返回 None。"""
    return next((t for t in _manifest()["tools"] if t["name"] == name), None)


def _check_type(name: str, value: Any, expected: str) -> str | None:
    types = _PY_TYPES.get(expected)
    if types is None:
        return f"参数类型错误: {name} 未知类型 {expected}"
    # bool 是 int 子类；int/bool 互不冒充
    if expected == "int" and isinstance(value, bool):
        return f"参数类型错误: {name} 期望 int，得到 bool"
    if expected == "bool" and not isinstance(value, bool):
        return f"参数类型错误: {name} 期望 bool，得到 {type(value).__name__}"
    if not isinstance(value, types):
        return (f"参数类型错误: {name} 期望 {expected}，"
                f"得到 {type(value).__name__}")
    return None


def _json_default(obj: Any) -> Any:
    """把工具结果里常见的非 JSON 原生类型转成可序列化形式。

    认不出的类型抛 TypeError，让上层走 repr 回落——契约要求只有真正
    不可序列化的对象才降级为字符串。
    """
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return dataclasses.asdict(obj)
    if isinstance(obj, Path):
        return str(obj)
    if isinstance(obj, enum.Enum):
        return obj.value
    if isinstance(obj, (set, frozenset)):
        return list(obj)
    raise TypeError(f"不可 JSON 序列化: {type(obj).__name__}")


def _roundtrip(result: Any) -> Any:
    """序列化后再解析回纯 JSON 结构；失败抛 TypeError 由调用方回落 repr。"""
    return json.loads(json.dumps(result, ensure_ascii=False, default=_json_default))


def dispatch(name: str, args: dict) -> dict:
    """按 manifest 校验/清洗参数后调用 gui.tool_impls_gen 同名实现。"""
    entry = tool_entry(name)
    if entry is None:
        return {"ok": False, "error": f"未知工具: {name}"}
    if not isinstance(args, dict):
        return {"ok": False, "error": f"参数必须为 dict，得到 {type(args).__name__}"}

    spec = {p["name"]: p for p in entry["params"]}
    cleaned: dict[str, Any] = {}
    for key, value in args.items():
        if key not in spec:
            continue  # 清洗：丢弃未知参数
        err = _check_type(key, value, spec[key]["type"])
        if err:
            return {"ok": False, "error": err}
        cleaned[key] = value
    for pname, pspec in spec.items():
        if pspec["required"] and pname not in cleaned:
            return {"ok": False, "error": f"缺少必填参数: {pname}"}

    fn = getattr(agent_ext, name, None)
    if not callable(fn):
        fn = getattr(impls, name, None)
    if not callable(fn):
        return {"ok": False, "error": f"工具实现缺失: {name}"}
    # T37-15：只读工具 TTL 缓存（60s，同参数直接回缓存）
    global _cache_store
    entry_meta = tool_entry(name)
    cacheable = (entry_meta is not None and not entry_meta.get("needs_approval")
                 and name not in _UNCACHEABLE)
    cache_key = None
    if cacheable:
        args_json = json.dumps(cleaned, ensure_ascii=False, sort_keys=True, default=str)
        cache_key = name + ":" + args_json
    if cache_key:
        hit = _cache_store.get(cache_key)
        if hit is not None and time.time() - hit[0] < 60:
            return {"ok": True, "result": hit[1], "cached": True}
    try:
        result = fn(**cleaned)
    except Exception as first_err:  # noqa: BLE001 — T37-22 只读失败自动重试一次
        if cacheable:
            try:
                result = fn(**cleaned)
            except Exception as e:  # noqa: BLE001
                return {"ok": False, "error": f"{type(e).__name__}: {e}"}
        else:
            return {"ok": False, "error": f"{type(first_err).__name__}: {first_err}"}
    try:
        result = _roundtrip(result)
    except (TypeError, ValueError):
        result = repr(result)
    if cache_key:
        _cache_store[cache_key] = (time.time(), result)
        if len(_cache_store) > 300:
            for k in list(_cache_store)[:100]:
                _cache_store.pop(k, None)
    return {"ok": True, "result": result}

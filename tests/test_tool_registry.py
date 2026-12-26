"""tool_registry 测试（T15 Task 3）。

离线安全：只用 list_disciplines（本地 registry）与 monkeypatch，
其余工具的副作用测试全部经 patch 规避真实执行。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from gui import tool_impls_gen as impls
import pytest
from gui import tool_registry as reg


@pytest.fixture(autouse=True)
def _clear_cache():
    """T37 缓存跨测试隔离。"""
    reg._cache_store.clear()
    yield
    reg._cache_store.clear()


def test_load_manifest_default():
    doc = reg.load_manifest()
    assert doc["count"] == 233
    assert len(doc["tools"]) == 233
    for t in doc["tools"]:
        assert set(t) >= {"name", "group", "summary", "params",
                          "needs_approval", "source_commit"}
        for p in t["params"]:
            assert set(p) == {"name", "type", "required", "default", "desc"}


def test_load_manifest_custom_path(tmp_path):
    doc = {"count": 1, "tools": [{"name": "x", "group": "其他", "summary": "s",
                                  "params": [], "needs_approval": False,
                                  "source_commit": "c"}]}
    p = tmp_path / "m.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    assert reg.load_manifest(p)["count"] == 1


def test_dispatch_ok_offline():
    res = reg.dispatch("list_disciplines", {})
    assert res["ok"] is True
    assert isinstance(res["result"], (dict, list))


def test_dispatch_result_is_pure_json():
    # 真实工具结果回环成纯 JSON：dataclass 等非原生类型不得残留，
    # 否则 QWebChannel 信号与 json.dumps 搬运时会炸。
    res = reg.dispatch("list_disciplines", {})
    assert res["ok"] is True
    payload = res["result"]
    assert isinstance(payload, dict)
    assert payload["ok"] is True
    names = payload["disciplines"]
    assert isinstance(names, list) and names
    assert all(isinstance(n, (str, dict)) for n in names)
    json.dumps(payload, ensure_ascii=False)  # 不得抛


def test_dispatch_chinese_roundtrip():
    res = reg.dispatch("list_disciplines", {"domain": "工学"})
    assert res["ok"] is True
    text = json.dumps(res["result"], ensure_ascii=False)
    assert isinstance(text, str)
    assert "\ufffd" not in text


def test_dispatch_unknown_tool():
    res = reg.dispatch("no_such_tool", {})
    assert res["ok"] is False
    assert isinstance(res["error"], str)
    assert "no_such_tool" in res["error"]


def test_dispatch_missing_required():
    res = reg.dispatch("batch_ref_export", {})
    assert res["ok"] is False
    assert "text" in res["error"]


def test_dispatch_type_mismatch():
    res = reg.dispatch("batch_ref_export", {"text": 123})
    assert res["ok"] is False
    assert "text" in res["error"]


def test_dispatch_extra_args_dropped():
    res = reg.dispatch("list_disciplines", {"domain": "", "bogus": 1})
    assert res["ok"] is True


def test_dispatch_tool_raises_valueerror(monkeypatch):
    def _boom(**_kw):
        raise ValueError("坏参")
    monkeypatch.setattr(impls, "list_disciplines", _boom)
    res = reg.dispatch("list_disciplines", {})
    assert res == {"ok": False, "error": "ValueError: 坏参"}


def test_dispatch_non_serializable_fallback(monkeypatch):
    def _obj(**_kw):
        return {"obj": object()}
    monkeypatch.setattr(impls, "list_disciplines", _obj)
    res = reg.dispatch("list_disciplines", {})
    assert res["ok"] is True
    assert isinstance(res["result"], str)
    assert "object object at" in res["result"]

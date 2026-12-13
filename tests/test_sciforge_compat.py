"""sciforge 兼容垫片测试（T15 Task 3）。

覆盖：名字映射表、模块/类身份同一性、模块属性不被别名 spec 覆写、
两种导入顺序、查找器边界（非 sciforge 名字 / 不存在的目标）、
以及经垫片跑通真实工具 dispatch 的端到端链路。
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

import sciforge  # noqa: E402
from sciforge import map_name  # noqa: E402


@pytest.mark.parametrize(
    ("fullname", "expected"),
    [
        ("sciforge", "core"),
        ("sciforge.core", "core"),
        ("sciforge.core.model", "core.model"),
        ("sciforge.core.parse.pdf", "core.parse.pdf"),
        ("sciforge.disciplines", "core.disciplines"),
        ("sciforge.disciplines.base", "core.disciplines.base"),
        ("sciforge.science.api", "core.science.api"),
        ("sciforge.research.lit", "core.research.lit"),
        ("core", None),
        ("core.disciplines", None),
        ("sciforge_desktop", None),
        ("json", None),
        ("", None),
    ],
)
def test_map_name(fullname, expected):
    assert map_name(fullname) == expected


def test_finder_installed_first_and_idempotent():
    finders = [f for f in sys.meta_path if type(f).__name__ == "_AliasFinder"]
    assert len(finders) == 1
    assert sys.meta_path[0] is finders[0]
    sciforge.install()
    assert len([f for f in sys.meta_path if type(f).__name__ == "_AliasFinder"]) == 1


def test_finder_ignores_foreign_names():
    from sciforge import _AliasFinder

    finder = _AliasFinder()
    assert finder.find_spec("json") is None
    assert finder.find_spec("core.disciplines") is None


def test_module_identity_same_object():
    import core.disciplines.base as direct

    alias = importlib.import_module("sciforge.disciplines.base")
    assert alias is direct
    assert sys.modules["sciforge.disciplines.base"] is direct


def test_symbol_identity_same_object():
    from core.disciplines.base import Discipline as direct_cls
    from sciforge.disciplines.base import Discipline as alias_cls

    assert alias_cls is direct_cls


def test_package_alias_keeps_path_and_package_attrs():
    import core.disciplines as pkg
    alias = importlib.import_module("sciforge.disciplines")

    assert alias is pkg
    # 别名 spec 不得覆写 core 模块自身属性，否则相对导入会解析错位置。
    assert pkg.__name__ == "core.disciplines"
    assert pkg.__package__ == "core.disciplines"
    assert pkg.__path__


def test_module_alias_keeps_file_and_name():
    import core.write.doc as mod
    alias = importlib.import_module("sciforge.write.doc")

    assert alias is mod
    assert mod.__name__ == "core.write.doc"
    assert mod.__package__ == "core.write"
    assert mod.__file__.endswith("core\\write\\doc.py")


def test_anchor_flatten_mapping():
    # 源 sciforge/core/ 被拍平进桌面 core/ 根：sciforge.core 与 sciforge.core.model
    # 都必须是 core 命名空间下的对象。
    import core as base
    import core.model as model

    assert importlib.import_module("sciforge.core") is base
    assert importlib.import_module("sciforge.core.model") is model
    from sciforge.core import model as from_import_model

    assert from_import_model is model


def test_reverse_import_order_same_object():
    # core 先加载、sciforge 后加载（以及反向）都必须拿到同一对象。
    import core.review.validators as v1
    import sciforge.review.validators as v2

    assert v1 is v2
    assert sys.modules["core.review.validators"] is sys.modules["sciforge.review.validators"]


def test_missing_target_raises_module_not_found():
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("sciforge.no_such_module_here")


def test_dispatch_through_shim_end_to_end():
    # 端到端：tool_registry -> tool_impls_gen -> core.* -> 垫片 -> core.*。
    from gui import tool_registry as reg

    result = reg.dispatch("list_disciplines", {})
    assert result["ok"] is True
    # registry 会把 dataclass 等非原生类型回环成纯 JSON，这里断言链路真的跑通。
    payload = result["result"]
    assert isinstance(payload, dict)
    assert payload["ok"] is True
    assert isinstance(payload["disciplines"], list)
    assert payload["disciplines"]

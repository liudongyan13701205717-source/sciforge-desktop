"""sciforge 兼容垫片：把源仓的 sciforge.* 绝对导入转接到桌面仓的 core.* 投影。

背景：``core/`` 是源仓核心库的逐字节投影（scripts/sync_core.py 要求投影文件与源
文件逐字节相同，因此不能改写投影内部的 import 行）。投影代码里写死了
``from sciforge.xxx import ...``，而桌面 venv 并未安装 sciforge 包，这些导入在
桌面仓会直接失败。方案选型与取舍见 docs/architecture/core-sync.md 第 7 节
（方案 A：在 core/ 之外建 sciforge 兼容包，转调 core.*）。

名字映射（与 sync_core.py 的投影布局一致）：：

    sciforge            -> core
    sciforge.core       -> core          （源 sciforge/core/ 被拍平进 core/ 根）
    sciforge.core.X     -> core.X
    sciforge.<子包>     -> core.<子包>
    sciforge.<子包>.X   -> core.<子包>.X

设计要点：``sciforge.X`` 与 ``core.X`` 必须是**同一个模块对象**。若各加载一份，
类对象、注册表、单例都会分裂，``isinstance`` 判断和跨模块状态共享都会失效。因此
本包用 meta path finder 惰性转接：``sciforge.*`` 的 spec 由别名 loader 产生，
loader 直接导入已映射的 ``core.*`` 模块并把该对象交还导入机制，``sys.modules``
下两个名字指向同一对象，``core.*`` 的模块体只执行一次。
"""

from __future__ import annotations

import importlib
import importlib.abc
import importlib.util
import sys

__all__ = ["install", "map_name"]

_ALIAS = "sciforge"
_BASE = "core"


def map_name(fullname: str) -> str | None:
    """把 ``sciforge.*`` 模块名映射为桌面仓 ``core.*`` 模块名；不相关返回 ``None``。"""
    if fullname == _ALIAS:
        return _BASE
    if not fullname.startswith(_ALIAS + "."):
        return None
    rest = fullname[len(_ALIAS) + 1 :].split(".")
    if rest and rest[0] == _BASE:
        rest = rest[1:]
    return ".".join([_BASE, *rest])


class _AliasLoader(importlib.abc.Loader):
    """按映射名导入真正的 ``core.*`` 模块，让 ``sciforge.*`` 复用同一对象。"""

    def __init__(self, target: str) -> None:
        self._target = target

    def create_module(self, spec):
        # 交还已加载的 core 模块本体：导入机制会把 sys.modules[spec.name] 指向它，
        # 于是 sciforge.X 与 core.X 是同一对象，模块体不会执行两次。
        return importlib.import_module(self._target)

    def exec_module(self, module) -> None:
        # create_module 已通过 import_module 执行完目标模块体，这里不能再执行一遍。
        return None


class _AliasFinder(importlib.abc.MetaPathFinder):
    """惰性别名查找器：只处理 ``sciforge.*``，其余交给默认查找链。"""

    def find_spec(self, fullname, path=None, target=None):
        mapped = map_name(fullname)
        if mapped is None:
            return None
        return importlib.util.spec_from_loader(fullname, _AliasLoader(mapped))


def install() -> None:
    """把别名查找器插到 ``sys.meta_path`` 最前（幂等）。

    必须早于 PathFinder：``import sciforge.disciplines`` 时，导入机制会先导入父包
    ``sciforge``，再向 ``sciforge.__path__`` 要子模块；若由 PathFinder 处理，磁盘上
    只有 ``core/`` 而没有 ``sciforge/`` 目录，查找必然失败。
    """
    if any(isinstance(f, _AliasFinder) for f in sys.meta_path):
        return
    sys.meta_path.insert(0, _AliasFinder())


install()

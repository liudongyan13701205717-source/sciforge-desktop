"""主题对比度测试（T15 Task 4）。

从 gui/web/app.css 抽取两套令牌——`:root`（暗，默认）与
`[data-theme="light"]`（亮）——按 WCAG 2.x 相对亮度公式计算对比度：

- fg / accent / green / red / magenta 对 bg 与 panel 均 ≥ 4.5:1；
- dim 对 bg 与 panel 均 ≥ 3.0:1。

两套主题都测；语义色不得随主题漂移（各主题内独立满足，不跨主题比）。
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
CSS_PATH = REPO_ROOT / "gui" / "web" / "app.css"

# 语义色 → 最低对比度（WCAG AA：正文 4.5，大字/次要 3.0）
MIN_RATIOS = {
    "fg": 4.5,
    "accent": 4.5,
    "green": 4.5,
    "red": 4.5,
    "magenta": 4.5,
    "dim": 3.0,
}
BACKGROUNDS = ("bg", "panel")

_TOKEN_RE = re.compile(r"--([a-z0-9-]+)\s*:\s*(#[0-9a-fA-F]{6})\s*;")
_ROOT_RE = re.compile(r":root\s*\{(.*?)\}", re.DOTALL)
_LIGHT_RE = re.compile(r'\[data-theme="light"\]\s*\{(.*?)\}', re.DOTALL)


def _hex_to_rgb(value: str) -> tuple[float, float, float]:
    """#rrggbb → 0..1 的 sRGB 三元组。"""
    v = value.lstrip("#")
    return (int(v[0:2], 16) / 255, int(v[2:4], 16) / 255, int(v[4:6], 16) / 255)


def _relative_luminance(rgb: tuple[float, float, float]) -> float:
    """WCAG 2.x 相对亮度。"""
    channels = []
    for c in rgb:
        c = c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        channels.append(c)
    r, g, b = channels
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a: str, b: str) -> float:
    """两个 #rrggbb 颜色之间的对比度。"""
    la = _relative_luminance(_hex_to_rgb(a))
    lb = _relative_luminance(_hex_to_rgb(b))
    lighter, darker = max(la, lb), min(la, lb)
    return (lighter + 0.05) / (darker + 0.05)


def _tokens(block: str) -> dict[str, str]:
    return {name: value for name, value in _TOKEN_RE.findall(block)}


@pytest.fixture(scope="module")
def themes() -> dict[str, dict[str, str]]:
    """从 app.css 抽出暗（默认）与亮两套令牌。"""
    css = CSS_PATH.read_text(encoding="utf-8")
    dark = _ROOT_RE.search(css)
    light = _LIGHT_RE.search(css)
    assert dark, "app.css 缺少 :root 令牌块"
    assert light, 'app.css 缺少 [data-theme="light"] 令牌块'
    return {"dark": _tokens(dark.group(1)), "light": _tokens(light.group(1))}


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_required_tokens_present(themes, theme):
    tokens = themes[theme]
    missing = [k for k in (*MIN_RATIOS, *BACKGROUNDS, "border") if k not in tokens]
    assert not missing, f"{theme} 主题缺少令牌: {missing}"


@pytest.mark.parametrize("theme", ["dark", "light"])
@pytest.mark.parametrize("name", sorted(MIN_RATIOS))
@pytest.mark.parametrize("bg", BACKGROUNDS)
def test_semantic_contrast(themes, theme, name, bg):
    ratio = _contrast(themes[theme][name], themes[theme][bg])
    assert ratio >= MIN_RATIOS[name], (
        f"{theme}: {name}({themes[theme][name]}) 对 {bg}"
        f"({themes[theme][bg]}) 对比度 {ratio:.2f} < {MIN_RATIOS[name]}"
    )


@pytest.mark.parametrize("theme", ["dark", "light"])
@pytest.mark.parametrize("g", [f"g{i}" for i in range(1, 9)])
@pytest.mark.parametrize("bg", BACKGROUNDS)
def test_group_palette_contrast(themes, theme, g, bg):
    """T16-4 分组色板：每组色对 panel/bg 至少 3.0（色点是装饰+辨识，dim 级即可）。"""
    tokens = themes[theme]
    assert g in tokens, f"{theme} 缺少 {g}"
    ratio = _contrast(tokens[g], tokens[bg])
    assert ratio >= 3.0, f"{theme}: {g}({tokens[g]}) 对 {bg} {ratio:.2f} < 3.0"


def test_dark_and_light_differ(themes):
    """两主题不能是同一套色值（否则其中一套必然对比度不足）。"""
    for token in BACKGROUNDS:
        assert themes["dark"][token] != themes["light"][token], (
            f"{token} 在暗/亮主题中相同"
        )

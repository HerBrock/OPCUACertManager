"""The brand theme: palette contrast and the sv-ttk sprite sheets."""

from __future__ import annotations

import contextlib
from pathlib import Path

import pytest

from opcuacertmanager.ui import theme


def _luminance(color: str) -> float:
    channels = [int(color[index : index + 2], 16) / 255 for index in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(first: str, second: str) -> float:
    high, low = sorted((_luminance(first), _luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


@pytest.mark.parametrize("palette", [theme.LIGHT, theme.DARK], ids=["light", "dark"])
def test_text_contrast_is_at_least_4_5(palette: theme.Palette) -> None:
    pairs = [
        (palette.text, palette.background),
        (palette.text, palette.surface),
        (palette.text, palette.sidebar),
        (palette.text, palette.selection),
        (palette.muted, palette.surface),
        (palette.muted, palette.sidebar),
        (palette.accent_text, palette.accent),
        (palette.success, palette.background),
        (palette.error, palette.background),
    ]
    for foreground, background in pairs:
        assert contrast(foreground, background) >= 4.5, (palette.name, foreground, background)


def test_brand_sprites_match_sv_ttk() -> None:
    sv_ttk = pytest.importorskip("sv_ttk")
    tk = pytest.importorskip("tkinter")
    stock_dir = Path(sv_ttk.__file__).with_name("theme")
    try:
        root = tk.Tk()
    except tk.TclError as error:
        pytest.skip(f"No display available: {error}")
    try:
        for name in ("light", "dark"):
            ours = tk.PhotoImage(master=root, file=str(theme.SPRITE_DIR / f"spritesheet_{name}.png"))
            stock = tk.PhotoImage(master=root, file=str(stock_dir / f"spritesheet_{name}.png"))
            assert (ours.width(), ours.height()) == (stock.width(), stock.height())
        assert theme._sv_ttk_loaded(root)
        theme.apply_theme(root, "dark")
        assert ttk_theme(root) == "sun-valley-dark"
        theme.apply_theme(root, "light")
        assert ttk_theme(root) == "sun-valley-light"
    finally:
        with contextlib.suppress(tk.TclError):
            root.destroy()


def ttk_theme(root) -> str:
    from tkinter import ttk

    return ttk.Style(root).theme_use()


def test_resolve_mode() -> None:
    assert theme.resolve_mode("dark") == "dark"
    assert theme.resolve_mode("light") == "light"
    assert theme.resolve_mode("system") in ("light", "dark")

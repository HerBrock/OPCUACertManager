"""
Central look and feel of the application.

Every colour, font, and spacing value of the user interface lives here, so the
visual redesign (docs/UI_MODERNIZATION_PLAN.md) changes this module instead of
every window. Windows and views use the named ttk styles below and register
classic Tk widgets (``Text``, ``Listbox``, ``Canvas``) with
:func:`register_widget`, so a theme change recolours everything at once.

The brand colours are violet ``#6D28D9`` and cyan blue ``#5DD4F0``.
"""

from __future__ import annotations

import sys
import tkinter as tk
import tkinter.font as tkfont
import weakref
from dataclasses import dataclass
from tkinter import ttk

THEME_MODES = ("system", "light", "dark")
DEFAULT_MODE = "system"

# Named styles used by the windows. Keep this list short and semantic.
TITLE = "Title.TLabel"
HEADING = "Heading.TLabel"
MUTED = "Muted.TLabel"
SUCCESS = "Success.TLabel"
ERROR = "Error.TLabel"
ACCENT_BUTTON = "Accent.TButton"
CARD = "Card.TFrame"

# Spacing in pixels.
PAD_SMALL = 4
PAD = 8
PAD_LARGE = 16


@dataclass(frozen=True)
class Palette:
    """Colours of one theme."""

    name: str
    background: str  # window background
    surface: str  # cards, entries, tables
    text: str
    muted: str
    border: str
    accent: str  # brand violet, or its light variant on dark backgrounds
    accent_text: str  # text on the accent colour
    highlight: str  # brand cyan blue
    highlight_text: str  # text on the highlight colour
    selection: str
    success: str
    warning: str
    error: str


LIGHT = Palette(
    name="light",
    background="#F6F6F9",
    surface="#FFFFFF",
    text="#1F2328",
    muted="#59636E",
    border="#D0D7DE",
    accent="#6D28D9",
    accent_text="#FFFFFF",
    highlight="#5DD4F0",
    highlight_text="#0F172A",
    selection="#E4DAFB",
    success="#15803D",
    warning="#B45309",
    error="#B91C1C",
)

DARK = Palette(
    name="dark",
    background="#0F172A",
    surface="#1E293B",
    text="#E6E6EA",
    muted="#A0A6B2",
    border="#334155",
    accent="#A78BFA",
    accent_text="#0F172A",
    highlight="#5DD4F0",
    highlight_text="#0F172A",
    selection="#4C1D95",
    success="#4ADE80",
    warning="#FBBF24",
    error="#F87171",
)

PALETTES = {"light": LIGHT, "dark": DARK}

_registered: weakref.WeakSet[tk.Misc] = weakref.WeakSet()
_current: Palette = LIGHT
_fonts: dict[str, tkfont.Font] = {}


def system_prefers_dark() -> bool:
    """Return True when Windows is set to dark mode for apps (False elsewhere)."""
    if sys.platform != "win32":
        return False
    try:
        import winreg

        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        )
        value, _type = winreg.QueryValueEx(key, "AppsUseLightTheme")
        return value == 0
    except OSError:
        return False


def resolve_mode(mode: str | None) -> str:
    """Turn a setting (``system``, ``light``, ``dark``) into ``light`` or ``dark``."""
    if mode in PALETTES:
        return mode  # type: ignore[return-value]
    return "dark" if system_prefers_dark() else "light"


def palette() -> Palette:
    """Return the palette applied last."""
    return _current


def font(name: str = "body") -> tkfont.Font:
    """Return a named font: ``body``, ``small``, ``heading``, ``title``, or ``mono``."""
    if name not in _fonts:
        _create_fonts()
    return _fonts[name]


def _create_fonts() -> None:
    base = tkfont.nametofont("TkDefaultFont")
    size = abs(int(base.cget("size"))) or 9
    specs = {
        "body": (size + 1, "normal"),
        "small": (size, "normal"),
        "heading": (size + 3, "bold"),
        "title": (size + 7, "bold"),
    }
    for name, (font_size, weight) in specs.items():
        copy = base.copy()
        copy.configure(size=font_size, weight=weight)
        _fonts[name] = copy
    mono = tkfont.nametofont("TkFixedFont").copy()
    mono.configure(size=size)
    _fonts["mono"] = mono


def apply_theme(root: tk.Misc, mode: str | None = DEFAULT_MODE) -> Palette:
    """Apply a theme to every ttk widget and every registered Tk widget.

    Args:
        root: Any widget of the application.
        mode: ``system``, ``light`` or ``dark``.

    Returns:
        The palette that was applied.
    """
    global _current
    _current = PALETTES[resolve_mode(mode)]
    p = _current
    _create_fonts()
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    body, small = _fonts["body"], _fonts["small"]
    style.configure(".", background=p.background, foreground=p.text, fieldbackground=p.surface,
                    bordercolor=p.border, lightcolor=p.surface, darkcolor=p.border,
                    troughcolor=p.background, focuscolor=p.accent, selectbackground=p.selection,
                    selectforeground=p.text, insertcolor=p.text, font=body)
    style.map(".", foreground=[("disabled", p.muted)])
    style.configure("TFrame", background=p.background)
    style.configure(CARD, background=p.surface, relief="solid", borderwidth=1)
    style.configure("TLabel", background=p.background, foreground=p.text)
    style.configure(TITLE, font=_fonts["title"])
    style.configure(HEADING, font=_fonts["heading"])
    style.configure(MUTED, foreground=p.muted, font=small)
    style.configure(SUCCESS, foreground=p.success)
    style.configure(ERROR, foreground=p.error)
    style.configure("TLabelframe", background=p.background, bordercolor=p.border)
    style.configure("TLabelframe.Label", background=p.background, foreground=p.text, font=_fonts["heading"])
    style.configure("TButton", background=p.surface, foreground=p.text, padding=(10, 4))
    style.map("TButton", background=[("pressed", p.selection), ("active", p.selection)])
    style.configure(ACCENT_BUTTON, background=p.accent, foreground=p.accent_text, bordercolor=p.accent)
    style.map(ACCENT_BUTTON, background=[("disabled", p.border), ("pressed", p.accent), ("active", p.accent)],
              foreground=[("disabled", p.muted)])
    style.configure("TCheckbutton", background=p.background, foreground=p.text)
    style.map("TCheckbutton", background=[("active", p.background)], indicatorcolor=[("selected", p.accent)])
    style.configure("TEntry", fieldbackground=p.surface, foreground=p.text)
    style.configure("TCombobox", fieldbackground=p.surface, foreground=p.text, arrowcolor=p.text)
    style.map("TCombobox", fieldbackground=[("readonly", p.surface)], foreground=[("readonly", p.text)],
              selectbackground=[("readonly", p.surface)], selectforeground=[("readonly", p.text)])
    style.configure("TNotebook", background=p.background, bordercolor=p.border)
    style.configure("TNotebook.Tab", background=p.background, foreground=p.muted, padding=(12, 6))
    style.map("TNotebook.Tab", background=[("selected", p.surface)], foreground=[("selected", p.accent), ("disabled", p.border)])
    style.configure("Treeview", background=p.surface, fieldbackground=p.surface, foreground=p.text, rowheight=int(body.metrics("linespace") * 1.5))
    style.map("Treeview", background=[("selected", p.selection)], foreground=[("selected", p.text)])
    style.configure("Treeview.Heading", background=p.background, foreground=p.text, font=small)
    style.configure("TProgressbar", background=p.accent, troughcolor=p.surface)
    style.configure("TScrollbar", background=p.background, arrowcolor=p.muted)
    style.configure("TPanedwindow", background=p.background)

    # Classic Tk widgets created from now on.
    for pattern, value in (
        ("*Text.background", p.surface), ("*Text.foreground", p.text),
        ("*Text.insertBackground", p.text), ("*Text.selectBackground", p.selection),
        ("*Listbox.background", p.surface), ("*Listbox.foreground", p.text),
        ("*Menu.background", p.surface), ("*Menu.foreground", p.text),
        ("*Menu.activeBackground", p.selection), ("*Menu.activeForeground", p.text),
        ("*TCombobox*Listbox.background", p.surface), ("*TCombobox*Listbox.foreground", p.text),
        ("*TCombobox*Listbox.selectBackground", p.selection), ("*TCombobox*Listbox.selectForeground", p.text),
        ("*Toplevel.background", p.background),
    ):
        root.option_add(pattern, value)

    for widget in (root.winfo_toplevel(), *_registered):
        _recolor(widget)
    return p


def register_widget(widget: tk.Misc) -> tk.Misc:
    """Recolour a classic Tk widget now and on every theme change. Returns it."""
    _registered.add(widget)
    _recolor(widget)
    return widget


def _recolor(widget: tk.Misc) -> None:
    p = _current
    try:
        if not widget.winfo_exists():
            return
        if isinstance(widget, (tk.Tk, tk.Toplevel)):
            widget.configure(background=p.background)
        elif isinstance(widget, (tk.Text, tk.Listbox)):
            options = {"background": p.surface, "foreground": p.text, "selectbackground": p.selection,
                       "highlightbackground": p.border, "highlightcolor": p.accent}
            if isinstance(widget, tk.Text):
                options["insertbackground"] = p.text
            widget.configure(**options)
            for tag, color in (("info", p.text), ("success", p.success), ("warning", p.warning), ("error", p.error)):
                if isinstance(widget, tk.Text) and tag in widget.tag_names():
                    widget.tag_configure(tag, foreground=color)
        elif isinstance(widget, tk.Canvas):
            widget.configure(background=p.background, highlightthickness=0)
    except tk.TclError:
        pass

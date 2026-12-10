"""
Central look and feel of the application.

Every colour, font, and spacing value of the user interface lives here, so the
visual redesign (docs/UI_MODERNIZATION_PLAN.md) changes this module instead of
every window. Windows and views use the named ttk styles below and register
classic Tk widgets (``Text``, ``Listbox``, ``Canvas``) with
:func:`register_widget`, so a theme change recolours everything at once.

Until the 0.5.0 redesign the themes are a plain, standard light and dark look;
the brand colours (graphite and green, see ``BRAND_*`` below and
``assets/brand/README.md``) are not used in the widgets yet. The application
icon is already set by :func:`apply_theme`.
"""

from __future__ import annotations

import contextlib
import sys
import tkinter as tk
import tkinter.font as tkfont
import weakref
from dataclasses import dataclass
from pathlib import Path
from tkinter import ttk
from typing import Literal

THEME_MODES = ("system", "light", "dark")

# Icon images per window; Tk shows nothing once the Python objects are collected.
_icon_images: weakref.WeakKeyDictionary[tk.Misc, list[tk.PhotoImage]] = weakref.WeakKeyDictionary()
DEFAULT_MODE = "system"

# Named styles used by the windows. Keep this list short and semantic.
TITLE = "Title.TLabel"
HEADING = "Heading.TLabel"
MUTED = "Muted.TLabel"
SUCCESS = "Success.TLabel"
ERROR = "Error.TLabel"
ACCENT_BUTTON = "Accent.TButton"
CARD = "Card.TFrame"

# Brand colours (palette "graphite and green", chosen by the project owner).
BRAND_GRAPHITE = "#334155"  # logo and main accent in the light theme
BRAND_GRAPHITE_LIGHT = "#CBD5E1"  # logo and main accent in the dark theme
BRAND_GREEN = "#22C55E"  # second logo stroke; "valid" and "created" details

# Logo and icon files (sources and exports in assets/brand/).
BRAND_DIR = Path(__file__).resolve().parents[2] / "assets" / "brand"
ICON_SIZES = (16, 32, 48, 256)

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
    accent: str  # focus, links, checkmarks, progress (standard blue; brand colours come in 0.5.0)
    accent_text: str  # text on the accent colour
    highlight: str  # search matches
    highlight_text: str  # text on the highlight colour
    selection: str
    success: str
    warning: str
    error: str


LIGHT = Palette(
    name="light",
    background="#F3F3F3",
    surface="#FFFFFF",
    text="#1B1B1B",
    muted="#5F5F5F",
    border="#C8C8C8",
    accent="#0067C0",
    accent_text="#FFFFFF",
    highlight="#FFE066",
    highlight_text="#1B1B1B",
    selection="#CCE4F7",
    success="#107C10",
    warning="#9D5D00",
    error="#C42B1C",
)

DARK = Palette(
    name="dark",
    background="#202020",
    surface="#2B2B2B",
    text="#F0F0F0",
    muted="#ABABAB",
    border="#454545",
    accent="#60CDFF",
    accent_text="#1B1B1B",
    highlight="#8A6D00",
    highlight_text="#FFFFFF",
    selection="#264F78",
    success="#6CCB5F",
    warning="#FCE100",
    error="#FF99A4",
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

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        ) as key:
            value, _type = winreg.QueryValueEx(key, "AppsUseLightTheme")
        return bool(value == 0)
    except OSError:
        return False


def resolve_mode(mode: str | None) -> str:
    """Turn a setting (``system``, ``light``, ``dark``) into ``light`` or ``dark``."""
    if mode in PALETTES:
        return mode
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
    specs: dict[str, tuple[int, Literal["normal", "bold"]]] = {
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


def set_app_icon(root: tk.Misc) -> bool:
    """Show the application icon in the title bar and taskbar of every window.

    The icon is set on the main window with ``default=True``, so dialogs and
    other ``Toplevel`` windows inherit it. A missing or unreadable icon file
    never stops the application.

    Returns:
        True when the icon was set (or was already set), False otherwise.
    """
    top = root.winfo_toplevel()
    if top in _icon_images:
        return True
    try:
        images = [tk.PhotoImage(master=top, file=str(BRAND_DIR / f"app-icon-{size}.png")) for size in ICON_SIZES]
        top.iconphoto(True, *images)
        if sys.platform == "win32":
            top.iconbitmap(default=str(BRAND_DIR / "app-icon.ico"))
    except (tk.TclError, OSError):
        return False
    _icon_images[top] = images  # keep a reference, or Tk drops the images
    return True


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
    set_app_icon(root)
    p = _current
    _create_fonts()
    style = ttk.Style(root)
    with contextlib.suppress(tk.TclError):
        style.theme_use("clam")

    body, small = _fonts["body"], _fonts["small"]
    style.configure(
        ".",
        background=p.background,
        foreground=p.text,
        fieldbackground=p.surface,
        bordercolor=p.border,
        lightcolor=p.surface,
        darkcolor=p.border,
        troughcolor=p.background,
        focuscolor=p.accent,
        selectbackground=p.selection,
        selectforeground=p.text,
        insertcolor=p.text,
        font=body,
    )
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
    # Main actions look like any other button for now; the 0.5.0 redesign gives them their own colour.
    style.configure(ACCENT_BUTTON, background=p.surface, foreground=p.text, padding=(10, 4))
    style.map(ACCENT_BUTTON, background=[("pressed", p.selection), ("active", p.selection)])
    style.configure("TCheckbutton", background=p.background, foreground=p.text)
    style.map("TCheckbutton", background=[("active", p.background)], indicatorcolor=[("selected", p.accent)])
    style.configure("TEntry", fieldbackground=p.surface, foreground=p.text)
    style.configure("TCombobox", fieldbackground=p.surface, foreground=p.text, arrowcolor=p.text)
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", p.surface)],
        foreground=[("readonly", p.text)],
        selectbackground=[("readonly", p.surface)],
        selectforeground=[("readonly", p.text)],
    )
    style.configure("TNotebook", background=p.background, bordercolor=p.border)
    style.configure("TNotebook.Tab", background=p.background, foreground=p.muted, padding=(12, 6))
    style.map(
        "TNotebook.Tab", background=[("selected", p.surface)], foreground=[("selected", p.text), ("disabled", p.border)]
    )
    style.configure(
        "Treeview",
        background=p.surface,
        fieldbackground=p.surface,
        foreground=p.text,
        rowheight=int(body.metrics("linespace") * 1.5),
    )
    style.map("Treeview", background=[("selected", p.selection)], foreground=[("selected", p.text)])
    style.configure("Treeview.Heading", background=p.background, foreground=p.text, font=small)
    style.configure("TProgressbar", background=p.accent, troughcolor=p.surface)
    style.configure("TScrollbar", background=p.background, arrowcolor=p.muted)
    style.configure("TPanedwindow", background=p.background)

    # Classic Tk widgets created from now on.
    for pattern, value in (
        ("*Text.background", p.surface),
        ("*Text.foreground", p.text),
        ("*Text.insertBackground", p.text),
        ("*Text.selectBackground", p.selection),
        ("*Listbox.background", p.surface),
        ("*Listbox.foreground", p.text),
        ("*Menu.background", p.surface),
        ("*Menu.foreground", p.text),
        ("*Menu.activeBackground", p.selection),
        ("*Menu.activeForeground", p.text),
        ("*TCombobox*Listbox.background", p.surface),
        ("*TCombobox*Listbox.foreground", p.text),
        ("*TCombobox*Listbox.selectBackground", p.selection),
        ("*TCombobox*Listbox.selectForeground", p.text),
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
            options = {
                "background": p.surface,
                "foreground": p.text,
                "selectbackground": p.selection,
                "highlightbackground": p.border,
                "highlightcolor": p.accent,
            }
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

"""
Central look and feel of the application.

Every colour, font, and spacing value of the user interface lives here, so a
change of look changes this module instead of every window. Windows and views
use the named ttk styles below and register classic Tk widgets (``Text``,
``Listbox``, ``Canvas``) with :func:`register_widget`, so a theme change
recolours everything at once.

The widgets are drawn by the `Sun Valley <https://github.com/rdbende/Sun-Valley-ttk-theme>`_
theme (``sv-ttk``, MIT), which looks like Windows 11. Its blue accent images are
replaced by the brand graphite (light theme) and light slate (dark theme) from
``opcuacertmanager/ui/assets/`` (made by ``tools/brand_sprites.py``), and its
colours by the brand palette (``assets/brand/README.md``). Without ``sv-ttk``
the application falls back to Tk's ``clam`` theme with the same palette.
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
DEFAULT_MODE = "system"

# Icon images per window; Tk shows nothing once the Python objects are collected.
_icon_images: weakref.WeakKeyDictionary[tk.Misc, list[tk.PhotoImage]] = weakref.WeakKeyDictionary()

# Named styles used by the windows. Keep this list short and semantic.
TITLE = "Title.TLabel"
HEADING = "Heading.TLabel"
SUBHEADING = "Subheading.TLabel"
MUTED = "Muted.TLabel"
SUCCESS = "Success.TLabel"
WARNING = "Warning.TLabel"
ERROR = "Error.TLabel"
ACCENT_BUTTON = "Accent.TButton"
LINK_BUTTON = "Link.TButton"  # flat button that looks like a link ("?", "Edit")
SECTION_BUTTON = "Section.Toolbutton"  # form section header: looks like a heading, works with the keyboard
CARD = "Card.TFrame"
# The header, sidebar, and status bar have their own background. sv-ttk labels
# always show the window background, so those areas use classic Tk widgets
# coloured through register_widget(widget, background=..., foreground=...).

# Brand colours (palette "graphite and green", chosen by the project owner).
BRAND_GRAPHITE = "#334155"  # logo and main accent in the light theme
BRAND_GRAPHITE_LIGHT = "#CBD5E1"  # logo and main accent in the dark theme
BRAND_GREEN = "#22C55E"  # second logo stroke; "valid" and "created" details

# Logo and icon files (sources and exports in assets/brand/).
BRAND_DIR = Path(__file__).resolve().parents[2] / "assets" / "brand"
ICON_SIZES = (16, 32, 48, 256)
# Brand versions of the sv-ttk sprite sheets.
SPRITE_DIR = Path(__file__).resolve().parent / "assets"

# Spacing in pixels.
PAD_SMALL = 4
PAD = 8
PAD_LARGE = 16
SIDEBAR_WIDTH = 190


@dataclass(frozen=True)
class Palette:
    """Colours of one theme (see the brand table in docs/UI_MODERNIZATION_PLAN.md)."""

    name: str
    background: str  # window background
    surface: str  # cards, entries, tables
    sidebar: str  # sidebar and header background
    text: str
    muted: str
    border: str
    accent: str  # primary button, selected item mark, focus, links
    accent_text: str  # text on the accent colour
    highlight: str  # search matches
    highlight_text: str  # text on the highlight colour
    selection: str  # selected item background
    success: str
    warning: str
    error: str
    brand_green: str  # logo and decorations only, never text on a light background


LIGHT = Palette(
    name="light",
    background="#F4F5F6",
    surface="#FFFFFF",
    sidebar="#EBEDEF",
    text="#1E2329",
    muted="#5C636B",
    border="#C9CDD2",
    accent=BRAND_GRAPHITE,
    accent_text="#FFFFFF",
    highlight="#FFE066",
    highlight_text="#1E2329",
    selection="#E2E8F0",
    success="#15803D",
    warning="#9D5D00",
    error="#C42B1C",
    brand_green=BRAND_GREEN,
)

DARK = Palette(
    name="dark",
    background="#1E2125",
    surface="#2A2E33",
    sidebar="#25292E",
    text="#EEF0F2",
    muted="#A8AEB5",
    border="#444A51",
    accent=BRAND_GRAPHITE_LIGHT,
    accent_text="#1E2329",
    highlight="#8A6D00",
    highlight_text="#FFFFFF",
    selection="#3A424C",
    success="#4ADE80",
    warning="#FCE100",
    error="#FF99A4",
    brand_green=BRAND_GREEN,
)

PALETTES = {"light": LIGHT, "dark": DARK}

# Classic Tk widgets and the palette colours they use: {widget: (background, foreground)}.
_registered: weakref.WeakKeyDictionary[tk.Misc, tuple[str | None, str | None]] = weakref.WeakKeyDictionary()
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
    """Return a named font: ``body``, ``strong``, ``small``, ``heading``, ``title``, or ``mono``."""
    if name not in _fonts:
        _create_fonts()
    return _fonts[name]


def _create_fonts() -> None:
    base = tkfont.nametofont("TkDefaultFont")
    size = abs(int(base.cget("size"))) or 9
    specs: dict[str, tuple[int, Literal["normal", "bold"]]] = {
        "body": (size + 1, "normal"),
        "strong": (size + 1, "bold"),
        "small": (size, "normal"),
        "heading": (size + 4, "bold"),
        "title": (size + 8, "bold"),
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


def logo_image(master: tk.Misc, size: int = 128) -> tk.PhotoImage | None:
    """Return the logo for the current theme, scaled down by an integer factor to about ``size`` pixels."""
    name = "logo-dark" if _current.name == "dark" else "logo"
    try:
        image = tk.PhotoImage(master=master, file=str(BRAND_DIR / f"{name}-128.png"))
    except (tk.TclError, OSError):
        return None
    factor = max(1, round(128 / size))
    return image.subsample(factor) if factor > 1 else image


# ---------------------------------------------------------------- sv-ttk
def _sv_ttk_loaded(root: tk.Misc) -> bool:
    """Load the Sun Valley theme with the brand images once per Tk interpreter."""
    top = root.winfo_toplevel()
    tk_root = top if isinstance(top, tk.Tk) else top.nametowidget(".")
    if getattr(tk_root, "_opcua_sv_ttk", None) is not None:
        return bool(getattr(tk_root, "_opcua_sv_ttk"))  # noqa: B009
    loaded = False
    try:
        import sv_ttk

        tk_root.tk.call("source", str(sv_ttk.TCL_THEME_FILE_PATH))
        setattr(tk_root, "_sv_ttk_loaded", True)  # noqa: B010 - what sv_ttk.set_theme checks
        _load_brand_sprites(tk_root, Path(sv_ttk.TCL_THEME_FILE_PATH).with_name("theme"))
        loaded = True
    except (ImportError, tk.TclError):
        loaded = False
    setattr(tk_root, "_opcua_sv_ttk", loaded)  # noqa: B010
    return loaded


def _load_brand_sprites(root: tk.Misc, sv_theme_dir: Path) -> None:
    """Copy the brand sprite sheets over the sv-ttk images, if their layout matches."""
    for name in ("light", "dark"):
        ours = SPRITE_DIR / f"spritesheet_{name}.png"
        original = sv_theme_dir / f"spritesheet_{name}.png"
        if not ours.is_file():
            continue
        try:
            brand = tk.PhotoImage(master=root, file=str(ours))
            stock = tk.PhotoImage(master=root, file=str(original))
        except tk.TclError:
            continue
        if (brand.width(), brand.height()) != (stock.width(), stock.height()):
            continue  # another sv-ttk version: keep its own images
        # Both themes describe the same layout; the sprite list of the theme loaded last is in ::spriteinfo.
        root.tk.eval(
            f"""
            foreach {{sprite x y w h}} $::spriteinfo {{
                set image $::ttk::theme::sv_{name}::I($sprite)
                $image blank
                $image copy {brand.name} -from $x $y [expr {{$x + $w}}] [expr {{$y + $h}}] -to 0 0
            }}
            """
        )


def _configure_sv_ttk(root: tk.Misc, p: Palette) -> None:
    namespace = f"::ttk::theme::sv_{p.name}::colors"
    for option, value in (
        ("-fg", p.text),
        ("-bg", p.background),
        ("-selbg", p.accent),
        ("-selfg", p.accent_text),
        ("-accent", p.accent),
    ):
        root.tk.call("set", f"{namespace}({option})", value)
    style = ttk.Style(root)
    style.theme_use(f"sun-valley-{p.name}")
    # sv-ttk recolours on <<ThemeChanged>>, after this function returns, which would undo the
    # brand colours of classic widgets. Do it now instead, and only now.
    root.tk.call("bind", "Tk", "<<ThemeChanged>>", "")
    root.tk.call("bind", "Menu", "<<ThemeChanged>>", "")  # menus get the palette in _recolor
    root.tk.call("configure_colors")


SUN_VALLEY_FONTS = {
    "body": "SunValleyBodyFont",
    "strong": "SunValleyBodyStrongFont",
    "small": "SunValleyCaptionFont",
    "heading": "SunValleySubtitleFont",
    "title": "SunValleyTitleFont",
}


def _use_sun_valley_fonts(root: tk.Misc) -> None:
    """Use the Windows 11 type ramp of sv-ttk; elsewhere give it the default font family."""
    family = tkfont.nametofont("TkDefaultFont", root=root).actual("family")
    for name, sv_name in SUN_VALLEY_FONTS.items():
        sv_font = tkfont.nametofont(sv_name, root=root)
        if sys.platform != "win32":
            sv_font.configure(family=family)
        _fonts[name] = sv_font
    if sys.platform != "win32":
        for sv_name in ("SunValleyBodyLargeFont", "SunValleyTitleLargeFont", "SunValleyDisplayFont"):
            tkfont.nametofont(sv_name, root=root).configure(family=family)


# -------------------------------------------------------------- applying
# DwmSetWindowAttribute ids for a dark title bar (Windows 10 2004+ uses 20, older builds 19).
_DWM_DARK_MODE_ATTRIBUTES = (20, 19)
_SWP_REFRESH_FRAME = 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020  # no size/move/zorder/activate, frame changed


def style_title_bar(window: tk.Misc) -> bool:
    """Make the Windows title bar of ``window`` light or dark, like the theme.

    Windows draws the title bar itself, so Tk cannot colour it; the Desktop
    Window Manager can switch it to its dark variant. Does nothing on other
    systems and never raises.

    Returns:
        True when Windows accepted the setting.
    """
    if sys.platform != "win32":
        return False
    try:
        import ctypes

        top = window.winfo_toplevel()
        top.update_idletasks()
        windll = ctypes.windll  # type: ignore[attr-defined,unused-ignore]
        hwnd = windll.user32.GetParent(top.winfo_id()) or top.winfo_id()
        value = ctypes.c_int(1 if _current.name == "dark" else 0)
        for attribute in _DWM_DARK_MODE_ATTRIBUTES:
            result = windll.dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(value), ctypes.sizeof(value))
            if result == 0:
                windll.user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, _SWP_REFRESH_FRAME)
                return True
    except (AttributeError, OSError, tk.TclError):
        return False
    return False


def _style_all_title_bars(root: tk.Misc) -> None:
    """Style the title bar of the main window, of every open window, and of new ones."""
    top = root.winfo_toplevel()
    style_title_bar(top)
    for child in top.winfo_children():
        if isinstance(child, tk.Toplevel):
            style_title_bar(child)
    top.bind_class("Toplevel", "<Map>", lambda event: style_title_bar(event.widget))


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
    _style_all_title_bars(root)
    p = _current
    _create_fonts()
    style = ttk.Style(root)
    sun_valley = _sv_ttk_loaded(root)
    if sun_valley:
        _configure_sv_ttk(root, p)
        _use_sun_valley_fonts(root)
    else:
        with contextlib.suppress(tk.TclError):
            style.theme_use("clam")
        _configure_clam(style, p)

    body, small, strong = _fonts["body"], _fonts["small"], _fonts["strong"]
    style.configure(".", font=body)
    style.configure("TFrame", background=p.background)
    style.configure("TLabel", background=p.background, foreground=p.text, font=body)
    style.configure(TITLE, font=_fonts["title"])
    style.configure(HEADING, font=_fonts["heading"])
    style.configure(SUBHEADING, font=strong)
    style.configure(MUTED, foreground=p.muted, font=small)
    style.configure(SUCCESS, foreground=p.success)
    style.configure(WARNING, foreground=p.warning)
    style.configure(ERROR, foreground=p.error)
    style.configure(LINK_BUTTON, foreground=p.accent, padding=(4, 0))
    style.configure(SECTION_BUTTON, font=strong, anchor="w", padding=(2, 0))
    style.configure("TLabelframe", background=p.background)
    style.configure("TLabelframe.Label", background=p.background, foreground=p.text, font=strong)
    style.configure("TCheckbutton", background=p.background, foreground=p.text)
    style.configure("Treeview", rowheight=int(body.metrics("linespace") * 1.6))
    style.configure("Treeview.Heading", font=small)
    style.map("Treeview", background=[("selected", p.selection)], foreground=[("selected", p.text)])
    style.map(
        "TCombobox",
        selectbackground=[("readonly", "!focus", p.surface), ("readonly", p.selection)],
        selectforeground=[("readonly", p.text)],
    )

    # Classic Tk widgets created from now on.
    for pattern, value in (
        ("*Text.background", p.surface),
        ("*Text.foreground", p.text),
        ("*Text.insertBackground", p.text),
        ("*Text.selectBackground", p.selection),
        ("*Text.selectForeground", p.text),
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

    for widget in (root.winfo_toplevel(), *list(_registered)):
        _recolor(widget)
    return p


def _configure_clam(style: ttk.Style, p: Palette) -> None:
    """Fallback look when sv-ttk is not installed."""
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
    )
    style.map(".", foreground=[("disabled", p.muted)])
    style.configure("TButton", background=p.surface, foreground=p.text, padding=(10, 4))
    style.map("TButton", background=[("pressed", p.selection), ("active", p.selection)])
    style.configure(ACCENT_BUTTON, background=p.accent, foreground=p.accent_text, padding=(10, 4))
    style.map(ACCENT_BUTTON, background=[("disabled", p.border), ("pressed", p.text), ("active", p.text)])
    style.configure("TEntry", fieldbackground=p.surface, foreground=p.text)
    style.configure("TCombobox", fieldbackground=p.surface, foreground=p.text, arrowcolor=p.text)
    style.map("TCombobox", fieldbackground=[("readonly", p.surface)], foreground=[("readonly", p.text)])
    style.configure("Treeview", background=p.surface, fieldbackground=p.surface, foreground=p.text)
    style.configure("Treeview.Heading", background=p.background, foreground=p.text)
    style.configure("TProgressbar", background=p.accent, troughcolor=p.surface)
    style.configure("TScrollbar", background=p.background, arrowcolor=p.muted)


def register_widget(widget: tk.Misc, background: str | None = None, foreground: str | None = None) -> tk.Misc:
    """Recolour a classic Tk widget now and on every theme change. Returns it.

    Args:
        background: Name of a :class:`Palette` colour, such as ``"sidebar"``. Without
            it, text boxes get the surface colour and windows the background colour.
        foreground: Name of a :class:`Palette` colour for the text.
    """
    _registered[widget] = (background, foreground)
    _recolor(widget)
    return widget


def color(name: str) -> str:
    """Return a colour of the current palette by name, such as ``"accent"``."""
    return str(getattr(_current, name))


def _recolor(widget: tk.Misc) -> None:
    p = _current
    background, foreground = _registered.get(widget, (None, None))
    try:
        if not widget.winfo_exists():
            return
        if background or foreground:
            options = {}
            if background:
                options["background"] = color(background)
            if foreground:
                options["foreground"] = color(foreground)
            if isinstance(widget, (tk.Label, tk.Button)) and background:
                options["activebackground"] = color(background)
            widget.configure(**options)
        elif isinstance(widget, tk.Menu):
            widget.configure(
                background=p.surface,
                foreground=p.text,
                activebackground=p.selection,
                activeforeground=p.text,
                disabledforeground=p.muted,
                selectcolor=p.text,
            )
        elif isinstance(widget, (tk.Tk, tk.Toplevel)):
            widget.configure(background=p.background)
        elif isinstance(widget, (tk.Text, tk.Listbox)):
            options = {
                "background": p.surface,
                "foreground": p.text,
                "selectbackground": p.selection,
                "selectforeground": p.text,
                "highlightbackground": p.border,
                "highlightcolor": p.accent,
            }
            if isinstance(widget, tk.Text):
                options["insertbackground"] = p.text
            widget.configure(**options)
            for tag, tag_color in (
                ("info", p.text),
                ("success", p.success),
                ("warning", p.warning),
                ("error", p.error),
            ):
                if isinstance(widget, tk.Text) and tag in widget.tag_names():
                    widget.tag_configure(tag, foreground=tag_color)
        elif isinstance(widget, tk.Canvas):
            widget.configure(background=p.background, highlightthickness=0)
    except tk.TclError:
        pass

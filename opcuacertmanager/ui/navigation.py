"""The header bar and the left sidebar of the main window."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from functools import partial
from tkinter import ttk

from opcuacertmanager.core.inventory import CAStatus
from opcuacertmanager.ui import theme
from opcuacertmanager.ui.views.base import View
from opcuacertmanager.ui.widgets import Tooltip
from opcuacertmanager.utils.i18n import tr

CA_STATE_COLORS = {"valid": "success", "expiring": "warning", "expired": "error", "missing": "error"}


class SidebarItem:
    """One entry of the sidebar: an accent mark and a label."""

    def __init__(self, parent: tk.Misc, text: str, command: Callable[[], None]) -> None:
        self.text = text
        self.badge = ""
        self.selected = False
        self.enabled = True
        self.command = command
        self.frame = tk.Frame(parent, takefocus=True, highlightthickness=0)
        self.mark = tk.Frame(self.frame, width=3)
        self.mark.pack(side="left", fill="y", pady=7)
        self.label = tk.Label(self.frame, anchor="w", padx=12, pady=7, cursor="hand2")
        self.label.pack(side="left", fill="x", expand=True)
        self.tooltip = Tooltip(self.label, "")
        for widget in (self.frame, self.label):
            widget.bind("<Button-1>", lambda _event: self.activate())
        self.frame.bind("<Return>", lambda _event: self.activate())
        self.frame.bind("<space>", lambda _event: self.activate())
        self.frame.bind("<FocusIn>", lambda _event: self._paint())
        self.frame.bind("<FocusOut>", lambda _event: self._paint())
        self._paint()

    def activate(self) -> None:
        if self.enabled:
            self.command()

    def set_badge(self, badge: str) -> None:
        self.badge = badge
        self._paint()

    def set_selected(self, selected: bool) -> None:
        self.selected = selected
        self._paint()

    def set_enabled(self, enabled: bool, reason: str = "") -> None:
        self.enabled = enabled
        self.tooltip.text = "" if enabled else reason
        self._paint()

    def _paint(self) -> None:
        background = "selection" if self.selected else "sidebar"
        foreground = "text" if self.enabled else "border"
        text = f"{self.text}  ({self.badge})" if self.badge else self.text
        self.label.configure(
            text=text,
            font=theme.font("strong" if self.selected else "body"),
            cursor="hand2" if self.enabled else "arrow",
        )
        theme.register_widget(self.frame, background)
        theme.register_widget(self.label, background, foreground)
        focused = self.frame.focus_get() == self.frame if self.frame.winfo_exists() else False
        theme.register_widget(self.mark, "accent" if self.selected or focused else background)


class Sidebar:
    """Shows one view at a time, chosen in a list on the left.

    The views only fill their own frame, so they do not depend on how they are
    shown. Ctrl+1 to Ctrl+9 and the Up and Down keys move between screens.
    The Preferences entry at the bottom opens the settings (theme, language);
    :meth:`add_menu` puts entries that open a menu (File) just above it.
    """

    def __init__(self, parent: tk.Misc, content: tk.Misc, on_preferences: Callable[[], None] | None = None) -> None:
        self.frame = tk.Frame(parent, width=theme.SIDEBAR_WIDTH, pady=theme.PAD)
        theme.register_widget(self.frame, "sidebar")
        self.frame.pack_propagate(False)
        self.preferences: SidebarItem | None = None
        if on_preferences is not None:
            self.preferences = SidebarItem(self.frame, tr("nav.preferences"), on_preferences)
            self.preferences.frame.pack(side="bottom", fill="x", padx=theme.PAD_SMALL + 2, pady=1)
        self.content = content
        self.views: dict[str, View] = {}
        self.items: dict[str, SidebarItem] = {}
        self._current: str | None = None
        self.listeners: list[Callable[[View], None]] = []

    def add(self, view: View) -> None:
        key = view.key
        self.views[key] = view
        item = SidebarItem(self.frame, view.display_title(), partial(self.select, key))
        item.frame.pack(fill="x", padx=theme.PAD_SMALL + 2, pady=1)
        item.frame.bind("<Up>", lambda _event: self._move(key, -1))
        item.frame.bind("<Down>", lambda _event: self._move(key, 1))
        self.items[key] = item
        index = len(self.items)
        if index <= 9:
            self.frame.winfo_toplevel().bind(f"<Control-Key-{index}>", lambda _event: self.select(key))

    def add_menu(self, text: str, menu: tk.Menu) -> SidebarItem:
        """Add an entry at the bottom, above Preferences, that opens ``menu`` beside it."""
        item = SidebarItem(self.frame, text, lambda: None)
        item.command = partial(self._post_menu, item, menu)
        item.frame.pack(side="bottom", fill="x", padx=theme.PAD_SMALL + 2, pady=1)
        return item

    @staticmethod
    def _post_menu(item: SidebarItem, menu: tk.Menu) -> None:
        frame = item.frame
        menu.tk_popup(frame.winfo_rootx() + frame.winfo_width(), frame.winfo_rooty())

    def _move(self, key: str, step: int) -> None:
        keys = [k for k in self.items if self.items[k].enabled]
        if key not in keys:
            return
        target = keys[(keys.index(key) + step) % len(keys)]
        self.select(target)
        self.items[target].frame.focus_set()

    def select(self, key: str) -> None:
        if key not in self.views or not self.items[key].enabled:
            return
        if self._current is not None:
            self.views[self._current].frame.pack_forget()
            self.items[self._current].set_selected(False)
        self._current = key
        view = self.views[key]
        view.frame.pack(fill="both", expand=True)
        self.items[key].set_selected(True)
        view.on_show()
        for listener in self.listeners:
            listener(view)

    def current(self) -> View:
        assert self._current is not None
        return self.views[self._current]

    def set_enabled(self, key: str, enabled: bool, reason: str = "") -> None:
        self.items[key].set_enabled(enabled, reason)
        if not enabled and self._current == key:
            self.select(next(k for k, item in self.items.items() if item.enabled))

    def is_enabled(self, key: str) -> bool:
        return self.items[key].enabled

    def set_badge(self, key: str, badge: str) -> None:
        self.items[key].set_badge(badge)


class Header:
    """Project name, CA status, and the Help menu, above every screen."""

    def __init__(self, parent: tk.Misc, project_name: str) -> None:
        self.frame = tk.Frame(parent, padx=theme.PAD_LARGE, pady=theme.PAD)
        theme.register_widget(self.frame, "sidebar")
        self.logo = theme.logo_image(self.frame, 32)
        logo = tk.Label(self.frame, image=self.logo) if self.logo else tk.Label(self.frame)
        theme.register_widget(logo, "sidebar")
        logo.pack(side="left")
        name = tk.Label(self.frame, text=project_name, font=theme.font("heading"))
        theme.register_widget(name, "sidebar", "text")
        name.pack(side="left", padx=(theme.PAD, theme.PAD_LARGE + theme.PAD))
        self.ca_label = tk.Label(self.frame, text="", font=theme.font("body"))
        theme.register_widget(self.ca_label, "sidebar", "text")
        self.ca_label.pack(side="left")
        self.ca_state = tk.Label(self.frame, text="", font=theme.font("small"))
        theme.register_widget(self.ca_state, "sidebar", "muted")
        self.ca_state.pack(side="left", padx=(theme.PAD, 0))

    def add_menu(self, text: str, menu: tk.Menu) -> ttk.Menubutton:
        """Add a drop-down menu button at the right end; the first one added is rightmost."""
        button = ttk.Menubutton(self.frame, text=text, menu=menu)
        button.pack(side="right", padx=(theme.PAD, 0))
        return button

    def show_ca(self, status: CAStatus) -> None:
        if status.state in ("missing", "unreadable"):
            self.ca_label.configure(text=tr("header.no_ca"))
            self.ca_state.configure(text=f"● {tr(f'ca_state.{status.state}')}")
        else:
            self.ca_label.configure(text=tr("header.ca", name=status.common_name))
            date = f"{status.not_after:%Y-%m-%d}" if status.not_after else ""
            self.ca_state.configure(text=f"● {tr(f'ca_state.{status.state}_until', date=date)}")
        theme.register_widget(self.ca_state, "sidebar", CA_STATE_COLORS.get(status.state, "muted"))

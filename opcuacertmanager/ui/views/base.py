"""Base class of a main-window screen."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from opcuacertmanager.ui import theme
from opcuacertmanager.ui.context import AppContext
from opcuacertmanager.ui.widgets import ScrollableFrame


class View:
    """One screen of the main window.

    Subclasses set the class attributes and implement :meth:`build`. The main
    window decides how screens are shown (the sidebar), so a view only fills
    :attr:`body`, which scrolls when the window is small.
    """

    key: str = ""
    title_key: str = ""  # translation key for the sidebar entry
    requires_ca: bool = False  # disabled while the project has no CA
    help_manual: str = "USER_GUIDE.md"
    help_anchor: str = ""
    scrollable: bool = True

    def __init__(self, context: AppContext, parent: tk.Misc) -> None:
        self.context = context
        self.root = context.root
        self.frame = ttk.Frame(parent)
        if self.scrollable:
            self.scroller: ScrollableFrame | None = ScrollableFrame(self.frame)
            self.scroller.outer.pack(fill="both", expand=True)
            self.body: ttk.Frame = self.scroller.inner
        else:
            self.scroller = None
            self.body = ttk.Frame(self.frame, padding=(24, 16))
            self.body.pack(fill="both", expand=True)
        self.build()

    def build(self) -> None:
        """Create the widgets of the screen inside :attr:`body`."""
        raise NotImplementedError

    def display_title(self) -> str:
        return self.context.t(self.title_key)

    def page_title(self, title: str, subtitle: str = "") -> None:
        """Add the heading of the screen."""
        ttk.Label(self.body, text=title, style=theme.HEADING).pack(anchor="w")
        if subtitle:
            ttk.Label(self.body, text=subtitle, style=theme.MUTED, wraplength=720, justify="left").pack(
                anchor="w", pady=(2, 0)
            )
        ttk.Frame(self.body, height=theme.PAD_LARGE).pack()

    def open_help(self, anchor: str = "") -> None:
        """Open the manual at ``anchor``, or at the topic of this screen."""
        self.context.open_help(self.help_manual, anchor or self.help_anchor)

    def on_show(self) -> None:
        """Called when the screen becomes visible."""

    def clear(self) -> None:
        """Remove every widget of the body, for example before building again."""
        for widget in self.body.winfo_children():
            widget.destroy()

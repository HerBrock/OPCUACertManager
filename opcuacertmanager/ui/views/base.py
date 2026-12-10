"""Base class of a main-window screen."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from opcuacertmanager.ui.context import AppContext


class View:
    """One screen of the main window.

    Subclasses set the class attributes and implement :meth:`build`. The main
    window decides how screens are shown (tabs today, a sidebar later), so a
    view only fills :attr:`frame`.
    """

    key: str = ""
    title: str = ""
    title_key: str = ""  # translation key for the title
    requires_ca: bool = False  # disabled while the project has no CA
    help_manual: str = "USER_GUIDE.md"
    help_anchor: str = ""

    def __init__(self, context: AppContext, parent: tk.Misc) -> None:
        self.context = context
        self.root = context.root
        self.frame = ttk.Frame(parent)
        self.build()

    def build(self) -> None:
        """Create the widgets of the screen inside :attr:`frame`."""
        raise NotImplementedError

    def display_title(self) -> str:
        return self.context.t(self.title_key, self.title) if self.title_key else self.title

    def on_show(self) -> None:
        """Called when the screen becomes visible."""

    def clear(self) -> None:
        """Remove every widget, for example before building again."""
        for widget in self.frame.winfo_children():
            widget.destroy()

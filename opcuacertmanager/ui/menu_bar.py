"""File and Help menus of the project window.

The window has no classic menu bar: Windows draws it in its own light colours,
so it does not follow the dark theme. The menus open from the **File** and
**Help** buttons in the header instead, and keep their keyboard shortcuts.
Preferences live at the bottom of the sidebar.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from functools import partial
from tkinter import filedialog, messagebox

from opcuacertmanager.ui import theme
from opcuacertmanager.ui.help_window import open_help
from opcuacertmanager.utils.i18n import tr


class AppMenus:
    """Build the File and Help drop-down menus and bind their shortcuts."""

    def __init__(
        self,
        root: tk.Misc,
        on_new_project: Callable[[], None] | None = None,
        on_open_project: Callable[..., None] | None = None,
        on_exit: Callable[[], None] | None = None,
        on_context_help: Callable[[], None] | None = None,
    ) -> None:
        """Create the menus; place them with :meth:`Header.add_menu`."""
        self.root = root
        self.on_new_project = on_new_project
        self.on_open_project = on_open_project
        self.on_exit = on_exit
        self.on_context_help = on_context_help
        self.files = self._files_menu()
        self.help = self._help_menu()
        self.root.bind("<Control-n>", lambda _event: self._on_new_project())
        self.root.bind("<Control-o>", lambda _event: self._on_open_project())
        self.root.bind("<F1>", lambda _event: self._on_help_key())

    def _menu(self, parent: tk.Misc) -> tk.Menu:
        menu = tk.Menu(parent, tearoff=False)
        theme.register_widget(menu)
        return menu

    def _files_menu(self) -> tk.Menu:
        menu = self._menu(self.root)
        menu.add_command(label=tr("menu.new_project"), command=self._on_new_project, accelerator="Ctrl+N")
        menu.add_command(label=tr("menu.open_project"), command=self._on_open_project, accelerator="Ctrl+O")
        recent = self._menu(menu)
        menu.add_cascade(label=tr("menu.recent_projects"), menu=recent)
        self._populate_recent_projects(recent)
        menu.add_separator()
        menu.add_command(label=tr("menu.exit"), command=self._on_exit, accelerator="Alt+F4")
        return menu

    def _help_menu(self) -> tk.Menu:
        menu = self._menu(self.root)
        menu.add_command(label=tr("menu.screen_help"), command=self._on_help_key, accelerator="F1")
        menu.add_command(label=tr("menu.user_manual"), command=self._on_documentation)
        menu.add_separator()
        menu.add_command(label=tr("menu.about"), command=self._on_about)
        return menu

    def _populate_recent_projects(self, menu: tk.Menu) -> None:
        """Populate the recent-project submenu."""
        from opcuacertmanager.core.project_manager import load_recent_projects

        recent = load_recent_projects()
        if not recent:
            menu.add_command(label=tr("menu.no_recent"), state="disabled")
            return
        for project in recent[:10]:
            name = project.get("name", tr("start.unknown_project"))
            path = project.get("path", "")
            display_name = name[:40] + "..." if len(name) > 40 else name
            menu.add_command(label=display_name, command=partial(self._open_recent_project, path))

    def _open_recent_project(self, project_path: str) -> None:
        if self.on_open_project:
            self.on_open_project(project_path)

    def _on_new_project(self) -> None:
        if self.on_new_project:
            self.on_new_project()

    def _on_open_project(self) -> None:
        """Ask for a project folder and invoke the open-project callback."""
        if not self.on_open_project:
            return
        folder = filedialog.askdirectory(title=tr("dialog.select_project"), parent=self.root)
        if folder:
            self.on_open_project(folder)

    def _on_exit(self) -> None:
        if self.on_exit:
            self.on_exit()
        else:
            self.root.winfo_toplevel().destroy()

    def _on_documentation(self) -> None:
        open_help(self.root)

    def _on_help_key(self) -> None:
        """F1: open the help topic for the current screen, or the manual."""
        if self.on_context_help:
            self.on_context_help()
        else:
            open_help(self.root)

    def _on_about(self) -> None:
        from opcuacertmanager import __version__

        messagebox.showinfo(tr("about.title"), tr("about.message", version=__version__), parent=self.root)

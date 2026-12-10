"""Application menu bar for OPC UA Certificate Manager."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from functools import partial
from tkinter import filedialog, messagebox

from opcuacertmanager.ui.help_window import open_help
from opcuacertmanager.utils.i18n import tr


class MenuBar:
    """Build the Files, Options, and Help menus."""

    def __init__(
        self,
        root: tk.Tk,
        on_new_project: Callable | None = None,
        on_open_project: Callable | None = None,
        on_exit: Callable | None = None,
        on_view_logs: Callable | None = None,
        on_settings_changed: Callable[[dict], None] | None = None,
        on_context_help: Callable[[], None] | None = None,
        project_loaded: bool = False,
    ) -> None:
        """Initialize the menu bar and callbacks."""
        self.root = root
        self.on_new_project = on_new_project
        self.on_open_project = on_open_project
        self.on_exit = on_exit
        self.on_view_logs = on_view_logs
        self.on_settings_changed = on_settings_changed
        self.on_context_help = on_context_help
        self.project_loaded = project_loaded
        self._create_menu()

    def _create_menu(self) -> None:
        """Create the complete menu bar."""
        menubar = tk.Menu(self.root)
        self.root.configure(menu=menubar)

        files_menu = tk.Menu(menubar, tearoff=False)
        menubar.add_cascade(label=tr("menu.files"), menu=files_menu)
        files_menu.add_command(
            label=tr("menu.new_project"),
            command=self._on_new_project,
            accelerator="Ctrl+N",
        )
        files_menu.add_command(
            label=tr("menu.open_project"),
            command=self._on_open_project,
            accelerator="Ctrl+O",
            state="normal" if self.project_loaded else "disabled",
        )
        recent_menu = tk.Menu(files_menu, tearoff=False)
        files_menu.add_cascade(
            label=tr("menu.recent_projects"),
            menu=recent_menu,
        )
        self._populate_recent_projects(recent_menu)
        files_menu.add_separator()
        files_menu.add_command(
            label=tr("menu.exit"),
            command=self._on_exit,
            accelerator="Alt+F4",
        )

        options_menu = tk.Menu(menubar, tearoff=False)
        menubar.add_cascade(label=tr("menu.options"), menu=options_menu)
        options_menu.add_command(
            label=tr("menu.settings"),
            command=self._on_settings,
        )

        help_menu = tk.Menu(menubar, tearoff=False)
        menubar.add_cascade(label=tr("menu.help"), menu=help_menu)
        help_menu.add_command(
            label=tr("menu.user_manual"),
            command=self._on_documentation,
            accelerator="F1",
        )
        help_menu.add_command(
            label=tr("menu.view_logs"),
            command=self._on_view_logs,
            state="normal" if self.project_loaded and self.on_view_logs else "disabled",
        )
        help_menu.add_separator()
        help_menu.add_command(
            label=tr("menu.about"),
            command=self._on_about,
        )

        self.root.bind("<Control-n>", lambda _: self._on_new_project())
        self.root.bind("<Control-o>", lambda _: self._on_open_project() if self.project_loaded else None)
        self.root.bind("<Alt-F4>", lambda _: self._on_exit())
        self.root.bind("<F1>", lambda _: self._on_help_key())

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
            menu.add_command(
                label=display_name,
                command=partial(self._open_recent_project, path),
            )

    def _open_recent_project(self, project_path: str) -> None:
        """Open a project selected from the recent-project list."""
        if self.on_open_project:
            self.on_open_project(project_path)

    def _on_new_project(self) -> None:
        """Invoke the new-project callback."""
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
        """Invoke the exit callback or close the root window."""
        if self.on_exit:
            self.on_exit()
        else:
            self.root.destroy()

    def _on_settings(self) -> None:
        """Open the global settings dialog."""
        from opcuacertmanager.ui.settings_dialog import show_settings_dialog

        show_settings_dialog(self.root, on_settings_changed=self._handle_settings_changed)

    def _handle_settings_changed(self, settings: dict) -> None:
        """Forward saved settings to the owning application window."""
        if self.on_settings_changed:
            self.on_settings_changed(settings)

    def _on_documentation(self) -> None:
        """Open the user manual in the in-app help window."""
        open_help(self.root)

    def _on_help_key(self) -> None:
        """F1: open the help topic for the current screen, or the manual."""
        if self.on_context_help:
            self.on_context_help()
        else:
            open_help(self.root)

    def _on_view_logs(self) -> None:
        """Invoke the certificate-log callback."""
        if self.on_view_logs:
            self.on_view_logs()

    def _on_about(self) -> None:
        """Display application and version information."""
        from opcuacertmanager import __version__

        messagebox.showinfo(tr("about.title"), tr("about.message", version=__version__), parent=self.root)

    def update_project_state(self, project_loaded: bool) -> None:
        """Rebuild the menu after the project state changes."""
        self.project_loaded = project_loaded
        self._create_menu()

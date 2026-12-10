"""Main application window of OPC UA Certificate Manager.

The window is a shell: it owns the menu, the navigation between screens, and
the activity log. Each screen is a :class:`~opcuacertmanager.ui.views.base.View` in
``opcuacertmanager/ui/views``. Navigation is a small interface (:class:`TabNavigator`), so
the planned sidebar can replace the tabs without touching the screens.
"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any

from opcuacertmanager.core.project_manager import has_valid_ca, load_project_config
from opcuacertmanager.ui import theme
from opcuacertmanager.ui.context import CA_CREATED, AppContext
from opcuacertmanager.ui.help_window import open_help
from opcuacertmanager.ui.menu_bar import MenuBar
from opcuacertmanager.ui.views import BatchView, CAView, CertificateView, LogView, View
from opcuacertmanager.ui.widgets import ActivityLog
from opcuacertmanager.utils.config import load_config


class TabNavigator:
    """Shows views as notebook tabs."""

    def __init__(self, parent: tk.Misc) -> None:
        self.notebook = ttk.Notebook(parent)
        self.views: dict[str, View] = {}

    def add(self, view: View) -> None:
        self.views[view.key] = view
        self.notebook.add(view.frame, text=view.display_title())

    def select(self, key: str) -> None:
        self.notebook.select(self.views[key].frame)

    def current(self) -> View:
        selected = self.notebook.select()
        return next(view for view in self.views.values() if str(view.frame) == selected)

    def set_enabled(self, key: str, enabled: bool) -> None:
        self.notebook.tab(self.views[key].frame, state="normal" if enabled else "disabled")

    def is_enabled(self, key: str) -> bool:
        return bool(self.notebook.tab(self.views[key].frame, "state") == "normal")


class CertApp:
    """Main window used after a project is selected."""

    def __init__(self, root: tk.Tk, project_path: str | Path) -> None:
        self.root = root
        project_path = Path(project_path).resolve()
        self.global_config = load_config()
        config: dict[str, Any] = load_project_config(project_path)
        project_name = config.get("project_name", project_path.name)
        self.root.title(f"OPC UA Certificate Manager - {project_name}")
        self.root.geometry("1000x780")
        self.root.minsize(900, 650)
        theme.apply_theme(self.root, self.global_config.get("theme", theme.DEFAULT_MODE))

        container = ttk.Frame(self.root, padding=theme.PAD)
        container.pack(fill="both", expand=True)
        self.activity = ActivityLog(container)
        self.context = AppContext(self.root, project_path, config, self.global_config, self.activity.write)
        self.navigator = TabNavigator(container)
        self.navigator.notebook.pack(fill="both", expand=True)
        self.activity.frame.pack(fill="both", expand=False, pady=(theme.PAD, 0))

        for view in (
            CAView(self.context, self.navigator.notebook),
            CertificateView(self.context, self.navigator.notebook, "server"),
            CertificateView(self.context, self.navigator.notebook, "client"),
            BatchView(self.context, self.navigator.notebook),
            LogView(self.context, self.navigator.notebook),
        ):
            self.navigator.add(view)
        self.context.subscribe(CA_CREATED, self._update_enabled_views)

        self.menu_bar = MenuBar(
            root=self.root,
            on_new_project=self._on_new_project,
            on_open_project=self._on_open_project,
            on_exit=self._on_exit,
            on_view_logs=lambda: self.navigator.select("log"),
            on_settings_changed=self._on_settings_changed,
            on_context_help=self.open_context_help,
            project_loaded=True,
        )
        self.context.log(f"Project loaded: {project_name}")
        self.context.log(f"Project folder: {project_path}")
        self._update_enabled_views()
        if not has_valid_ca(project_path):
            messagebox.showwarning(
                self.context.t("messages.ca_required", "CA Required"),
                self.context.t("messages.ca_required_message", "Create a CA before generating certificates."),
                parent=self.root,
            )
            self.context.log("CA not found. Server, client, and batch screens disabled.", "warning")

    @property
    def views(self) -> dict[str, View]:
        return self.navigator.views

    @property
    def project_path(self) -> Path:
        return self.context.project_path

    def _update_enabled_views(self) -> None:
        has_ca = self.context.has_ca()
        for view in self.views.values():
            if view.requires_ca:
                self.navigator.set_enabled(view.key, has_ca)

    def open_context_help(self) -> None:
        """F1: open the manual at the topic of the current screen."""
        view = self.navigator.current()
        open_help(self.root, view.help_manual, view.help_anchor)

    def _on_settings_changed(self, settings: dict[str, Any]) -> None:
        previous_language = self.global_config.get("language")
        self.global_config.update(settings)
        theme.apply_theme(self.root, self.global_config.get("theme", theme.DEFAULT_MODE))
        self.context.log("Settings updated.", "success")
        if settings.get("language") and settings.get("language") != previous_language:
            messagebox.showinfo(
                "Language Changed",
                "The language preference was saved. Restart the application to refresh all existing controls.",
                parent=self.root,
            )

    def _on_new_project(self) -> None:
        self.root.destroy()
        main()

    def _on_open_project(self, project_path: str | None = None) -> None:
        if project_path is None:
            project_path = filedialog.askdirectory(title="Select Project Folder", parent=self.root)
        if project_path:
            self.root.destroy()
            main(project_path)

    def _on_exit(self) -> None:
        self.root.destroy()


def main(project_path: str | None = None) -> None:
    """Start the application with an optional project path."""
    root = tk.Tk()
    if project_path:
        CertApp(root, project_path)
    else:
        from opcuacertmanager.ui.start_screen import StartScreen

        StartScreen(root, lambda path: _open_project_from_start(root, path))
    root.mainloop()


def _open_project_from_start(root: tk.Tk, project_path: str) -> None:
    root.destroy()
    main(project_path)


if __name__ == "__main__":
    main()

"""Main application window of OPC UA Certificate Manager.

The window is a shell: the header (project and CA status), the sidebar, the
screen in use, the activity log, and the status bar. Each screen is a
:class:`~opcuacertmanager.ui.views.base.View` in ``opcuacertmanager/ui/views``.
A change of language rebuilds the window, so every text is translated at once
without a restart.
"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk
from typing import Any

from opcuacertmanager.core.inventory import CERT_WARNING_DAYS, ca_status, certificates, counts, expiring
from opcuacertmanager.core.project_manager import load_project_config
from opcuacertmanager.core.reconcile import reconcile_log
from opcuacertmanager.ui import dialogs, theme
from opcuacertmanager.ui.context import CA_CHANGED, CA_CREATED, LOG_CHANGED, THEME_CHANGED, AppContext
from opcuacertmanager.ui.help_window import open_help
from opcuacertmanager.ui.menu_bar import AppMenus
from opcuacertmanager.ui.navigation import Header, Sidebar
from opcuacertmanager.ui.views import (
    BatchView,
    CAView,
    CertificateView,
    CsrView,
    InventoryView,
    LogView,
    OverviewView,
    View,
)
from opcuacertmanager.ui.widgets import ActivityLog, StatusBar
from opcuacertmanager.utils.config import load_config
from opcuacertmanager.utils.i18n import set_language, tr


class CertApp:
    """Main window used after a project is selected.

    ``CertApp.last`` is the window built last; :meth:`rebuild` replaces it.

    Args:
        root: The Tk main window.
        project_path: The project folder.
        ca_password: The CA password already entered in this session, if any.
        start_view: The screen to show first; by default the Overview, or the CA screen without a CA.
    """

    last: CertApp | None = None

    def __init__(
        self,
        root: tk.Tk,
        project_path: str | Path,
        ca_password: str | None = None,
        start_view: str | None = None,
    ) -> None:
        self.root = root
        CertApp.last = self
        project_path = Path(project_path).resolve()
        self.global_config = load_config()
        set_language(self.global_config.get("language", "en"))
        config: dict[str, Any] = load_project_config(project_path)
        self.project_name = config.get("project_name", project_path.name)
        self.root.title(f"{tr('app.title')} — {self.project_name}")
        self.root.geometry("1120x780")
        self.root.minsize(940, 640)
        theme.apply_theme(self.root, self.global_config.get("theme", theme.DEFAULT_MODE))

        self.container = ttk.Frame(self.root)
        self.container.pack(fill="both", expand=True)
        self.header = Header(self.container, self.project_name)
        self.header.frame.pack(fill="x")
        self.status = StatusBar(self.container, dialogs.open_in_file_manager, self.copy_path, self.toggle_log)
        self.status.frame.pack(fill="x", side="bottom")
        self.activity = ActivityLog(self.container)
        self.log_visible = False
        body = ttk.Frame(self.container)
        body.pack(fill="both", expand=True)
        content = ttk.Frame(body)
        self.navigator = Sidebar(body, content, self.open_preferences)
        self.navigator.frame.pack(side="left", fill="y")
        content.pack(side="left", fill="both", expand=True)

        self.context = AppContext(self.root, project_path, config, self.global_config, self.activity.write)
        self.context.remember_ca_password(ca_password)
        self.context.show_status = self._show_status
        self.context.set_busy = self.status.set_busy
        self.context.open_help = self._open_help
        self.context.navigate = self.navigator.select

        for view in (
            OverviewView(self.context, content),
            CAView(self.context, content),
            CertificateView(self.context, content, "server"),
            CertificateView(self.context, content, "client"),
            CertificateView(self.context, content, "user"),
            CsrView(self.context, content),
            BatchView(self.context, content),
            InventoryView(self.context, content),
            LogView(self.context, content),
        ):
            self.navigator.add(view)
        for event in (CA_CREATED, CA_CHANGED, LOG_CHANGED):
            self.context.subscribe(event, self.update_project_state)

        self.menus = AppMenus(
            root=self.root,
            on_new_project=self._on_new_project,
            on_open_project=self._on_open_project,
            on_exit=self._on_exit,
            on_context_help=self.open_context_help,
        )
        self.header.add_menu(tr("menu.help"), self.menus.help)
        self.file_item = self.navigator.add_menu(tr("menu.files"), self.menus.files)
        self.root.bind("<Control-Shift-O>", lambda _event: self._open_last_folder())
        self.root.bind("<Control-Shift-o>", lambda _event: self._open_last_folder())
        self.context.log(tr("activity.project_loaded", name=self.project_name))
        self.context.log(tr("activity.project_folder", path=project_path))
        self._reconcile_log()
        self.update_project_state()
        has_ca = self.context.has_ca()
        self.navigator.select(start_view or ("overview" if has_ca else "ca"))
        if not has_ca:
            self.context.report(tr("status.no_ca"), "warning")
        elif soon := expiring(certificates(self.project_path)):
            self.context.report(tr("status.expiring", count=len(soon), days=CERT_WARNING_DAYS), "warning")

    @property
    def views(self) -> dict[str, View]:
        return self.navigator.views

    def _reconcile_log(self) -> None:
        """Add the log rows that the certificate files and the CRL prove are missing."""
        try:
            repairs = reconcile_log(self.project_path)
        except (OSError, ValueError) as error:
            self.context.report(tr("log.repair_failed", error=error), "warning")
            return
        if repairs:
            self.context.log(tr("log.repaired", count=len(repairs)), "warning")

    @property
    def project_path(self) -> Path:
        return self.context.project_path

    def update_project_state(self) -> None:
        """Refresh the CA status, the sidebar counts, and which screens can be used."""
        has_ca = self.context.has_ca()
        for view in self.views.values():
            if view.requires_ca:
                self.navigator.set_enabled(view.key, has_ca, tr("nav.needs_ca"))
        self.header.show_ca(ca_status(self.project_path))
        records = certificates(self.project_path)
        number = counts(records)
        for kind in ("server", "client", "user"):
            self.navigator.set_badge(kind, str(number[kind]) if number[kind] else "")
        soon = len(expiring(records))
        self.navigator.set_badge("inventory", f"{soon} !" if soon else "")

    # ------------------------------------------------------------ status bar
    def _show_status(self, message: str, level: str, path: str | Path | None) -> None:
        self.status.show(message, level, path)
        if level == "error" and not self.log_visible:
            self.toggle_log()

    def copy_path(self, path: str) -> None:
        self.root.clipboard_clear()
        self.root.clipboard_append(path)
        self.status.show(tr("status.copied", path=path), "info", path)

    def toggle_log(self) -> None:
        """Show or hide the activity log above the status bar."""
        self.log_visible = not self.log_visible
        if self.log_visible:
            self.activity.frame.pack(fill="x", side="bottom", before=self.status.frame)
        else:
            self.activity.frame.pack_forget()

    def _open_last_folder(self) -> None:
        if self.status.path:
            dialogs.open_in_file_manager(self.status.path)

    # ------------------------------------------------------------- settings
    def open_preferences(self) -> None:
        """Open the settings dialog (theme, language, export format)."""
        from opcuacertmanager.ui.settings_dialog import show_settings_dialog

        show_settings_dialog(self.root, on_settings_changed=self._on_settings_changed)

    def apply_theme(self) -> None:
        theme.apply_theme(self.root, self.global_config.get("theme", theme.DEFAULT_MODE))
        self.context.emit(THEME_CHANGED)

    def _open_help(self, manual: str, anchor: str) -> None:
        open_help(self.root, manual, anchor)

    def open_context_help(self) -> None:
        """F1: open the manual at the topic of the current screen."""
        self.navigator.current().open_help()

    def _on_settings_changed(self, settings: dict[str, Any]) -> None:
        previous_language = self.global_config.get("language")
        self.global_config.update(settings)
        if settings.get("language") and settings.get("language") != previous_language:
            self.rebuild()
            return
        self.apply_theme()
        self.context.report(tr("status.settings_saved"), "success")

    def rebuild(self) -> CertApp:
        """Build the window again, for example in another language, keeping the screen and CA password."""
        current = self.navigator.current().key
        password = self.context._ca_password
        for child in self.root.winfo_children():
            child.destroy()
        app = CertApp(self.root, self.project_path, ca_password=password, start_view=current)
        app.context.report(tr("status.settings_saved"), "success")
        return app

    # -------------------------------------------------------------- projects
    def _on_new_project(self) -> None:
        self.root.destroy()
        main()

    def _on_open_project(self, project_path: str | None = None) -> None:
        if project_path is None:
            # askdirectory returns "" or () when the dialog is cancelled.
            project_path = filedialog.askdirectory(title=tr("dialog.select_project"), parent=self.root) or None
        if project_path:
            self.root.destroy()
            main(project_path)

    def _on_exit(self) -> None:
        self.root.destroy()


def main(project_path: str | None = None) -> None:
    """Start the application with an optional project path."""
    root = tk.Tk()
    set_language(load_config().get("language", "en"))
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

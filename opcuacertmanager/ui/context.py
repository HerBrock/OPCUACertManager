"""
State shared by the main window and its views.

A view never talks to another view directly: it reads the project through the
:class:`AppContext` and announces changes with :meth:`AppContext.emit`. Other
views subscribe to the events they care about. This keeps each view
independent, so the navigation (tabs today, a sidebar later) can change
without touching the views.
"""

from __future__ import annotations

import threading
import time
import tkinter as tk
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Any

from opcuacertmanager.core.ca import ca_key_is_encrypted, load_ca
from opcuacertmanager.core.project_manager import get_ca_folder, has_valid_ca, log_certificate, save_project_config
from opcuacertmanager.ui import dialogs
from opcuacertmanager.utils.cert_export import PasswordRequiredError
from opcuacertmanager.utils.i18n import tr

# Events
CA_CREATED = "ca_created"
CA_CHANGED = "ca_changed"  # CRL published or certificate revoked
LOG_CHANGED = "log_changed"  # a row was added to the certificate log
BUSY_CHANGED = "busy_changed"  # a background task started or finished
THEME_CHANGED = "theme_changed"  # light and dark were switched

POLL_MS = 50


class Task:
    """Work running in a background thread; the result is handed back on the Tk thread."""

    def __init__(self, work: Callable[[], Any]) -> None:
        self.result: Any = None
        self.error: BaseException | None = None
        self.thread = threading.Thread(target=self._run, args=(work,), daemon=True)

    def _run(self, work: Callable[[], Any]) -> None:
        try:
            self.result = work()
        except Exception as error:  # noqa: BLE001 - handed to the Tk thread
            self.error = error


class AppContext:
    """The open project, settings, and services available to every view."""

    def __init__(
        self,
        root: tk.Misc,
        project_path: Path,
        config: dict[str, Any],
        global_config: dict[str, Any],
        log: Callable[[str, str], None],
    ) -> None:
        self.root = root
        self.project_path = project_path
        self.config = config
        self.global_config = global_config
        self._log = log
        self._ca_password: str | None = None
        self._listeners: dict[str, list[Callable[[], None]]] = defaultdict(list)
        self.tasks: list[Task] = []
        # Set by the main window.
        self.show_status: Callable[[str, str, str | Path | None], None] = lambda _m, _l, _p: None
        self.set_busy: Callable[[bool, str], None] = lambda _busy, _message: None
        self.open_help: Callable[[str, str], None] = lambda _manual, _anchor: None
        self.navigate: Callable[[str], None] = lambda _key: None

    # ------------------------------------------------------------- services
    def log(self, message: str, level: str = "info") -> None:
        """Write to the activity log."""
        self._log(message, level)

    def t(self, key: str, **values: object) -> str:
        """Return a translated text (see :func:`opcuacertmanager.utils.i18n.tr`)."""
        return tr(key, **values)

    def report(self, message: str, level: str = "info", path: str | Path | None = None) -> None:
        """Show a result in the status bar and write it to the activity log."""
        self.log(message, level)
        self.show_status(message, level, path)

    def record(self, *row: str, done: str = "") -> bool:
        """
        Append a row to the certificate log (arguments of :func:`log_certificate` after the project).

        The certificate files are already written when this runs, so a failed
        log write (for example, the CSV is open in Excel) must not look like a
        failed operation: the user is told that ``done`` happened, that the log
        could not be updated, and that it is repaired when the project opens.

        Returns:
            True if the row was written.
        """
        try:
            log_certificate(self.project_path, *row)
        except OSError as error:
            message = tr("log.write_failed", done=done or tr("log.write_failed_default"), error=error)
            self.report(message, "warning")
            messagebox.showwarning(tr("log.write_failed_title"), message, parent=self.root)
            return False
        return True

    # ------------------------------------------------------ background work
    @property
    def busy(self) -> bool:
        return bool(self.tasks)

    def run_task(
        self,
        work: Callable[[], Any],
        on_done: Callable[[Any], None],
        on_error: Callable[[BaseException], None] | None = None,
        message: str = "",
    ) -> Task:
        """Run ``work`` in a background thread so the window keeps responding.

        ``work`` must not touch Tk widgets. ``on_done`` (with the result) or
        ``on_error`` (with the exception) runs afterwards on the Tk thread.
        """
        task = Task(work)
        self.tasks.append(task)
        self.set_busy(True, message)
        self.emit(BUSY_CHANGED)
        task.thread.start()

        def poll() -> None:
            if task.thread.is_alive():
                self.root.after(POLL_MS, poll)
                return
            self._finish(task, on_done, on_error)

        self.root.after(POLL_MS, poll)
        return task

    def _finish(
        self, task: Task, on_done: Callable[[Any], None], on_error: Callable[[BaseException], None] | None
    ) -> None:
        if task not in self.tasks:
            return
        self.tasks.remove(task)
        if not self.tasks:
            self.set_busy(False, "")
        self.emit(BUSY_CHANGED)
        if task.error is not None:
            if on_error is None:
                self.report(tr("errors.unexpected", error=task.error), "error")
            else:
                on_error(task.error)
            return
        on_done(task.result)

    def wait_for_tasks(self, timeout: float = 60.0) -> None:
        """Process events until every background task has finished (used by tests)."""
        deadline = time.monotonic() + timeout
        while self.tasks and time.monotonic() < deadline:
            self.root.update()
            time.sleep(0.01)
        self.root.update()

    @property
    def ca_folder(self) -> Path:
        return get_ca_folder(self.project_path)

    def has_ca(self) -> bool:
        return has_valid_ca(self.project_path)

    def project_folder(self, kind: str) -> Path:
        """Return the configured output folder for ``server`` or ``client``."""
        folder = str(self.config.get(f"{kind}_folder", f"certs/{kind}"))
        return (self.project_path / folder).resolve()

    def save_setting(self, key: str, value: Any) -> None:
        """Store a value in the project configuration."""
        self.config[key] = value
        save_project_config(self.project_path, self.config)

    def browse_folder(self, variable: tk.StringVar, title: str, config_key: str | None = None) -> None:
        """Let the user pick a folder; store it in ``variable`` and optionally in the project."""
        folder = filedialog.askdirectory(title=title, initialdir=str(self.project_path), parent=self.root)
        if not folder:
            return
        resolved = str(Path(folder).resolve())
        variable.set(resolved)
        if config_key:
            self.save_setting(config_key, resolved)
        self.log(tr("activity.folder_selected", path=resolved))

    def remember_ca_password(self, password: str | None) -> None:
        self._ca_password = password

    def get_ca_password(self) -> tuple[bool, str | None]:
        """Return (ok, password) for the CA key, asking once per session if it is encrypted."""
        ca_folder = self.ca_folder
        if not ca_key_is_encrypted(ca_folder):
            return True, None
        while True:
            if self._ca_password is None:
                password = dialogs.ask_password(self.root, tr("password.ca_title"), tr("password.ca_prompt"))
                if password is None:
                    return False, None
            else:
                password = self._ca_password
            try:
                load_ca(ca_folder, password)
            except PasswordRequiredError:
                continue
            except ValueError as error:
                self._ca_password = None
                messagebox.showerror(tr("password.wrong"), str(error), parent=self.root)
                continue
            self._ca_password = password
            return True, password

    # --------------------------------------------------------------- events
    def subscribe(self, event: str, callback: Callable[[], None]) -> None:
        self._listeners[event].append(callback)

    def emit(self, event: str) -> None:
        for callback in list(self._listeners[event]):
            callback()

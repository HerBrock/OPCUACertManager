"""
State shared by the main window and its views.

A view never talks to another view directly: it reads the project through the
:class:`AppContext` and announces changes with :meth:`AppContext.emit`. Other
views subscribe to the events they care about. This keeps each view
independent, so the navigation (tabs today, a sidebar later) can change
without touching the views.
"""

from __future__ import annotations

import tkinter as tk
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Any

from opcuacertmanager.core.ca import ca_key_is_encrypted, load_ca
from opcuacertmanager.core.project_manager import get_ca_folder, has_valid_ca, save_project_config
from opcuacertmanager.ui import dialogs
from opcuacertmanager.utils.cert_export import PasswordRequiredError
from opcuacertmanager.utils.i18n import get_translator

# Events
CA_CREATED = "ca_created"
CA_CHANGED = "ca_changed"  # CRL published or certificate revoked
LOG_CHANGED = "log_changed"  # a row was added to the certificate log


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

    # ------------------------------------------------------------- services
    def log(self, message: str, level: str = "info") -> None:
        """Write to the activity log."""
        self._log(message, level)

    def t(self, key: str, fallback: str) -> str:
        """Return a translated text."""
        return get_translator(self.global_config.get("language", "en")).get(key, fallback)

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
        self.log(f"Folder selected: {resolved}")

    def remember_ca_password(self, password: str | None) -> None:
        self._ca_password = password

    def get_ca_password(self) -> tuple[bool, str | None]:
        """Return (ok, password) for the CA key, asking once per session if it is encrypted."""
        ca_folder = self.ca_folder
        if not ca_key_is_encrypted(ca_folder):
            return True, None
        while True:
            if self._ca_password is None:
                password = dialogs.ask_password(self.root, "CA Password", "Enter the password of the project CA key.")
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
                messagebox.showerror("Wrong Password", str(error), parent=self.root)
                continue
            self._ca_password = password
            return True, password

    # --------------------------------------------------------------- events
    def subscribe(self, event: str, callback: Callable[[], None]) -> None:
        self._listeners[event].append(callback)

    def emit(self, event: str) -> None:
        for callback in list(self._listeners[event]):
            callback()

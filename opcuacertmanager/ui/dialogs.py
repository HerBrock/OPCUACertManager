"""Small reusable dialogs and helpers for the Tkinter interface."""

from __future__ import annotations

import os
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from opcuacertmanager.ui import theme
from opcuacertmanager.utils.cert_export import MIN_PASSWORD_LENGTH
from opcuacertmanager.utils.i18n import tr


class PasswordDialog:
    """Modal dialog that asks for a password, optionally twice for confirmation."""

    def __init__(self, parent: tk.Misc, title: str, prompt: str, confirm: bool = False) -> None:
        self.result: str | None = None
        self.confirm = confirm
        self.top = tk.Toplevel(parent)
        self.top.title(title)
        self.top.resizable(False, False)
        self.top.transient(parent.winfo_toplevel())

        frame = ttk.Frame(self.top, padding=16)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=prompt, wraplength=360, justify="left").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 10)
        )
        ttk.Label(frame, text=tr("password.password")).grid(row=1, column=0, sticky="w", pady=4)
        self.password = ttk.Entry(frame, show="•", width=32)
        self.password.grid(row=1, column=1, sticky="ew", pady=4)
        if confirm:
            ttk.Label(frame, text=tr("password.confirm")).grid(row=2, column=0, sticky="w", pady=4)
            self.repeat = ttk.Entry(frame, show="•", width=32)
            self.repeat.grid(row=2, column=1, sticky="ew", pady=4)
            ttk.Label(frame, text=tr("password.min_length", count=MIN_PASSWORD_LENGTH), style=theme.MUTED).grid(
                row=3, column=0, columnspan=2, sticky="w"
            )
        buttons = ttk.Frame(frame)
        buttons.grid(row=4, column=0, columnspan=2, pady=(12, 0), sticky="e")
        ttk.Button(buttons, text=tr("buttons.ok"), command=self._ok, width=10, style=theme.ACCENT_BUTTON).pack(
            side="left", padx=4
        )
        ttk.Button(buttons, text=tr("buttons.cancel"), command=self.top.destroy, width=10).pack(side="left")
        self.top.bind("<Return>", lambda _: self._ok())
        self.top.bind("<Escape>", lambda _: self.top.destroy())
        self.password.focus_set()
        self.top.grab_set()
        self.top.wait_window()

    def _ok(self) -> None:
        value = self.password.get()
        if self.confirm:
            if len(value) < MIN_PASSWORD_LENGTH:
                messagebox.showwarning(
                    tr("password.too_short_title"),
                    tr("password.min_length", count=MIN_PASSWORD_LENGTH),
                    parent=self.top,
                )
                return
            if value != self.repeat.get():
                messagebox.showwarning(tr("password.differ_title"), tr("password.differ"), parent=self.top)
                return
        self.result = value
        self.top.destroy()


def ask_password(parent: tk.Misc, title: str, prompt: str) -> str | None:
    """Ask for an existing password. Returns None when cancelled."""
    return PasswordDialog(parent, title, prompt).result


def ask_new_password(parent: tk.Misc, title: str, prompt: str) -> str | None:
    """Ask for a new password twice. Returns None when cancelled."""
    return PasswordDialog(parent, title, prompt, confirm=True).result


def open_in_file_manager(path: str | Path) -> None:
    """Open a folder (or the folder containing a file) in the system file manager."""
    target = Path(path)
    folder = target if target.is_dir() else target.parent
    if sys.platform == "win32":
        os.startfile(folder)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(folder)])
    else:
        subprocess.Popen(["xdg-open", str(folder)])

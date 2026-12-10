"""
Reusable form widgets.

Views build their forms with these helpers instead of placing labels and
entries by hand, so a new layout (sections, inline validation, tooltips) can be
introduced here once for every form.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from tkinter import scrolledtext, ttk

from opcuacertmanager.ui import theme

KEY_SIZES = ("2048", "4096")
EXPORT_FORMATS = ("PEM", "DER")
CERT_EXTENSIONS = (".pem", ".cer", ".crt", ".der")


class Form:
    """A two-column grid form: label on the left, control on the right.

    Rows are added in order; :attr:`row` is the next free row.
    """

    def __init__(self, parent: tk.Misc, padding: int = theme.PAD) -> None:
        self.frame = ttk.Frame(parent, padding=padding)
        self.frame.columnconfigure(1, weight=1)
        self.row = 0

    def _next(self) -> int:
        row = self.row
        self.row += 1
        return row

    def _label(self, row: int, text: str, sticky: str = "w") -> None:
        ttk.Label(self.frame, text=text).grid(row=row, column=0, sticky=sticky, padx=theme.PAD, pady=theme.PAD_SMALL)

    def heading(self, text: str) -> ttk.Label:
        """Add a full-width heading."""
        label = ttk.Label(self.frame, text=text, style=theme.HEADING)
        label.grid(
            row=self._next(), column=0, columnspan=3, sticky="w", padx=theme.PAD, pady=(theme.PAD, theme.PAD_LARGE)
        )
        return label

    def hint(self, text: str, wraplength: int = 760) -> ttk.Label:
        """Add a muted explanation under the previous row."""
        label = ttk.Label(self.frame, text=text, style=theme.MUTED, wraplength=wraplength)
        label.grid(row=self._next(), column=1, columnspan=2, sticky="w", padx=theme.PAD, pady=(0, theme.PAD_SMALL))
        return label

    def entry(self, label: str, value: str | int = "", width: int = 45) -> ttk.Entry:
        """Add a labelled text entry."""
        row = self._next()
        self._label(row, label)
        entry = ttk.Entry(self.frame, width=width)
        entry.insert(0, str(value))
        entry.grid(row=row, column=1, sticky="w", padx=theme.PAD, pady=theme.PAD_SMALL)
        return entry

    def entry_with_button(self, label: str, value: str, button: str, command: Callable[[], None]) -> ttk.Entry:
        """Add a labelled entry with an action button on its right."""
        entry = self.entry(label, value)
        ttk.Button(self.frame, text=button, command=command).grid(
            row=self.row - 1, column=2, sticky="w", padx=theme.PAD
        )
        return entry

    def combo(self, label: str, values: tuple[str, ...], value: str, width: int = 12) -> tk.StringVar:
        """Add a labelled read-only drop-down list."""
        row = self._next()
        self._label(row, label)
        variable = tk.StringVar(value=value)
        ttk.Combobox(self.frame, textvariable=variable, values=values, state="readonly", width=width).grid(
            row=row, column=1, sticky="w", padx=theme.PAD, pady=theme.PAD_SMALL
        )
        return variable

    def key_size(self, value: int | str = 2048) -> tk.StringVar:
        """Add the RSA key size selector."""
        return self.combo("Key size:", KEY_SIZES, str(value))

    def export_format(self, value: str = "PEM") -> tuple[tk.StringVar, tk.StringVar]:
        """Add the encoding and file extension selectors on one row."""
        row = self._next()
        self._label(row, "Export format:")
        format_var = tk.StringVar(value=value)
        extension_var = tk.StringVar(value=".pem" if value == "PEM" else ".cer")
        holder = ttk.Frame(self.frame)
        holder.grid(row=row, column=1, sticky="w", padx=theme.PAD, pady=theme.PAD_SMALL)
        ttk.Combobox(holder, textvariable=format_var, values=EXPORT_FORMATS, state="readonly", width=8).pack(
            side="left"
        )
        ttk.Label(holder, text="  file extension:").pack(side="left")
        ttk.Combobox(holder, textvariable=extension_var, values=CERT_EXTENSIONS, state="readonly", width=6).pack(
            side="left"
        )
        return format_var, extension_var

    def folder(self, label: str, path: Path | str, browse: Callable[[], None]) -> tk.StringVar:
        """Add a folder display with a Browse button."""
        row = self._next()
        self._label(row, label)
        variable = tk.StringVar(value=str(Path(path).resolve()))
        ttk.Label(self.frame, textvariable=variable, anchor="w").grid(
            row=row, column=1, sticky="ew", padx=theme.PAD, pady=theme.PAD_SMALL
        )
        ttk.Button(self.frame, text="Browse...", command=browse).grid(
            row=row, column=2, padx=theme.PAD, pady=theme.PAD_SMALL
        )
        return variable

    def text(self, label: str, height: int = 3, width: int = 56) -> tk.Text:
        """Add a multi-line text box."""
        row = self._next()
        self._label(row, label, sticky="nw")
        widget = tk.Text(self.frame, width=width, height=height, relief="solid", borderwidth=1, font=theme.font("body"))
        theme.register_widget(widget)
        widget.grid(row=row, column=1, columnspan=2, sticky="ew", padx=theme.PAD, pady=theme.PAD_SMALL)
        return widget

    def checkbox(self, text: str, value: bool = False) -> tk.BooleanVar:
        """Add a check box in the control column."""
        variable = tk.BooleanVar(value=value)
        ttk.Checkbutton(self.frame, text=text, variable=variable).grid(
            row=self._next(), column=1, columnspan=2, sticky="w", padx=theme.PAD, pady=2
        )
        return variable

    def button(self, text: str, command: Callable[[], None], accent: bool = True, width: int = 28) -> ttk.Button:
        """Add a full-width, centred action button."""
        button = ttk.Button(
            self.frame, text=text, command=command, width=width, style=theme.ACCENT_BUTTON if accent else "TButton"
        )
        button.grid(row=self._next(), column=0, columnspan=3, pady=theme.PAD_LARGE)
        return button

    def frame_row(self) -> ttk.Frame:
        """Add an empty full-width frame for custom content."""
        holder = ttk.Frame(self.frame)
        holder.grid(row=self._next(), column=0, columnspan=3, sticky="ew", padx=theme.PAD, pady=theme.PAD_SMALL)
        return holder


class ActivityLog:
    """The session's message panel (info, success, warning, error)."""

    LEVELS = ("info", "success", "warning", "error")

    def __init__(self, parent: tk.Misc, height: int = 8) -> None:
        self.frame = ttk.LabelFrame(parent, text="Activity Log", padding=theme.PAD)
        self.text = scrolledtext.ScrolledText(
            self.frame, height=height, wrap=tk.WORD, font=theme.font("mono"), state="disabled", relief="flat"
        )
        for level in self.LEVELS:
            self.text.tag_configure(level)
        theme.register_widget(self.text)
        self.text.pack(fill="both", expand=True)
        ttk.Button(self.frame, text="Clear Log", command=self.clear).pack(pady=(theme.PAD_SMALL, 0))

    def write(self, message: str, level: str = "info") -> None:
        """Append a timestamped message."""
        self.text.configure(state="normal")
        self.text.insert(tk.END, f"[{datetime.now():%H:%M:%S}] ", "info")
        self.text.insert(tk.END, f"{message}\n", level if level in self.LEVELS else "info")
        self.text.see(tk.END)
        self.text.configure(state="disabled")

    def clear(self) -> None:
        """Remove every message."""
        self.text.configure(state="normal")
        self.text.delete("1.0", tk.END)
        self.text.configure(state="disabled")
        self.write("Log cleared.")


def make_table(
    parent: tk.Misc, columns: dict[str, tuple[str, int]], height: int = 10, horizontal: bool = False
) -> ttk.Treeview:
    """Create a Treeview with headings and scroll bars inside ``parent``.

    Args:
        columns: ``{key: (heading, width)}`` in display order.
    """
    tree = ttk.Treeview(parent, columns=tuple(columns), show="headings", height=height)
    for key, (heading, width) in columns.items():
        tree.heading(key, text=heading)
        tree.column(key, width=width, anchor="w")
    y_scroll = ttk.Scrollbar(parent, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=y_scroll.set)
    tree.grid(row=0, column=0, sticky="nsew")
    y_scroll.grid(row=0, column=1, sticky="ns")
    if horizontal:
        x_scroll = ttk.Scrollbar(parent, orient="horizontal", command=tree.xview)
        tree.configure(xscrollcommand=x_scroll.set)
        x_scroll.grid(row=1, column=0, sticky="ew")
    parent.grid_rowconfigure(0, weight=1)
    parent.grid_columnconfigure(0, weight=1)
    return tree

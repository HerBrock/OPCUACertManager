"""
Reusable widgets: forms with sections, field help and inline validation, the
activity log, the status bar, tooltips, and tables.

Views build their screens with these helpers instead of placing labels and
entries by hand, so every form looks and behaves the same.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from tkinter import scrolledtext, ttk
from typing import ClassVar

from opcuacertmanager.core import keys
from opcuacertmanager.core.keys import key_label, parse_key_label
from opcuacertmanager.ui import theme
from opcuacertmanager.utils import validation
from opcuacertmanager.utils.i18n import tr

KEY_CHOICES = tuple(key_label(key_type, key_size) for key_type, key_size in keys.KEY_CHOICES)
EXPORT_FORMATS = ("PEM", "DER")


def key_arguments(label: str) -> dict[str, str | int]:
    """Turn a key choice such as ``ECC nistP256`` into ``key_type`` and ``key_size`` arguments."""
    key_type, key_size = parse_key_label(label)
    return {"key_type": key_type, "key_size": key_size or 2048}


CERT_EXTENSIONS = (".pem", ".cer", ".crt", ".der")

OK_MARK = "✓"
ERROR_MARK = "✗"


class Tooltip:
    """A small window with help text, shown on mouse hover or keyboard focus."""

    DELAY_MS = 450

    def __init__(self, widget: tk.Misc, text: str | Callable[[], str], wraplength: int = 360) -> None:
        self.widget = widget
        self.text = text
        self.wraplength = wraplength
        self.window: tk.Toplevel | None = None
        self._after: str | None = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<FocusIn>", self._schedule, add="+")
        widget.bind("<Leave>", self.hide, add="+")
        widget.bind("<FocusOut>", self.hide, add="+")
        widget.bind("<ButtonPress>", self.hide, add="+")

    def current_text(self) -> str:
        return self.text() if callable(self.text) else self.text

    def _schedule(self, _event: object = None) -> None:
        self._cancel()
        self._after = self.widget.after(self.DELAY_MS, self.show)

    def _cancel(self) -> None:
        if self._after is not None:
            self.widget.after_cancel(self._after)
            self._after = None

    def show(self) -> None:
        """Show the tooltip under the widget."""
        self._after = None
        text = self.current_text()
        if self.window is not None or not text or not self.widget.winfo_exists():
            return
        window = tk.Toplevel(self.widget)
        window.wm_overrideredirect(True)
        x = self.widget.winfo_rootx()
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        window.wm_geometry(f"+{x}+{y}")
        label = tk.Label(
            window,
            text=text,
            justify="left",
            wraplength=self.wraplength,
            padx=10,
            pady=6,
            font=theme.font("small"),
            highlightthickness=1,
        )
        theme.register_widget(label, "surface", "text")
        label.configure(highlightbackground=theme.color("border"))
        label.pack()
        self.window = window

    def hide(self, _event: object = None) -> None:
        self._cancel()
        if self.window is not None:
            self.window.destroy()
            self.window = None


@dataclass
class Field:
    """One validated control of a form."""

    name: str
    get: Callable[[], str]
    check: validation.Check | None
    mark: ttk.Label
    error: ttk.Label
    section: Section | None
    help_key: str = ""
    message: str | None = field(default=None)

    def validate(self) -> bool:
        self.message = self.check(self.get()) if self.check else None
        return self.message is None


class Section:
    """A titled part of a form that can be folded to a one-line summary."""

    def __init__(
        self,
        parent: tk.Misc,
        title: str,
        summary: Callable[[], str] | None = None,
        expanded: bool = True,
    ) -> None:
        self.frame = ttk.Frame(parent)
        self.summary = summary
        self.expanded = expanded
        header = ttk.Frame(self.frame)
        header.pack(fill="x")
        self.title = title
        # A button, not a label, so that Tab reaches it and Space or Enter folds it.
        self.toggle_button = ttk.Button(
            header, style=theme.SECTION_BUTTON, cursor="hand2", takefocus=True, command=self.toggle
        )
        self.toggle_button.pack(side="left")
        self.toggle_button.bind("<Return>", lambda _event: self.toggle())
        self.summary_label = ttk.Label(header, text="", style=theme.MUTED)
        self.summary_label.pack(side="left", padx=(theme.PAD_LARGE, 0))
        ttk.Separator(self.frame).pack(fill="x", pady=(theme.PAD_SMALL, theme.PAD_SMALL))
        self.body = ttk.Frame(self.frame, padding=(theme.PAD_LARGE + theme.PAD, 0, 0, theme.PAD))
        self.body.columnconfigure(1, weight=1)
        self.rows = 0
        self._update(summary=False)  # the fields of the summary do not exist yet

    def toggle(self) -> None:
        self.set_expanded(not self.expanded)

    def set_expanded(self, expanded: bool) -> None:
        self.expanded = expanded
        self._update()

    def refresh_summary(self) -> None:
        if self.summary is not None:
            self.summary_label.configure(text="" if self.expanded else self.summary())

    def _update(self, summary: bool = True) -> None:
        sign = "\u2212" if self.expanded else "+"  # minus when open, plus when folded (glyphs every font has)
        self.toggle_button.configure(text=f"{sign}  {self.title}")
        if self.expanded:
            self.body.pack(fill="x")
        else:
            self.body.pack_forget()
        if summary:
            self.refresh_summary()


class Form:
    """A form made of sections; each row is a label, a control, and a validity mark.

    F1 in a control opens the manual at the topic of its field (``help_key`` and ``help_anchors``).

    Args:
        parent: Where the form is placed (call ``form.frame.pack(...)``).
        on_change: Called with True or False (form valid) after every change.
        on_help: Opens the manual at an anchor; used by F1.
        help_anchors: The manual anchor of each help key, for F1.
        on_submit: Called when Enter is pressed in a text field.
    """

    def __init__(
        self,
        parent: tk.Misc,
        on_change: Callable[[bool], None] | None = None,
        on_help: Callable[[str], None] | None = None,
        help_anchors: dict[str, str] | None = None,
        on_submit: Callable[[], None] | None = None,
    ) -> None:
        self.frame = ttk.Frame(parent)
        self.on_change = on_change
        self.on_submit = on_submit
        self.on_help = on_help
        self.help_anchors = help_anchors or {}
        self.fields: list[Field] = []
        self.sections: list[Section] = []
        self.current: Section | None = None
        self._plain = ttk.Frame(self.frame)
        self._plain.columnconfigure(1, weight=1)
        self._plain.pack(fill="x")
        self._plain_rows = 0
        self.variables: list[tk.Variable] = []  # Tk forgets a variable once Python drops it
        self.active = False  # becomes True with the first refresh(), once every field exists

    # --------------------------------------------------------------- layout
    @property
    def grid(self) -> ttk.Frame:
        return self.current.body if self.current else self._plain

    def _next(self) -> int:
        if self.current:
            self.current.rows += 1
            return self.current.rows - 1
        self._plain_rows += 1
        return self._plain_rows - 1

    def section(self, title: str, summary: Callable[[], str] | None = None, expanded: bool = True) -> Section:
        """Start a new section; the following rows go into it."""
        section = Section(self.frame, title, summary, expanded)
        section.frame.pack(fill="x", pady=(theme.PAD, 0))
        self.sections.append(section)
        self.current = section
        return section

    def heading(self, text: str) -> ttk.Label:
        label = ttk.Label(self.grid, text=text, style=theme.HEADING)
        label.grid(row=self._next(), column=0, columnspan=3, sticky="w", pady=(0, theme.PAD))
        return label

    def hint(self, text: str, wraplength: int = 620) -> ttk.Label:
        """Add a muted explanation under the previous row."""
        label = ttk.Label(self.grid, text=text, style=theme.MUTED, wraplength=wraplength, justify="left")
        label.grid(row=self._next(), column=1, columnspan=3, sticky="w", pady=(0, theme.PAD_SMALL))
        return label

    def _label(self, row: int, text: str) -> None:
        ttk.Label(self.grid, text=text).grid(
            row=row, column=0, sticky="w", padx=(0, theme.PAD_LARGE), pady=theme.PAD_SMALL
        )

    def _register(
        self, name: str, row: int, get: Callable[[], str], check: validation.Check | None, help_key: str
    ) -> Field:
        mark = ttk.Label(self.grid, text="", width=2)
        mark.grid(row=row, column=2, padx=(theme.PAD_SMALL, 0))
        error = ttk.Label(self.grid, text="", style=theme.ERROR, wraplength=520, justify="left")
        error.grid(row=self._next(), column=1, columnspan=3, sticky="w")
        error.grid_remove()
        item = Field(name, get, check, mark, error, self.current, help_key)
        self.fields.append(item)
        return item

    def _bind_help_key(self, widget: tk.Misc, help_key: str) -> None:
        """F1 on the control opens the manual at the field's topic."""
        on_help = self.on_help
        if on_help is None or not help_key:
            return
        anchor = self.help_anchors.get(help_key, "")

        def open_topic(_event: object) -> str:
            on_help(anchor)
            return "break"

        widget.bind("<F1>", open_topic)

    # ------------------------------------------------------------- controls
    def entry(
        self,
        name: str,
        label: str,
        value: str | int = "",
        check: validation.Check | None = None,
        help_key: str = "",
        width: int = 48,
    ) -> ttk.Entry:
        """Add a labelled text entry."""
        row = self._next()
        self._label(row, label)
        variable = tk.StringVar(value=str(value))
        entry = ttk.Entry(self.grid, textvariable=variable, width=width)
        entry.grid(row=row, column=1, sticky="w", pady=theme.PAD_SMALL)
        self._bind_help_key(entry, help_key)
        self._register(name, row, entry.get, check, help_key)
        self._watch(variable)
        on_submit = self.on_submit
        if on_submit is not None:
            entry.bind("<Return>", lambda _event: on_submit())
        return entry

    def entry_with_button(
        self,
        name: str,
        label: str,
        value: str,
        button: str,
        command: Callable[[], None],
        check: validation.Check | None = None,
        help_key: str = "",
    ) -> ttk.Entry:
        """Add a labelled entry with an action button under it on the right."""
        entry = self.entry(name, label, value, check, help_key)
        ttk.Button(self.grid, text=button, command=command).grid(
            row=self._next(), column=1, sticky="w", pady=(0, theme.PAD_SMALL)
        )
        return entry

    def combo(
        self, name: str, label: str, values: tuple[str, ...], value: str, help_key: str = "", width: int = 12
    ) -> tk.StringVar:
        """Add a labelled read-only drop-down list."""
        row = self._next()
        self._label(row, label)
        variable = tk.StringVar(value=value)
        combo = ttk.Combobox(self.grid, textvariable=variable, values=values, state="readonly", width=width)
        combo.grid(row=row, column=1, sticky="w", pady=theme.PAD_SMALL)
        self._bind_help_key(combo, help_key)
        self._watch(variable)
        return variable

    def key_size(self, value: int | str = 2048, help_key: str = "help.field.key_size") -> tk.StringVar:
        """Add the key selector (``RSA 2048`` ... ``ECC brainpoolP384r1``); ``value`` may be a size or a label."""
        try:
            label = key_label(*parse_key_label(value))
        except ValueError:
            label = KEY_CHOICES[0]
        return self.combo("key_size", tr("field.key_size"), KEY_CHOICES, label, help_key, width=20)

    def export_format(
        self, value: str = "PEM", help_key: str = "help.field.export_format"
    ) -> tuple[tk.StringVar, tk.StringVar]:
        """Add the encoding and file extension selectors on one row."""
        row = self._next()
        self._label(row, tr("field.export_format"))
        format_var = tk.StringVar(value=value)
        extension_var = tk.StringVar(value=".pem" if value == "PEM" else ".cer")
        holder = ttk.Frame(self.grid)
        holder.grid(row=row, column=1, sticky="w", pady=theme.PAD_SMALL)
        self._bind_help_key(holder, help_key)
        ttk.Combobox(holder, textvariable=format_var, values=EXPORT_FORMATS, state="readonly", width=8).pack(
            side="left"
        )
        ttk.Label(holder, text=tr("field.file_extension")).pack(side="left", padx=(theme.PAD_LARGE, theme.PAD))
        ttk.Combobox(holder, textvariable=extension_var, values=CERT_EXTENSIONS, state="readonly", width=6).pack(
            side="left"
        )
        for variable in (format_var, extension_var):
            self._watch(variable)
        return format_var, extension_var

    def folder(self, label: str, path: Path | str, browse: Callable[[], None], help_key: str = "") -> tk.StringVar:
        """Add a folder display with a Browse button."""
        row = self._next()
        self._label(row, label)
        variable = tk.StringVar(value=str(Path(path).resolve()))
        holder = ttk.Frame(self.grid)
        holder.grid(row=row, column=1, sticky="ew", pady=theme.PAD_SMALL)
        ttk.Button(holder, text=tr("buttons.browse"), command=browse).pack(side="left")
        ttk.Label(holder, textvariable=variable, anchor="w", style=theme.MUTED).pack(
            side="left", padx=(theme.PAD, 0), fill="x", expand=True
        )
        self._watch(variable)
        return variable

    def checkbox(self, text: str, value: bool = False, help_key: str = "") -> tk.BooleanVar:
        """Add a check box in the control column."""
        variable = tk.BooleanVar(value=value)
        row = self._next()
        box = ttk.Checkbutton(self.grid, text=text, variable=variable)
        box.grid(row=row, column=1, sticky="w", pady=theme.PAD_SMALL)
        self._bind_help_key(box, help_key)
        self._watch(variable)
        return variable

    def frame_row(self) -> ttk.Frame:
        """Add an empty full-width frame for custom content."""
        holder = ttk.Frame(self.grid)
        holder.grid(row=self._next(), column=0, columnspan=3, sticky="ew", pady=theme.PAD_SMALL)
        return holder

    def end_sections(self) -> ttk.Frame:
        """Return a frame under every section, for the form's buttons."""
        self.current = None
        holder = ttk.Frame(self.frame)
        holder.pack(fill="x", pady=(theme.PAD_LARGE, 0))
        return holder

    # ----------------------------------------------------------- validation
    def field(self, name: str) -> Field:
        return next(item for item in self.fields if item.name == name)

    @property
    def errors(self) -> list[Field]:
        return [item for item in self.fields if item.message]

    def _watch(self, variable: tk.Variable) -> None:
        self.variables.append(variable)
        variable.trace_add("write", lambda *_args: self._changed())

    def _changed(self) -> None:
        if self.active:
            self.refresh()

    def refresh(self) -> bool:
        """Check every field, show the marks and messages, and report the result.

        Call it once when the form is complete; after that it runs on every change.
        """
        self.active = True
        valid = True
        for item in self.fields:
            ok = item.validate()
            valid = valid and ok
            if item.check is None:
                continue
            if ok:
                item.mark.configure(text=OK_MARK if item.get().strip() else "", style=theme.SUCCESS)
                item.error.grid_remove()
            else:
                item.mark.configure(text=ERROR_MARK, style=theme.ERROR)
                item.error.configure(text=item.message or "")
                item.error.grid()
                if item.section is not None and not item.section.expanded:
                    item.section.set_expanded(True)
        for section in self.sections:
            section.refresh_summary()
        if self.on_change:
            self.on_change(valid)
        return valid


class ActivityLog:
    """The session's message panel (info, success, warning, error)."""

    LEVELS = ("info", "success", "warning", "error")

    def __init__(self, parent: tk.Misc, height: int = 7) -> None:
        self.frame = ttk.Frame(parent, padding=(theme.PAD_LARGE, theme.PAD, theme.PAD_LARGE, theme.PAD))
        top = ttk.Frame(self.frame)
        top.pack(fill="x", pady=(0, theme.PAD_SMALL))
        ttk.Label(top, text=tr("activity.title"), style=theme.SUBHEADING).pack(side="left")
        ttk.Button(top, text=tr("buttons.clear_log"), command=self.clear).pack(side="right")
        self.text = scrolledtext.ScrolledText(
            self.frame, height=height, wrap=tk.WORD, font=theme.font("mono"), state="disabled", relief="flat"
        )
        for level in self.LEVELS:
            self.text.tag_configure(level)
        theme.register_widget(self.text)
        self.text.pack(fill="both", expand=True)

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
        self.write(tr("activity.cleared"))


class StatusBar:
    """The bottom bar: last result with its actions, a busy indicator, and the log switch."""

    LEVEL_COLORS: ClassVar[dict[str, str]] = {
        "info": "muted",
        "success": "success",
        "warning": "warning",
        "error": "error",
    }

    def __init__(
        self,
        parent: tk.Misc,
        open_folder: Callable[[str], None],
        copy_path: Callable[[str], None],
        toggle_log: Callable[[], None],
    ) -> None:
        self.frame = tk.Frame(parent, padx=theme.PAD_LARGE, pady=theme.PAD_SMALL + 2)
        theme.register_widget(self.frame, "sidebar")
        self.path = ""
        self.icon = tk.Label(self.frame, text="●", font=theme.font("small"))
        theme.register_widget(self.icon, "sidebar", "muted")
        self.icon.pack(side="left")
        self.message = tk.Label(self.frame, text=tr("status.ready"), font=theme.font("body"), anchor="w")
        theme.register_widget(self.message, "sidebar", "text")
        self.message.pack(side="left", padx=(theme.PAD_SMALL, theme.PAD))
        self.open_button = ttk.Button(
            self.frame, text=tr("buttons.open_folder"), command=lambda: open_folder(self.path)
        )
        self.copy_button = ttk.Button(self.frame, text=tr("buttons.copy_path"), command=lambda: copy_path(self.path))
        self.log_button = ttk.Button(self.frame, text=tr("buttons.activity_log"), command=toggle_log)
        self.log_button.pack(side="right")
        self.progress = ttk.Progressbar(self.frame, mode="indeterminate", length=140)

    def show(self, message: str, level: str = "info", path: str | Path | None = None) -> None:
        """Show a result. With ``path``, offer Open folder and Copy path for it."""
        theme.register_widget(self.icon, "sidebar", self.LEVEL_COLORS.get(level, "muted"))
        self.message.configure(text=message)
        self.path = str(path) if path else ""
        if self.path:
            self.open_button.pack(side="left", padx=(0, theme.PAD_SMALL), after=self.message)
            self.copy_button.pack(side="left", after=self.open_button)
        else:
            self.open_button.pack_forget()
            self.copy_button.pack_forget()

    def set_busy(self, busy: bool, message: str = "") -> None:
        """Show or hide the moving progress bar."""
        if busy:
            self.show(message or tr("status.working"))
            self.progress.pack(side="right", padx=theme.PAD)
            self.progress.start(12)
        else:
            self.progress.stop()
            self.progress.pack_forget()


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


class ScrollableFrame:
    """A frame whose content scrolls vertically when the window is too small."""

    def __init__(self, parent: tk.Misc, padding: tuple[int, int] = (24, 16)) -> None:
        self.outer = ttk.Frame(parent)
        self.canvas = tk.Canvas(self.outer, highlightthickness=0, borderwidth=0)
        theme.register_widget(self.canvas)
        scrollbar = ttk.Scrollbar(self.outer, orient="vertical", command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas, padding=padding)
        self._window = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.inner.bind("<Configure>", lambda _event: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda event: self.canvas.itemconfigure(self._window, width=event.width))
        self.canvas.bind_all("<MouseWheel>", self._on_wheel, add="+")

    def _on_wheel(self, event: tk.Event) -> None:
        """Scroll when the mouse is over this frame and its content is taller than the window."""
        try:
            widget = self.canvas.winfo_containing(event.x_root, event.y_root)
        except (tk.TclError, KeyError):
            return
        if widget is None or not str(widget).startswith(str(self.outer)):
            return
        if isinstance(widget, (tk.Text, ttk.Treeview)):
            return  # they scroll themselves
        if self.inner.winfo_reqheight() > self.canvas.winfo_height():
            self.canvas.yview_scroll(int(-event.delta / 120), "units")

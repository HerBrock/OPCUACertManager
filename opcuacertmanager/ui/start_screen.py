"""Start screen for creating and opening OPC UA certificate projects."""

from __future__ import annotations

import contextlib
import threading
import tkinter as tk
from collections.abc import Callable
from functools import partial
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any

from opcuacertmanager.core.ca import create_ca
from opcuacertmanager.core.ca_import import import_ca, record_imported_ca
from opcuacertmanager.core.project_manager import (
    add_recent_project,
    clean_invalid_recent_projects,
    create_project_structure,
    is_valid_project,
    load_project_config,
    load_recent_projects,
)
from opcuacertmanager.ui import theme
from opcuacertmanager.ui.ca_import_form import ImportCAForm
from opcuacertmanager.ui.help_window import open_help
from opcuacertmanager.ui.views.ca_view import CAForm, log_new_ca, report_root_key
from opcuacertmanager.ui.widgets import Form
from opcuacertmanager.utils import validation
from opcuacertmanager.utils.config import load_config
from opcuacertmanager.utils.i18n import set_language, tr

POLL_MS = 50


class StartScreen:
    """Initial screen used to select or create a certificate project."""

    def __init__(self, root: tk.Tk, on_project_selected: Callable[[str], None]) -> None:
        """Create the start screen and load recent projects."""
        self.root = root
        self.on_project_selected = on_project_selected
        config = load_config()
        set_language(config.get("language", "en"))
        self.root.title(f"{tr('app.title')} — {tr('start.window_title')}")
        self.root.geometry("760x600")
        self.root.minsize(700, 560)
        self.root.bind("<F1>", lambda _event: open_help(self.root))
        theme.apply_theme(self.root, config.get("theme", theme.DEFAULT_MODE))
        self._build_ui()
        self.root.after(50, self._load_recent_projects)

    def _build_ui(self) -> None:
        """Build the start-screen widgets."""
        main_frame = ttk.Frame(self.root, padding=(32, 24))
        main_frame.pack(fill="both", expand=True)
        top = ttk.Frame(main_frame)
        top.pack(fill="x", pady=(0, 24))
        self.logo = theme.logo_image(top, 64)
        if self.logo is not None:
            ttk.Label(top, image=self.logo).pack(side="left", padx=(0, theme.PAD_LARGE))
        titles = ttk.Frame(top)
        titles.pack(side="left")
        ttk.Label(titles, text=tr("app.title"), style=theme.TITLE).pack(anchor="w")
        ttk.Label(titles, text=tr("start.subtitle"), style=theme.MUTED).pack(anchor="w")

        buttons = ttk.Frame(main_frame)
        buttons.pack(fill="x", pady=(0, theme.PAD_LARGE))
        ttk.Button(
            buttons, text=tr("buttons.new_project"), command=self._create_new_project, style=theme.ACCENT_BUTTON
        ).pack(side="left", padx=(0, theme.PAD))
        ttk.Button(buttons, text=tr("buttons.open_project"), command=self._open_existing_project).pack(
            side="left", padx=(0, theme.PAD)
        )
        ttk.Button(buttons, text=tr("buttons.user_manual"), command=lambda: open_help(self.root)).pack(side="left")

        ttk.Separator(main_frame, orient="horizontal").pack(fill="x", pady=theme.PAD_LARGE)
        header = ttk.Frame(main_frame)
        header.pack(fill="x", pady=(0, theme.PAD))
        ttk.Label(header, text=tr("start.recent"), style=theme.SUBHEADING).pack(side="left")
        ttk.Button(header, text=tr("buttons.refresh"), command=self._load_recent_projects).pack(side="right")
        self.recent_frame = ttk.Frame(main_frame)
        self.recent_frame.pack(fill="both", expand=True)
        self.status_label = ttk.Label(main_frame, text="", style=theme.MUTED)
        self.status_label.pack(anchor="w")

    def _clear_recent_widgets(self) -> None:
        """Remove widgets currently displayed in the recent-project area."""
        for widget in self.recent_frame.winfo_children():
            widget.destroy()

    def _load_recent_projects(self) -> None:
        """Load and display valid recent projects."""
        self._clear_recent_widgets()
        removed_paths = clean_invalid_recent_projects()
        self.status_label.config(text=tr("start.removed", count=len(removed_paths)) if removed_paths else "")
        recent_projects = load_recent_projects()
        if not recent_projects:
            ttk.Label(self.recent_frame, text=tr("start.no_recent"), style=theme.MUTED).pack(pady=20)
            return

        canvas = tk.Canvas(self.recent_frame, highlightthickness=0)
        theme.register_widget(canvas)
        scrollbar = ttk.Scrollbar(self.recent_frame, orient="vertical", command=canvas.yview)
        content_frame = ttk.Frame(canvas)
        content_frame.bind("<Configure>", lambda _: canvas.configure(scrollregion=canvas.bbox("all")))
        window = canvas.create_window((0, 0), window=content_frame, anchor="nw")
        canvas.bind("<Configure>", lambda event: canvas.itemconfigure(window, width=event.width))
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        for index, project in enumerate(recent_projects):
            project_path = project.get("path", "")
            project_name = project.get("name", tr("start.unknown_project"))
            last_opened = project.get("last_opened", "")[:16].replace("T", " ")
            project_frame = ttk.Frame(content_frame, padding=(0, 6))
            project_frame.pack(fill="x")
            ttk.Label(project_frame, text=project_name, style=theme.SUBHEADING).grid(row=0, column=0, sticky="w")
            ttk.Label(project_frame, text=project_path, style=theme.MUTED).grid(row=1, column=0, sticky="w")
            ttk.Label(project_frame, text=tr("start.last_opened", date=last_opened), style=theme.MUTED).grid(
                row=2, column=0, sticky="w"
            )
            ttk.Button(
                project_frame, text=tr("buttons.open"), width=10, command=partial(self._open_project, project_path)
            ).grid(row=0, column=1, rowspan=3, padx=(15, 0))
            project_frame.columnconfigure(0, weight=1)
            if index < len(recent_projects) - 1:
                ttk.Separator(content_frame, orient="horizontal").pack(fill="x", pady=2)

    def _create_new_project(self) -> None:
        """Create a project and ask for its CA immediately."""
        dialog = CreateProjectDialog(self.root)
        if dialog.result is None:
            return
        project_name = dialog.result["name"]
        project_folder = Path(dialog.result["parent_folder"]) / project_name
        try:
            project_path = create_project_structure(project_folder, project_name)
            add_recent_project(project_path)
        except FileExistsError:
            messagebox.showerror(tr("start.exists_title"), tr("start.exists", folder=project_folder), parent=self.root)
            return
        except OSError as error:
            messagebox.showerror(tr("start.fs_error_title"), tr("start.fs_error", error=error), parent=self.root)
            return
        ca_dialog = CreateCADialog(self.root, project_path)
        if ca_dialog.ca_created:
            self._open_project(str(project_path))
        else:
            self._load_recent_projects()

    def _open_existing_project(self) -> None:
        """Open an existing valid project selected by the user."""
        project_folder = filedialog.askdirectory(title=tr("dialog.select_project"), parent=self.root)
        if not project_folder:
            return
        if not is_valid_project(project_folder):
            messagebox.showerror(tr("start.invalid_title"), tr("start.invalid"), parent=self.root)
            return
        add_recent_project(project_folder)
        self._open_project(project_folder)

    def _open_project(self, project_path: str) -> None:
        """Validate and pass a project path to the application callback."""
        if not is_valid_project(project_path):
            messagebox.showerror(
                tr("start.invalid_title"), tr("start.no_longer_valid", path=project_path), parent=self.root
            )
            self._load_recent_projects()
            return
        add_recent_project(project_path)
        self.root.after(0, lambda: self.on_project_selected(project_path))
        self.root.after(1, self.root.destroy)


class _Modal:
    """A modal dialog window with the theme's background."""

    def __init__(self, parent: tk.Tk, title: str) -> None:
        self.top = tk.Toplevel(parent)
        self.top.title(title)
        self.top.transient(parent)
        self.top.resizable(False, False)
        self.top.protocol("WM_DELETE_WINDOW", self._cancel)
        self.top.bind("<Escape>", lambda _event: self._cancel())

    def _show(self, parent: tk.Tk, focus: tk.Misc) -> None:
        with contextlib.suppress(tk.TclError):
            self.top.grab_set()
        focus.focus_set()
        parent.wait_window(self.top)

    def _close(self) -> None:
        with contextlib.suppress(tk.TclError):
            self.top.grab_release()
        self.top.destroy()

    def _cancel(self) -> None:
        self._close()


class CreateProjectDialog(_Modal):
    """Modal dialog for a project name and parent directory."""

    def __init__(self, parent: tk.Tk) -> None:
        super().__init__(parent, tr("start.new_project_title"))
        self.result: dict[str, str] | None = None
        frame = ttk.Frame(self.top, padding=24)
        frame.pack(fill="both", expand=True)
        self.form = Form(frame, on_change=self._on_change, on_submit=self._create)
        self.form.frame.pack(fill="x")
        self.name_entry = self.form.entry(
            "name", tr("field.project_name"), "", validation.project_name, "help.start.project_name", 40
        )
        self.parent_folder_entry = self.form.entry(
            "parent", tr("field.parent_folder"), "", self._check_folder, "help.start.parent_folder", 40
        )
        ttk.Button(self.form.frame_row(), text=tr("buttons.browse"), command=self._browse_parent_folder).pack(
            side="left"
        )
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=(theme.PAD_LARGE, 0))
        self.create_button = ttk.Button(
            buttons, text=tr("buttons.create_project"), command=self._create, style=theme.ACCENT_BUTTON
        )
        self.create_button.pack(side="right")
        ttk.Button(buttons, text=tr("buttons.cancel"), command=self._cancel).pack(side="right", padx=theme.PAD)
        self.form.refresh()
        self._show(parent, self.name_entry)

    @staticmethod
    def _check_folder(text: str) -> str | None:
        if not text.strip():
            return tr("validation.required")
        return None if Path(text.strip()).is_dir() else tr("validation.folder_missing")

    def _on_change(self, valid: bool) -> None:
        if hasattr(self, "create_button"):
            self.create_button.configure(state="normal" if valid else "disabled")

    def _browse_parent_folder(self) -> None:
        """Select the parent directory."""
        folder = filedialog.askdirectory(title=tr("dialog.select_parent"), parent=self.top)
        if folder:
            self.parent_folder_entry.delete(0, tk.END)
            self.parent_folder_entry.insert(0, folder)

    def _create(self) -> None:
        """Accept the dialog when both fields are valid."""
        if not self.form.refresh():
            return
        self.result = {
            "name": self.name_entry.get().strip(),
            "parent_folder": str(Path(self.parent_folder_entry.get().strip()).resolve()),
        }
        self._close()

    def _cancel(self) -> None:
        self.result = None
        self._close()


CREATE = "create"
IMPORT = "import"


class CreateCADialog(_Modal):
    """Modal dialog for creating the immutable project CA."""

    def __init__(self, parent: tk.Tk, project_path: Path) -> None:
        super().__init__(parent, tr("ca.new_title"))
        self.ca_created = False
        self.project_path = project_path
        self.working = False
        frame = ttk.Frame(self.top, padding=24)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=tr("ca.new_title"), style=theme.HEADING).pack(anchor="w")
        ttk.Label(frame, text=tr("ca.new_subtitle"), style=theme.MUTED, wraplength=520, justify="left").pack(
            anchor="w", pady=(2, theme.PAD_LARGE)
        )
        # Create a new CA, or import an existing one (docs/CA_IMPORT_SPEC.md).
        self.mode = tk.StringVar(value=CREATE)
        modes = ttk.Frame(frame)
        modes.pack(fill="x", pady=(0, theme.PAD_LARGE))
        for value, text in ((CREATE, tr("ca.mode_create")), (IMPORT, tr("ca.mode_import"))):
            ttk.Radiobutton(modes, text=text, value=value, variable=self.mode, command=self._switch_mode).pack(
                side="left", padx=(0, theme.PAD_LARGE)
            )
        self.forms = ttk.Frame(frame)
        self.forms.pack(fill="x")
        self.valid = {CREATE: False, IMPORT: False}
        self.ca_form = CAForm(
            self.forms,
            load_project_config(project_path),
            on_change=partial(self._form_changed, CREATE),
            on_help=self._open_help,
        )
        self.import_form = ImportCAForm(
            self.forms, on_change=partial(self._form_changed, IMPORT), on_help=self._open_help
        )
        self.ca_form.form.frame.pack(fill="x")
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=(theme.PAD_LARGE, 0))
        self.create_button = ttk.Button(
            buttons, text=tr("buttons.create_ca"), command=self._create_ca, style=theme.ACCENT_BUTTON
        )
        self.create_button.pack(side="right")
        self.cancel_button = ttk.Button(buttons, text=tr("buttons.cancel"), command=self._cancel)
        self.cancel_button.pack(side="right", padx=theme.PAD)
        self.progress = ttk.Progressbar(buttons, mode="indeterminate", length=160)
        self.ca_form.form.refresh()
        self.import_form.form.refresh()
        self.top.bind("<Return>", lambda _event: self._create_ca())
        self._show(parent, self.ca_form.common_name)

    def _form_changed(self, mode: str, valid: bool) -> None:
        self.valid[mode] = valid
        if mode == self.mode.get():
            self._on_change(valid)

    def _switch_mode(self) -> None:
        importing = self.mode.get() == IMPORT
        (self.ca_form.form.frame if importing else self.import_form.form.frame).pack_forget()
        (self.import_form.form.frame if importing else self.ca_form.form.frame).pack(fill="x")
        self.create_button.configure(text=tr("buttons.import_ca" if importing else "buttons.create_ca"))
        self._on_change(self.valid[self.mode.get()])

    def _open_help(self, anchor: str) -> None:
        open_help(self.top, "USER_GUIDE.md", anchor)

    def _on_change(self, valid: bool) -> None:
        if hasattr(self, "create_button"):
            self.create_button.configure(state="normal" if valid and not self.working else "disabled")

    def _create_ca(self) -> None:
        """Check the form and create (or import) the project CA in the background."""
        if self.mode.get() == IMPORT:
            self._import_ca()
            return
        if self.working or not self.ca_form.form.refresh():
            return
        secrets = self.ca_form.ask_secrets(self.top, self.project_path)
        if secrets is None:
            return
        values = {**self.ca_form.values(), **secrets}
        folder = self.project_path / "certs" / "ca"
        self._run(lambda: create_ca(ca_folder=folder, **values), self._finished)

    def _import_ca(self) -> None:
        """Check the files, show what will be imported, then import it in the background."""
        form = self.import_form
        if self.working or not form.form.refresh():
            return
        inspection = form.inspect(self.top)
        if inspection is None or not form.confirm(self.top, inspection):
            return
        go_on, key_password = form.ask_key_password(self.top)
        if not go_on:
            return
        arguments = form.arguments()
        folder = self.project_path / "certs" / "ca"
        self._run(lambda: import_ca(folder, key_password=key_password, **arguments), self._imported)

    def _run(self, work: Callable[[], dict[str, Any]], finished: Callable[[dict[str, Any]], None]) -> None:
        self.working = True
        self.create_button.configure(state="disabled")
        self.cancel_button.configure(state="disabled")
        self.progress.pack(side="left")
        self.progress.start(12)
        holder: dict[str, Any] = {}
        worker = threading.Thread(target=lambda: holder.setdefault("result", work()), daemon=True)
        worker.start()

        def poll() -> None:
            if worker.is_alive():
                self.top.after(POLL_MS, poll)
                return
            finished(holder.get("result") or {"success": False, "error": tr("errors.unknown")})

        self.top.after(POLL_MS, poll)

    def _stop_working(self) -> None:
        self.working = False
        self.progress.stop()
        self.progress.pack_forget()
        self.cancel_button.configure(state="normal")
        self._on_change(self.valid[self.mode.get()])

    def _imported(self, result: dict[str, Any]) -> None:
        self._stop_working()
        if not result.get("success"):
            messagebox.showerror(tr("import.error_title"), result.get("error") or tr("errors.unknown"), parent=self.top)
            return
        self.ca_created = True
        with contextlib.suppress(OSError):  # the CA files are written; the log is repaired on open
            record_imported_ca(self.project_path, result)
        messagebox.showinfo(tr("ca.created_title"), tr("import.imported", path=result["ca_cert_path"]), parent=self.top)
        self._close()

    def _finished(self, result: dict[str, Any]) -> None:
        self._stop_working()
        if not result.get("success"):
            messagebox.showerror(
                tr("ca.error_title"), tr("ca.error", error=result.get("error") or tr("errors.unknown")), parent=self.top
            )
            return
        self.ca_created = True
        log_new_ca(self.project_path, result)
        message = tr("ca.created_at", path=result["ca_cert_path"])
        if result.get("root_key_path"):
            message += "\n\n" + tr("ca.root_key_saved", path=result["root_key_path"])
        messagebox.showinfo(tr("ca.created_title"), message, parent=self.top)
        report_root_key(self.top, {"warnings": result.get("warnings")}, lambda _message, _level: None)
        self._close()

    def _cancel(self) -> None:
        if self.working:
            return
        self.ca_created = False
        self._close()

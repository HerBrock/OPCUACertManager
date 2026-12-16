"""Batch screen: import a CSV file and create every certificate in it."""

from __future__ import annotations

import shutil
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any

from opcuacertmanager.core.batch_generator import BatchGenerator, BatchResult, CertType
from opcuacertmanager.core.keys import key_label
from opcuacertmanager.ui import theme
from opcuacertmanager.ui.context import LOG_CHANGED, THEME_CHANGED
from opcuacertmanager.ui.views.base import View
from opcuacertmanager.ui.widgets import Form, make_table
from opcuacertmanager.utils.help_docs import docs_dir
from opcuacertmanager.utils.i18n import tr

SAMPLE_CSV = "batch_certificates_example.csv"
POLL_MS = 100


class BatchView(View):
    key = "batch"
    title_key = "nav.batch"
    requires_ca = True
    help_anchor = "issuing-certificates-in-batch"
    scrollable = False

    def build(self) -> None:
        self.generator: BatchGenerator | None = None
        self.worker: threading.Thread | None = None
        self.page_title(tr("batch.title"), tr("batch.subtitle"))
        anchors = dict.fromkeys(("help.batch.type", "help.batch.folder", "help.batch.csv"), "step-by-step")
        form = Form(self.body, on_help=self.open_help, help_anchors=anchors)
        form.frame.pack(fill="x")
        self.type_var = form.combo(
            "type",
            tr("batch.default_type"),
            (tr("kind.server"), tr("kind.client"), tr("kind.user")),
            tr("kind.client"),
            "help.batch.type",
        )
        self.type_var.trace_add(
            "write", lambda *_args: self.output_var.set(str(self.context.project_folder(self.kind)))
        )
        self.output_var = form.folder(
            tr("batch.output_folder"),
            self.context.project_folder("client"),
            self.browse_output,
            "help.batch.folder",
        )
        self.csv_entry = form.entry("csv", tr("batch.csv_file"), "", None, "help.batch.csv", 60)
        csv_buttons = form.frame_row()
        for text, command in (
            (tr("buttons.browse_csv"), self.browse_csv),
            (tr("buttons.import_csv"), self.import_csv),
            (tr("buttons.save_sample_csv"), self.save_sample_csv),
            (tr("buttons.csv_help"), lambda: self.context.open_help("BATCH_CSV.md", "")),
        ):
            ttk.Button(csv_buttons, text=text, command=command).pack(side="left", padx=(0, theme.PAD))
        form.hint(tr("batch.hint"))

        preview = ttk.Frame(self.body)
        preview.pack(fill="both", expand=True, pady=(theme.PAD, 0))
        self.tree = make_table(
            preview,
            {
                "name": (tr("batch.col.name"), 170),
                "type": (tr("batch.col.type"), 70),
                "cn": (tr("batch.col.cn"), 200),
                "validity": (tr("batch.col.days"), 60),
                "key_size": (tr("batch.col.key"), 60),
                "status": (tr("batch.col.status"), 260),
            },
            height=8,
        )
        self._color_tags()
        self.context.subscribe(THEME_CHANGED, self._color_tags)

        controls = ttk.Frame(self.body)
        controls.pack(fill="x", pady=(theme.PAD, 0))
        self.start_button = ttk.Button(
            controls, text=tr("buttons.start_batch"), command=self.start, state="disabled", style=theme.ACCENT_BUTTON
        )
        self.start_button.pack(side="right")
        self.cancel_button = ttk.Button(controls, text=tr("buttons.cancel_batch"), command=self.cancel)
        self.progress_var = tk.DoubleVar()
        self.progress = ttk.Progressbar(controls, variable=self.progress_var, maximum=100, length=320)
        self.progress.pack(side="left")
        self.status = ttk.Label(controls, text="", style=theme.MUTED)
        self.status.pack(side="left", padx=theme.PAD_LARGE)

    def _color_tags(self) -> None:
        for tag, color in (("ok", "success"), ("failed", "error"), ("skipped", "warning")):
            self.tree.tag_configure(tag, foreground=theme.color(color))

    @property
    def kind(self) -> str:
        selected = self.type_var.get()
        return next((kind for kind in ("server", "user") if selected == tr(f"kind.{kind}")), "client")

    @property
    def rows(self) -> list[Any]:
        return self.generator.certificates if self.generator else []

    def _set_csv(self, path: str) -> None:
        self.csv_entry.delete(0, tk.END)
        self.csv_entry.insert(0, path)

    def browse_output(self) -> None:
        self.context.browse_folder(self.output_var, tr("dialog.select_batch_folder"), f"{self.kind}_folder")

    def browse_csv(self) -> None:
        path = filedialog.askopenfilename(
            title=tr("dialog.select_csv"),
            filetypes=[(tr("dialog.csv_files"), "*.csv"), (tr("dialog.all_files"), "*.*")],
            parent=self.root,
        )
        if path:
            self._set_csv(str(Path(path).resolve()))

    def save_sample_csv(self) -> None:
        """Write the sample batch file, so users start from a valid file."""
        target = filedialog.asksaveasfilename(
            title=tr("dialog.save_sample_csv"),
            defaultextension=".csv",
            initialfile=SAMPLE_CSV,
            initialdir=str(self.context.project_path),
            filetypes=[(tr("dialog.csv_files"), "*.csv")],
            parent=self.root,
        )
        if not target:
            return
        try:
            shutil.copyfile(docs_dir() / SAMPLE_CSV, target)
        except OSError as error:
            messagebox.showerror(tr("batch.sample_failed"), str(error), parent=self.root)
            return
        self._set_csv(str(Path(target).resolve()))
        self.context.report(tr("batch.sample_saved", path=target), "success", target)

    def import_csv(self) -> None:
        """Read, validate, and preview the CSV file."""
        csv_path = self.csv_entry.get().strip()
        if not csv_path:
            messagebox.showwarning(tr("batch.no_csv_title"), tr("batch.no_csv"), parent=self.root)
            return
        try:
            self.generator = BatchGenerator(
                project_path=self.context.project_path,
                ca_folder=str(self.context.ca_folder),
                output_folder=self.output_var.get(),
                cert_type=CertType(self.kind),
                export_format=self.context.global_config.get("default_export_format", "PEM"),
                folders={kind: self.context.project_folder(kind.value) for kind in CertType},
            )
            count, errors = self.generator.load_from_csv(csv_path)
        except Exception as error:  # noqa: BLE001 - report any import problem
            messagebox.showerror(tr("batch.import_failed"), tr("batch.import_error", error=error), parent=self.root)
            self.context.report(tr("batch.import_failed_log", error=error), "error")
            return
        self.tree.delete(*self.tree.get_children())
        for index, certificate in enumerate(self.rows):
            self.tree.insert(
                "",
                "end",
                iid=str(index),
                values=(
                    certificate.certificate_name,
                    tr(f"kind.{certificate.certificate_type.value}"),
                    certificate.common_name,
                    certificate.validity_days,
                    key_label(certificate.key_type, certificate.key_size),
                    tr("batch.row_ready"),
                ),
            )
        self.start_button.configure(state="normal" if count else "disabled")
        self.progress_var.set(0)
        self.status.configure(text=tr("batch.imported", count=count))
        if errors:
            messagebox.showwarning(
                tr("batch.invalid_rows_title"),
                tr("batch.invalid_rows", summary=self.generator.get_validation_summary()),
                parent=self.root,
            )
        self.context.report(tr("batch.imported", count=count), "success" if count else "warning")

    def start(self) -> None:
        """Generate the imported certificates in a worker thread."""
        if not self.rows:
            messagebox.showwarning(tr("batch.nothing_title"), tr("batch.nothing"), parent=self.root)
            return
        if not self.context.has_ca():
            messagebox.showerror(tr("errors.ca_missing_title"), tr("errors.ca_missing"), parent=self.root)
            return
        ok, ca_password = self.context.get_ca_password()
        if not ok:
            return
        generator = self.generator
        assert generator is not None
        generator.ca_password = ca_password
        generator.output_folder = self.output_var.get().strip()
        generator.progress.cancelled = False
        self.start_button.configure(state="disabled")
        self.cancel_button.configure(state="normal")
        self.cancel_button.pack(side="right", padx=theme.PAD)
        self.context.set_busy(True, tr("batch.running"))
        holder: dict[str, list[BatchResult]] = {}
        self.worker = threading.Thread(
            target=lambda: holder.setdefault("results", generator.generate_all()), daemon=True
        )
        self.worker.start()
        self.root.after(POLL_MS, lambda: self._poll(generator, holder))

    def cancel(self) -> None:
        """Stop after the certificate being created now."""
        if self.generator is not None:
            self.generator.progress.cancelled = True
            self.cancel_button.configure(state="disabled")
            self.status.configure(text=tr("batch.cancelling"))

    def _poll(self, generator: BatchGenerator, holder: dict[str, list[BatchResult]]) -> None:
        total = len(generator.certificates)
        done = list(generator.results)
        for index, result in enumerate(done):
            self._show_row_result(index, result)
        self.progress_var.set(len(done) / total * 100 if total else 0)
        self.status.configure(text=tr("batch.progress", done=len(done), total=total))
        if self.worker is not None and self.worker.is_alive():
            self.root.after(POLL_MS, lambda: self._poll(generator, holder))
            return
        self._finished(holder.get("results", done), total)

    def _show_row_result(self, index: int, result: BatchResult) -> None:
        if not self.tree.exists(str(index)):
            return
        values = list(self.tree.item(str(index), "values"))
        if result.success:
            values[-1], tag = tr("batch.row_created"), "ok"
        else:
            values[-1], tag = tr("batch.row_failed", error=result.error), "failed"
        self.tree.item(str(index), values=values, tags=(tag,))

    def _finished(self, results: list[BatchResult], total: int) -> None:
        self.worker = None
        self.context.set_busy(False, "")
        self.cancel_button.pack_forget()
        self.start_button.configure(state="normal")
        for index, result in enumerate(results):
            self._show_row_result(index, result)
        for index in range(len(results), total):
            values = list(self.tree.item(str(index), "values"))
            values[-1] = tr("batch.row_skipped")
            self.tree.item(str(index), values=values, tags=("skipped",))
        successes = sum(1 for result in results if result.success)
        failed = [result for result in results if not result.success]
        skipped = total - len(results)
        summary = tr("batch.completed", successes=successes, failures=len(failed), skipped=skipped)
        self.status.configure(text=summary)
        self.context.emit(LOG_CHANGED)
        for result in failed:
            self.context.log(tr("batch.row_failed_log", name=result.certificate_name, error=result.error), "error")
        for result in results:
            for warning in result.warnings:
                self.context.log(tr("batch.row_warning_log", name=result.certificate_name, warning=warning), "warning")
        level = "error" if failed else ("warning" if skipped else "success")
        output = self.output_var.get()
        self.context.report(summary, level, output)
        if failed:
            details = "\n".join(f"- {result.certificate_name}: {result.error}" for result in failed)
            messagebox.showwarning(tr("batch.completed_title"), f"{summary}\n\n{details}", parent=self.root)

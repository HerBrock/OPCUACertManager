"""Batch screen: import a CSV file and create every certificate in it."""

from __future__ import annotations

import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any

from opcuacertmanager.core.batch_generator import BatchGenerator, BatchProgress, CertType
from opcuacertmanager.ui import theme
from opcuacertmanager.ui.context import LOG_CHANGED
from opcuacertmanager.ui.help_window import open_help
from opcuacertmanager.ui.views.base import View
from opcuacertmanager.ui.widgets import make_table


class BatchView(View):
    key = "batch"
    title = "Batch Certificates"
    title_key = "tabs.batch"
    requires_ca = True
    help_anchor = "issuing-certificates-in-batch"

    def build(self) -> None:
        self.generator: BatchGenerator | None = None
        frame = ttk.Frame(self.frame, padding=theme.PAD_LARGE)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(1, weight=1)
        pad: dict[str, Any] = {"padx": theme.PAD_SMALL, "pady": theme.PAD_SMALL}
        ttk.Label(frame, text="Batch Certificate Generation", style=theme.HEADING).grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(0, theme.PAD_LARGE)
        )

        ttk.Label(frame, text="Default Type:").grid(row=1, column=0, sticky="w", **pad)
        self.type_var = tk.StringVar(value="client")
        self.output_var = tk.StringVar(value=str(self.context.project_folder("client")))
        type_combo = ttk.Combobox(
            frame, textvariable=self.type_var, values=("server", "client"), state="readonly", width=18
        )
        type_combo.grid(row=1, column=1, sticky="w", **pad)
        type_combo.bind(
            "<<ComboboxSelected>>",
            lambda _event: self.output_var.set(str(self.context.project_folder(self.type_var.get()))),
        )

        ttk.Label(frame, text="Output Folder:").grid(row=2, column=0, sticky="w", **pad)
        ttk.Label(frame, textvariable=self.output_var, anchor="w").grid(row=2, column=1, sticky="ew", **pad)
        ttk.Button(frame, text="Browse...", command=self.browse_output).grid(row=2, column=2, **pad)

        ttk.Label(frame, text="CSV File:").grid(row=3, column=0, sticky="w", **pad)
        self.csv_var = tk.StringVar()
        ttk.Entry(frame, textvariable=self.csv_var, width=60).grid(row=3, column=1, sticky="ew", **pad)
        ttk.Button(frame, text="Browse CSV...", command=self.browse_csv).grid(row=3, column=2, **pad)
        ttk.Label(
            frame,
            text="CSV columns: cert_name;Type;Country;State/Province;Locality;Organization;CN;SAN;Validity days;key size. "
            "Type (server or client) is optional; empty rows use the Default Type and the Output Folder. "
            "Rows of the other type go to the project folder of that type. CSV Format Help explains every column.",
            style=theme.MUTED,
            wraplength=800,
        ).grid(row=4, column=0, columnspan=3, sticky="w", padx=theme.PAD_SMALL, pady=(0, theme.PAD_SMALL))

        import_buttons = ttk.Frame(frame)
        import_buttons.grid(row=5, column=0, columnspan=3, pady=(theme.PAD_SMALL, theme.PAD))
        ttk.Button(import_buttons, text="Import CSV", command=self.import_csv, width=18).pack(
            side="left", padx=theme.PAD_SMALL
        )
        ttk.Button(
            import_buttons, text="CSV Format Help", command=lambda: open_help(self.root, "BATCH_CSV.md"), width=18
        ).pack(side="left", padx=theme.PAD_SMALL)

        preview = ttk.LabelFrame(frame, text="Certificate List Preview", padding=theme.PAD_SMALL)
        preview.grid(row=6, column=0, columnspan=3, sticky="nsew", **pad)
        frame.rowconfigure(6, weight=1)
        self.tree = make_table(
            preview,
            {
                "name": ("Name", 170),
                "type": ("Type", 70),
                "cn": ("CN", 210),
                "validity": ("Days", 70),
                "key_size": ("Key", 70),
                "status": ("Status", 150),
            },
            height=8,
        )

        controls = ttk.Frame(frame)
        controls.grid(row=7, column=0, columnspan=3, pady=(theme.PAD, 0))
        self.start_button = ttk.Button(
            controls,
            text="Start Batch Generation",
            command=self.start,
            width=25,
            state="disabled",
            style=theme.ACCENT_BUTTON,
        )
        self.start_button.pack(side="left", padx=theme.PAD_SMALL)
        self.progress_var = tk.DoubleVar()
        ttk.Progressbar(controls, variable=self.progress_var, maximum=100, length=400).pack(
            side="left", padx=theme.PAD_SMALL
        )
        self.status = ttk.Label(frame, text="", style=theme.MUTED)
        self.status.grid(row=8, column=0, columnspan=3, pady=(theme.PAD_SMALL, 0))

    @property
    def rows(self) -> list[Any]:
        return self.generator.certificates if self.generator else []

    def browse_output(self) -> None:
        self.context.browse_folder(self.output_var, "Select Batch Output Folder", f"{self.type_var.get()}_folder")

    def browse_csv(self) -> None:
        path = filedialog.askopenfilename(
            title="Select Batch CSV File", filetypes=[("CSV files", "*.csv"), ("All files", "*.*")], parent=self.root
        )
        if path:
            self.csv_var.set(str(Path(path).resolve()))

    def import_csv(self) -> None:
        """Read, validate, and preview the CSV file."""
        csv_path = self.csv_var.get().strip()
        if not csv_path:
            messagebox.showwarning("No CSV File", "Please select a CSV file first.", parent=self.root)
            return
        try:
            self.generator = BatchGenerator(
                project_path=self.context.project_path,
                ca_folder=str(self.context.ca_folder),
                output_folder=self.output_var.get(),
                cert_type=CertType.SERVER if self.type_var.get() == "server" else CertType.CLIENT,
                export_format=self.context.global_config.get("default_export_format", "PEM"),
                folders={kind: self.context.project_folder(kind.value) for kind in CertType},
            )
            count, errors = self.generator.load_from_csv(csv_path)
            self.tree.delete(*self.tree.get_children())
            for certificate in self.rows:
                self.tree.insert(
                    "",
                    "end",
                    values=(
                        certificate.certificate_name,
                        certificate.certificate_type.value,
                        certificate.common_name,
                        certificate.validity_days,
                        certificate.key_size,
                        "Valid",
                    ),
                )
            self.start_button.configure(state="normal" if count else "disabled")
            if errors:
                messagebox.showwarning(
                    "Invalid CSV Rows",
                    f"Invalid rows will not be created:\n\n{self.generator.get_validation_summary()}",
                    parent=self.root,
                )
            self.context.log(f"Imported {count} valid certificate row(s).", "success")
        except Exception as error:  # noqa: BLE001 - report any import problem
            messagebox.showerror("Import Failed", f"Error importing CSV:\n\n{error}", parent=self.root)
            self.context.log(f"CSV import failed: {error}", "error")

    def start(self) -> None:
        """Generate the imported certificates in a worker thread."""
        if not self.rows:
            messagebox.showwarning("No Certificates", "Import a valid CSV file first.", parent=self.root)
            return
        if not self.context.has_ca():
            messagebox.showerror("CA Not Found", "Create the Certificate Authority first.", parent=self.root)
            return
        ok, ca_password = self.context.get_ca_password()
        if not ok:
            return
        generator = self.generator
        assert generator is not None
        generator.ca_password = ca_password
        generator.output_folder = self.output_var.get().strip()
        self.start_button.configure(state="disabled")
        self.status.configure(text="Generating certificates...")

        def progress(update: BatchProgress) -> None:
            percent = (update.current / update.total * 100) if update.total else 0
            self.root.after(0, lambda: self._show_progress(percent, update.current_message))

        generator.set_progress_callback(progress)

        def worker() -> None:
            results = generator.generate_all()
            self.root.after(0, lambda: self._finished(results))

        threading.Thread(target=worker, daemon=True).start()

    def _show_progress(self, percent: float, message: str) -> None:
        self.progress_var.set(percent)
        self.status.configure(text=message)

    def _finished(self, results: list[Any]) -> None:
        self.start_button.configure(state="normal")
        successes = sum(1 for result in results if result.success)
        failures = len(results) - successes
        self.status.configure(text=f"Completed: {successes} success(es), {failures} failure(s)")
        self.context.emit(LOG_CHANGED)
        failed = [result for result in results if not result.success]
        for result in failed:
            self.context.log(f"Batch: {result.certificate_name} failed: {result.error}", "error")
        if failed:
            details = "\n".join(f"- {result.certificate_name}: {result.error}" for result in failed)
            messagebox.showwarning(
                "Batch Completed", f"Generated: {successes}\nFailed: {failures}\n\n{details}", parent=self.root
            )
        else:
            messagebox.showinfo("Batch Completed", f"Generated: {successes}\nFailed: 0", parent=self.root)

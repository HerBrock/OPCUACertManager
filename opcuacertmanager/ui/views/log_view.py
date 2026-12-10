"""Certificate log screen: history, export, revocation."""

from __future__ import annotations

from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from opcuacertmanager.core.application_cert import format_name
from opcuacertmanager.core.ca import CRL_PEM_FILE, revoke_certificate
from opcuacertmanager.core.project_manager import export_log_to_csv, get_certificate_log, log_certificate
from opcuacertmanager.ui import dialogs, theme
from opcuacertmanager.ui.context import CA_CHANGED, LOG_CHANGED
from opcuacertmanager.ui.views.base import View
from opcuacertmanager.ui.widgets import make_table
from opcuacertmanager.utils.cert_export import load_certificate


class LogView(View):
    key = "log"
    title = "Certificate Log"
    title_key = "tabs.log"
    help_anchor = "certificate-log-and-revocation"

    def build(self) -> None:
        frame = ttk.Frame(self.frame, padding=theme.PAD_LARGE)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Certificate Log", style=theme.HEADING).pack(anchor="w", pady=(0, theme.PAD))
        controls = ttk.Frame(frame)
        controls.pack(fill="x", pady=(0, theme.PAD))
        for text, command in (
            ("Refresh", self.refresh),
            ("Export to CSV...", self.export_csv),
            ("Revoke Selected...", self.revoke_selected),
            ("Open Folder", self.open_selected_folder),
        ):
            ttk.Button(controls, text=text, command=command).pack(side="left", padx=(0, theme.PAD))
        holder = ttk.LabelFrame(frame, text="Certificate History", padding=theme.PAD_SMALL)
        holder.pack(fill="both", expand=True)
        self.tree = make_table(
            holder,
            {
                "timestamp": ("Timestamp", 180),
                "name": ("Certificate Name", 150),
                "type": ("Type", 80),
                "status": ("Status", 80),
                "expiry": ("Expiration Date", 110),
                "subject": ("Subject", 320),
                "path": ("File", 300),
            },
            height=15,
            horizontal=True,
        )
        self.context.subscribe(LOG_CHANGED, self.refresh)
        self.refresh()

    def refresh(self) -> None:
        """Reload the table from the project's log file."""
        self.tree.delete(*self.tree.get_children())
        for entry in get_certificate_log(self.context.project_path):
            self.tree.insert(
                "",
                "end",
                values=(
                    entry.get("timestamp", "")[:19],
                    entry.get("certificate_name", ""),
                    entry.get("certificate_type", ""),
                    entry.get("status", ""),
                    entry.get("expires_at", "")[:10],
                    entry.get("subject", ""),
                    entry.get("file_path", ""),
                ),
            )

    def selected(self) -> tuple[str, str, str] | None:
        """Return (name, type, path) of the selected row, or None."""
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo("No Selection", "Select a certificate in the list first.", parent=self.root)
            return None
        values = self.tree.item(selection[0], "values")
        return values[1], values[2], values[6]

    def open_selected_folder(self) -> None:
        entry = self.selected()
        if entry and entry[2]:
            dialogs.open_in_file_manager(entry[2])

    def revoke_selected(self) -> None:
        """Revoke the selected certificate and publish the new CRL."""
        entry = self.selected()
        if entry is None:
            return
        name, kind, path = entry
        if kind == "ca":
            messagebox.showerror(
                "Cannot Revoke",
                "The CA cannot revoke itself. Create a new project to replace the CA.",
                parent=self.root,
            )
            return
        if not path or not Path(path).is_file():
            messagebox.showerror(
                "File Not Found", f"The certificate file no longer exists:\n\n{path}", parent=self.root
            )
            return
        if not messagebox.askyesno(
            "Revoke Certificate?",
            f"Revoke '{name}'?\n\nApplications that load the updated CRL will reject it. This cannot be undone.",
            icon="warning",
            parent=self.root,
        ):
            return
        ok, ca_password = self.context.get_ca_password()
        if not ok:
            return
        try:
            cert = load_certificate(path)
            revoke_certificate(self.context.ca_folder, cert, ca_password)
        except Exception as error:  # noqa: BLE001
            messagebox.showerror("Revocation Failed", str(error), parent=self.root)
            return
        log_certificate(
            self.context.project_path,
            name,
            kind,
            path,
            cert.not_valid_after_utc.isoformat(),
            format_name(cert.subject),
            format_name(cert.issuer),
            "revoked",
        )
        self.context.log(f"Revoked {name}. Distribute the new {CRL_PEM_FILE} to your OPC UA applications.", "warning")
        self.context.emit(LOG_CHANGED)
        self.context.emit(CA_CHANGED)

    def export_csv(self) -> None:
        file_path = filedialog.asksaveasfilename(
            title="Export Certificate Log to CSV",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            initialfile="certificate_log_export.csv",
            parent=self.root,
        )
        if not file_path:
            return
        try:
            export_log_to_csv(self.context.project_path, file_path)
            messagebox.showinfo("Export Successful", f"Certificate log exported to:\n\n{file_path}", parent=self.root)
            self.context.log(f"Log exported to: {file_path}", "success")
        except Exception as error:  # noqa: BLE001
            messagebox.showerror("Export Failed", f"Error exporting log:\n\n{error}", parent=self.root)
            self.context.log(f"Log export failed: {error}", "error")

"""Certificate log screen: history, export, revocation."""

from __future__ import annotations

from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from opcuacertmanager.core.application_cert import format_name
from opcuacertmanager.core.ca import CRL_PEM_FILE, revoke_certificate
from opcuacertmanager.core.project_manager import export_log_to_csv, get_certificate_log, log_certificate
from opcuacertmanager.ui import dialogs, theme
from opcuacertmanager.ui.context import CA_CHANGED, LOG_CHANGED, THEME_CHANGED
from opcuacertmanager.ui.views.base import View
from opcuacertmanager.ui.widgets import make_table
from opcuacertmanager.utils.cert_export import load_certificate
from opcuacertmanager.utils.i18n import tr


class LogView(View):
    key = "log"
    title_key = "nav.log"
    help_anchor = "certificate-log-and-revocation"
    scrollable = False

    def build(self) -> None:
        self.page_title(tr("log.title"), tr("log.subtitle"))
        controls = ttk.Frame(self.body)
        controls.pack(fill="x", pady=(0, theme.PAD))
        for text, command in (
            (tr("buttons.refresh"), self.refresh),
            (tr("buttons.export_csv"), self.export_csv),
            (tr("buttons.revoke_selected"), self.revoke_selected),
            (tr("buttons.open_folder"), self.open_selected_folder),
        ):
            ttk.Button(controls, text=text, command=command).pack(side="left", padx=(0, theme.PAD))
        holder = ttk.Frame(self.body)
        holder.pack(fill="both", expand=True)
        self.tree = make_table(
            holder,
            {
                "timestamp": (tr("log.col.timestamp"), 160),
                "name": (tr("log.col.name"), 160),
                "type": (tr("log.col.type"), 70),
                "status": (tr("log.col.status"), 80),
                "expiry": (tr("log.col.expiry"), 100),
                "subject": (tr("log.col.subject"), 320),
                "path": (tr("log.col.file"), 300),
            },
            height=15,
            horizontal=True,
        )
        self._color_tags()
        self.context.subscribe(THEME_CHANGED, self._color_tags)
        self.context.subscribe(LOG_CHANGED, self.refresh)
        self.refresh()

    def _color_tags(self) -> None:
        self.tree.tag_configure("revoked", foreground=theme.color("error"))

    def refresh(self) -> None:
        """Reload the table from the project's log file."""
        self.tree.delete(*self.tree.get_children())
        for entry in get_certificate_log(self.context.project_path):
            status = entry.get("status", "")
            self.tree.insert(
                "",
                "end",
                values=(
                    entry.get("timestamp", "")[:19].replace("T", " "),
                    entry.get("certificate_name", ""),
                    entry.get("certificate_type", ""),
                    status,
                    entry.get("expires_at", "")[:10],
                    entry.get("subject", ""),
                    entry.get("file_path", ""),
                ),
                tags=(status,),
            )
        children = self.tree.get_children()
        if children:
            self.tree.see(children[-1])

    def selected(self) -> tuple[str, str, str] | None:
        """Return (name, type, path) of the selected row, or None."""
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo(tr("log.no_selection_title"), tr("log.no_selection"), parent=self.root)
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
        if entry is not None:
            revoke_with_confirmation(self, *entry)

    def export_csv(self) -> None:
        file_path = filedialog.asksaveasfilename(
            title=tr("dialog.export_log"),
            defaultextension=".csv",
            filetypes=[(tr("dialog.csv_files"), "*.csv"), (tr("dialog.all_files"), "*.*")],
            initialfile="certificate_log_export.csv",
            parent=self.root,
        )
        if not file_path:
            return
        try:
            export_log_to_csv(self.context.project_path, file_path)
        except Exception as error:  # noqa: BLE001
            messagebox.showerror(tr("log.export_failed"), tr("log.export_error", error=error), parent=self.root)
            self.context.report(tr("log.export_failed_log", error=error), "error")
            return
        self.context.report(tr("log.exported", path=file_path), "success", file_path)


def revoke_with_confirmation(view: View, name: str, kind: str, path: str) -> bool:
    """Ask, revoke the certificate at ``path``, publish the new CRL, and log it. Returns True when revoked."""
    root, context = view.root, view.context
    if kind == "ca":
        messagebox.showerror(tr("log.cannot_revoke_title"), tr("log.cannot_revoke_ca"), parent=root)
        return False
    if not path or not Path(path).is_file():
        messagebox.showerror(tr("log.file_missing_title"), tr("log.file_missing", path=path), parent=root)
        return False
    if not messagebox.askyesno(
        tr("log.revoke_title"), tr("log.revoke_confirm", name=name), icon="warning", parent=root
    ):
        return False
    ok, ca_password = context.get_ca_password()
    if not ok:
        return False
    try:
        cert = load_certificate(path)
        revoke_certificate(context.ca_folder, cert, ca_password)
    except Exception as error:  # noqa: BLE001
        messagebox.showerror(tr("log.revoke_failed"), str(error), parent=root)
        return False
    log_certificate(
        context.project_path,
        name,
        kind,
        path,
        cert.not_valid_after_utc.isoformat(),
        format_name(cert.subject),
        format_name(cert.issuer),
        "revoked",
    )
    crl = context.ca_folder / CRL_PEM_FILE
    context.report(tr("log.revoked", name=name, file=CRL_PEM_FILE), "warning", crl)
    context.emit(LOG_CHANGED)
    context.emit(CA_CHANGED)
    return True

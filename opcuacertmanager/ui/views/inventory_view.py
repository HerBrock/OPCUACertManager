"""Certificates screen: every certificate of the project with its state, and renewal."""

from __future__ import annotations

import tkinter as tk
from datetime import UTC, datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any

from opcuacertmanager.core import inventory
from opcuacertmanager.core.keys import key_label
from opcuacertmanager.core.presets import GENERIC, PRESETS, Preset, presets_for, write_package
from opcuacertmanager.core.project_manager import log_certificate
from opcuacertmanager.core.renewal import renew_certificate, renewal_info
from opcuacertmanager.ui import dialogs, theme
from opcuacertmanager.ui.context import CA_CHANGED, LOG_CHANGED, THEME_CHANGED
from opcuacertmanager.ui.views.base import View
from opcuacertmanager.ui.views.log_view import revoke_with_confirmation
from opcuacertmanager.ui.widgets import make_table
from opcuacertmanager.utils.cert_export import is_private_key_encrypted
from opcuacertmanager.utils.i18n import tr


def record_state(record: inventory.CertificateRecord, now: datetime | None = None) -> str:
    """``valid``, ``expiring``, ``expired``, ``revoked``, or ``deleted``."""
    if record.status != "created":
        return record.status if record.status in ("revoked", "deleted") else "valid"
    left = record.days_left(now)
    if left is None:
        return "valid"
    if left < 0:
        return "expired"
    return "expiring" if left <= inventory.CERT_WARNING_DAYS else "valid"


class InventoryView(View):
    key = "inventory"
    title_key = "nav.inventory"
    requires_ca = True
    help_anchor = "certificates-expiry-and-renewal"
    scrollable = False

    def build(self) -> None:
        self.page_title(tr("inventory.title"), tr("inventory.subtitle", days=inventory.CERT_WARNING_DAYS))
        controls = ttk.Frame(self.body)
        controls.pack(fill="x", pady=(0, theme.PAD))
        ttk.Button(controls, text=tr("buttons.renew"), command=self.renew_selected, style=theme.ACCENT_BUTTON).pack(
            side="left", padx=(0, theme.PAD)
        )
        for text, command in (
            (tr("buttons.deployment_package"), self.export_package),
            (tr("buttons.revoke_selected"), self.revoke_selected),
            (tr("buttons.open_folder"), self.open_selected_folder),
        ):
            ttk.Button(controls, text=text, command=command).pack(side="left", padx=(0, theme.PAD))
        self.show_inactive = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            controls, text=tr("inventory.show_inactive"), variable=self.show_inactive, command=self.refresh
        ).pack(side="right")
        holder = ttk.Frame(self.body)
        holder.pack(fill="both", expand=True)
        self.tree = make_table(
            holder,
            {
                "name": (tr("log.col.name"), 160),
                "type": (tr("log.col.type"), 70),
                "state": (tr("inventory.col.state"), 150),
                "expiry": (tr("log.col.expiry"), 100),
                "subject": (tr("log.col.subject"), 300),
                "path": (tr("log.col.file"), 300),
            },
            height=15,
            horizontal=True,
        )
        self.tree.bind("<Double-1>", lambda _event: self.renew_selected())
        self.records: dict[str, inventory.CertificateRecord] = {}
        self._color_tags()
        self.context.subscribe(THEME_CHANGED, self._color_tags)
        self.context.subscribe(LOG_CHANGED, self.refresh)
        self.refresh()

    def on_show(self) -> None:
        self.refresh()

    def _color_tags(self) -> None:
        for tag, color in (("expiring", "warning"), ("expired", "error"), ("revoked", "error"), ("deleted", "muted")):
            self.tree.tag_configure(tag, foreground=theme.color(color))

    def state_text(self, record: inventory.CertificateRecord, state: str) -> str:
        left = record.days_left()
        if state in ("valid", "expiring") and left is not None:
            return tr(f"inventory.state.{state}", days=left)
        return tr(f"inventory.state.{state}")

    def refresh(self) -> None:
        """Reload the table, soonest expiry first, active certificates before the others."""
        self.tree.delete(*self.tree.get_children())
        self.records = {}
        records = inventory.certificates(self.context.project_path)
        far = datetime.max.replace(tzinfo=UTC)
        records.sort(key=lambda r: (r.status != "created", r.expires_at or far))
        for record in records:
            state = record_state(record)
            if state in ("revoked", "deleted") and not self.show_inactive.get():
                continue
            item = self.tree.insert(
                "",
                "end",
                values=(
                    record.name,
                    record.kind,
                    self.state_text(record, state),
                    f"{record.expires_at:%Y-%m-%d}" if record.expires_at else "",
                    record.subject,
                    record.path,
                ),
                tags=(state,),
            )
            self.records[item] = record

    def selected(self) -> inventory.CertificateRecord | None:
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo(tr("log.no_selection_title"), tr("log.no_selection"), parent=self.root)
            return None
        return self.records[selection[0]]

    def open_selected_folder(self) -> None:
        record = self.selected()
        if record and record.path:
            dialogs.open_in_file_manager(record.path)

    def revoke_selected(self) -> None:
        record = self.selected()
        if record is not None:
            revoke_with_confirmation(self, record.name, record.kind, record.path)

    def export_package(self) -> None:
        """Save a ZIP with the selected certificate, its key, the CA, and the CRLs, laid out for a product."""
        record = self.selected()
        if record is None:
            return
        if not record.path or not Path(record.path).is_file():
            messagebox.showerror(
                tr("log.file_missing_title"), tr("log.file_missing", path=record.path), parent=self.root
            )
            return
        choices = presets_for(record.kind) if record.kind in ("server", "client") else [PRESETS[GENERIC]]
        preset = PackageDialog(self.root, record.name, choices).result
        if preset is None:
            return
        target = filedialog.asksaveasfilename(
            title=tr("package.save_title"),
            defaultextension=".zip",
            filetypes=[(tr("package.zip_files"), "*.zip")],
            initialdir=str(self.context.project_path),
            initialfile=f"{record.name}_{preset.key}.zip",
            parent=self.root,
        )
        if not target:
            return
        stem = Path(record.path).stem
        readme = "\n\n".join(
            (
                tr("package.readme.header", product=tr(f"preset.{preset.key}"), name=record.name),
                tr(f"package.readme.{preset.key}", cert=stem, uri=preset.application_uri),
                tr("package.readme.footer"),
            )
        )
        result = write_package(record.path, self.context.ca_folder, preset, target, readme)
        if not result["success"]:
            messagebox.showerror(tr("package.failed_title"), result["error"], parent=self.root)
            self.context.report(tr("package.failed", error=result["error"]), "error")
            return
        self.context.report(tr("package.done", path=result["path"]), "success", result["path"])
        if result["has_key"]:
            self.context.log(tr("package.key_warning"), "warning")

    def renew_selected(self) -> None:
        """Ask how to renew the selected certificate and renew it in the background."""
        record = self.selected()
        if record is None or self.context.busy:
            return
        if record.status != "created":
            messagebox.showerror(tr("renew.not_active_title"), tr("renew.not_active"), parent=self.root)
            return
        if not record.path or not Path(record.path).is_file():
            messagebox.showerror(
                tr("log.file_missing_title"), tr("log.file_missing", path=record.path), parent=self.root
            )
            return
        try:
            info = renewal_info(record.path)
        except Exception as error:  # noqa: BLE001
            messagebox.showerror(tr("renew.failed_title"), str(error), parent=self.root)
            return
        options = RenewDialog(self.root, record, info).result
        if options is None:
            return
        arguments = self._passwords(record, info, options)
        if arguments is None:
            return
        cert_path, ca_folder = record.path, self.context.ca_folder
        self.context.run_task(
            lambda: renew_certificate(cert_path, ca_folder, **arguments),
            lambda result: self._renewed(record, result),
            message=tr("renew.working", name=record.name),
        )

    def _passwords(
        self, record: inventory.CertificateRecord, info: dict[str, Any], options: dict[str, Any]
    ) -> dict[str, Any] | None:
        ok, ca_password = self.context.get_ca_password()
        if not ok:
            return None
        key_name = f"{Path(record.path).stem}_key.pem"
        key_password = pfx_password = None
        if options["new_key"] and options["protect_key"]:
            key_password = dialogs.ask_new_password(
                self.root, tr("password.key_title"), tr("password.key_prompt", name=key_name)
            )
            if key_password is None:
                return None
        if options["rebuild_pfx"]:
            if not options["new_key"] and is_private_key_encrypted(Path(record.path).with_name(key_name)):
                key_password = dialogs.ask_password(
                    self.root, tr("password.key_title"), tr("renew.existing_key_prompt", name=key_name)
                )
                if key_password is None:
                    return None
            pfx_name = f"{Path(record.path).stem}.pfx"
            pfx_password = (key_password if options["new_key"] else None) or dialogs.ask_new_password(
                self.root, tr("password.pfx_title"), tr("password.pfx_prompt", name=pfx_name)
            )
            if pfx_password is None:
                return None
        return {
            "validity_days": options["validity_days"],
            "new_key": options["new_key"],
            "key_password": key_password,
            "pfx_password": pfx_password,
            "revoke_old": options["revoke_old"],
            "ca_password": ca_password,
        }

    def _renewed(self, record: inventory.CertificateRecord, result: dict[str, Any]) -> None:
        if not result.get("success"):
            error = result.get("error") or tr("errors.unknown")
            self.context.report(tr("renew.failed", error=error), "error")
            messagebox.showerror(tr("renew.failed_title"), error, parent=self.root)
            return
        project = self.context.project_path
        if result["revoked"]:
            log_certificate(
                project,
                record.name,
                record.kind,
                record.path,
                result["old_expires_at"],
                result["old_subject"],
                result["old_issuer"],
                "revoked",
            )
        log_certificate(
            project,
            record.name,
            record.kind,
            result["cert_path"],
            result["expires_at"],
            result["subject"],
            result["issuer"],
            "created",
        )
        self.context.report(
            tr("renew.done", name=record.name, date=result["expires_at"][:10]), "success", result["cert_path"]
        )
        if result.get("archive_folder"):
            self.context.log(tr("renew.archived", path=result["archive_folder"]))
        for warning in result.get("warnings", []):
            self.context.log(tr("status.self_check", warning=warning), "warning")
        if result.get("warnings"):
            messagebox.showwarning(tr("self_check.title"), "\n".join(result["warnings"]), parent=self.root)
        self.context.emit(LOG_CHANGED)
        if result["revoked"]:
            self.context.emit(CA_CHANGED)


class RenewDialog:
    """Asks for the validity and the options of a renewal. ``result`` is None when cancelled."""

    def __init__(self, parent: tk.Misc, record: inventory.CertificateRecord, info: dict[str, Any]) -> None:
        self.result: dict[str, Any] | None = None
        self.top = tk.Toplevel(parent)
        self.top.title(tr("renew.title", name=record.name))
        self.top.resizable(False, False)
        self.top.transient(parent.winfo_toplevel())
        theme.style_title_bar(self.top)

        frame = ttk.Frame(self.top, padding=16)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=info["subject"], style=theme.SUBHEADING, wraplength=420).grid(
            row=0, column=0, columnspan=2, sticky="w"
        )
        details = tr(
            "renew.details",
            date=f"{info['expires_at']:%Y-%m-%d}",
            key_name=key_label(info["key_type"], info["key_size"]),
        )
        ttk.Label(frame, text=details, style=theme.MUTED).grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 8))
        ttk.Label(frame, text=tr("renew.validity")).grid(row=2, column=0, sticky="w", pady=4)
        self.validity = tk.StringVar(value=str(info["validity_days"]))
        entry = ttk.Entry(frame, textvariable=self.validity, width=10)
        entry.grid(row=2, column=1, sticky="w", pady=4)

        self.new_key = tk.BooleanVar(value=info["has_key"])
        new_key = ttk.Checkbutton(frame, text=tr("renew.new_key"), variable=self.new_key, command=self._update)
        new_key.grid(row=3, column=0, columnspan=2, sticky="w", pady=2)
        if not info["has_key"]:
            new_key.state(["disabled"])
            ttk.Label(frame, text=tr("renew.no_key"), style=theme.MUTED, wraplength=420, justify="left").grid(
                row=4, column=0, columnspan=2, sticky="w"
            )
        key_file = Path(record.path).with_name(f"{Path(record.path).stem}_key.pem")
        self.protect_key = tk.BooleanVar(value=info["has_key"] and is_private_key_encrypted(key_file))
        self.protect = ttk.Checkbutton(frame, text=tr("renew.protect_key"), variable=self.protect_key)
        self.protect.grid(row=5, column=0, columnspan=2, sticky="w", padx=(20, 0), pady=2)
        self.rebuild_pfx = tk.BooleanVar(value=info["has_pfx"])
        pfx = ttk.Checkbutton(frame, text=tr("renew.rebuild_pfx"), variable=self.rebuild_pfx)
        pfx.grid(row=6, column=0, columnspan=2, sticky="w", pady=2)
        if not info["has_key"]:
            self.rebuild_pfx.set(False)
            pfx.state(["disabled"])
        self.revoke_old = tk.BooleanVar(value=False)
        ttk.Checkbutton(frame, text=tr("renew.revoke_old"), variable=self.revoke_old).grid(
            row=7, column=0, columnspan=2, sticky="w", pady=2
        )
        ttk.Label(frame, text=tr("renew.hint"), style=theme.MUTED, wraplength=420, justify="left").grid(
            row=8, column=0, columnspan=2, sticky="w", pady=(8, 0)
        )
        buttons = ttk.Frame(frame)
        buttons.grid(row=9, column=0, columnspan=2, pady=(12, 0), sticky="e")
        ttk.Button(buttons, text=tr("buttons.renew_now"), command=self._ok, style=theme.ACCENT_BUTTON).pack(
            side="left", padx=4
        )
        ttk.Button(buttons, text=tr("buttons.cancel"), command=self.top.destroy, width=10).pack(side="left")
        self._update()
        self.top.bind("<Return>", lambda _: self._ok())
        self.top.bind("<Escape>", lambda _: self.top.destroy())
        entry.focus_set()
        self.top.grab_set()
        self.top.wait_window()

    def _update(self) -> None:
        self.protect.state(["!disabled"] if self.new_key.get() else ["disabled"])

    def _ok(self) -> None:
        try:
            days = int(self.validity.get().strip())
            if days <= 0:
                raise ValueError
        except ValueError:
            messagebox.showwarning(tr("renew.title_short"), tr("renew.bad_validity"), parent=self.top)
            return
        self.result = {
            "validity_days": days,
            "new_key": self.new_key.get(),
            "protect_key": self.new_key.get() and self.protect_key.get(),
            "rebuild_pfx": self.rebuild_pfx.get(),
            "revoke_old": self.revoke_old.get(),
        }
        self.top.destroy()


class PackageDialog:
    """Asks which product a deployment package is for. ``result`` is None when cancelled."""

    def __init__(self, parent: tk.Misc, name: str, presets: list[Preset]) -> None:
        self.result: Preset | None = None
        self.presets = {tr(f"preset.{preset.key}"): preset for preset in presets}
        self.top = tk.Toplevel(parent)
        self.top.title(tr("package.title", name=name))
        self.top.resizable(False, False)
        self.top.transient(parent.winfo_toplevel())
        theme.style_title_bar(self.top)
        frame = ttk.Frame(self.top, padding=16)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=tr("field.product")).grid(row=0, column=0, sticky="w", padx=(0, 8))
        self.product = tk.StringVar(value=next(iter(self.presets)))
        ttk.Combobox(frame, textvariable=self.product, values=tuple(self.presets), state="readonly", width=40).grid(
            row=0, column=1, sticky="w"
        )
        ttk.Label(frame, text=tr("package.hint"), style=theme.MUTED, wraplength=440, justify="left").grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(8, 0)
        )
        buttons = ttk.Frame(frame)
        buttons.grid(row=2, column=0, columnspan=2, pady=(12, 0), sticky="e")
        ttk.Button(buttons, text=tr("buttons.save"), command=self._ok, style=theme.ACCENT_BUTTON).pack(
            side="left", padx=4
        )
        ttk.Button(buttons, text=tr("buttons.cancel"), command=self.top.destroy, width=10).pack(side="left")
        self.top.bind("<Return>", lambda _: self._ok())
        self.top.bind("<Escape>", lambda _: self.top.destroy())
        self.top.grab_set()
        self.top.wait_window()

    def _ok(self) -> None:
        self.result = self.presets[self.product.get()]
        self.top.destroy()

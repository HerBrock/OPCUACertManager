"""Sign Requests screen: sign a certificate signing request (CSR) from a device."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any

from cryptography import x509

from opcuacertmanager.core.csr import CSR_KINDS, CsrInfo, default_certificate_name, inspect_csr, load_csr, sign_csr
from opcuacertmanager.core.keys import key_type_of
from opcuacertmanager.core.project_manager import log_certificate
from opcuacertmanager.ui import theme
from opcuacertmanager.ui.context import BUSY_CHANGED, LOG_CHANGED
from opcuacertmanager.ui.views.base import View
from opcuacertmanager.ui.widgets import Form
from opcuacertmanager.utils import validation
from opcuacertmanager.utils.cert_export import resolve_certificate_extension
from opcuacertmanager.utils.i18n import tr

HELP_ANCHOR = "signing-a-device-request-csr"


class CsrView(View):
    """Sign a device's request with the project CA; the private key stays on the device."""

    key = "csr"
    title_key = "nav.csr"
    requires_ca = True
    help_anchor = HELP_ANCHOR

    def build(self) -> None:
        self.csr: x509.CertificateSigningRequest | None = None
        self.info: CsrInfo | None = None
        self.last_result: dict[str, Any] | None = None
        self.page_title(tr("csr.title"), tr("csr.subtitle"))
        anchors = dict.fromkeys(
            ("help.csr.file", "help.csr.type", "help.field.validity", "help.field.folder", "help.field.export_format"),
            HELP_ANCHOR,
        )
        form = self.form = Form(
            self.body, on_change=self._on_form_change, on_help=self.open_help, help_anchors=anchors, on_submit=self.sign
        )
        form.frame.pack(fill="x")
        form.section(tr("section.request"))
        self.csr_entry = form.entry_with_button(
            "csr", tr("csr.file"), "", tr("buttons.browse_csr"), self.browse_csr, self._check_csr, "help.csr.file"
        )
        self.type_var = form.combo(
            "type",
            tr("csr.type"),
            tuple(tr(f"kind.{kind}") for kind in CSR_KINDS),
            tr("kind.server"),
            "help.csr.type",
        )
        self.details = ttk.Label(form.frame_row(), text="", style=theme.MUTED, justify="left", wraplength=640)
        self.details.pack(anchor="w")

        form.section(tr("section.key_validity"))
        self.validity = form.entry(
            "validity",
            tr("field.validity_days"),
            self.context.config.get("validity_days_server", 365),
            validation.positive_days,
            "help.field.validity",
            10,
        )
        form.section(tr("section.output"))
        self.folder = form.folder(
            tr("field.folder"),
            self.context.project_folder("server"),
            lambda: self.context.browse_folder(self.folder, tr(f"dialog.select_{self.kind}_folder")),
            "help.field.folder",
        )
        self.format, self.extension = form.export_format(self.context.global_config.get("default_export_format", "PEM"))
        self.type_var.trace_add("write", lambda *_args: self._type_changed())

        buttons = form.end_sections()
        self.sign_button = ttk.Button(
            buttons, text=tr("buttons.sign_csr"), style=theme.ACCENT_BUTTON, command=self.sign
        )
        self.sign_button.pack(side="right")
        self.form_hint = ttk.Label(buttons, text="", style=theme.MUTED)
        self.form_hint.pack(side="right", padx=theme.PAD_LARGE)
        self.context.subscribe(BUSY_CHANGED, lambda: self._on_form_change(not form.errors))
        form.refresh()

    # ------------------------------------------------------------ properties
    @property
    def kind(self) -> str:
        selected = self.type_var.get()
        return next((kind for kind in CSR_KINDS if selected == tr(f"kind.{kind}")), "server")

    # ---------------------------------------------------------------- events
    def browse_csr(self) -> None:
        path = filedialog.askopenfilename(
            title=tr("dialog.select_csr"),
            filetypes=[(tr("dialog.csr_files"), "*.csr *.req *.p10 *.pem *.der"), (tr("dialog.all_files"), "*.*")],
            parent=self.root,
        )
        if path:
            self.csr_entry.delete(0, tk.END)
            self.csr_entry.insert(0, str(Path(path).resolve()))

    def _type_changed(self) -> None:
        self.folder.set(str(self.context.project_folder(self.kind)))
        self.form.refresh()

    def _on_form_change(self, valid: bool) -> None:
        if not hasattr(self, "sign_button"):
            return
        self.sign_button.configure(state="normal" if valid and not self.context.busy else "disabled")
        errors = len(self.form.errors)
        self.form_hint.configure(text=tr("form.fix_fields", count=errors) if errors else "")

    def _check_csr(self, text: str) -> str | None:
        """Load the request, show what it asks for, and say why it cannot be signed."""
        self.csr, self.info = None, None
        if hasattr(self, "details"):
            self.details.configure(text="")
        path = text.strip()
        if not path:
            return tr("validation.required")
        try:
            csr = load_csr(path)
        except (OSError, ValueError):
            return tr("csr.invalid_file")
        self.csr, self.info = csr, inspect_csr(csr)
        if hasattr(self, "details"):
            self.details.configure(text=self._describe(self.info))
        return self._problem(csr, self.info)

    def _problem(self, csr: x509.CertificateSigningRequest, info: CsrInfo) -> str | None:
        if not info.common_name.strip():
            return tr("csr.no_cn")
        try:
            key_type_of(csr.public_key())
        except ValueError:
            return tr("csr.bad_key", algorithm=info.key)
        kind = self.kind if hasattr(self, "type_var") else "server"
        if kind != "user" and len(info.application_uris) != 1:
            return tr("csr.uri_count", count=len(info.application_uris))
        return None

    @staticmethod
    def _describe(info: CsrInfo) -> str:
        none = tr("csr.none")
        return "\n".join(
            (
                tr("csr.detail.subject", value=info.subject),
                tr("csr.detail.key", value=info.key),
                tr("csr.detail.uri", value=", ".join(info.application_uris) or none),
                tr("csr.detail.hosts", value=", ".join(info.dns_names) or none),
                tr("csr.detail.ips", value=", ".join(info.ip_addresses) or none),
            )
        )

    # ------------------------------------------------------------------ sign
    def sign(self) -> None:
        """Sign the request in the background."""
        if self.context.busy or not self.form.refresh() or self.info is None:
            return
        folder = Path(self.folder.get())
        name = default_certificate_name(self.info.common_name, f"{self.kind}_cert")
        try:
            extension = resolve_certificate_extension(self.format.get(), self.extension.get())  # type: ignore[arg-type]
        except ValueError:
            extension = ".pem"
        target = folder / f"{name}{extension}"
        if target.exists() and not messagebox.askyesno(
            tr("overwrite.title"), tr("overwrite.message", files=str(target)), icon="warning", parent=self.root
        ):
            return
        ok, ca_password = self.context.get_ca_password()
        if not ok:
            return
        arguments: dict[str, Any] = {
            "csr_path": self.csr_entry.get().strip(),
            "output_folder": folder,
            "ca_folder": self.context.ca_folder,
            "kind": self.kind,
            "validity_days": int(self.validity.get().strip()),
            "export_format": self.format.get(),
            "cert_extension": self.extension.get(),
            "certificate_name": name,
            "ca_password": ca_password,
        }
        self.context.run_task(
            lambda: sign_csr(**arguments), self._signed, message=tr("csr.signing", name=self.info.common_name)
        )

    def _signed(self, result: dict[str, Any]) -> None:
        self.last_result = result
        if not result.get("success"):
            error = result.get("error") or tr("errors.unknown")
            self.context.report(tr("status.create_failed", error=error), "error")
            messagebox.showerror(tr("csr.error_title"), error, parent=self.root)
            return
        log_certificate(
            self.context.project_path,
            Path(result["cert_path"]).stem,
            self.kind,
            result["cert_path"],
            result["expires_at"],
            result["subject"],
            result["issuer"],
            "created",
        )
        self.context.report(tr("csr.signed", name=Path(result["cert_path"]).name), "success", result["cert_path"])
        for warning in result.get("warnings", []):
            self.context.log(tr("status.self_check", warning=warning), "warning")
        if result.get("warnings"):
            messagebox.showwarning(tr("self_check.title"), "\n".join(result["warnings"]), parent=self.root)
        self.context.emit(LOG_CHANGED)

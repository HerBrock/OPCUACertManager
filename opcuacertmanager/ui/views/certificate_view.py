"""Server and client certificate screens (one form, two kinds)."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from opcuacertmanager.core.application_cert import suggest_application_uri
from opcuacertmanager.core.client_cert import create_client_certificate
from opcuacertmanager.core.project_manager import log_certificate
from opcuacertmanager.core.server_cert import create_server_certificate
from opcuacertmanager.ui import dialogs, theme
from opcuacertmanager.ui.context import LOG_CHANGED, AppContext
from opcuacertmanager.ui.views.base import View
from opcuacertmanager.ui.views.ca_view import read_positive_int
from opcuacertmanager.ui.widgets import Form
from opcuacertmanager.utils.cert_export import resolve_certificate_extension


def parse_san_text(text: str) -> list[str]:
    """Split SAN entries separated by new lines or commas."""
    values: list[str] = []
    for line in text.splitlines():
        values.extend(value.strip() for value in line.split(",") if value.strip())
    return values


def certificate_name_from_cn(common_name: str, default: str) -> str:
    """Create a safe file name from the Common Name."""
    name = common_name.strip().replace(" ", "_")
    safe = "".join(character for character in name if character.isalnum() or character in "._-")
    return safe or default


class CertificateView(View):
    """Issue one server or client certificate."""

    requires_ca = True
    help_anchor = "issuing-a-server-or-client-certificate"

    def __init__(self, context: AppContext, parent: tk.Misc, kind: str) -> None:
        self.kind = kind
        self.key = kind
        self.label = "Server" if kind == "server" else "Client"
        self.title = f"{self.label} Certificate"
        self.title_key = f"tabs.{kind}"
        super().__init__(context, parent)

    def build(self) -> None:
        config = self.context.config
        kind, label = self.kind, self.label
        form = Form(self.frame)
        form.frame.pack(fill="both", expand=True)
        form.heading(f"Create {label} Certificate")
        self.folder = form.folder(
            f"{label} Folder:",
            self.context.project_folder(kind),
            lambda: self.context.browse_folder(self.folder, f"Select {label} Certificate Folder", f"{kind}_folder"),
        )
        self.country = form.entry("Country (2 letters):", config.get("country", "ES"))
        self.state = form.entry("State / Province:", config.get("state", "Madrid"))
        self.locality = form.entry("Locality:", config.get("locality", "Madrid"))
        self.organization = form.entry("Organization:", config.get("organization", "MiEmpresa"))
        default_cn = config.get(f"common_name_{kind}", "servidor-opcua.local" if kind == "server" else "client1")
        self.common_name = form.entry("Common Name (CN):", default_cn)
        self.app_uri = form.entry_with_button(
            "ApplicationUri (required):", suggest_application_uri(default_cn), "Suggest from CN", self.suggest_uri
        )
        self.san = form.text("Host names and IPs:")
        form.hint("One per line, e.g. DNS:server.local or IP:192.168.1.10. Must match the endpoint URL clients use.")
        self.validity = form.entry("Validity (days):", config.get(f"validity_days_{kind}", 365), 12)
        self.key_size = form.key_size(config.get(f"key_size_{kind}", 2048))
        self.format, self.extension = form.export_format(self.context.global_config.get("default_export_format", "PEM"))
        self.protect_key = form.checkbox("Protect the private key with a password")
        self.create_pfx = form.checkbox("Also create a .pfx file (PKCS#12, for Windows products)")
        form.button(f"Create {label} Certificate", self.create)
        result_row = form.frame_row()
        self.result = ttk.Label(result_row, text="", wraplength=700, style=theme.SUCCESS)
        self.result.pack(side="left")
        self.open_button = ttk.Button(
            result_row, text="Open Folder", command=lambda: dialogs.open_in_file_manager(self.folder.get())
        )

    def suggest_uri(self) -> None:
        """Fill the ApplicationUri from the Common Name."""
        self.app_uri.delete(0, tk.END)
        self.app_uri.insert(0, suggest_application_uri(self.common_name.get()))

    def confirm_overwrite(self, folder: Path, certificate_name: str) -> bool | None:
        """Ask before replacing files. None means cancel; otherwise the ``overwrite`` flag."""
        try:
            extension = resolve_certificate_extension(self.format.get(), self.extension.get())  # type: ignore[arg-type]
        except ValueError:
            return False
        candidates = (
            folder / f"{certificate_name}{extension}",
            folder / f"{certificate_name}_key.pem",
            folder / f"{certificate_name}.pfx",
        )
        existing = [path for path in candidates if path.exists()]
        if not existing:
            return False
        names = "\n".join(str(path) for path in existing)
        if messagebox.askyesno(
            "Overwrite Files?",
            f"These files already exist and will be replaced:\n\n{names}\n\nContinue?",
            icon="warning",
            parent=self.root,
        ):
            return True
        return None

    def create(self) -> None:
        """Validate the form and create the certificate."""
        label = self.label
        if not self.context.has_ca():
            messagebox.showerror("CA Not Found", "Create the Certificate Authority first.", parent=self.root)
            return
        validity = read_positive_int(self.root, self.validity, f"{label} validity")
        if validity is None:
            return
        common_name = self.common_name.get().strip()
        app_uri = self.app_uri.get().strip()
        if not common_name or not app_uri:
            messagebox.showerror(
                f"Invalid {label} Data", "Common Name and ApplicationUri are required.", parent=self.root
            )
            return
        san_list = [f"URI:{app_uri}", *parse_san_text(self.san.get("1.0", tk.END))]
        folder = Path(self.folder.get())
        certificate_name = certificate_name_from_cn(common_name, f"{self.kind}_cert")
        overwrite = self.confirm_overwrite(folder, certificate_name)
        if overwrite is None:
            return
        ok, ca_password = self.context.get_ca_password()
        if not ok:
            return
        key_password = pfx_password = None
        if self.protect_key.get():
            key_password = dialogs.ask_new_password(
                self.root, "Private Key Password", f"Choose a password for {certificate_name}_key.pem."
            )
            if key_password is None:
                return
        if self.create_pfx.get():
            pfx_password = key_password or dialogs.ask_new_password(
                self.root,
                "PFX Password",
                f"Choose a password for {certificate_name}.pfx. The OPC UA product asks for it on import.",
            )
            if pfx_password is None:
                return
        creator = create_server_certificate if self.kind == "server" else create_client_certificate
        result = creator(
            folder,
            self.context.ca_folder,
            key_size=int(self.key_size.get()),
            country_name=self.country.get().strip(),
            state_name=self.state.get().strip(),
            locality_name=self.locality.get().strip(),
            organization_name=self.organization.get().strip(),
            common_name=common_name,
            san_list=san_list,
            validity_days=validity,
            export_format=self.format.get(),  # type: ignore[arg-type]  # the combo box only offers PEM and DER
            cert_extension=self.extension.get(),
            certificate_name=certificate_name,
            overwrite=overwrite,
            ca_password=ca_password,
            key_password=key_password,
            pfx_password=pfx_password,
            create_pfx=self.create_pfx.get(),
        )
        if not result.get("success"):
            messagebox.showerror(f"{label} Certificate Error", result.get("error") or "Unknown error", parent=self.root)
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
        created = [result["cert_path"], result["key_path"]] + ([result["pfx_path"]] if result.get("pfx_path") else [])
        self.result.config(text="Created: " + ", ".join(Path(path).name for path in created))
        self.open_button.pack(side="left", padx=theme.PAD)
        self.context.log(f"{label} certificate created: {result['cert_path']}", "success")
        for warning in result.get("warnings", []):
            self.context.log(f"Self-check: {warning}", "warning")
        if result.get("warnings"):
            messagebox.showwarning("Self-Check Problems", "\n".join(result["warnings"]), parent=self.root)
        self.context.emit(LOG_CHANGED)

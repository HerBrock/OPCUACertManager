"""CA screen: create the project CA, or show it and publish its CRL."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from cryptography import x509
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.hazmat.primitives.asymmetric.types import PublicKeyTypes

from opcuacertmanager.core.application_cert import format_name
from opcuacertmanager.core.ca import CRL_PEM_FILE, ca_key_is_encrypted, create_ca, load_crl, refresh_crl
from opcuacertmanager.core.project_manager import log_certificate
from opcuacertmanager.ui import dialogs, theme
from opcuacertmanager.ui.context import CA_CHANGED, CA_CREATED, LOG_CHANGED
from opcuacertmanager.ui.views.base import View
from opcuacertmanager.ui.widgets import Form


def read_positive_int(root: tk.Misc, entry: ttk.Entry, field_name: str) -> int | None:
    """Read a positive integer from an entry, showing an error otherwise."""
    try:
        value = int(entry.get().strip())
    except ValueError:
        messagebox.showerror("Invalid Value", f"{field_name} must be an integer.", parent=root)
        return None
    if value <= 0:
        messagebox.showerror("Invalid Value", f"{field_name} must be greater than zero.", parent=root)
        return None
    return value


def describe_public_key(key: PublicKeyTypes) -> str:
    """Return a short description such as ``RSA 2048 bits``."""
    if isinstance(key, rsa.RSAPublicKey):
        return f"RSA {key.key_size} bits"
    if isinstance(key, ec.EllipticCurvePublicKey):
        return f"ECC {key.curve.name}"
    return type(key).__name__


class CAView(View):
    key = "ca"
    title = "CA Certificate"
    title_key = "tabs.ca"
    help_anchor = "ca-certificate-tab"

    def build(self) -> None:
        self.context.subscribe(CA_CHANGED, self.rebuild)
        self._build_content()

    def rebuild(self) -> None:
        self.clear()
        self._build_content()

    def _build_content(self) -> None:
        if self.context.has_ca():
            self._build_info()
        else:
            self._build_form()

    # ------------------------------------------------------------ no CA yet
    def _build_form(self) -> None:
        config = self.context.config
        form = Form(self.frame)
        form.frame.pack(fill="both", expand=True)
        form.heading("Certificate Authority (CA)")
        self.folder = form.folder(
            "CA Folder:",
            self.context.ca_folder,
            lambda: self.context.browse_folder(self.folder, "Select CA Certificate Folder", "ca_folder"),
        )
        self.country = form.entry("Country (2 letters):", config.get("country", "ES"))
        self.state = form.entry("State / Province:", config.get("state", "Madrid"))
        self.locality = form.entry("Locality:", config.get("locality", "Madrid"))
        self.organization = form.entry("Organization:", config.get("organization", "MiEmpresa"))
        self.common_name = form.entry("Common Name (CN):", config.get("common_name_ca", "MiCA OPC UA"))
        self.validity = form.entry("Validity (days):", config.get("validity_days_ca", 3650), 12)
        self.key_size = form.key_size(config.get("key_size_ca", 2048))
        self.protect_key = form.checkbox("Protect the CA private key with a password (recommended)", True)
        form.button("Create CA Certificate", self.create_ca)

    def create_ca(self) -> None:
        """Create the project's immutable CA from the form."""
        if self.context.has_ca():
            messagebox.showerror("CA Already Exists", "The CA is immutable and cannot be recreated.", parent=self.root)
            return
        validity = read_positive_int(self.root, self.validity, "CA validity")
        common_name = self.common_name.get().strip()
        if validity is None or not common_name:
            messagebox.showerror(
                "Invalid CA Data", "Common Name and a positive validity are required.", parent=self.root
            )
            return
        key_password = None
        if self.protect_key.get():
            key_password = dialogs.ask_new_password(
                self.root,
                "CA Key Password",
                "Choose a password for the CA private key. You will need it to issue and revoke certificates. It cannot be recovered.",
            )
            if key_password is None:
                return
        result = create_ca(
            ca_folder=Path(self.folder.get()),
            key_size=int(self.key_size.get()),
            country_name=self.country.get().strip(),
            state_name=self.state.get().strip(),
            locality_name=self.locality.get().strip(),
            organization_name=self.organization.get().strip(),
            common_name=common_name,
            validity_days=validity,
            key_password=key_password,
        )
        if not result.get("success"):
            messagebox.showerror("CA Error", result.get("error", "Unknown error"), parent=self.root)
            return
        log_certificate(
            self.context.project_path,
            "ca_cert",
            "ca",
            result["ca_cert_path"],
            result["expires_at"],
            result["subject"],
            result["issuer"],
            "created",
        )
        self.context.remember_ca_password(key_password)
        self.context.log("CA certificate created successfully.", "success")
        self.rebuild()
        self.context.emit(CA_CREATED)
        self.context.emit(LOG_CHANGED)

    # ------------------------------------------------------------- CA exists
    def _build_info(self) -> None:
        ca_folder = self.context.ca_folder
        container = ttk.Frame(self.frame, padding=theme.PAD)
        container.pack(fill="both", expand=True)
        ttk.Label(container, text="Certificate Authority (CA)", style=theme.HEADING).pack(
            anchor="w", padx=theme.PAD, pady=(theme.PAD, theme.PAD_LARGE)
        )
        info = ttk.LabelFrame(container, text="CA Information (immutable)", padding=theme.PAD_LARGE)
        info.pack(fill="x", padx=theme.PAD)
        crl = None
        try:
            cert = x509.load_pem_x509_certificate((ca_folder / "ca_cert.pem").read_bytes())
            crl = load_crl(ca_folder)
            protected = "password-protected" if ca_key_is_encrypted(ca_folder) else "NOT password-protected"
            rows = [
                ("Subject", format_name(cert.subject)),
                ("Valid", f"{cert.not_valid_before_utc:%Y-%m-%d} to {cert.not_valid_after_utc:%Y-%m-%d}"),
                ("Key", f"{describe_public_key(cert.public_key())}, {protected}"),
                (
                    "Revocation list",
                    f"{CRL_PEM_FILE} ({len(list(crl))} revoked)"
                    if crl is not None
                    else "missing. Click 'Create CRL' to publish one.",
                ),
                ("Folder", str(ca_folder)),
            ]
            for index, (label, value) in enumerate(rows):
                ttk.Label(info, text=f"{label}:", style=theme.MUTED).grid(
                    row=index, column=0, sticky="nw", padx=(0, theme.PAD), pady=2
                )
                ttk.Label(info, text=value, wraplength=640).grid(row=index, column=1, sticky="w", pady=2)
        except Exception as error:  # noqa: BLE001 - show whatever can be shown
            ttk.Label(info, text=f"CA at {ca_folder} cannot be read: {error}", style=theme.ERROR).grid(
                row=0, column=0, sticky="w"
            )
        buttons = ttk.Frame(container)
        buttons.pack(pady=theme.PAD_LARGE)
        ttk.Button(buttons, text="Open CA Folder", command=lambda: dialogs.open_in_file_manager(ca_folder)).pack(
            side="left", padx=theme.PAD_SMALL
        )
        ttk.Button(buttons, text="Create CRL" if crl is None else "Re-sign CRL", command=self.refresh_crl).pack(
            side="left", padx=theme.PAD_SMALL
        )
        ttk.Label(
            container,
            text="Install ca_cert.pem and ca_crl.pem (or .crl) in the trusted issuers list of every OPC UA application.",
            style=theme.MUTED,
            wraplength=760,
        ).pack(padx=theme.PAD)

    def refresh_crl(self) -> None:
        """Create or re-sign the CRL."""
        ok, password = self.context.get_ca_password()
        if not ok:
            return
        try:
            path = refresh_crl(self.context.ca_folder, password)
        except Exception as error:  # noqa: BLE001
            messagebox.showerror("CRL Error", str(error), parent=self.root)
            return
        self.context.log(f"CRL published: {path}", "success")
        self.context.emit(CA_CHANGED)

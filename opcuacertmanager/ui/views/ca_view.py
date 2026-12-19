"""CA screen: create the project CA, or show it and publish its CRL."""

from __future__ import annotations

import contextlib
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any

from cryptography import x509
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.hazmat.primitives.asymmetric.types import PublicKeyTypes

from opcuacertmanager.core.application_cert import format_name
from opcuacertmanager.core.ca import (
    CHAIN_FILE,
    CRL_PEM_FILE,
    ROOT_FOLDER,
    ROOT_KEY_FILE,
    ca_key_is_encrypted,
    create_ca,
    load_crl,
    load_root_ca_certificate,
    refresh_crl,
)
from opcuacertmanager.core.keys import key_label, key_type_of
from opcuacertmanager.core.project_manager import log_certificate
from opcuacertmanager.ui import dialogs, theme
from opcuacertmanager.ui.context import CA_CHANGED, CA_CREATED, LOG_CHANGED
from opcuacertmanager.ui.views.base import View
from opcuacertmanager.ui.widgets import Form, key_arguments
from opcuacertmanager.utils import validation
from opcuacertmanager.utils.i18n import tr

CA_HELP_ANCHOR = "creating-a-project-and-its-ca"


def describe_public_key(key: PublicKeyTypes) -> str:
    """Return a short description such as ``RSA 2048 bits`` or ``ECC nistP256``."""
    if isinstance(key, rsa.RSAPublicKey):
        return f"RSA {key.key_size} bits"
    try:
        return key_label(*key_type_of(key))
    except ValueError:
        return f"ECC {key.curve.name}" if isinstance(key, ec.EllipticCurvePublicKey) else type(key).__name__


def subject_summary(country: str, state: str, locality: str, organization: str) -> str:
    """One-line summary of subject fields, such as ``ES · Madrid · Madrid · MyCompany``."""
    parts = [value.strip() for value in (country, state, locality, organization) if value.strip()]
    return " · ".join(parts) or tr("summary.empty")


class CAForm:
    """The fields of a new CA, used by the CA screen and the new-project dialog.

    Args:
        parent: Where the form goes.
        config: Project configuration with the default values.
        on_change: Called with True or False (form valid) after every change.
        on_help: Opens the manual at an anchor.
        folder: The CA folder; when given, an Output section lets the user change it.
        browse: Called by the folder's Browse button.
    """

    def __init__(
        self,
        parent: tk.Misc,
        config: dict[str, Any],
        on_change: Callable[[bool], None] | None = None,
        on_help: Callable[[str], None] | None = None,
        folder: Path | None = None,
        browse: Callable[[], None] | None = None,
    ) -> None:
        anchors = dict.fromkeys(
            (
                "help.ca.common_name",
                "help.field.organization",
                "help.field.country",
                "help.field.state",
                "help.field.locality",
                "help.ca.validity",
                "help.field.key_size",
                "help.ca.protect_key",
                "help.ca.two_level",
                "help.ca.folder",
            ),
            CA_HELP_ANCHOR,
        )
        form = self.form = Form(parent, on_change=on_change, on_help=on_help, help_anchors=anchors)
        form.section(tr("section.identity"))
        self.common_name = form.entry(
            "common_name",
            tr("field.common_name"),
            config.get("common_name_ca", ""),
            validation.common_name,
            "help.ca.common_name",
        )
        self.organization = form.entry(
            "organization",
            tr("field.organization"),
            config.get("organization", ""),
            validation.max_length(validation.MAX_ORGANIZATION),
            "help.field.organization",
        )
        self.country = form.entry(
            "country", tr("field.country"), config.get("country", ""), validation.country, "help.field.country", 6
        )
        self.state = form.entry(
            "state",
            tr("field.state"),
            config.get("state", ""),
            validation.max_length(validation.MAX_LOCALITY),
            "help.field.state",
        )
        self.locality = form.entry(
            "locality",
            tr("field.locality"),
            config.get("locality", ""),
            validation.max_length(validation.MAX_LOCALITY),
            "help.field.locality",
        )
        form.section(tr("section.key_validity"), self.key_summary, expanded=False)
        self.validity = form.entry(
            "validity",
            tr("field.validity_days"),
            config.get("validity_days_ca", 3650),
            validation.positive_days,
            "help.ca.validity",
            10,
        )
        self.key_size = form.key_size(config.get("key_size_ca", 2048))
        self.protect_key = form.checkbox(tr("field.protect_ca_key"), True, "help.ca.protect_key")
        self.two_level = form.checkbox(tr("field.two_level_ca"), False, "help.ca.two_level")
        self.folder: tk.StringVar | None = None
        if folder is not None:
            form.section(tr("section.output"), lambda: str(self.folder.get() if self.folder else ""), expanded=False)
            self.folder = form.folder(tr("field.ca_folder"), folder, browse or (lambda: None), "help.ca.folder")

    def key_summary(self) -> str:
        protected = tr("summary.key_protected" if self.protect_key.get() else "summary.key_not_protected")
        return tr("summary.key", algorithm=self.key_size.get(), days=self.validity.get().strip()) + f" · {protected}"

    def values(self) -> dict[str, Any]:
        """Keyword arguments for :func:`opcuacertmanager.core.ca.create_ca` (without folder and password)."""
        return {
            **key_arguments(self.key_size.get()),
            "country_name": self.country.get().strip().upper(),
            "state_name": self.state.get().strip(),
            "locality_name": self.locality.get().strip(),
            "organization_name": self.organization.get().strip(),
            "common_name": self.common_name.get().strip(),
            "validity_days": int(self.validity.get().strip()),
            "two_level": self.two_level.get(),
        }

    def ask_key_password(self, parent: tk.Misc) -> tuple[bool, str | None]:
        """Ask for the CA key password if the box is ticked. Returns (go on, password)."""
        if not self.protect_key.get():
            return True, None
        password = dialogs.ask_new_password(parent, tr("password.ca_key_title"), tr("password.ca_key_prompt"))
        return password is not None, password


def log_new_ca(project_path: Path, result: dict[str, Any]) -> None:
    """Record a new CA in the log; the CA state is read from its files, so a failed write is harmless."""
    with contextlib.suppress(OSError):
        _log_new_ca(project_path, result)


def _log_new_ca(project_path: Path, result: dict[str, Any]) -> None:
    if result.get("root_cert_path"):
        log_certificate(
            project_path,
            "root_ca_cert",
            "ca",
            result["root_cert_path"],
            result["root_expires_at"],
            result["root_subject"],
            result["root_subject"],
            "created",
        )
    log_certificate(
        project_path,
        "ca_cert",
        "ca",
        result["ca_cert_path"],
        result["expires_at"],
        result["subject"],
        result["issuer"],
        "created",
    )


class CAView(View):
    key = "ca"
    title_key = "nav.ca"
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
        self.page_title(tr("ca.new_title"), tr("ca.new_subtitle"))
        self.ca_form = CAForm(
            self.body,
            self.context.config,
            on_change=self._on_form_change,
            on_help=self.open_help,
            folder=self.context.ca_folder,
            browse=lambda: (
                self.context.browse_folder(self.ca_form.folder, tr("dialog.select_ca_folder"), "ca_folder")
                if self.ca_form.folder
                else None
            ),
        )
        self.form = self.ca_form.form
        self.form.frame.pack(fill="x")
        buttons = self.form.end_sections()
        self.create_button = ttk.Button(
            buttons, text=tr("buttons.create_ca"), style=theme.ACCENT_BUTTON, command=self.create_ca
        )
        self.create_button.pack(side="right")
        self.form_hint = ttk.Label(buttons, text="", style=theme.MUTED)
        self.form_hint.pack(side="right", padx=theme.PAD_LARGE)
        self.form.refresh()

    def _on_form_change(self, valid: bool) -> None:
        if not hasattr(self, "create_button"):
            return
        busy = self.context.busy
        self.create_button.configure(state="normal" if valid and not busy else "disabled")
        errors = len(self.form.errors)
        self.form_hint.configure(text=tr("form.fix_fields", count=errors) if errors else "")

    def create_ca(self) -> None:
        """Create the project's immutable CA from the form, in the background."""
        if self.context.has_ca():
            messagebox.showerror(tr("ca.exists_title"), tr("ca.exists_message"), parent=self.root)
            return
        if not self.form.refresh() or self.context.busy:
            return
        go_on, key_password = self.ca_form.ask_key_password(self.root)
        if not go_on:
            return
        values = self.ca_form.values()
        folder = Path(self.ca_form.folder.get()) if self.ca_form.folder else self.context.ca_folder
        self.create_button.configure(state="disabled")

        def done(result: dict[str, Any]) -> None:
            if not result.get("success"):
                self.form.refresh()
                messagebox.showerror(
                    tr("ca.error_title"), result.get("error") or tr("errors.unknown"), parent=self.root
                )
                return
            log_new_ca(self.context.project_path, result)
            self.context.remember_ca_password(key_password)
            self.context.report(tr("ca.created"), "success", result["ca_cert_path"])
            self.rebuild()
            self.context.emit(CA_CREATED)
            self.context.emit(LOG_CHANGED)

        self.context.run_task(
            lambda: create_ca(ca_folder=folder, key_password=key_password, **values),
            done,
            message=tr("ca.creating", algorithm=key_label(values["key_type"], values["key_size"])),
        )

    # ------------------------------------------------------------- CA exists
    def _build_info(self) -> None:
        ca_folder = self.context.ca_folder
        self.page_title(tr("ca.title"), tr("ca.subtitle"))
        info = ttk.Frame(self.body)
        info.pack(fill="x")
        crl = None
        try:
            cert = x509.load_pem_x509_certificate((ca_folder / "ca_cert.pem").read_bytes())
            crl = load_crl(ca_folder)
            protected = tr("ca.key_protected" if ca_key_is_encrypted(ca_folder) else "ca.key_not_protected")
            rows = [
                (tr("ca.row.subject"), format_name(cert.subject)),
                (
                    tr("ca.row.valid"),
                    tr(
                        "ca.valid_range",
                        start=f"{cert.not_valid_before_utc:%Y-%m-%d}",
                        end=f"{cert.not_valid_after_utc:%Y-%m-%d}",
                    ),
                ),
                (tr("ca.row.key"), f"{describe_public_key(cert.public_key())}, {protected}"),
                (
                    tr("ca.row.crl"),
                    tr("ca.crl_status", file=CRL_PEM_FILE, count=len(list(crl)))
                    if crl is not None
                    else tr("ca.crl_missing"),
                ),
                (tr("ca.row.folder"), str(ca_folder)),
            ]
            root = load_root_ca_certificate(ca_folder)
            if root is not None:
                root_key = ca_folder / ROOT_FOLDER / ROOT_KEY_FILE
                rows[-1:-1] = [
                    (tr("ca.row.root"), format_name(root.subject)),
                    (
                        tr("ca.row.root_valid"),
                        tr(
                            "ca.valid_range",
                            start=f"{root.not_valid_before_utc:%Y-%m-%d}",
                            end=f"{root.not_valid_after_utc:%Y-%m-%d}",
                        ),
                    ),
                    (
                        tr("ca.row.root_key"),
                        tr("ca.root_key_here", file=ROOT_KEY_FILE) if root_key.is_file() else tr("ca.root_key_offline"),
                    ),
                    (tr("ca.row.chain"), CHAIN_FILE),
                ]
            for index, (label, value) in enumerate(rows):
                ttk.Label(info, text=label, style=theme.MUTED).grid(
                    row=index, column=0, sticky="nw", padx=(0, theme.PAD_LARGE), pady=3
                )
                ttk.Label(info, text=value, wraplength=620, justify="left").grid(
                    row=index, column=1, sticky="w", pady=3
                )
        except Exception as error:  # noqa: BLE001 - show whatever can be shown
            ttk.Label(
                info, text=tr("ca.unreadable", folder=ca_folder, error=error), style=theme.ERROR, wraplength=700
            ).grid(row=0, column=0, sticky="w")
        buttons = ttk.Frame(self.body)
        buttons.pack(fill="x", pady=theme.PAD_LARGE)
        ttk.Button(
            buttons, text=tr("buttons.open_ca_folder"), command=lambda: dialogs.open_in_file_manager(ca_folder)
        ).pack(side="left", padx=(0, theme.PAD))
        ttk.Button(
            buttons, text=tr("buttons.create_crl" if crl is None else "buttons.resign_crl"), command=self.refresh_crl
        ).pack(side="left")
        hint = "ca.install_hint_two" if (ca_folder / ROOT_FOLDER).is_dir() else "ca.install_hint"
        ttk.Label(self.body, text=tr(hint), style=theme.MUTED, wraplength=720, justify="left").pack(anchor="w")

    def refresh_crl(self) -> None:
        """Create or re-sign the CRL."""
        ok, password = self.context.get_ca_password()
        if not ok:
            return
        try:
            path = refresh_crl(self.context.ca_folder, password)
        except Exception as error:  # noqa: BLE001
            messagebox.showerror(tr("ca.crl_error"), str(error), parent=self.root)
            return
        self.context.report(tr("ca.crl_published", path=path), "success", path)
        self.context.emit(CA_CHANGED)

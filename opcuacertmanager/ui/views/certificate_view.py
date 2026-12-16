"""Server, client, and user certificate screens (one form, three kinds).

A user certificate has no ApplicationUri, host names, or IP addresses, so its
Identity section only asks for the user name.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any

from opcuacertmanager.core.application_cert import suggest_application_uri
from opcuacertmanager.core.ca import ca_key_type
from opcuacertmanager.core.client_cert import create_client_certificate
from opcuacertmanager.core.keys import is_ecc, key_label
from opcuacertmanager.core.presets import GENERIC, Preset, presets_for
from opcuacertmanager.core.project_manager import log_certificate
from opcuacertmanager.core.server_cert import create_server_certificate
from opcuacertmanager.core.user_cert import create_user_certificate
from opcuacertmanager.ui import dialogs, theme
from opcuacertmanager.ui.context import BUSY_CHANGED, LOG_CHANGED, AppContext
from opcuacertmanager.ui.views.base import View
from opcuacertmanager.ui.views.ca_view import subject_summary
from opcuacertmanager.ui.widgets import Form, key_arguments
from opcuacertmanager.utils import validation
from opcuacertmanager.utils.cert_export import resolve_certificate_extension
from opcuacertmanager.utils.i18n import tr

HELP_ANCHOR = "issuing-a-server-or-client-certificate"
USER_HELP_ANCHOR = "issuing-a-user-certificate"
SECTION_ANCHORS = {
    "identity": "identity",
    "subject": "subject",
    "key": "key-and-validity",
    "output": "output",
}
FIELD_SECTIONS = {
    "help.field.common_name": "identity",
    "help.field.application_uri": "identity",
    "help.field.host_names": "identity",
    "help.field.ip_addresses": "identity",
    "help.field.country": "subject",
    "help.field.state": "subject",
    "help.field.locality": "subject",
    "help.field.organization": "subject",
    "help.field.validity": "key",
    "help.field.key_size": "key",
    "help.field.protect_key": "key",
    "help.field.folder": "output",
    "help.field.export_format": "output",
    "help.field.pfx": "output",
}


CREATORS: dict[str, Callable[..., dict[str, Any]]] = {
    "server": create_server_certificate,
    "client": create_client_certificate,
    "user": create_user_certificate,
}


def certificate_name_from_cn(common_name: str, default: str) -> str:
    """Create a safe file name from the Common Name."""
    name = common_name.strip().replace(" ", "_")
    safe = "".join(character for character in name if character.isalnum() or character in "._-")
    return safe or default


class CertificateView(View):
    """Issue one server, client, or user certificate."""

    requires_ca = True
    help_anchor = HELP_ANCHOR

    def __init__(self, context: AppContext, parent: tk.Misc, kind: str) -> None:
        self.kind = kind
        self.is_user = kind == "user"
        if self.is_user:
            self.help_anchor = USER_HELP_ANCHOR
        self.key = kind
        self.title_key = f"nav.{kind}"
        self.last_result: dict[str, Any] | None = None
        self._uri_follows_cn = True
        self._hosts_follow_cn = kind == "server"
        self._setting_uri = False
        super().__init__(context, parent)

    # ---------------------------------------------------------------- build
    def build(self) -> None:
        config = self.context.config
        kind = self.kind
        self.page_title(tr(f"{kind}.title"), tr(f"{kind}.subtitle"))
        anchors = {key: SECTION_ANCHORS[section] for key, section in FIELD_SECTIONS.items()}
        anchors["help.field.product"] = "product-presets"
        form = self.form = Form(
            self.body,
            on_change=self._on_form_change,
            on_help=self.open_help,
            help_anchors=anchors,
            on_submit=self.create,
        )
        form.frame.pack(fill="x")

        form.section(tr("section.identity"))
        if not self.is_user:
            self.presets = {tr(f"preset.{preset.key}"): preset for preset in presets_for(kind)}
            self.product = form.combo(
                "product",
                tr("field.product"),
                tuple(self.presets),
                tr(f"preset.{GENERIC}"),
                "help.field.product",
                width=40,
            )
            self.product.trace_add("write", lambda *_args: self.apply_preset())
        default_cn = config.get(f"common_name_{kind}", "")
        self.common_name = form.entry(
            "common_name",
            tr("field.user_name" if self.is_user else "field.common_name"),
            default_cn,
            validation.common_name,
            "help.field.common_name",
        )
        if self.is_user:
            form.hint(tr("hint.user"))
        else:
            self._build_application_identity(form, default_cn)
        self._build_subject_key_output(form, config)

    def _build_application_identity(self, form: Form, default_cn: str) -> None:
        """ApplicationUri, host names, and IP addresses of a server or client."""
        kind = self.kind
        self.app_uri = form.entry_with_button(
            "application_uri",
            tr("field.application_uri"),
            suggest_application_uri(default_cn) if default_cn else "",
            tr("buttons.suggest_uri"),
            self.suggest_uri,
            validation.application_uri,
            "help.field.application_uri",
        )
        self.host_names = form.entry(
            "host_names",
            tr("field.host_names"),
            default_cn if kind == "server" and validation.host_name(default_cn) else "",
            validation.host_names,
            "help.field.host_names",
        )
        self.ip_addresses = form.entry(
            "ip_addresses", tr("field.ip_addresses"), "", validation.ip_addresses, "help.field.ip_addresses"
        )
        form.hint(tr("hint.endpoint"))
        self.common_name.bind("<KeyRelease>", lambda _event: self._follow_cn(), add="+")
        self.app_uri.bind("<KeyRelease>", lambda _event: self._uri_edited(), add="+")
        self.host_names.bind("<KeyRelease>", lambda _event: setattr(self, "_hosts_follow_cn", False), add="+")

    def _build_subject_key_output(self, form: Form, config: dict[str, Any]) -> None:
        kind = self.kind

        form.section(tr("section.subject"), self.subject_summary, expanded=False)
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
        self.organization = form.entry(
            "organization",
            tr("field.organization"),
            config.get("organization", ""),
            validation.max_length(validation.MAX_ORGANIZATION),
            "help.field.organization",
        )
        ttk.Button(form.frame_row(), text=tr("buttons.save_defaults"), command=self.save_subject_defaults).pack(
            side="left"
        )

        form.section(tr("section.key_validity"), self.key_summary, expanded=False)
        self.validity = form.entry(
            "validity",
            tr("field.validity_days"),
            config.get(f"validity_days_{kind}", 365),
            validation.positive_days,
            "help.field.validity",
            10,
        )
        default_key: int | str = config.get(f"key_size_{kind}", 2048)
        ca_key = ca_key_type(self.context.ca_folder)
        if ca_key and is_ecc(ca_key[0]):
            default_key = key_label(*ca_key)  # an ECC CA needs certificates on its curve
        self.key_size = form.key_size(default_key)
        self.protect_key = form.checkbox(tr("field.protect_key"), help_key="help.field.protect_key")

        form.section(tr("section.output"), self.output_summary, expanded=False)
        self.folder = form.folder(
            tr("field.folder"),
            self.context.project_folder(kind),
            lambda: self.context.browse_folder(self.folder, tr(f"dialog.select_{kind}_folder"), f"{kind}_folder"),
            "help.field.folder",
        )
        self.format, self.extension = form.export_format(self.context.global_config.get("default_export_format", "PEM"))
        self.create_pfx = form.checkbox(tr("field.create_pfx"), help_key="help.field.pfx")

        buttons = form.end_sections()
        self.create_button = ttk.Button(
            buttons, text=tr(f"buttons.create_{kind}"), style=theme.ACCENT_BUTTON, command=self.create
        )
        self.create_button.pack(side="right")
        self.form_hint = ttk.Label(buttons, text="", style=theme.MUTED)
        self.form_hint.pack(side="right", padx=theme.PAD_LARGE)
        self.context.subscribe(BUSY_CHANGED, lambda: self._on_form_change(not form.errors))
        form.refresh()

    # ------------------------------------------------------------- summaries
    def subject_summary(self) -> str:
        return subject_summary(self.country.get(), self.state.get(), self.locality.get(), self.organization.get())

    def key_summary(self) -> str:
        protected = tr("summary.key_protected" if self.protect_key.get() else "summary.key_not_protected")
        return tr("summary.key", algorithm=self.key_size.get(), days=self.validity.get().strip()) + f" · {protected}"

    def output_summary(self) -> str:
        try:
            relative = Path(self.folder.get()).relative_to(self.context.project_path)
            folder = str(relative)
        except ValueError:
            folder = self.folder.get()
        pfx = tr("summary.with_pfx" if self.create_pfx.get() else "summary.no_pfx")
        return f"{self.format.get()} {self.extension.get()} → {folder} · {pfx}"

    # ---------------------------------------------------------------- events
    def _on_form_change(self, valid: bool) -> None:
        if not hasattr(self, "create_button"):
            return
        self.create_button.configure(state="normal" if valid and not self.context.busy else "disabled")
        errors = len(self.form.errors)
        self.form_hint.configure(text=tr("form.fix_fields", count=errors) if errors else "")

    def _follow_cn(self) -> None:
        """Keep the ApplicationUri (and a server's host name) in step with the Common Name until edited."""
        common_name = self.common_name.get().strip()
        if self.is_user:
            return
        if self._uri_follows_cn:
            self._set_uri(suggest_application_uri(common_name) if common_name else "")
        if self._hosts_follow_cn:
            self.host_names.delete(0, tk.END)
            if validation.host_name(common_name):
                self.host_names.insert(0, common_name)

    def _uri_edited(self) -> None:
        if not self._setting_uri:
            self._uri_follows_cn = False

    def _set_uri(self, value: str) -> None:
        self._setting_uri = True
        self.app_uri.delete(0, tk.END)
        self.app_uri.insert(0, value)
        self._setting_uri = False

    def suggest_uri(self) -> None:
        """Fill the ApplicationUri from the Common Name."""
        self._uri_follows_cn = True
        self._set_uri(suggest_application_uri(self.common_name.get()))

    def selected_preset(self) -> Preset:
        return self.presets.get(self.product.get()) or presets_for(self.kind)[0]

    def apply_preset(self) -> None:
        """Fill the ApplicationUri, key, and output fields with what the chosen product expects."""
        preset = self.selected_preset()
        if preset.application_uri:
            self._uri_follows_cn = False
            self._set_uri(preset.application_uri)
        else:
            self._uri_follows_cn = True
            self._follow_cn()
        if preset.key == GENERIC:
            self.form.refresh()
            return
        self.format.set(preset.export_format)
        self.extension.set(preset.extension)
        ca_key = ca_key_type(self.context.ca_folder)
        if not (ca_key and is_ecc(ca_key[0])):
            self.key_size.set(preset.key_label)
        self.protect_key.set(preset.protect_key)
        self.create_pfx.set(preset.create_pfx)
        self.form.refresh()

    def save_subject_defaults(self) -> None:
        """Store the subject fields as the project defaults for every new certificate."""
        if any(self.form.field(name).message for name in ("country", "state", "locality", "organization")):
            return
        for key, value in (
            ("country", self.country.get().strip().upper()),
            ("state", self.state.get().strip()),
            ("locality", self.locality.get().strip()),
            ("organization", self.organization.get().strip()),
        ):
            self.context.save_setting(key, value)
        self.context.report(tr("status.defaults_saved"), "success")

    # ---------------------------------------------------------------- create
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
            tr("overwrite.title"), tr("overwrite.message", files=names), icon="warning", parent=self.root
        ):
            return True
        return None

    def create(self) -> None:
        """Check the form, ask for passwords, and create the certificate in the background."""
        if self.context.busy or not self.form.refresh():
            return
        if not self.context.has_ca():
            messagebox.showerror(tr("errors.ca_missing_title"), tr("errors.ca_missing"), parent=self.root)
            return
        common_name = self.common_name.get().strip()
        san_list = (
            []
            if self.is_user
            else [
                f"URI:{self.app_uri.get().strip()}",
                *validation.san_entries(self.host_names.get(), self.ip_addresses.get()),
            ]
        )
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
                self.root, tr("password.key_title"), tr("password.key_prompt", name=f"{certificate_name}_key.pem")
            )
            if key_password is None:
                return
        if self.create_pfx.get():
            pfx_password = key_password or dialogs.ask_new_password(
                self.root, tr("password.pfx_title"), tr("password.pfx_prompt", name=f"{certificate_name}.pfx")
            )
            if pfx_password is None:
                return
        creator = CREATORS[self.kind]
        arguments: dict[str, Any] = {
            **key_arguments(self.key_size.get()),
            "country_name": self.country.get().strip().upper(),
            "state_name": self.state.get().strip(),
            "locality_name": self.locality.get().strip(),
            "organization_name": self.organization.get().strip(),
            "common_name": common_name,
            "validity_days": int(self.validity.get().strip()),
            "export_format": self.format.get(),
            "cert_extension": self.extension.get(),
            "certificate_name": certificate_name,
            "overwrite": overwrite,
            "ca_password": ca_password,
            "key_password": key_password,
            "pfx_password": pfx_password,
            "create_pfx": self.create_pfx.get(),
        }
        if not self.is_user:
            arguments["san_list"] = san_list
        ca_folder = self.context.ca_folder
        self.context.run_task(
            lambda: creator(folder, ca_folder, **arguments),
            self._created,
            message=tr("status.creating", name=certificate_name, algorithm=self.key_size.get()),
        )

    def _created(self, result: dict[str, Any]) -> None:
        self.last_result = result
        if not result.get("success"):
            error = result.get("error") or tr("errors.unknown")
            self.context.report(tr("status.create_failed", error=error), "error")
            messagebox.showerror(tr(f"{self.kind}.error_title"), error, parent=self.root)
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
        names = ", ".join(Path(path).name for path in created)
        self.context.report(tr("status.created", names=names), "success", result["cert_path"])
        for warning in result.get("warnings", []):
            self.context.log(tr("status.self_check", warning=warning), "warning")
        if result.get("warnings"):
            messagebox.showwarning(tr("self_check.title"), "\n".join(result["warnings"]), parent=self.root)
        self.context.emit(LOG_CHANGED)

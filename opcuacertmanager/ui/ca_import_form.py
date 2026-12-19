"""The form that imports an existing CA when a project is created (docs/CA_IMPORT_SPEC.md)."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Any

from opcuacertmanager.core.ca_import import INTERMEDIATE, Inspection, inspect_ca, is_pfx, read_ca_source
from opcuacertmanager.ui import dialogs
from opcuacertmanager.ui.widgets import Form
from opcuacertmanager.utils.cert_export import PasswordRequiredError
from opcuacertmanager.utils.i18n import tr

IMPORT_HELP_ANCHOR = "importing-an-existing-ca"
CERT_TYPES = "*.pem *.crt *.cer *.der *.pfx *.p12"
KEY_TYPES = "*.pem *.key *.der"
CRL_TYPES = "*.pem *.crl"


def _existing_file(required: bool) -> Callable[[str], str | None]:
    def check(text: str) -> str | None:
        if not text.strip():
            return tr("validation.required") if required else None
        return None if Path(text.strip()).is_file() else tr("validation.file_missing")

    return check


class ImportCAForm:
    """
    Fields for :func:`opcuacertmanager.core.ca_import.import_ca`.

    Args:
        parent: Where the form goes.
        on_change: Called with True or False (form valid) after every change.
        on_help: Opens the manual at an anchor.
    """

    def __init__(
        self,
        parent: tk.Misc,
        on_change: Callable[[bool], None] | None = None,
        on_help: Callable[[str], None] | None = None,
    ) -> None:
        keys = (
            "help.import.file",
            "help.import.key",
            "help.import.password",
            "help.import.root",
            "help.import.crl",
            "help.import.root_crl",
            "help.ca.protect_key",
        )
        form = self.form = Form(
            parent, on_change=on_change, on_help=on_help, help_anchors=dict.fromkeys(keys, IMPORT_HELP_ANCHOR)
        )
        form.section(tr("section.import_ca"))
        form.hint(tr("import.hint"))
        self.parent = parent
        self.ca_file = self._file("ca_file", "field.import_file", CERT_TYPES, True, "help.import.file")
        self.key_file = self._file("key_file", "field.import_key", KEY_TYPES, False, "help.import.key")
        self.password = form.entry("password", tr("field.import_password"), "", None, "help.import.password")
        self.password.configure(show="•")
        form.section(tr("section.import_chain"), expanded=False)
        form.hint(tr("import.chain_hint"))
        self.root_file = self._file("root_file", "field.import_root", CERT_TYPES, False, "help.import.root")
        self.crl_file = self._file("crl_file", "field.import_crl", CRL_TYPES, False, "help.import.crl")
        self.root_crl_file = self._file(
            "root_crl_file", "field.import_root_crl", CRL_TYPES, False, "help.import.root_crl"
        )
        form.section(tr("section.import_project"), expanded=False)
        self.protect_key = form.checkbox(tr("field.protect_ca_key"), True, "help.ca.protect_key")
        # The key file is required unless the first file is a PFX, which carries the key.
        form.field("key_file").check = self._check_key

    def _file(self, name: str, label: str, types: str, required: bool, help_key: str) -> tk.Entry:
        holder: dict[str, tk.Entry] = {}

        def browse() -> None:
            chosen = filedialog.askopenfilename(
                title=tr(label), filetypes=[(tr(label), types), (tr("dialog.all_files"), "*.*")], parent=self.parent
            )
            if chosen:
                holder["entry"].delete(0, "end")
                holder["entry"].insert(0, chosen)

        entry = self.form.entry_with_button(
            name, tr(label), "", tr("buttons.browse"), browse, _existing_file(required), help_key
        )
        holder["entry"] = entry
        return entry

    def _check_key(self, text: str) -> str | None:
        if not text.strip() and is_pfx(self.ca_file.get().strip()):
            return None
        return _existing_file(True)(text)

    def arguments(self) -> dict[str, Any]:
        """Keyword arguments for :func:`import_ca` (without the CA folder and the project key password)."""

        def path(entry: tk.Entry) -> str | None:
            return entry.get().strip() or None

        return {
            "cert_path": self.ca_file.get().strip(),
            "key_path": None if is_pfx(self.ca_file.get().strip()) else path(self.key_file),
            "source_password": self.password.get() or None,
            "root_cert_path": path(self.root_file),
            "crl_path": path(self.crl_file),
            "root_crl_path": path(self.root_crl_file),
        }

    def inspect(self, parent: tk.Misc) -> Inspection | None:
        """Read and check the files; show what blocks the import. None when it cannot go on."""
        try:
            inspection = inspect_ca(read_ca_source(**self.arguments()))
        except PasswordRequiredError as error:
            messagebox.showerror(tr("import.error_title"), tr("import.password_needed", error=error), parent=parent)
            return None
        except (OSError, ValueError) as error:
            messagebox.showerror(tr("import.error_title"), str(error), parent=parent)
            return None
        if inspection.errors:
            text = "\n".join(f"• {error}" for error in inspection.errors)
            messagebox.showerror(tr("import.error_title"), tr("import.blocked", errors=text), parent=parent)
            return None
        return inspection

    def confirm(self, parent: tk.Misc, inspection: Inspection) -> bool:
        """Show what will be imported, with its warnings, and ask to go on."""
        lines = [
            tr("import.summary_kind_intermediate")
            if inspection.kind == INTERMEDIATE
            else tr("import.summary_kind_root"),
            tr("import.summary_subject", subject=inspection.subject),
            tr("import.summary_key", algorithm=inspection.key),
            tr(
                "import.summary_valid",
                start=f"{inspection.not_before:%Y-%m-%d}",
                end=f"{inspection.not_after:%Y-%m-%d}",
            ),
        ]
        if inspection.root_subject:
            lines.append(tr("import.summary_root", subject=inspection.root_subject))
        if self.crl_file.get().strip():
            lines.append(tr("import.summary_crl", count=inspection.revoked_count))
        if inspection.warnings:
            lines += ["", tr("import.summary_warnings"), *(f"• {warning}" for warning in inspection.warnings)]
        lines += ["", tr("import.summary_question")]
        text = "\n".join(lines)
        if inspection.warnings:
            return bool(messagebox.askyesno(tr("import.confirm_title"), text, icon="warning", parent=parent))
        return bool(messagebox.askyesno(tr("import.confirm_title"), text, parent=parent))

    def ask_key_password(self, parent: tk.Misc) -> tuple[bool, str | None]:
        """Ask for the project's password for the imported key (confirmation when left unprotected)."""
        if not self.protect_key.get():
            go_on = messagebox.askyesno(
                tr("ca.unprotected_title"), tr("ca.unprotected_confirm"), icon="warning", parent=parent
            )
            return bool(go_on), None
        password = dialogs.ask_new_password(parent, tr("password.ca_key_title"), tr("import.key_password_prompt"))
        return password is not None, password

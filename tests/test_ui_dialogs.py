"""Dialogs used the way a person uses them: fill in the fields, press OK, check the result.

``wait_window`` is replaced so that a modal dialog returns from its constructor
at once; the test then fills in its fields and calls the same method as the
OK button.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import pytest

tk = pytest.importorskip("tkinter")


@pytest.fixture
def no_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    """Modal dialogs return immediately instead of blocking until closed."""
    monkeypatch.setattr(tk.Misc, "wait_window", lambda self, window=None: None)
    monkeypatch.setattr(tk.Misc, "grab_set", lambda self: None)


def _warnings(shown: list[tuple[str, tuple]]) -> list[str]:
    return [args[0] for kind, args in shown if kind in ("showwarning", "showerror")]


# ---------------------------------------------------------------- passwords


def test_new_password_dialog_checks_length_and_repeat(root, dialogs, no_wait) -> None:
    from opcuacertmanager.ui.dialogs import PasswordDialog

    dialog = PasswordDialog(root, "Key password", "Protect the key", confirm=True)
    dialog.password.insert(0, "short")
    dialog.repeat.insert(0, "short")
    dialog._ok()
    assert dialog.result is None
    assert _warnings(dialogs) == ["Password Too Short"]

    dialog.password.delete(0, "end")
    dialog.password.insert(0, "a-long-password")
    dialog.repeat.delete(0, "end")
    dialog.repeat.insert(0, "another-password")
    dialog._ok()
    assert dialog.result is None
    assert len(_warnings(dialogs)) == 2

    dialog.repeat.delete(0, "end")
    dialog.repeat.insert(0, "a-long-password")
    dialog._ok()
    assert dialog.result == "a-long-password"
    assert not dialog.top.winfo_exists()


def test_existing_password_dialog_accepts_any_text(root, dialogs, no_wait) -> None:
    from opcuacertmanager.ui.dialogs import PasswordDialog

    dialog = PasswordDialog(root, "CA password", "Enter it")
    dialog.password.insert(0, "x")
    dialog._ok()
    assert dialog.result == "x"
    assert dialogs == []


# ------------------------------------------------------- renewal and package


def _renew_dialog(root, project: Path, ca_folder: Path) -> Any:
    from opcuacertmanager.core import inventory
    from opcuacertmanager.core.renewal import renewal_info
    from opcuacertmanager.core.server_cert import create_server_certificate
    from opcuacertmanager.ui.views.inventory_view import RenewDialog

    result = create_server_certificate(
        project / "certs" / "server", ca_folder, common_name="plc", san_list=["URI:urn:plc:app"], validity_days=90
    )
    record = inventory.CertificateRecord("plc", "server", result["cert_path"], "created", None, "CN=plc", "")
    return RenewDialog(root, record, renewal_info(result["cert_path"]))


def test_renew_dialog_rejects_a_bad_validity_and_returns_the_options(
    root, dialogs, no_wait, project: Path, ca_folder: Path
) -> None:
    dialog = _renew_dialog(root, project, ca_folder)
    assert dialog.validity.get() == "90"
    for bad in ("0", "-5", "ninety"):
        dialog.validity.set(bad)
        dialog._ok()
        assert dialog.result is None
    assert len(_warnings(dialogs)) == 3

    dialog.validity.set("365")
    dialog.revoke_old.set(True)
    dialog._ok()
    assert dialog.result == {
        "validity_days": 365,
        "new_key": True,
        "protect_key": False,
        "rebuild_pfx": False,
        "revoke_old": True,
    }


def test_renew_dialog_keeps_the_key_without_protecting_it(
    root, dialogs, no_wait, project: Path, ca_folder: Path
) -> None:
    dialog = _renew_dialog(root, project, ca_folder)
    dialog.new_key.set(False)
    dialog.protect_key.set(True)
    dialog._update()
    assert dialog.protect.instate(["disabled"])
    dialog._ok()
    assert dialog.result is not None
    assert dialog.result["new_key"] is False
    assert dialog.result["protect_key"] is False  # only a new key can be protected


def test_package_dialog_returns_the_chosen_product(root, dialogs, no_wait) -> None:
    from opcuacertmanager.core.presets import PRESETS
    from opcuacertmanager.ui.views.inventory_view import PackageDialog

    presets = list(PRESETS.values()) if isinstance(PRESETS, dict) else list(PRESETS)
    dialog = PackageDialog(root, "plc", presets)
    choice = list(dialog.presets)[-1]
    dialog.product.set(choice)
    dialog._ok()
    assert dialog.result is dialog.presets[choice]


# ------------------------------------------------------------------ settings


def test_settings_dialog_saves_and_reports_the_choice(root, dialogs) -> None:
    from opcuacertmanager.ui.settings_dialog import SettingsDialog
    from opcuacertmanager.utils.config import load_config
    from opcuacertmanager.utils.i18n import set_language

    changed: list[dict] = []
    dialog = SettingsDialog(root, changed.append)
    dialog.language_var.set("Español")
    dialog.export_format_var.set("DER")
    dialog._on_save()
    try:
        assert changed == [dialog.selected()]
        assert changed[0]["language"] == "es"
        assert load_config()["default_export_format"] == "DER"
        assert not dialog.dialog.winfo_exists()
    finally:
        set_language("en")


def test_settings_dialog_reports_a_failed_save(root, dialogs, monkeypatch: pytest.MonkeyPatch) -> None:
    from opcuacertmanager.ui import settings_dialog

    def fail(config: dict) -> None:
        raise PermissionError("read-only folder")

    monkeypatch.setattr(settings_dialog, "save_config", fail)
    changed: list[dict] = []
    dialog = settings_dialog.SettingsDialog(root, changed.append)
    dialog._on_save()
    assert changed == []
    assert _warnings(dialogs)
    assert dialog.dialog.winfo_exists()
    dialog.dialog.destroy()


# -------------------------------------------------------------- start screen


def test_create_project_dialog_validates_before_accepting(root, dialogs, no_wait, tmp_path: Path) -> None:
    from opcuacertmanager.ui.start_screen import CreateProjectDialog

    dialog = CreateProjectDialog(root)
    assert str(dialog.create_button.cget("state")) == "disabled"
    dialog.name_entry.insert(0, "bad:name")
    dialog.parent_folder_entry.insert(0, str(tmp_path))
    dialog._create()
    assert dialog.result is None
    dialog.name_entry.delete(0, "end")
    dialog.name_entry.insert(0, "Plant A")
    dialog._create()
    assert dialog.result == {"name": "Plant A", "parent_folder": str(tmp_path.resolve())}


def test_create_ca_dialog_creates_the_ca_in_the_background(root, dialogs, no_wait, project: Path) -> None:
    from opcuacertmanager.ui.start_screen import CreateCADialog

    dialog = CreateCADialog(root, project)
    dialog.ca_form.protect_key.set(False)
    dialog._create_ca()
    deadline = time.monotonic() + 30
    while dialog.working and time.monotonic() < deadline:
        root.update()
        time.sleep(0.02)
    assert dialog.ca_created, dialogs
    assert (project / "certs" / "ca" / "ca_cert.pem").is_file()


def test_start_screen_creates_and_opens_a_project(
    root, dialogs, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from opcuacertmanager.ui import start_screen

    class ProjectDialog:
        def __init__(self, parent: Any) -> None:
            self.result = {"name": "Plant B", "parent_folder": str(tmp_path)}

    class CADialog:
        def __init__(self, parent: Any, project_path: Path) -> None:
            self.ca_created = True

    monkeypatch.setattr(start_screen, "CreateProjectDialog", ProjectDialog)
    monkeypatch.setattr(start_screen, "CreateCADialog", CADialog)
    opened: list[str] = []
    window = tk.Toplevel(root)
    screen = start_screen.StartScreen(window, opened.append)
    screen._create_new_project()
    root.update()
    assert opened == [str(tmp_path / "Plant B")]

    # The same name again: the folder exists, so the user is told and nothing opens.
    screen = start_screen.StartScreen(tk.Toplevel(root), opened.append)
    screen._create_new_project()
    assert any("exists" in title.lower() for title in _warnings(dialogs)), dialogs
    assert len(opened) == 1


def test_start_screen_refuses_a_folder_that_is_not_a_project(
    root, dialogs, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, project: Path
) -> None:
    from tkinter import filedialog

    from opcuacertmanager.ui import start_screen

    opened: list[str] = []
    screen = start_screen.StartScreen(tk.Toplevel(root), opened.append)
    monkeypatch.setattr(filedialog, "askdirectory", lambda **kwargs: str(tmp_path / "empty"))
    (tmp_path / "empty").mkdir()
    screen._open_existing_project()
    assert _warnings(dialogs)
    assert opened == []

    monkeypatch.setattr(filedialog, "askdirectory", lambda **kwargs: str(project))
    screen._open_existing_project()
    root.update()
    assert opened == [str(project)]


def test_form_sections_open_and_close_with_the_keyboard(root) -> None:
    from tkinter import ttk

    from opcuacertmanager.ui.widgets import Section

    root.deiconify()
    section = Section(root, "Subject", summary=lambda: "C=ES")
    section.frame.pack()
    ttk.Entry(root).pack()
    root.update()
    assert section.toggle_button.cget("text") == "\u2212  Subject"
    assert section.toggle_button.instate(["!disabled"])
    assert str(section.toggle_button.cget("takefocus")) in ("1", "True", "true")

    section.toggle_button.focus_force()
    root.update()
    section.toggle_button.event_generate("<KeyPress-space>")
    section.toggle_button.event_generate("<KeyRelease-space>")
    root.update()
    assert not section.expanded
    assert section.toggle_button.cget("text") == "+  Subject"
    assert section.summary_label.cget("text") == "C=ES"

    section.toggle_button.event_generate("<Return>")
    root.update()
    assert section.expanded


def _wait_until_done(root, dialog) -> None:
    deadline = time.monotonic() + 30
    while dialog.working and time.monotonic() < deadline:
        root.update()
        time.sleep(0.02)


def test_create_ca_dialog_imports_an_existing_ca(
    root, dialogs, no_wait, monkeypatch: pytest.MonkeyPatch, project: Path, tmp_path: Path
) -> None:
    from opcuacertmanager.core.ca import create_ca, load_ca
    from opcuacertmanager.core.project_manager import get_certificate_log, load_project_config
    from opcuacertmanager.ui import dialogs as dialog_module
    from opcuacertmanager.ui.start_screen import IMPORT, CreateCADialog

    source = tmp_path / "existing"
    assert create_ca(source, common_name="Site CA", country_name="FR", key_password="source-password")["success"]
    monkeypatch.setattr(dialog_module, "ask_new_password", lambda *args: "project-password")

    dialog = CreateCADialog(root, project)
    dialog.mode.set(IMPORT)
    dialog._switch_mode()
    assert dialog.create_button.cget("text") == "Import CA"
    assert str(dialog.create_button.cget("state")) == "disabled"  # no file chosen yet
    form = dialog.import_form
    form.ca_file.insert(0, str(source / "ca_cert.pem"))
    form.key_file.insert(0, str(source / "ca_key.pem"))
    form.password.insert(0, "source-password")
    root.update()
    assert str(dialog.create_button.cget("state")) == "normal"

    dialog._create_ca()
    _wait_until_done(root, dialog)
    assert dialog.ca_created, dialogs
    confirm = next(args for kind, args in dialogs if kind == "askyesno")
    assert "Root CA (self-signed)" in confirm[1] and "CN=Site CA" in confirm[1]
    load_ca(project / "certs" / "ca", "project-password")
    config = load_project_config(project)
    assert (config["ca_origin"], config["country"], config["common_name_ca"]) == ("imported", "FR", "Site CA")
    assert get_certificate_log(project)[-1]["status"] == "imported"


def test_import_form_accepts_a_pfx_without_key_and_reports_blocking_rules(
    root, dialogs, no_wait, project: Path, tmp_path: Path, ca_folder: Path
) -> None:
    from cryptography.hazmat.primitives.serialization import BestAvailableEncryption, pkcs12

    from opcuacertmanager.core.ca import load_ca
    from opcuacertmanager.core.server_cert import create_server_certificate
    from opcuacertmanager.ui.start_screen import IMPORT, CreateCADialog

    other = tmp_path / "other-project"
    other.mkdir()
    dialog = CreateCADialog(root, other)
    dialog.mode.set(IMPORT)
    dialog._switch_mode()
    key, cert = load_ca(ca_folder)
    pfx = tmp_path / "ca.pfx"
    pfx.write_bytes(pkcs12.serialize_key_and_certificates(b"ca", key, cert, None, BestAvailableEncryption(b"pfx-pass")))
    dialog.import_form.ca_file.insert(0, str(pfx))
    root.update()
    assert dialog.import_form.form.refresh()  # the key field is not needed with a PFX
    assert dialog.import_form.arguments()["key_path"] is None

    # Without the password the user is told to type it; nothing is imported.
    dialog._create_ca()
    assert "Password of the files" in _warnings(dialogs)[-1] or dialogs[-1][0] == "showerror"
    assert not dialog.ca_created

    # A server certificate is not a CA: the blocking rule is shown.
    server = create_server_certificate(tmp_path / "srv", ca_folder, common_name="srv", san_list=["URI:urn:srv:app"])
    dialog.import_form.ca_file.delete(0, "end")
    dialog.import_form.ca_file.insert(0, server["cert_path"])
    dialog.import_form.key_file.insert(0, server["key_path"])
    dialog._create_ca()
    assert any("not a CA" in args[1] for kind, args in dialogs if kind == "showerror"), dialogs
    assert not (other / "certs").exists()

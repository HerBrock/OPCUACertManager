"""Smoke tests that build the Tkinter windows (skipped when no display is available)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

tk = pytest.importorskip("tkinter")


def _set(entry, value: str) -> None:
    entry.delete(0, "end")
    entry.insert(0, value)


def test_main_window_without_ca_disables_screens(root, dialogs, project: Path) -> None:
    from opcuacertmanager.ui.main_window import CertApp

    app = CertApp(root, project)
    root.update()
    assert not dialogs  # no pop-up: the status bar and the CA screen explain it
    assert app.navigator.current().key == "ca"
    assert not app.navigator.is_enabled("server")
    assert app.navigator.is_enabled("log")
    assert app.header.ca_label.cget("text") == "No CA"
    app.navigator.select("server")  # ignored while disabled
    assert app.navigator.current().key == "ca"


def test_create_ca_from_main_window_in_background(root, dialogs, project: Path) -> None:
    from opcuacertmanager.ui.main_window import CertApp

    app = CertApp(root, project)
    ca = app.views["ca"]
    ca.ca_form.protect_key.set(False)
    _set(ca.ca_form.common_name, "Plant CA")
    ca.create_ca()
    assert app.context.busy
    app.context.wait_for_tasks()
    assert app.context.has_ca(), dialogs
    assert app.navigator.is_enabled("server")
    assert "Plant CA" in app.header.ca_label.cget("text")


def test_main_window_creates_server_and_confirms_overwrite(root, dialogs, project: Path, ca_folder: Path) -> None:
    from opcuacertmanager.ui.main_window import CertApp

    app = CertApp(root, project)
    assert app.navigator.current().key == "overview"
    server = app.views["server"]
    _set(server.common_name, "test.local")
    server._follow_cn()
    assert server.app_uri.get() == "urn:test.local:opcua"
    assert server.host_names.get() == "test.local"
    _set(server.ip_addresses, "10.0.0.5")
    server.create()
    app.context.wait_for_tasks()
    assert server.last_result and server.last_result["success"], dialogs
    assert app.status.message.cget("text").startswith("Created test.local.pem")
    assert app.status.path.endswith("test.local.pem")
    assert not any(kind == "askyesno" for kind, _ in dialogs)
    assert app.navigator.items["server"].badge == "1"

    server.create()
    app.context.wait_for_tasks()
    assert any(kind == "askyesno" for kind, _ in dialogs)


def test_invalid_form_blocks_create(root, dialogs, project: Path, ca_folder: Path) -> None:
    from opcuacertmanager.ui.main_window import CertApp

    app = CertApp(root, project)
    client = app.views["client"]
    _set(client.ip_addresses, "10.0.0.300")
    root.update()
    assert str(client.create_button.cget("state")) == "disabled"
    assert client.form.field("ip_addresses").message
    assert "1" in client.form_hint.cget("text")
    _set(client.validity, "0")
    assert len(client.form.errors) == 2
    assert client.form.field("validity").section.expanded  # opened to show the error
    client.create()
    assert not app.context.busy
    _set(client.ip_addresses, "10.0.0.30")
    _set(client.validity, "30")
    assert str(client.create_button.cget("state")) == "normal"


def test_revoke_from_log_screen(root, dialogs, project: Path, ca_folder: Path) -> None:
    from opcuacertmanager.core.ca import load_crl
    from opcuacertmanager.ui.main_window import CertApp

    app = CertApp(root, project)
    app.views["client"].create()
    app.context.wait_for_tasks()
    log = app.views["log"]
    rows = log.tree.get_children()
    log.tree.selection_set(rows[-1])
    log.revoke_selected()
    assert len(list(load_crl(ca_folder))) == 1
    statuses = [log.tree.item(row, "values")[3] for row in log.tree.get_children()]
    assert statuses[-1] == "revoked"


def test_encrypted_ca_prompts_for_password(root, dialogs, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from opcuacertmanager.core.ca import create_ca
    from opcuacertmanager.core.project_manager import create_project_structure
    from opcuacertmanager.ui import dialogs as ui_dialogs
    from opcuacertmanager.ui import main_window

    project = create_project_structure(tmp_path / "secure", "Secure")
    create_ca(project / "certs" / "ca", key_password="ca-secret-1")
    asked: list[str] = []
    monkeypatch.setattr(ui_dialogs, "ask_password", lambda *args: asked.append("ca") or "ca-secret-1")

    app = main_window.CertApp(root, project)
    server = app.views["server"]
    server.create()
    app.context.wait_for_tasks()
    _set(server.common_name, "second")
    server._follow_cn()
    server.create()
    app.context.wait_for_tasks()

    assert asked == ["ca"]  # asked once, then cached
    assert server.last_result and server.last_result["success"]


def test_batch_runs_in_background_and_marks_rows(root, dialogs, project: Path, ca_folder: Path) -> None:
    import time

    from opcuacertmanager.ui.main_window import CertApp
    from opcuacertmanager.utils.help_docs import docs_dir

    app = CertApp(root, project)
    batch = app.views["batch"]
    _set(batch.csv_entry, str(docs_dir() / "batch_certificates_example.csv"))
    batch.import_csv()
    assert len(batch.tree.get_children()) == 4
    batch.start()
    deadline = time.monotonic() + 120
    while batch.worker is not None and time.monotonic() < deadline:
        root.update()
        time.sleep(0.02)
    statuses = [batch.tree.item(row, "values")[-1] for row in batch.tree.get_children()]
    assert statuses == ["Created"] * 4, dialogs
    assert app.navigator.items["client"].badge == "2"


def test_language_change_rebuilds_the_window_in_spanish(root, dialogs, project: Path, ca_folder: Path) -> None:
    from opcuacertmanager.ui.main_window import CertApp
    from opcuacertmanager.utils.config import load_config, save_config

    app = CertApp(root, project)
    app.navigator.select("client")
    config = load_config()
    config["language"] = "es"
    save_config(config)
    app._on_settings_changed({"language": "es"})
    rebuilt = CertApp.last
    assert rebuilt is not None and rebuilt is not app
    assert rebuilt.navigator.current().key == "client"  # same screen as before
    titles = [item.label.cget("text") for item in rebuilt.navigator.items.values()]
    assert "Resumen" in titles and "Clientes" in titles
    assert rebuilt.navigator.preferences is not None
    assert rebuilt.navigator.preferences.label.cget("text") == "Preferencias"


def test_theme_switch_recolours_registered_widgets(root, project: Path, ca_folder: Path) -> None:
    from opcuacertmanager.ui import theme
    from opcuacertmanager.ui.main_window import CertApp

    app = CertApp(root, project)
    app.global_config["theme"] = "dark"
    app.apply_theme()
    assert app.header.frame.cget("background").upper() == theme.DARK.sidebar
    app.global_config["theme"] = "light"
    app.apply_theme()
    assert app.header.frame.cget("background").upper() == theme.LIGHT.sidebar


def test_start_screen_builds(root, dialogs) -> None:
    from opcuacertmanager.ui.start_screen import StartScreen

    StartScreen(root, lambda path: None)
    root.update()


def test_settings_dialog_lists_languages_by_name(root) -> None:
    from opcuacertmanager.ui.settings_dialog import SettingsDialog

    dialog = SettingsDialog(root)
    assert set(dialog.language_names.values()) >= {"English", "Español"}
    assert dialog.selected()["language"] == "en"
    dialog.dialog.destroy()


def test_app_icon_is_set_once(root) -> None:
    from opcuacertmanager.ui import theme

    assert theme.set_app_icon(root)
    images = theme._icon_images[root]
    assert theme.set_app_icon(root)
    assert theme._icon_images[root] is images


def test_file_and_help_menus_replace_the_menu_bar(root, project: Path) -> None:
    from tkinter import ttk

    from opcuacertmanager.ui import theme
    from opcuacertmanager.ui.main_window import CertApp

    app = CertApp(root, project)
    root.update()
    assert not root.cget("menu")  # Windows draws a classic menu bar light, whatever the theme
    buttons = [w for w in app.header.frame.winfo_children() if isinstance(w, ttk.Menubutton)]
    assert [b.cget("text") for b in buttons] == ["Help"]
    assert app.file_item.label.cget("text") == "File"
    assert app.navigator.preferences is not None
    # Both sit at the bottom; the one packed first (Preferences) is the lowest.
    slaves = app.navigator.frame.pack_slaves()
    assert app.file_item.frame.pack_info()["side"] == "bottom"
    assert slaves.index(app.file_item.frame) > slaves.index(app.navigator.preferences.frame)
    labels = [app.menus.help.entrycget(i, "label") for i in (0, 1)]
    assert labels == ["Help for This Screen", "User Manual"]
    assert str(app.menus.files.cget("background")) == theme.color("surface")
    # Only Windows lets the application recolour the title bar.
    assert theme.style_title_bar(root) == (sys.platform == "win32")


def test_user_screen_creates_a_user_certificate(root, dialogs, project: Path, ca_folder: Path) -> None:
    from opcuacertmanager.ui.main_window import CertApp

    app = CertApp(root, project)
    user = app.views["user"]
    assert not hasattr(user, "app_uri")  # no ApplicationUri, host names, or IP addresses
    assert user.help_anchor == "issuing-a-user-certificate"
    _set(user.common_name, "operator1")
    root.update()
    assert str(user.create_button.cget("state")) == "normal"
    user.create()
    app.context.wait_for_tasks()
    root.update()
    assert user.last_result and user.last_result["success"], user.last_result
    assert (project / "certs" / "user" / "operator1.pem").is_file()
    assert app.navigator.items["user"].badge == "1"


def test_sign_requests_screen(root, dialogs, project: Path, ca_folder: Path, tmp_path: Path) -> None:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID

    from opcuacertmanager.ui.main_window import CertApp

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    csr = (
        x509.CertificateSigningRequestBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "plc-7")]))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName("plc-7.local")]), critical=False)
        .sign(key, hashes.SHA256())
    )
    csr_path = tmp_path / "plc-7.csr"
    csr_path.write_bytes(csr.public_bytes(serialization.Encoding.PEM))

    app = CertApp(root, project)
    view = app.views["csr"]
    _set(view.csr_entry, str(csr_path))
    root.update()
    assert "plc-7.local" in view.details.cget("text")
    assert view.form.field("csr").message  # no ApplicationUri: a server needs one
    assert str(view.sign_button.cget("state")) == "disabled"
    view.type_var.set("user")  # a user certificate does not
    root.update()
    assert not view.form.errors
    assert view.folder.get().endswith("user")
    view.sign()
    app.context.wait_for_tasks()
    root.update()
    assert view.last_result and view.last_result["success"], view.last_result
    assert (project / "certs" / "user" / "plc-7.pem").is_file()
    assert app.navigator.items["user"].badge == "1"


def test_create_two_level_ca_from_ca_screen(
    root, dialogs, monkeypatch: pytest.MonkeyPatch, project: Path, tmp_path: Path
) -> None:
    from tkinter import filedialog, ttk

    from opcuacertmanager.core.project_manager import get_certificate_log
    from opcuacertmanager.ui import dialogs as dialog_module
    from opcuacertmanager.ui.main_window import CertApp

    usb = tmp_path / "usb"
    usb.mkdir()
    folders = iter([str(project / "certs"), str(usb)])  # first inside the project: refused
    monkeypatch.setattr(filedialog, "askdirectory", lambda **kwargs: next(folders))
    passwords = iter(["root-password", "root-password", "issuing-password"])
    monkeypatch.setattr(dialog_module, "ask_new_password", lambda *args: next(passwords))

    app = CertApp(root, project)
    ca = app.views["ca"]
    ca.ca_form.two_level.set(True)
    _set(ca.ca_form.common_name, "Plant CA")
    ca.create_ca()
    app.context.wait_for_tasks()
    root.update()
    assert (project / "certs" / "ca" / "root" / "root_ca_cert.pem").is_file()
    assert not list(project.rglob("*root*key*"))
    assert (usb / "Plant_CA_root_ca_key.pem").is_file()
    titles = [args[0] for kind, args in dialogs if kind == "showwarning"]
    assert titles == ["Root CA Key Goes Outside the Project", "Use Another Password"], dialogs

    def labels(widget):
        for child in widget.winfo_children():
            if isinstance(child, ttk.Label):
                yield str(child.cget("text"))
            yield from labels(child)

    texts = list(labels(ca.body))
    assert any("CN=Plant CA Root" in text for text in texts), texts
    assert any(text == "ca_chain.pem" for text in texts)
    assert any(text.startswith("not in the project") for text in texts)
    names = [entry["certificate_name"] for entry in get_certificate_log(project)]
    assert names[-2:] == ["root_ca_cert", "ca_cert"]

    # Re-sign the root CRL with the key from the USB stick.
    from opcuacertmanager.core.ca import load_crl

    monkeypatch.setattr(filedialog, "askopenfilename", lambda **kwargs: str(usb / "Plant_CA_root_ca_key.pem"))
    monkeypatch.setattr(dialog_module, "ask_password", lambda *args: "root-password")
    ca.resign_root_crl()
    root_crl = load_crl(project / "certs" / "ca" / "root", "root_ca")
    assert root_crl is not None
    assert app.status.message.cget("text").startswith("Root CRL re-signed")


def test_unprotected_ca_key_needs_confirmation(root, dialogs, monkeypatch: pytest.MonkeyPatch, project: Path) -> None:
    from tkinter import messagebox

    from opcuacertmanager.ui.main_window import CertApp

    monkeypatch.setattr(messagebox, "askyesno", lambda *args, **kwargs: False)
    app = CertApp(root, project)
    ca = app.views["ca"]
    ca.ca_form.protect_key.set(False)
    ca.create_ca()
    app.context.wait_for_tasks()
    assert not (project / "certs" / "ca" / "ca_key.pem").exists()


def test_root_key_of_a_1_0_0_project_is_moved_out_from_the_ca_screen(
    root, dialogs, monkeypatch: pytest.MonkeyPatch, project: Path, tmp_path: Path
) -> None:
    from tkinter import filedialog

    from opcuacertmanager.core.ca import create_ca, root_key_in_project
    from opcuacertmanager.ui import dialogs as dialog_module
    from opcuacertmanager.ui.main_window import CertApp
    from opcuacertmanager.utils.cert_export import load_private_key, write_private_key

    usb = tmp_path / "usb"
    usb.mkdir()
    ca_folder = project / "certs" / "ca"
    result = create_ca(ca_folder, two_level=True, root_key_folder=usb, root_key_password="root-password")
    assert result["success"], result["error"]
    # Make it look like 1.0.0: root key in the project, unencrypted like its unprotected CA key.
    key = load_private_key(result["root_key_path"], "root-password")
    write_private_key(key, ca_folder / "root" / "root_ca_key.pem")
    Path(result["root_key_path"]).unlink()

    app = CertApp(root, project)
    ca = app.views["ca"]
    assert root_key_in_project(ca_folder)
    monkeypatch.setattr(filedialog, "askdirectory", lambda **kwargs: str(usb))
    monkeypatch.setattr(dialog_module, "ask_new_password", lambda *args: "new-root-password")
    ca.move_root_key()
    assert not root_key_in_project(ca_folder)
    assert load_private_key(next(usb.iterdir()), "new-root-password")
    assert app.status.message.cget("text").startswith("Root CA key moved out")


def test_certificates_screen_warns_and_renews(
    root, dialogs, monkeypatch: pytest.MonkeyPatch, project: Path, ca_folder: Path
) -> None:
    from opcuacertmanager.core.inventory import certificates
    from opcuacertmanager.core.project_manager import log_certificate
    from opcuacertmanager.core.server_cert import create_server_certificate
    from opcuacertmanager.ui.main_window import CertApp
    from opcuacertmanager.ui.views import inventory_view

    result = create_server_certificate(
        project / "certs" / "server", ca_folder, common_name="plc-9", san_list=["URI:urn:plc-9:app"], validity_days=20
    )
    assert result["success"], result["error"]
    log_certificate(
        project, "server_cert", "server", result["cert_path"], result["expires_at"], result["subject"], "", "created"
    )
    app = CertApp(root, project)
    assert "1 certificate(s) expire" in app.status.message.cget("text")
    assert app.navigator.items["inventory"].badge == "1 !"

    view = app.views["inventory"]
    rows = view.tree.get_children()
    assert len(rows) == 1
    assert view.tree.item(rows[0], "tags") == ("expiring",)

    class Options:
        def __init__(self, *args) -> None:
            self.result = {
                "validity_days": 365,
                "new_key": True,
                "protect_key": False,
                "rebuild_pfx": False,
                "revoke_old": True,
            }

    monkeypatch.setattr(inventory_view, "RenewDialog", Options)
    view.tree.selection_set(rows[0])
    view.renew_selected()
    app.context.wait_for_tasks()
    assert app.status.message.cget("text").startswith("Renewed server_cert"), dialogs
    records = certificates(project)
    assert [r.status for r in records] == ["created"]
    assert records[0].days_left() >= 364
    assert app.navigator.items["inventory"].badge == ""
    assert view.tree.item(view.tree.get_children()[0], "tags") == ("valid",)
    assert (project / "certs" / "server" / "archive").is_dir()


def test_renew_dialog_builds(root, project: Path, ca_folder: Path) -> None:
    from opcuacertmanager.core.inventory import CertificateRecord
    from opcuacertmanager.core.renewal import renewal_info
    from opcuacertmanager.core.user_cert import create_user_certificate
    from opcuacertmanager.ui.views.inventory_view import RenewDialog

    result = create_user_certificate(project / "certs" / "user", ca_folder)
    record = CertificateRecord("user_cert", "user", result["cert_path"], "created", None, "", "")
    root.after(50, lambda: [w.destroy() for w in root.winfo_children() if isinstance(w, tk.Toplevel)])
    assert RenewDialog(root, record, renewal_info(result["cert_path"])).result is None


def test_product_preset_fills_the_form_and_package_is_saved(
    root, dialogs, monkeypatch: pytest.MonkeyPatch, project: Path, ca_folder: Path, tmp_path: Path
) -> None:
    import zipfile

    from opcuacertmanager.core.presets import PRESETS
    from opcuacertmanager.ui.main_window import CertApp
    from opcuacertmanager.ui.views import inventory_view

    app = CertApp(root, project)
    server = app.views["server"]
    _set(server.common_name, "flexy")
    server._follow_cn()
    server.product.set("Ewon Flexy, OPC UA server")
    assert server.app_uri.get() == "urn:localhost:ewon:ewontags"
    assert (server.format.get(), server.extension.get()) == ("DER", ".der")
    _set(server.common_name, "flexy-2")
    server._follow_cn()
    assert server.app_uri.get() == "urn:localhost:ewon:ewontags"  # a fixed URI does not follow the CN
    server.product.set("Generic (no preset)")
    assert server.app_uri.get() == "urn:flexy-2:opcua"
    server.product.set("Ewon Flexy, OPC UA server")
    server.create()
    app.context.wait_for_tasks()
    assert server.last_result and server.last_result["success"], dialogs

    view = app.views["inventory"]
    view.refresh()
    view.tree.selection_set(view.tree.get_children()[0])
    monkeypatch.setattr(
        inventory_view, "PackageDialog", lambda *args: type("D", (), {"result": PRESETS["ewon_server"]})()
    )
    target = tmp_path / "flexy.zip"
    monkeypatch.setattr(inventory_view.filedialog, "asksaveasfilename", lambda **kwargs: str(target))
    view.export_package()
    with zipfile.ZipFile(target) as archive:
        assert "own/flexy-2.der" in archive.namelist()
        assert "urn:localhost:ewon:ewontags" in archive.read("README.txt").decode("utf-8-sig")
    assert app.status.message.cget("text").startswith("Deployment package saved")


def test_package_dialog_builds(root) -> None:
    from opcuacertmanager.core.presets import presets_for
    from opcuacertmanager.ui.views.inventory_view import PackageDialog

    root.after(50, lambda: [w.destroy() for w in root.winfo_children() if isinstance(w, tk.Toplevel)])
    assert PackageDialog(root, "flexy", presets_for("server")).result is None


def test_revoke_survives_a_locked_log_and_is_repaired_on_reopen(
    root, dialogs, monkeypatch: pytest.MonkeyPatch, project: Path, ca_folder: Path
) -> None:
    from opcuacertmanager.core.ca import load_crl
    from opcuacertmanager.core.inventory import certificates
    from opcuacertmanager.ui import context as context_module
    from opcuacertmanager.ui.main_window import CertApp

    app = CertApp(root, project)
    app.views["client"].create()
    app.context.wait_for_tasks()
    log = app.views["log"]
    log.tree.selection_set(log.tree.get_children()[-1])

    def locked(*args, **kwargs) -> None:
        raise PermissionError("certificate_log.csv is open in Excel")

    monkeypatch.setattr(context_module, "log_certificate", locked)
    dialogs.clear()
    assert log.revoke_selected() is not False
    assert len(list(load_crl(ca_folder))) == 1  # the revocation itself happened
    warnings = [args for kind, args in dialogs if kind == "showwarning"]
    assert warnings and "could not be updated" in warnings[0][1], dialogs
    assert [r.status for r in certificates(project)] == ["created"]

    monkeypatch.undo()
    CertApp(root, project)  # reopening the project repairs the log
    assert [r.status for r in certificates(project)] == ["revoked"]


def test_renewal_survives_a_locked_log_and_the_new_certificate_reappears(
    root, dialogs, monkeypatch: pytest.MonkeyPatch, project: Path, ca_folder: Path
) -> None:
    from opcuacertmanager.core.inventory import certificates
    from opcuacertmanager.core.project_manager import get_certificate_log, log_certificate
    from opcuacertmanager.core.server_cert import create_server_certificate
    from opcuacertmanager.ui import context as context_module
    from opcuacertmanager.ui.main_window import CertApp
    from opcuacertmanager.ui.views import inventory_view

    result = create_server_certificate(
        project / "certs" / "server", ca_folder, common_name="plc-9", san_list=["URI:urn:plc-9:app"], validity_days=20
    )
    log_certificate(
        project, "server_cert", "server", result["cert_path"], result["expires_at"], result["subject"], "", "created"
    )
    app = CertApp(root, project)

    class Options:
        def __init__(self, *args) -> None:
            self.result = {
                "validity_days": 365,
                "new_key": True,
                "protect_key": False,
                "rebuild_pfx": False,
                "revoke_old": True,
            }

    def locked(*args, **kwargs) -> None:
        raise PermissionError("locked")

    monkeypatch.setattr(inventory_view, "RenewDialog", Options)
    monkeypatch.setattr(context_module, "log_certificate", locked)
    view = app.views["inventory"]
    view.tree.selection_set(view.tree.get_children()[0])
    view.renew_selected()
    app.context.wait_for_tasks()
    assert any(kind == "showwarning" for kind, _ in dialogs), dialogs
    rows_before = len(get_certificate_log(project))

    monkeypatch.undo()
    CertApp(root, project)
    records = certificates(project)
    assert [r.status for r in records] == ["created"]
    assert records[0].days_left() >= 364  # the renewed certificate, not the old one
    assert len(get_certificate_log(project)) == rows_before + 1

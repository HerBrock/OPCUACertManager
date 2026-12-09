"""Smoke tests that build the Tkinter windows (skipped when no display is available)."""

from __future__ import annotations

from pathlib import Path

import pytest

tk = pytest.importorskip("tkinter")


@pytest.fixture
def root():
    try:
        window = tk.Tk()
    except tk.TclError as error:
        pytest.skip(f"No display available: {error}")
    window.withdraw()
    yield window
    try:
        window.destroy()
    except tk.TclError:
        pass


@pytest.fixture
def dialogs(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, tuple]]:
    """Record message boxes instead of blocking on them."""
    from tkinter import messagebox

    shown: list[tuple[str, tuple]] = []
    for name in ("showinfo", "showwarning", "showerror"):
        monkeypatch.setattr(messagebox, name, lambda *args, _name=name, **kwargs: shown.append((_name, args)))
    monkeypatch.setattr(messagebox, "askyesno", lambda *args, **kwargs: shown.append(("askyesno", args)) or True)
    return shown


def test_main_window_without_ca_disables_tabs(root, dialogs, project: Path) -> None:
    from src.ui.main_window import CertApp

    app = CertApp(root, project)
    root.update()
    assert dialogs[0][0] == "showwarning"
    assert app.tabs.tab(1, "state") == "disabled"


def test_main_window_creates_server_and_confirms_overwrite(root, dialogs, project: Path, ca_folder: Path) -> None:
    from src.ui.main_window import CertApp

    app = CertApp(root, project)
    app.server_san.insert("1.0", "DNS:test.local\nIP:10.0.0.5")
    app._create_server_certificate()
    assert app.server_result.cget("text").startswith("Created:"), dialogs
    assert not any(kind == "askyesno" for kind, _ in dialogs)

    app._create_server_certificate()
    assert any(kind == "askyesno" for kind, _ in dialogs)


def test_revoke_from_log_tab(root, dialogs, project: Path, ca_folder: Path) -> None:
    from src.core.ca import load_crl
    from src.ui.main_window import CertApp

    app = CertApp(root, project)
    app._create_client_certificate()
    rows = app.log_tree.get_children()
    app.log_tree.selection_set(rows[-1])
    app._revoke_selected()
    assert len(list(load_crl(ca_folder))) == 1
    statuses = [app.log_tree.item(row, "values")[3] for row in app.log_tree.get_children()]
    assert statuses[-1] == "revoked"


def test_encrypted_ca_prompts_for_password(root, dialogs, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from src.core.ca import create_ca
    from src.core.project_manager import create_project_structure
    from src.ui import main_window

    project = create_project_structure(tmp_path / "secure", "Secure")
    create_ca(project / "certs" / "ca", key_password="ca-secret-1")
    asked: list[str] = []
    monkeypatch.setattr(main_window, "ask_password", lambda *args: asked.append("ca") or "ca-secret-1")

    app = main_window.CertApp(root, project)
    app._create_server_certificate()
    app.cert_forms["server"]["common_name"].delete(0, "end")
    app.cert_forms["server"]["common_name"].insert(0, "second")
    app._create_server_certificate()

    assert asked == ["ca"]  # asked once, then cached
    assert app.server_result.cget("text").startswith("Created:")


def test_start_screen_builds(root, dialogs) -> None:
    from src.ui.start_screen import StartScreen

    StartScreen(root, lambda path: None)
    root.update()

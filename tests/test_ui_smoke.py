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
    app.server_san.insert("1.0", "URI:urn:test\nDNS:test.local")
    app._create_server_certificate()
    assert app.server_result.cget("text").startswith("Created:")
    assert not any(kind == "askyesno" for kind, _ in dialogs)

    app._create_server_certificate()
    assert any(kind == "askyesno" for kind, _ in dialogs)


def test_start_screen_builds(root, dialogs) -> None:
    from src.ui.start_screen import StartScreen

    StartScreen(root, lambda path: None)
    root.update()

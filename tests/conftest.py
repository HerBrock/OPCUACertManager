"""Shared pytest fixtures for OPC UA Certificate Manager tests."""

from __future__ import annotations

import contextlib
from pathlib import Path

import pytest
from cryptography import x509

from opcuacertmanager.core.ca import create_ca
from opcuacertmanager.core.project_manager import create_project_structure

CSV_HEADER = "cert_name;Country;State/Province;Locality;Organization;CN;SAN;Validity days;key size"


@pytest.fixture(autouse=True)
def isolated_app_files(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Keep config.json and recent_projects.json out of the repository during tests."""
    app_dir = tmp_path_factory.mktemp("app_root")
    monkeypatch.setattr(
        "opcuacertmanager.core.project_manager.get_recent_projects_path",
        lambda: app_dir / "recent_projects.json",
    )
    monkeypatch.setattr("opcuacertmanager.utils.config.get_config_path", lambda: app_dir / "config.json")
    from opcuacertmanager.utils.i18n import set_language

    set_language("en")  # the translator is shared by the whole process
    return app_dir


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """A freshly created, valid project without a CA."""
    return create_project_structure(tmp_path / "project", "Test Project")


@pytest.fixture
def ca_folder(project: Path) -> Path:
    """The project's CA folder with a 2048-bit CA already created."""
    folder = project / "certs" / "ca"
    result = create_ca(folder, common_name="Test CA", country_name="AR")
    assert result["success"], result["error"]
    return folder


@pytest.fixture
def ca_cert(ca_folder: Path) -> x509.Certificate:
    """The CA certificate loaded from disk."""
    return x509.load_pem_x509_certificate((ca_folder / "ca_cert.pem").read_bytes())


@pytest.fixture
def write_csv(tmp_path: Path):
    """Write CSV rows (without header) to a file and return its path."""

    def _write(*rows: str, header: str = CSV_HEADER, encoding: str = "utf-8", name: str = "batch.csv") -> Path:
        path = tmp_path / name
        path.write_text("\n".join([header, *rows]) + "\n", encoding=encoding)
        return path

    return _write


@pytest.fixture
def root():
    """A hidden Tk root window; the test is skipped when no display is available."""
    tk = pytest.importorskip("tkinter")
    try:
        window = tk.Tk()
    except tk.TclError as error:
        pytest.skip(f"No display available: {error}")
    window.withdraw()
    yield window
    with contextlib.suppress(tk.TclError):
        window.destroy()


@pytest.fixture
def dialogs(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, tuple]]:
    """Record message boxes instead of blocking on them."""
    from tkinter import messagebox

    shown: list[tuple[str, tuple]] = []
    for name in ("showinfo", "showwarning", "showerror"):
        monkeypatch.setattr(messagebox, name, lambda *args, _name=name, **kwargs: shown.append((_name, args)))
    monkeypatch.setattr(messagebox, "askyesno", lambda *args, **kwargs: shown.append(("askyesno", args)) or True)
    # A real file dialog would wait for a click forever: cancel unless a test says otherwise.
    from tkinter import filedialog

    for name in ("askdirectory", "askopenfilename", "asksaveasfilename"):
        monkeypatch.setattr(filedialog, name, lambda *args, **kwargs: "")
    return shown

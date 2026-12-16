"""Tests for the files of the Windows executable build."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_launcher_self_test_passes(tmp_path: Path) -> None:
    pytest.importorskip("tkinter")
    import tkinter as tk

    try:
        tk.Tk().destroy()
    except tk.TclError as error:
        pytest.skip(f"No display available: {error}")
    spec = importlib.util.spec_from_file_location("launcher", ROOT / "packaging" / "launcher.py")
    assert spec and spec.loader
    launcher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(launcher)
    report = tmp_path / "report.txt"
    assert launcher.self_test(report) == 0, report.read_text(encoding="utf-8")
    assert report.read_text(encoding="utf-8").rstrip().endswith("OK")


def test_spec_bundles_every_runtime_folder() -> None:
    spec = (ROOT / "packaging" / "opcuacertmanager.spec").read_text(encoding="utf-8")
    for folder in ('"locales"', '"ui" / "assets"', '"brand"', '"docs" / "es"', '"docs" / "*.csv"', '"sv_ttk"'):
        assert folder in spec, folder
    build = (ROOT / "requirements-build.txt").read_text(encoding="utf-8")
    assert "pyinstaller==" in build

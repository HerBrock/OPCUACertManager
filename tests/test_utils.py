"""Tests for configuration, translation, and export helpers."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import serialization

from src.core.server_cert import load_ca_from_disk
from src.utils import cert_export, config
from src.utils.i18n import Translator

LOCALES = Path(__file__).resolve().parent.parent / "src" / "locales"


def _keys(data: dict, prefix: str = "") -> set[str]:
    keys = set()
    for key, value in data.items():
        full = f"{prefix}{key}"
        keys |= _keys(value, f"{full}.") if isinstance(value, dict) else {full}
    return keys


def test_config_defaults_and_round_trip() -> None:
    assert config.load_config() == config.DEFAULT_CONFIG
    settings = config.load_config()
    settings["theme"] = "dark"
    config.save_config(settings)
    assert config.get_theme() == "dark"
    assert config.get_language() == config.DEFAULT_CONFIG["language"]


def test_corrupt_config_falls_back_to_defaults() -> None:
    config.get_config_path().write_text("[1, 2", encoding="utf-8")
    assert config.load_config() == config.DEFAULT_CONFIG


def test_locale_files_have_the_same_keys() -> None:
    files = sorted(LOCALES.glob("*.json"))
    assert len(files) >= 2
    reference = _keys(json.loads(files[0].read_text(encoding="utf-8")))
    for path in files[1:]:
        assert _keys(json.loads(path.read_text(encoding="utf-8"))) == reference, path.name


def test_translator_lookup_and_fallback() -> None:
    spanish = Translator("es")
    assert spanish.get("menu.files") != Translator("en").get("menu.files")
    assert spanish.get("does.not.exist", "fallback") == "fallback"
    assert Translator("xx").get("menu.files") == Translator("en").get("menu.files")


def test_language_names_are_readable() -> None:
    names = {lang["code"]: lang["name"] for lang in Translator("en").get_available_languages()}
    assert names["es"] == "Español"
    assert names["en"] == "English"


def test_cert_export_helpers(tmp_path: Path, ca_folder: Path) -> None:
    key, cert = load_ca_from_disk(ca_folder)
    paths = cert_export.export_cert_and_key(cert, key, tmp_path / "copy", "DER", ".cer")
    x509.load_der_x509_certificate(Path(paths["cert_path"]).read_bytes())
    serialization.load_pem_private_key(Path(paths["key_path"]).read_bytes(), password=None)

    converted = cert_export.convert_certificate(paths["cert_path"], tmp_path / "converted.pem", "PEM")
    assert x509.load_pem_x509_certificate(Path(converted).read_bytes()) == cert


def test_cert_export_rejects_unknown_format(tmp_path: Path, ca_folder: Path) -> None:
    _, cert = load_ca_from_disk(ca_folder)
    with pytest.raises(ValueError):
        cert_export.export_certificate(cert, tmp_path / "x.pem", "P12")  # type: ignore[arg-type]

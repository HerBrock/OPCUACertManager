"""Tests for configuration, translation, and export helpers."""

from __future__ import annotations

import json
import os
import stat
import sys
from pathlib import Path

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import serialization

from opcuacertmanager.core.ca import load_ca
from opcuacertmanager.utils import cert_export, config
from opcuacertmanager.utils.i18n import Translator

LOCALES = Path(__file__).resolve().parent.parent / "opcuacertmanager" / "locales"


def _keys(data: dict, prefix: str = "") -> set[str]:
    keys = set()
    for key, value in data.items():
        full = f"{prefix}{key}"
        keys |= _keys(value, f"{full}.") if isinstance(value, dict) else {full}
    return keys


def test_config_defaults_and_round_trip(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "detect_system_language", lambda default="en": "es")
    defaults = config.load_config()
    assert defaults["language"] == "es"
    assert {k: v for k, v in defaults.items() if k != "language"} == {
        k: v for k, v in config.DEFAULT_CONFIG.items() if k != "language"
    }
    settings = config.load_config()
    settings["theme"] = "dark"
    config.save_config(settings)
    assert config.get_theme() == "dark"
    assert config.get_language() == "es"


def test_detect_system_language(monkeypatch: pytest.MonkeyPatch) -> None:
    import locale

    for value, expected in [("es_AR", "es"), ("Spanish_Argentina", "es"), ("de_DE", "en"), (None, "en")]:
        monkeypatch.setattr(locale, "getlocale", lambda value=value: (value, "UTF-8"))
        assert config.detect_system_language() == expected


def test_user_files_and_legacy_migration(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from opcuacertmanager.utils import paths

    home = tmp_path / "home"
    monkeypatch.setenv("OPCUACERTMANAGER_HOME", str(home))
    legacy = tmp_path / "legacy_config.json"
    legacy.write_text('{"theme": "dark"}', encoding="utf-8")
    monkeypatch.setitem(paths._LEGACY_LOCATIONS, "config.json", [legacy])

    target = paths.user_file("config.json")
    assert target == home / "config.json"
    assert target.read_text(encoding="utf-8") == '{"theme": "dark"}'
    assert paths.user_file("other.json") == home / "other.json"


def test_spanish_recent_projects_file_is_renamed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from opcuacertmanager.utils import paths

    monkeypatch.setenv("OPCUACERTMANAGER_HOME", str(tmp_path))
    monkeypatch.setitem(paths._LEGACY_LOCATIONS, "recent_projects.json", [])
    (tmp_path / "proyectos_recientes.json").write_text("[]", encoding="utf-8")

    target = paths.user_file("recent_projects.json")
    assert target == tmp_path / "recent_projects.json"
    assert target.read_text(encoding="utf-8") == "[]"
    assert not (tmp_path / "proyectos_recientes.json").exists()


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
    key, cert = load_ca(ca_folder)
    der = tmp_path / "copy.cer"
    der.write_bytes(cert_export.serialize_certificate(cert, "DER"))
    assert x509.load_der_x509_certificate(der.read_bytes()) == cert
    converted = cert_export.convert_certificate(der, tmp_path / "converted.pem", "PEM")
    assert cert_export.load_certificate(converted) == cert

    key_path = cert_export.write_private_key(key, tmp_path / "k.pem", "a-long-password")
    assert cert_export.is_private_key_encrypted(key_path)
    with pytest.raises(ValueError, match="not encrypted"):
        cert_export.load_private_key(ca_folder / "ca_key.pem", "a-long-password")
    serialization.load_pem_private_key(key_path.read_bytes(), password=b"a-long-password")


def test_cert_export_rejects_bad_input(tmp_path: Path, ca_folder: Path) -> None:
    _, cert = load_ca(ca_folder)
    with pytest.raises(ValueError):
        cert_export.serialize_certificate(cert, "P12")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        cert_export.resolve_certificate_extension("PEM", ".txt")
    assert cert_export.resolve_certificate_extension("DER", "crt") == ".crt"
    assert cert_export.resolve_certificate_extension("DER", ".der") == ".der"
    with pytest.raises(FileNotFoundError):
        cert_export.convert_certificate(tmp_path / "missing.pem", tmp_path / "out.pem", "DER")
    garbage = tmp_path / "garbage.cer"
    garbage.write_bytes(b"not a certificate")
    with pytest.raises(ValueError):
        cert_export.load_certificate(garbage)


def test_private_keys_are_created_locked(tmp_path: Path, ca_folder: Path) -> None:
    key, _cert = load_ca(ca_folder)
    path = tmp_path / "locked.pem"
    path.write_text("old content, readable by everyone")
    if sys.platform != "win32":
        os.chmod(path, 0o644)
    cert_export.write_private_key(key, path, "a-long-password")
    assert b"ENCRYPTED PRIVATE KEY" in path.read_bytes()
    if sys.platform != "win32":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_a_key_that_cannot_be_locked_is_not_left_on_disk(
    tmp_path: Path, ca_folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    key, _cert = load_ca(ca_folder)

    def refuse(path: Path) -> None:
        raise cert_export.KeyProtectionError("no ACL support")

    monkeypatch.setattr(cert_export, "restrict_permissions", refuse)
    with pytest.raises(cert_export.KeyProtectionError):
        cert_export.write_private_key(key, tmp_path / "k.pem")
    assert not (tmp_path / "k.pem").exists()
    # Removable media without permissions can still receive a key on purpose.
    assert cert_export.write_private_key(key, tmp_path / "usb.pem", "a-long-password", protect=False).is_file()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows access control lists")
def test_windows_key_file_is_limited_to_the_current_user(tmp_path: Path, ca_folder: Path) -> None:
    """Only the current user (plus SYSTEM, Administrators and the owner, as OpenSSH accepts) may read a key."""
    import re
    import subprocess

    key, _cert = load_ca(ca_folder)
    path = cert_export.write_private_key(key, tmp_path / "k.pem", "a-long-password")
    saved = tmp_path / "acl.txt"
    subprocess.run(["icacls", str(path), "/save", str(saved)], capture_output=True, check=True)
    sddl = saved.read_bytes().decode("utf-16").splitlines()[1]  # line 1 is the file name
    assert sddl.startswith("D:P"), sddl  # protected: nothing inherited from the folder
    aces = re.findall(r"\(([^)]*)\)", sddl)
    trustees = {ace.split(";")[-1] for ace in aces if ace.startswith("A;")}
    sid = cert_export._windows_user_sid()
    # SDDL writes well-known accounts as aliases, such as LA for the built-in Administrator (RID 500).
    user = {sid} | ({"LA"} if sid.endswith("-500") else set())
    assert trustees & user, sddl
    assert trustees <= user | {"SY", "BA", "OW", "S-1-3-4", "S-1-5-18", "S-1-5-32-544"}, sddl

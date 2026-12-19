"""Tests for product presets and deployment packages."""

from __future__ import annotations

import zipfile
from pathlib import Path

from cryptography import x509

from opcuacertmanager.core.ca import create_ca
from opcuacertmanager.core.client_cert import create_client_certificate
from opcuacertmanager.core.keys import parse_key_label
from opcuacertmanager.core.presets import PRESETS, presets_for, write_package
from opcuacertmanager.core.server_cert import create_server_certificate


def test_every_preset_is_consistent() -> None:
    for preset in PRESETS.values():
        assert preset.kind in ("", "server", "client")
        assert preset.export_format in ("PEM", "DER")
        parse_key_label(preset.key_label)
        if preset.application_uri:
            assert preset.application_uri.startswith("urn:")
    assert presets_for("server")[0].key == "generic"
    assert {p.key for p in presets_for("client")} == {"generic", "ewon_client", "uaexpert_client"}
    assert PRESETS["ewon_server"].application_uri == "urn:localhost:ewon:ewontags"
    assert PRESETS["ewon_client"].application_uri == "urn:HMS:IOServer:Client:C0"


def test_ewon_package(tmp_path: Path, ca_folder: Path) -> None:
    preset = PRESETS["ewon_server"]
    cert = create_server_certificate(
        tmp_path / "server",
        ca_folder,
        common_name="flexy",
        san_list=[f"URI:{preset.application_uri}", "IP:192.168.1.50"],
        export_format="DER",
        cert_extension=".der",
        certificate_name="flexy",
    )
    assert cert["success"], cert["error"]
    result = write_package(cert["cert_path"], ca_folder, preset, tmp_path / "flexy.zip", readme="Steps\nhere")
    assert result["success"], result["error"]
    assert result["has_key"]
    assert result["files"] == [
        "README.txt",
        "own/flexy.der",
        "own/flexy_key.pem",
        "trusted/ca_cert.der",
        "trusted/ca_crl.crl",
    ]
    with zipfile.ZipFile(result["path"]) as archive:
        x509.load_der_x509_certificate(archive.read("own/flexy.der"))
        x509.load_der_x509_certificate(archive.read("trusted/ca_cert.der"))
        x509.load_der_x509_crl(archive.read("trusted/ca_crl.crl"))
        assert archive.read("README.txt").decode("utf-8-sig") == "Steps\r\nhere"


def test_pem_certificate_is_converted_and_two_level_ca_included(tmp_path: Path) -> None:
    ca = tmp_path / "ca"
    usb = tmp_path / "usb"
    usb.mkdir()
    assert create_ca(ca, two_level=True, root_key_folder=usb, root_key_password="root-password")["success"]
    cert = create_client_certificate(
        tmp_path / "client", ca, common_name="uaexpert", san_list=["URI:urn:pc:UnifiedAutomation:UaExpert"]
    )
    assert cert["success"], cert["error"]
    result = write_package(cert["cert_path"], ca, PRESETS["uaexpert_client"], tmp_path / "pkg.zip")
    assert result["success"], result["error"]
    assert result["files"] == [
        "own/certs/client_cert.der",
        "own/private/client_cert_key.pem",
        "trusted/certs/ca_cert.der",
        "trusted/certs/root_ca_cert.der",
        "trusted/crl/ca_crl.crl",
        "trusted/crl/root_ca_crl.crl",
    ]
    with zipfile.ZipFile(result["path"]) as archive:
        x509.load_der_x509_certificate(archive.read("own/certs/client_cert.der"))


def test_signed_request_package_has_no_key(tmp_path: Path, ca_folder: Path) -> None:
    cert = create_server_certificate(
        tmp_path / "s", ca_folder, san_list=["URI:urn:x:y"], create_pfx=True, pfx_password="pfx-password"
    )
    Path(cert["key_path"]).unlink()
    Path(cert["pfx_path"]).unlink()
    result = write_package(cert["cert_path"], ca_folder, PRESETS["ignition_server"], tmp_path / "p.zip")
    assert result["success"], result["error"]
    assert not result["has_key"]
    assert "server/server_cert.pem" in result["files"]


def test_missing_certificate_fails(tmp_path: Path, ca_folder: Path) -> None:
    result = write_package(tmp_path / "nothing.pem", ca_folder, PRESETS["generic"], tmp_path / "p.zip")
    assert not result["success"]
    assert not (tmp_path / "p.zip").exists()

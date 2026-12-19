"""Tests for certificate renewal."""

from __future__ import annotations

from pathlib import Path

import pytest
from cryptography import x509
from cryptography.hazmat.primitives.serialization import pkcs12

from opcuacertmanager.core.ca import is_revoked
from opcuacertmanager.core.csr import sign_csr
from opcuacertmanager.core.renewal import renew_certificate, renewal_info
from opcuacertmanager.core.server_cert import create_server_certificate
from opcuacertmanager.core.user_cert import create_user_certificate
from opcuacertmanager.utils.cert_export import load_certificate, load_private_key, same_public_key
from tests.test_csr import _write_csr

SAN = ["URI:urn:plc-7:acme:opcua", "DNS:plc-7.local", "IP:10.0.0.7"]


@pytest.fixture
def server(tmp_path: Path, ca_folder: Path) -> dict:
    result = create_server_certificate(
        tmp_path / "server",
        ca_folder,
        common_name="plc-7",
        san_list=SAN,
        validity_days=200,
        key_type="nistP256",
        create_pfx=True,
        pfx_password="pfx-password",
    )
    assert result["success"], result["error"]
    return result


def test_renewal_keeps_identity_with_a_new_key(server: dict, ca_folder: Path) -> None:
    old = load_certificate(server["cert_path"])
    info = renewal_info(server["cert_path"])
    assert info["validity_days"] == 200
    assert info["has_key"] and info["has_pfx"]
    assert info["key_type"] == "nistP256"

    result = renew_certificate(server["cert_path"], ca_folder, pfx_password="pfx-password")
    assert result["success"], result["error"]
    assert result["warnings"] == []
    new = load_certificate(result["cert_path"])
    assert result["cert_path"] == server["cert_path"]
    assert new.serial_number != old.serial_number
    assert new.subject == old.subject
    assert new.extensions.get_extension_for_class(x509.SubjectAlternativeName).value == (
        old.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    )
    assert new.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value == (
        old.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value
    )
    assert not same_public_key(new.public_key(), old.public_key())
    assert same_public_key(load_private_key(result["key_path"]).public_key(), new.public_key())
    assert renewal_info(result["cert_path"])["key_type"] == "nistP256"
    bundle = pkcs12.load_pkcs12(Path(result["pfx_path"]).read_bytes(), b"pfx-password")
    assert bundle.cert is not None and bundle.cert.certificate == new

    archive = Path(result["archive_folder"])
    assert archive.parent.name == "archive"
    assert sorted(p.name for p in archive.iterdir()) == sorted(
        Path(server[k]).name for k in ("cert_path", "key_path", "pfx_path")
    )
    assert load_certificate(archive / Path(server["cert_path"]).name) == old
    assert not is_revoked(ca_folder, old)


def test_renewal_can_revoke_the_old_certificate(server: dict, ca_folder: Path) -> None:
    old = load_certificate(server["cert_path"])
    result = renew_certificate(server["cert_path"], ca_folder, validity_days=30, revoke_old=True)
    assert result["success"], result["error"]
    assert result["revoked"]
    assert is_revoked(ca_folder, old)
    assert not is_revoked(ca_folder, load_certificate(result["cert_path"]))
    assert result["pfx_path"] is None
    assert any(".pfx was archived" in warning for warning in result["warnings"])
    new = load_certificate(result["cert_path"])
    assert (new.not_valid_after_utc - new.not_valid_before_utc).days == 30


def test_signed_request_is_renewed_with_the_same_key(tmp_path: Path, ca_folder: Path) -> None:
    csr_path, device_key = _write_csr(tmp_path / "plc.csr")
    signed = sign_csr(csr_path, tmp_path / "signed", ca_folder, export_format="DER")
    assert signed["success"], signed["error"]
    assert not renewal_info(signed["cert_path"])["has_key"]

    result = renew_certificate(signed["cert_path"], ca_folder, new_key=False)
    assert result["success"], result["error"]
    assert result["key_path"] is None
    assert not Path(result["cert_path"]).read_bytes().startswith(b"-----")  # still DER
    assert same_public_key(load_certificate(result["cert_path"]).public_key(), device_key.public_key())


def test_user_certificate_keeps_no_san(tmp_path: Path, ca_folder: Path) -> None:
    user = create_user_certificate(tmp_path / "user", ca_folder, common_name="operator", key_password="key-password")
    assert user["success"], user["error"]
    result = renew_certificate(user["cert_path"], ca_folder, key_password="new-password")
    assert result["success"], result["error"]
    assert result["warnings"] == []
    new = load_certificate(result["cert_path"])
    with pytest.raises(x509.ExtensionNotFound):
        new.extensions.get_extension_for_class(x509.SubjectAlternativeName)
    load_private_key(result["key_path"], "new-password")


def test_failures_leave_the_old_files(server: dict, ca_folder: Path) -> None:
    before = Path(server["cert_path"]).read_bytes()
    too_long = renew_certificate(server["cert_path"], ca_folder, validity_days=100_000)
    assert not too_long["success"]
    assert "outlive the CA" in too_long["error"]
    assert not renew_certificate(server["cert_path"], ca_folder, key_password="short")["success"]
    assert not renew_certificate(ca_folder / "ca_cert.pem", ca_folder)["success"]
    assert Path(server["cert_path"]).read_bytes() == before
    assert not (Path(server["cert_path"]).parent / "archive").exists()


def test_renewal_with_the_same_key_rebuilds_the_pfx(server: dict, ca_folder: Path) -> None:
    old_key = load_private_key(server["key_path"])
    result = renew_certificate(server["cert_path"], ca_folder, new_key=False, pfx_password="new-pfx-password")
    assert result["success"], result["error"]
    assert result["pfx_path"] == server["pfx_path"]
    key, cert, _chain = pkcs12.load_key_and_certificates(Path(result["pfx_path"]).read_bytes(), b"new-pfx-password")
    assert key is not None and cert is not None
    assert same_public_key(key.public_key(), old_key.public_key())
    assert cert.serial_number == load_certificate(result["cert_path"]).serial_number


def test_renewal_with_the_same_key_needs_the_key_to_rebuild_the_pfx(server: dict, ca_folder: Path) -> None:
    Path(server["key_path"]).unlink()
    before = Path(server["cert_path"]).read_bytes()
    result = renew_certificate(server["cert_path"], ca_folder, new_key=False, pfx_password="pfx-password")
    assert not result["success"]
    assert "needed to rebuild the .pfx" in result["error"]
    assert Path(server["cert_path"]).read_bytes() == before


def test_archives_with_the_same_time_stamp_do_not_overwrite(tmp_path: Path) -> None:
    from opcuacertmanager.core.renewal import _archive

    folders = []
    for content in (b"first", b"second"):
        cert = tmp_path / "plc.pem"
        cert.write_bytes(content)
        folders.append(_archive([cert], "20300101-120000"))
    assert folders[0] != folders[1]
    assert [(folder / "plc.pem").read_bytes() for folder in folders if folder] == [b"first", b"second"]

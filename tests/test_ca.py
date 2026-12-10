"""Tests for the project CA and its revocation list."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
from cryptography import x509

from opcuacertmanager.core.ca import (
    build_ca_certificate,
    ca_key_is_encrypted,
    create_ca,
    generate_ca_key,
    is_revoked,
    load_ca,
    load_crl,
    refresh_crl,
    revoke_certificate,
)
from opcuacertmanager.core.server_cert import create_server_certificate
from opcuacertmanager.utils.cert_export import PasswordRequiredError, load_certificate


def test_create_ca_writes_self_signed_ca(tmp_path: Path) -> None:
    result = create_ca(tmp_path / "ca", common_name="Plant CA", country_name="ar", validity_days=100)

    assert result["success"], result["error"]
    cert = x509.load_pem_x509_certificate(Path(result["ca_cert_path"]).read_bytes())
    assert cert.subject == cert.issuer
    cert.verify_directly_issued_by(cert)
    assert result["subject"].startswith("C=AR")

    constraints = cert.extensions.get_extension_for_class(x509.BasicConstraints)
    assert constraints.critical and constraints.value.ca and constraints.value.path_length == 0
    usage = cert.extensions.get_extension_for_class(x509.KeyUsage).value
    assert usage.key_cert_sign and usage.crl_sign
    ski = cert.extensions.get_extension_for_class(x509.SubjectKeyIdentifier).value
    aki = cert.extensions.get_extension_for_class(x509.AuthorityKeyIdentifier).value
    assert aki.key_identifier == ski.digest
    assert cert.not_valid_before_utc < datetime.now(timezone.utc)
    assert (cert.not_valid_after_utc - datetime.now(timezone.utc)).days in (99, 100)


def test_empty_optional_subject_parts_are_omitted(tmp_path: Path) -> None:
    result = create_ca(tmp_path / "ca", state_name="", locality_name="", common_name="CA")
    assert result["success"]
    assert result["subject"] == "C=ES, O=MiEmpresa, CN=CA"


def test_ca_creates_empty_crl(tmp_path: Path) -> None:
    result = create_ca(tmp_path / "ca")
    _, cert = load_ca(tmp_path / "ca")
    crl = load_crl(tmp_path / "ca")
    assert Path(result["crl_path"]).name == "ca_crl.pem"
    assert (tmp_path / "ca" / "ca_crl.crl").is_file()
    assert crl.is_signature_valid(cert.public_key())
    assert len(list(crl)) == 0
    assert crl.next_update_utc >= cert.not_valid_after_utc


def test_existing_ca_is_never_overwritten(tmp_path: Path) -> None:
    folder = tmp_path / "ca"
    create_ca(folder, common_name="First CA")
    original = (folder / "ca_cert.pem").read_bytes()
    second = create_ca(folder, common_name="Second CA")
    assert not second["success"]
    assert "immutable" in second["error"]
    assert (folder / "ca_cert.pem").read_bytes() == original


def test_overwrite_flag_replaces_ca(tmp_path: Path) -> None:
    folder = tmp_path / "ca"
    create_ca(folder, common_name="First CA")
    result = create_ca(folder, common_name="Second CA", overwrite=True)
    assert result["success"]
    assert "Second CA" in result["subject"]


@pytest.mark.parametrize("key_size", [1024, 3072, 8192])
def test_unsupported_key_size_is_rejected(key_size: int) -> None:
    with pytest.raises(ValueError):
        generate_ca_key(key_size)


def test_invalid_input_returns_error_dict(tmp_path: Path) -> None:
    assert not create_ca(tmp_path / "a", key_size=1024)["success"]
    assert not create_ca(tmp_path / "b", validity_days=0)["success"]
    assert "two-letter" in create_ca(tmp_path / "c", country_name="ESP")["error"]
    assert "Common Name" in create_ca(tmp_path / "d", common_name=" ")["error"]
    assert "at least 8" in create_ca(tmp_path / "e", key_password="short")["error"]


def test_build_rejects_non_positive_validity() -> None:
    with pytest.raises(ValueError):
        build_ca_certificate(generate_ca_key(), validity_days=-1)


def test_password_protected_ca(tmp_path: Path) -> None:
    folder = tmp_path / "ca"
    assert create_ca(folder, key_password="ca-secret-1")["success"]
    assert ca_key_is_encrypted(folder)
    with pytest.raises(PasswordRequiredError):
        load_ca(folder)
    with pytest.raises(ValueError, match="wrong password"):
        load_ca(folder, "bad-password")
    load_ca(folder, "ca-secret-1")


def test_revoke_certificate_updates_crl(tmp_path: Path, ca_folder: Path) -> None:
    issued = create_server_certificate(tmp_path / "out", ca_folder, san_list=["URI:urn:a"])
    cert = load_certificate(issued["cert_path"])
    assert not is_revoked(ca_folder, cert)

    revoke_certificate(ca_folder, cert)

    crl = load_crl(ca_folder)
    assert is_revoked(ca_folder, cert)
    assert crl.extensions.get_extension_for_class(x509.CRLNumber).value.crl_number == 2
    with pytest.raises(ValueError, match="already revoked"):
        revoke_certificate(ca_folder, cert)

    refresh_crl(ca_folder)
    assert is_revoked(ca_folder, cert)
    assert load_crl(ca_folder).extensions.get_extension_for_class(x509.CRLNumber).value.crl_number == 3


def test_revoke_rejects_foreign_certificate(tmp_path: Path, ca_folder: Path) -> None:
    other_ca = tmp_path / "other"
    create_ca(other_ca)
    foreign = create_server_certificate(tmp_path / "out", other_ca, san_list=["URI:urn:x"])
    with pytest.raises(ValueError, match="not issued by this project"):
        revoke_certificate(ca_folder, load_certificate(foreign["cert_path"]))


def test_refresh_crl_creates_missing_crl(ca_folder: Path) -> None:
    (ca_folder / "ca_crl.pem").unlink()
    (ca_folder / "ca_crl.crl").unlink()
    assert load_crl(ca_folder) is None
    refresh_crl(ca_folder)
    assert load_crl(ca_folder) is not None


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX permissions only")
def test_ca_private_key_is_owner_only(tmp_path: Path) -> None:
    result = create_ca(tmp_path / "ca")
    assert os.stat(result["ca_key_path"]).st_mode & 0o077 == 0

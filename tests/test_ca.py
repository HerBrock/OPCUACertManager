"""Tests for src.core.ca."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import serialization

from src.core.ca import build_ca_certificate, create_ca, generate_ca_key


def test_create_ca_writes_self_signed_ca(tmp_path: Path) -> None:
    result = create_ca(tmp_path / "ca", common_name="Plant CA", country_name="AR", validity_days=100)

    assert result["success"], result["error"]
    cert = x509.load_pem_x509_certificate(Path(result["ca_cert_path"]).read_bytes())
    assert cert.subject == cert.issuer
    cert.verify_directly_issued_by(cert)
    assert "CN=Plant CA" in result["sujeto"]

    constraints = cert.extensions.get_extension_for_class(x509.BasicConstraints)
    assert constraints.critical and constraints.value.ca
    usage = cert.extensions.get_extension_for_class(x509.KeyUsage).value
    assert usage.key_cert_sign and usage.crl_sign
    assert (cert.not_valid_after_utc - cert.not_valid_before_utc).days == 100


def test_ca_key_matches_certificate(tmp_path: Path) -> None:
    result = create_ca(tmp_path / "ca")
    key = serialization.load_pem_private_key(Path(result["ca_key_path"]).read_bytes(), password=None)
    cert = x509.load_pem_x509_certificate(Path(result["ca_cert_path"]).read_bytes())
    assert key.public_key().public_numbers() == cert.public_key().public_numbers()


def test_existing_ca_is_never_overwritten(tmp_path: Path) -> None:
    folder = tmp_path / "ca"
    first = create_ca(folder, common_name="First CA")
    original = (folder / "ca_cert.pem").read_bytes()

    second = create_ca(folder, common_name="Second CA")

    assert first["success"]
    assert not second["success"]
    assert "immutable" in second["error"]
    assert (folder / "ca_cert.pem").read_bytes() == original


def test_overwrite_flag_replaces_ca(tmp_path: Path) -> None:
    folder = tmp_path / "ca"
    create_ca(folder, common_name="First CA")
    result = create_ca(folder, common_name="Second CA", overwrite=True)
    assert result["success"]
    assert "Second CA" in result["sujeto"]


@pytest.mark.parametrize("key_size", [1024, 3072, 8192])
def test_unsupported_key_size_is_rejected(key_size: int) -> None:
    with pytest.raises(ValueError):
        generate_ca_key(key_size)


def test_invalid_input_returns_error_dict(tmp_path: Path) -> None:
    assert not create_ca(tmp_path / "a", key_size=1024)["success"]
    assert not create_ca(tmp_path / "b", validity_days=0)["success"]
    bad_country = create_ca(tmp_path / "c", country_name="ESP")
    assert not bad_country["success"] and bad_country["error"]


def test_build_rejects_non_positive_validity() -> None:
    with pytest.raises(ValueError):
        build_ca_certificate(generate_ca_key(), validity_days=-1)


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX permissions only")
def test_ca_private_key_is_owner_only(tmp_path: Path) -> None:
    result = create_ca(tmp_path / "ca")
    assert os.stat(result["ca_key_path"]).st_mode & 0o077 == 0

"""Tests for server and client application certificates (OPC UA Part 6 profile)."""

from __future__ import annotations

import ipaddress
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest
from cryptography import x509
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import ExtendedKeyUsageOID

from opcuacertmanager.core.application_cert import (
    build_san_entries,
    suggest_application_uri,
    validate_application_uri,
    validate_certificate_name,
)
from opcuacertmanager.core.ca import create_ca
from opcuacertmanager.core.client_cert import create_client_certificate
from opcuacertmanager.core.server_cert import create_server_certificate
from opcuacertmanager.utils.cert_export import PasswordRequiredError, load_certificate, load_private_key

URI = "URI:urn:plant:app"

CREATORS = {
    "server": (create_server_certificate, "server_folder"),
    "client": (create_client_certificate, "client_folder"),
}


def _create(kind: str, out: Path, ca_folder: Path, **kwargs):
    creator, folder_arg = CREATORS[kind]
    kwargs.setdefault("san_list", [URI])
    return creator(**{folder_arg: out, "ca_folder": ca_folder}, **kwargs)


@pytest.mark.parametrize("kind", ["server", "client"])
def test_certificate_matches_opc_ua_profile(
    kind: str, tmp_path: Path, ca_folder: Path, ca_cert: x509.Certificate
) -> None:
    result = _create(kind, tmp_path / "out", ca_folder, common_name=f"{kind}-1", certificate_name=f"{kind}_1")

    assert result["success"], result["error"]
    assert result["warnings"] == []
    cert = load_certificate(result["cert_path"])
    cert.verify_directly_issued_by(ca_cert)
    assert result[f"{kind}_cert_path"] == result["cert_path"]

    ext = cert.extensions
    assert not ext.get_extension_for_class(x509.BasicConstraints).value.ca
    usage = ext.get_extension_for_class(x509.KeyUsage)
    assert usage.critical
    assert usage.value.digital_signature and usage.value.content_commitment
    assert usage.value.key_encipherment and usage.value.data_encipherment
    assert not usage.value.key_cert_sign

    eku = set(ext.get_extension_for_class(x509.ExtendedKeyUsage).value)
    expected = {ExtendedKeyUsageOID.CLIENT_AUTH} | ({ExtendedKeyUsageOID.SERVER_AUTH} if kind == "server" else set())
    assert eku == expected

    ski = ext.get_extension_for_class(x509.SubjectKeyIdentifier).value
    assert ski == x509.SubjectKeyIdentifier.from_public_key(cert.public_key())
    ca_ski = ca_cert.extensions.get_extension_for_class(x509.SubjectKeyIdentifier).value
    aki = ext.get_extension_for_class(x509.AuthorityKeyIdentifier).value
    assert aki.key_identifier == ca_ski.digest

    assert cert.not_valid_before_utc < datetime.now(UTC)
    key = load_private_key(result["key_path"])
    assert key.public_key().public_numbers() == cert.public_key().public_numbers()
    assert Path(result["key_path"]).name == f"{kind}_1_key.pem"


@pytest.mark.parametrize("kind", ["server", "client"])
def test_san_entries_are_typed(kind: str, tmp_path: Path, ca_folder: Path) -> None:
    result = _create(kind, tmp_path, ca_folder, san_list=[URI, "DNS:host.local", "IP:192.168.1.10", "IP:::1"])
    san = load_certificate(result["cert_path"]).extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    assert san.get_values_for_type(x509.UniformResourceIdentifier) == ["urn:plant:app"]
    assert san.get_values_for_type(x509.DNSName) == ["host.local"]
    assert san.get_values_for_type(x509.IPAddress) == [
        ipaddress.ip_address("192.168.1.10"),
        ipaddress.ip_address("::1"),
    ]


@pytest.mark.parametrize(
    ("san", "message"),
    [
        (None, "exactly one URI"),
        (["DNS:host"], "exactly one URI"),
        ([URI, "URI:urn:other"], "exactly one URI"),
        ([URI, "IP:999.1.1.1"], "not a valid IP address"),
        ([URI, "email:a@b.c"], "must start with DNS:, IP:, or URI:"),
        ([URI, "DNS:"], "has no value"),
        (["URI:not a uri"], "not a valid ApplicationUri"),
    ],
)
def test_invalid_san_returns_error(san, message: str, tmp_path: Path, ca_folder: Path) -> None:
    result = create_server_certificate(tmp_path, ca_folder, san_list=san)
    assert not result["success"]
    assert message in result["error"]


def test_application_uri_can_be_optional(tmp_path: Path, ca_folder: Path) -> None:
    result = create_server_certificate(tmp_path, ca_folder, san_list=["DNS:legacy"], require_application_uri=False)
    assert result["success"], result["error"]


@pytest.mark.parametrize("country", ["ESP", "E", ""])
def test_country_must_have_two_letters(country: str, tmp_path: Path, ca_folder: Path) -> None:
    result = create_server_certificate(tmp_path, ca_folder, san_list=[URI], country_name=country)
    assert not result["success"]
    assert "two-letter" in result["error"]


def test_validity_cannot_exceed_ca(tmp_path: Path, ca_folder: Path) -> None:
    result = create_client_certificate(tmp_path, ca_folder, san_list=[URI], validity_days=5000)
    assert not result["success"]
    assert "outlive the CA" in result["error"]


@pytest.mark.parametrize(
    ("export_format", "extension", "is_pem"),
    [
        ("PEM", ".pem", True),
        ("PEM", ".crt", True),
        ("DER", ".cer", False),
        ("DER", ".crt", False),
        ("DER", None, False),
    ],
)
def test_export_formats(
    export_format: str, extension: str | None, is_pem: bool, tmp_path: Path, ca_folder: Path
) -> None:
    result = create_server_certificate(
        tmp_path, ca_folder, san_list=[URI], export_format=export_format, cert_extension=extension
    )
    assert result["success"], result["error"]
    path = Path(result["cert_path"])
    assert path.suffix == (extension or ".cer")
    assert path.read_bytes().startswith(b"-----BEGIN CERTIFICATE-----") is is_pem
    load_certificate(path)


@pytest.mark.parametrize("extension", [".pfx", ".txt", ".p12"])
def test_unsupported_extension_is_rejected(extension: str, tmp_path: Path, ca_folder: Path) -> None:
    assert not create_server_certificate(tmp_path, ca_folder, san_list=[URI], cert_extension=extension)["success"]


@pytest.mark.parametrize("name", ["", "..", "../evil", "a/b", "a\\b", "x..y"])
def test_unsafe_certificate_names_are_rejected(name: str, tmp_path: Path, ca_folder: Path) -> None:
    with pytest.raises(ValueError):
        validate_certificate_name(name)
    assert not create_client_certificate(tmp_path, ca_folder, san_list=[URI], certificate_name=name)["success"]


@pytest.mark.parametrize("kind", ["server", "client"])
def test_overwrite_false_keeps_existing_files(kind: str, tmp_path: Path, ca_folder: Path) -> None:
    first = _create(kind, tmp_path, ca_folder, certificate_name="same")
    original = Path(first["cert_path"]).read_bytes()
    second = _create(kind, tmp_path, ca_folder, certificate_name="same", overwrite=False)
    assert not second["success"]
    assert "already exists" in second["error"]
    assert Path(first["cert_path"]).read_bytes() == original


def test_missing_ca_returns_error(tmp_path: Path) -> None:
    result = create_server_certificate(tmp_path / "out", tmp_path / "no_ca", san_list=[URI])
    assert not result["success"]
    assert "CA files not found" in result["error"]


@pytest.mark.parametrize("key_size", [2048, 4096])
def test_key_sizes(key_size: int, tmp_path: Path, ca_folder: Path) -> None:
    result = create_client_certificate(tmp_path, ca_folder, san_list=[URI], key_size=key_size)
    assert load_certificate(result["cert_path"]).public_key().key_size == key_size


def test_encrypted_private_key(tmp_path: Path, ca_folder: Path) -> None:
    result = create_server_certificate(tmp_path, ca_folder, san_list=[URI], key_password="key-secret-1")
    assert result["success"], result["error"]
    assert result["warnings"] == []
    with pytest.raises(PasswordRequiredError):
        load_private_key(result["key_path"])
    with pytest.raises(ValueError):
        load_private_key(result["key_path"], "wrong-password")
    load_private_key(result["key_path"], "key-secret-1")


def test_short_key_password_is_rejected(tmp_path: Path, ca_folder: Path) -> None:
    result = create_server_certificate(tmp_path, ca_folder, san_list=[URI], key_password="short")
    assert not result["success"]
    assert "at least 8" in result["error"]


def test_pfx_contains_key_certificate_and_ca(tmp_path: Path, ca_folder: Path, ca_cert: x509.Certificate) -> None:
    result = create_server_certificate(
        tmp_path, ca_folder, san_list=[URI], common_name="kepware", create_pfx=True, pfx_password="pfx-secret-1"
    )
    assert result["success"], result["error"]
    bundle = pkcs12.load_pkcs12(Path(result["pfx_path"]).read_bytes(), b"pfx-secret-1")
    assert bundle.cert.certificate == load_certificate(result["cert_path"])
    assert bundle.key.public_key().public_numbers() == bundle.cert.certificate.public_key().public_numbers()
    assert [extra.certificate for extra in bundle.additional_certs] == [ca_cert]
    assert bundle.cert.friendly_name == b"kepware"


def test_encrypted_ca_requires_password(tmp_path: Path) -> None:
    ca = tmp_path / "ca"
    assert create_ca(ca, key_password="ca-secret-1")["success"]

    without = create_server_certificate(tmp_path / "out", ca, san_list=[URI])
    assert not without["success"] and "protected by a password" in without["error"]
    wrong = create_server_certificate(tmp_path / "out", ca, san_list=[URI], ca_password="nope-nope")
    assert not wrong["success"] and "wrong password" in wrong["error"]
    right = create_server_certificate(tmp_path / "out", ca, san_list=[URI], ca_password="ca-secret-1")
    assert right["success"], right["error"]


def test_uri_helpers() -> None:
    assert suggest_application_uri("Kepware Server.local") == "urn:Kepware-Server.local:opcua"
    validate_application_uri("urn:host:company:product")
    validate_application_uri("http://opcfoundation.org/UA/")
    with pytest.raises(ValueError):
        validate_application_uri("plain-text")
    assert build_san_entries([" ", "DNS:a"], require_uri=False) == [x509.DNSName("a")]


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX permissions only")
def test_private_key_and_pfx_are_owner_only(tmp_path: Path, ca_folder: Path) -> None:
    result = create_server_certificate(
        tmp_path, ca_folder, san_list=[URI], create_pfx=True, pfx_password="pfx-secret-1"
    )
    assert os.stat(result["key_path"]).st_mode & 0o077 == 0
    assert os.stat(result["pfx_path"]).st_mode & 0o077 == 0

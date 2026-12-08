"""Tests for server and client certificate creation."""

from __future__ import annotations

import ipaddress
import os
import sys
from pathlib import Path

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.x509.oid import ExtendedKeyUsageOID

from src.core.client_cert import create_client_certificate
from src.core.server_cert import create_server_certificate, validate_certificate_name

CREATORS = {
    "server": (create_server_certificate, "server_folder", "server_cert_path", "server_key_path", ExtendedKeyUsageOID.SERVER_AUTH),
    "client": (create_client_certificate, "client_folder", "client_cert_path", "client_key_path", ExtendedKeyUsageOID.CLIENT_AUTH),
}


def _create(kind: str, out: Path, ca_folder: Path, **kwargs):
    creator, folder_arg, *_ = CREATORS[kind]
    return creator(**{folder_arg: out, "ca_folder": ca_folder}, **kwargs)


def _load(path: str) -> x509.Certificate:
    data = Path(path).read_bytes()
    if data.startswith(b"-----BEGIN"):
        return x509.load_pem_x509_certificate(data)
    return x509.load_der_x509_certificate(data)


@pytest.mark.parametrize("kind", ["server", "client"])
def test_certificate_is_signed_by_ca(kind: str, tmp_path: Path, ca_folder: Path, ca_cert: x509.Certificate) -> None:
    _, _, cert_key, key_key, eku = CREATORS[kind]
    result = _create(kind, tmp_path / "out", ca_folder, common_name=f"{kind}-1", certificate_name=f"{kind}_1")

    assert result["success"], result["error"]
    cert = _load(result[cert_key])
    cert.verify_directly_issued_by(ca_cert)
    assert cert.issuer == ca_cert.subject
    assert not cert.extensions.get_extension_for_class(x509.BasicConstraints).value.ca
    assert eku in cert.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value

    key = serialization.load_pem_private_key(Path(result[key_key]).read_bytes(), password=None)
    assert key.public_key().public_numbers() == cert.public_key().public_numbers()
    assert Path(result[key_key]).name == f"{kind}_1_key.pem"


@pytest.mark.parametrize("kind", ["server", "client"])
def test_san_entries_are_typed(kind: str, tmp_path: Path, ca_folder: Path) -> None:
    _, _, cert_key, _, _ = CREATORS[kind]
    result = _create(
        kind, tmp_path, ca_folder,
        san_list=["URI:urn:plant:app", "DNS:host.local", "IP:192.168.1.10", "IP:::1"],
    )
    san = _load(result[cert_key]).extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    assert san.get_values_for_type(x509.UniformResourceIdentifier) == ["urn:plant:app"]
    assert san.get_values_for_type(x509.DNSName) == ["host.local"]
    assert san.get_values_for_type(x509.IPAddress) == [ipaddress.ip_address("192.168.1.10"), ipaddress.ip_address("::1")]


def test_invalid_ip_san_returns_error(tmp_path: Path, ca_folder: Path) -> None:
    result = create_server_certificate(tmp_path, ca_folder, san_list=["IP:999.1.1.1"])
    assert not result["success"]
    assert "999.1.1.1" in result["error"]


@pytest.mark.parametrize(
    ("export_format", "extension", "is_pem"),
    [("PEM", ".pem", True), ("PEM", ".crt", True), ("DER", ".cer", False), ("DER", ".crt", False), ("DER", None, False)],
)
def test_export_formats(export_format: str, extension: str | None, is_pem: bool, tmp_path: Path, ca_folder: Path) -> None:
    result = create_server_certificate(tmp_path, ca_folder, export_format=export_format, cert_extension=extension)
    assert result["success"], result["error"]
    path = Path(result["server_cert_path"])
    assert path.suffix == (extension or ".cer")
    assert path.read_bytes().startswith(b"-----BEGIN CERTIFICATE-----") is is_pem
    _load(str(path))
    assert Path(result["server_key_path"]).read_bytes().startswith(b"-----BEGIN PRIVATE KEY-----")


@pytest.mark.parametrize("extension", [".der", ".txt", ".p12"])
def test_unsupported_extension_is_rejected(extension: str, tmp_path: Path, ca_folder: Path) -> None:
    assert not create_server_certificate(tmp_path, ca_folder, cert_extension=extension)["success"]


def test_unknown_export_format_is_rejected(tmp_path: Path, ca_folder: Path) -> None:
    assert not create_server_certificate(tmp_path, ca_folder, export_format="P12", cert_extension=".pem")["success"]


@pytest.mark.parametrize("name", ["", "..", "../evil", "a/b", "a\\b", "x..y"])
def test_unsafe_certificate_names_are_rejected(name: str, tmp_path: Path, ca_folder: Path) -> None:
    with pytest.raises(ValueError):
        validate_certificate_name(name)
    assert not create_client_certificate(tmp_path, ca_folder, certificate_name=name)["success"]


@pytest.mark.parametrize("kind", ["server", "client"])
def test_overwrite_false_keeps_existing_files(kind: str, tmp_path: Path, ca_folder: Path) -> None:
    _, _, cert_key, _, _ = CREATORS[kind]
    first = _create(kind, tmp_path, ca_folder, certificate_name="same")
    original = Path(first[cert_key]).read_bytes()

    second = _create(kind, tmp_path, ca_folder, certificate_name="same", overwrite=False)

    assert not second["success"]
    assert "already exists" in second["error"]
    assert Path(first[cert_key]).read_bytes() == original


def test_missing_ca_returns_error(tmp_path: Path) -> None:
    result = create_server_certificate(tmp_path / "out", tmp_path / "no_ca")
    assert not result["success"]
    assert "CA files not found" in result["error"]


@pytest.mark.parametrize("key_size", [2048, 4096])
def test_key_sizes(key_size: int, tmp_path: Path, ca_folder: Path) -> None:
    result = create_client_certificate(tmp_path, ca_folder, key_size=key_size)
    assert _load(result["client_cert_path"]).public_key().key_size == key_size


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX permissions only")
def test_private_key_is_owner_only(tmp_path: Path, ca_folder: Path) -> None:
    result = create_server_certificate(tmp_path, ca_folder)
    assert os.stat(result["server_key_path"]).st_mode & 0o077 == 0

"""Tests for signing device certificate requests (CSR)."""

from __future__ import annotations

import ipaddress
from pathlib import Path

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from opcuacertmanager.core.ca import create_ca
from opcuacertmanager.core.csr import csr_problems, inspect_csr, load_csr, sign_csr
from opcuacertmanager.utils.cert_export import load_certificate, same_public_key


def _write_csr(
    path: Path,
    san: list[x509.GeneralName] | None = None,
    key=None,
    common_name: str = "plc-1",
    der: bool = False,
) -> tuple[Path, object]:
    key = key or rsa.generate_private_key(public_exponent=65537, key_size=2048)
    builder = x509.CertificateSigningRequestBuilder().subject_name(
        x509.Name(
            [
                x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Plant"),
                x509.NameAttribute(NameOID.COMMON_NAME, common_name),
            ]
        )
    )
    if san is None:
        san = [
            x509.UniformResourceIdentifier("urn:plc-1:vendor:app"),
            x509.DNSName("plc-1.local"),
            x509.IPAddress(ipaddress.ip_address("10.0.0.5")),
        ]
    if san:
        builder = builder.add_extension(x509.SubjectAlternativeName(san), critical=False)
    # A request may ask for extensions the CA decides; they must be ignored.
    builder = builder.add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
    csr = builder.sign(key, hashes.SHA256())
    encoding = serialization.Encoding.DER if der else serialization.Encoding.PEM
    path.write_bytes(csr.public_bytes(encoding))
    return path, key


def test_server_request_is_signed_with_the_opc_ua_profile(
    tmp_path: Path, ca_folder: Path, ca_cert: x509.Certificate
) -> None:
    csr_path, key = _write_csr(tmp_path / "plc.csr")
    result = sign_csr(csr_path, tmp_path / "out", ca_folder, "server")

    assert result["success"], result["error"]
    assert result["warnings"] == []
    assert result["key_path"] is None
    assert sorted(path.name for path in (tmp_path / "out").iterdir()) == ["plc-1.pem"]
    cert = load_certificate(result["cert_path"])
    cert.verify_directly_issued_by(ca_cert)
    assert same_public_key(cert.public_key(), key.public_key())
    assert cert.subject == load_csr(csr_path).subject
    assert not cert.extensions.get_extension_for_class(x509.BasicConstraints).value.ca
    usage = cert.extensions.get_extension_for_class(x509.KeyUsage).value
    assert usage.key_encipherment and not usage.key_cert_sign
    assert list(cert.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value) == [
        ExtendedKeyUsageOID.SERVER_AUTH,
        ExtendedKeyUsageOID.CLIENT_AUTH,
    ]
    san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    assert san.get_values_for_type(x509.UniformResourceIdentifier) == ["urn:plc-1:vendor:app"]
    assert san.get_values_for_type(x509.DNSName) == ["plc-1.local"]


def test_der_ecc_request_as_client(tmp_path: Path) -> None:
    assert create_ca(tmp_path / "ca", key_type="nistP384")["success"]
    csr_path, _ = _write_csr(tmp_path / "hmi.der", key=ec.generate_private_key(ec.SECP384R1()), der=True)
    result = sign_csr(
        csr_path, tmp_path / "out", tmp_path / "ca", "client", export_format="DER", certificate_name="hmi"
    )
    assert result["success"], result["error"]
    assert result["warnings"] == []
    cert = load_certificate(result["cert_path"])
    assert Path(result["cert_path"]).name == "hmi.cer"
    assert isinstance(cert.signature_hash_algorithm, hashes.SHA384)
    assert not cert.extensions.get_extension_for_class(x509.KeyUsage).value.key_encipherment


def test_user_request_drops_the_san(tmp_path: Path, ca_folder: Path) -> None:
    csr_path, _ = _write_csr(tmp_path / "user.csr", common_name="operator1")
    result = sign_csr(csr_path, tmp_path / "out", ca_folder, "user")
    assert result["success"], result["error"]
    assert "SAN" in result["warnings"][0]
    cert = load_certificate(result["cert_path"])
    with pytest.raises(x509.ExtensionNotFound):
        cert.extensions.get_extension_for_class(x509.SubjectAlternativeName)


@pytest.mark.parametrize(
    "san",
    [
        [x509.DNSName("plc-1.local")],
        [x509.UniformResourceIdentifier("urn:a"), x509.UniformResourceIdentifier("urn:b")],
        [],
    ],
)
def test_application_requests_need_one_uri(tmp_path: Path, ca_folder: Path, san: list) -> None:
    csr_path, _ = _write_csr(tmp_path / "bad.csr", san=san)
    assert csr_problems(load_csr(csr_path), "server")
    result = sign_csr(csr_path, tmp_path / "out", ca_folder, "client")
    assert not result["success"]
    assert "exactly one ApplicationUri" in result["error"]
    assert not (tmp_path / "out").exists()


def test_rejected_requests(tmp_path: Path, ca_folder: Path) -> None:
    garbage = tmp_path / "garbage.csr"
    garbage.write_bytes(b"not a request")
    assert "not a certificate signing request" in sign_csr(garbage, tmp_path, ca_folder)["error"]

    csr_path, _ = _write_csr(tmp_path / "p521.csr", key=ec.generate_private_key(ec.SECP521R1()))
    assert "not used by OPC UA" in sign_csr(csr_path, tmp_path, ca_folder)["error"]
    assert "secp521r1" in inspect_csr(load_csr(csr_path)).key

    csr_path, _ = _write_csr(tmp_path / "plc.csr")
    assert "certificate type" in sign_csr(csr_path, tmp_path, ca_folder, "router")["error"]
    assert "greater than zero" in sign_csr(csr_path, tmp_path, ca_folder, validity_days=0)["error"]
    assert sign_csr(csr_path, tmp_path / "out", ca_folder)["success"]
    again = sign_csr(csr_path, tmp_path / "out", ca_folder, overwrite=False)
    assert "already exists" in again["error"]


def test_inspect_csr(tmp_path: Path) -> None:
    csr_path, _ = _write_csr(tmp_path / "plc.csr")
    info = inspect_csr(load_csr(csr_path))
    assert info.common_name == "plc-1"
    assert info.key == "RSA 2048"
    assert info.san_list == ["URI:urn:plc-1:vendor:app", "DNS:plc-1.local", "IP:10.0.0.5"]
    assert "O=Plant" in info.subject


def test_tampered_request_is_rejected(tmp_path: Path) -> None:
    csr_path, _ = _write_csr(tmp_path / "plc.csr", der=True)
    data = bytearray(csr_path.read_bytes())
    index = bytes(data).index(b"plc-1")
    data[index] = ord("x")  # change the subject after signing
    csr_path.write_bytes(bytes(data))
    with pytest.raises(ValueError, match="not valid"):
        load_csr(csr_path)

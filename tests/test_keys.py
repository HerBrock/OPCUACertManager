"""Tests for RSA and ECC key types (OPC UA RSA and ECC security policies)."""

from __future__ import annotations

from pathlib import Path

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.hazmat.primitives.serialization import pkcs12

from opcuacertmanager.core import keys
from opcuacertmanager.core.batch_generator import BatchGenerator, CertType
from opcuacertmanager.core.ca import ca_key_type, create_ca, load_crl, revoke_certificate
from opcuacertmanager.core.client_cert import create_client_certificate
from opcuacertmanager.core.server_cert import create_server_certificate
from opcuacertmanager.utils.cert_export import load_certificate, load_private_key

URI = "URI:urn:plant:app"
CURVE_HASH = {
    "nistP256": hashes.SHA256,
    "nistP384": hashes.SHA384,
    "brainpoolP256r1": hashes.SHA256,
    "brainpoolP384r1": hashes.SHA384,
}


def _ecc_ca(folder: Path, curve: str, **kwargs) -> Path:
    result = create_ca(folder, key_type=curve, common_name=f"{curve} CA", country_name="AR", **kwargs)
    assert result["success"], result["error"]
    return folder


@pytest.mark.parametrize("curve", list(keys.ECC_CURVES))
def test_ecc_ca_and_server_certificate(curve: str, tmp_path: Path) -> None:
    ca_folder = _ecc_ca(tmp_path / "ca", curve)
    ca_cert = load_certificate(ca_folder / "ca_cert.pem")
    assert isinstance(ca_cert.public_key(), ec.EllipticCurvePublicKey)
    assert isinstance(ca_cert.signature_hash_algorithm, CURVE_HASH[curve])
    assert ca_key_type(ca_folder) == (curve, 0)

    result = create_server_certificate(
        tmp_path / "server", ca_folder, key_type=curve, san_list=[URI, "DNS:host"], certificate_name="s"
    )
    assert result["success"], result["error"]
    assert result["warnings"] == []
    cert = load_certificate(result["cert_path"])
    cert.verify_directly_issued_by(ca_cert)
    assert keys.key_type_of(cert.public_key()) == (curve, 0)
    assert isinstance(cert.signature_hash_algorithm, CURVE_HASH[curve])

    # OPC 10000-6 Table 50: ECC keys carry digitalSignature only.
    usage = cert.extensions.get_extension_for_class(x509.KeyUsage)
    assert usage.critical and usage.value.digital_signature
    assert not usage.value.content_commitment
    assert not usage.value.key_encipherment and not usage.value.data_encipherment
    assert isinstance(load_private_key(result["key_path"]), ec.EllipticCurvePrivateKey)


def test_rsa_3072_is_offered(tmp_path: Path, ca_folder: Path) -> None:
    result = create_client_certificate(tmp_path / "client", ca_folder, key_size=3072, san_list=[URI])
    assert result["success"], result["error"]
    key = load_certificate(result["cert_path"]).public_key()
    assert isinstance(key, rsa.RSAPublicKey) and key.key_size == 3072


def test_ecc_certificate_under_rsa_ca_warns(tmp_path: Path, ca_folder: Path) -> None:
    result = create_server_certificate(tmp_path / "server", ca_folder, key_type="nistP256", san_list=[URI])
    assert result["success"], result["error"]
    assert len(result["warnings"]) == 1
    assert "same key type" in result["warnings"][0]


def test_rsa_certificate_under_ecc_ca_warns(tmp_path: Path) -> None:
    ca_folder = _ecc_ca(tmp_path / "ca", "nistP384")
    result = create_client_certificate(tmp_path / "client", ca_folder, san_list=[URI])
    assert result["success"], result["error"]
    assert "ECC nistP384 CA" in result["warnings"][0]


def test_curve_mismatch_warns(tmp_path: Path) -> None:
    ca_folder = _ecc_ca(tmp_path / "ca", "nistP256")
    result = create_server_certificate(tmp_path / "server", ca_folder, key_type="brainpoolP256r1", san_list=[URI])
    assert result["success"], result["error"]
    assert result["warnings"]


def test_ecc_pfx_password_and_crl(tmp_path: Path) -> None:
    ca_folder = _ecc_ca(tmp_path / "ca", "nistP256", key_password="ca-password")
    result = create_server_certificate(
        tmp_path / "server",
        ca_folder,
        key_type="nistP256",
        san_list=[URI],
        ca_password="ca-password",
        key_password="key-password",
        create_pfx=True,
        pfx_password="pfx-password",
    )
    assert result["success"], result["error"]
    bundle = pkcs12.load_pkcs12(Path(result["pfx_path"]).read_bytes(), b"pfx-password")
    assert isinstance(bundle.key, ec.EllipticCurvePrivateKey)

    cert = load_certificate(result["cert_path"])
    revoke_certificate(ca_folder, cert, "ca-password")
    crl = load_crl(ca_folder)
    assert crl is not None and crl.get_revoked_certificate_by_serial_number(cert.serial_number)
    assert crl.is_signature_valid(load_certificate(ca_folder / "ca_cert.pem").public_key())


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2048", ("RSA", 2048)),
        (4096, ("RSA", 4096)),
        ("RSA 3072", ("RSA", 3072)),
        ("ECC nistP256", ("nistP256", 0)),
        ("brainpoolp384r1", ("brainpoolP384r1", 0)),
        (" nistP384 ", ("nistP384", 0)),
    ],
)
def test_parse_key_label(text: str | int, expected: tuple[str, int]) -> None:
    assert keys.parse_key_label(text) == expected
    assert keys.parse_key_label(keys.key_label(*expected)) == expected


@pytest.mark.parametrize("text", ["1024", "RSA nistP256", "ECC 2048", "secp521r1", "", "RSA"])
def test_parse_key_label_rejects(text: str) -> None:
    with pytest.raises(ValueError):
        keys.parse_key_label(text)


def test_unknown_key_type_is_rejected(tmp_path: Path) -> None:
    assert "Key type" in create_ca(tmp_path / "ca", key_type="secp521r1")["error"]


def test_key_type_of_rejects_other_curves() -> None:
    with pytest.raises(ValueError):
        keys.key_type_of(ec.generate_private_key(ec.SECP521R1()))


def test_ca_key_type_without_ca(tmp_path: Path) -> None:
    assert ca_key_type(tmp_path) is None


def test_batch_rows_with_ecc_curves(project: Path, write_csv) -> None:
    ca_folder = _ecc_ca(project / "certs" / "ca", "nistP256")
    csv_path = write_csv(
        "Ecc_A;AR;BA;CS;Co;a.local;URI:urn:a;365;nistP256",
        "Ecc_B;AR;BA;CS;Co;b.local;URI:urn:b;365;ECC nistP256",
        "Bad;AR;BA;CS;Co;c.local;URI:urn:c;365;secp521r1",
    )
    generator = BatchGenerator(project, ca_folder, project / "certs" / "server", CertType.SERVER)
    count, errors = generator.load_from_csv(csv_path)
    assert count == 2
    assert "ECC curve" in errors[0].errors[0]
    results = generator.generate_all()
    assert all(result.success for result in results), [result.error for result in results]
    for result in results:
        assert keys.key_type_of(load_certificate(result.file_path).public_key()) == ("nistP256", 0)


def test_batch_reports_key_type_mismatch(project: Path, ca_folder: Path, write_csv) -> None:
    generator = BatchGenerator(project, ca_folder, project / "certs" / "server", CertType.SERVER)
    generator.load_from_csv(write_csv("Ecc_A;AR;BA;CS;Co;a.local;URI:urn:a;365;nistP384"))
    [result] = generator.generate_all()
    assert result.success, result.error
    assert result.warnings and "same key type" in result.warnings[0]

"""Tests for creating a project from an existing CA (docs/CA_IMPORT_SPEC.md)."""

from __future__ import annotations

import shutil
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID

from opcuacertmanager.core.ca import (
    create_ca,
    load_ca,
    load_crl,
    load_root_ca_certificate,
    revoke_certificate,
)
from opcuacertmanager.core.ca_import import (
    import_ca,
    inspect_ca,
    load_any_private_key,
    read_ca_source,
    record_imported_ca,
)
from opcuacertmanager.core.project_manager import get_certificate_log, load_project_config
from opcuacertmanager.core.server_cert import create_server_certificate
from opcuacertmanager.utils.cert_export import (
    PasswordRequiredError,
    is_private_key_encrypted,
    load_certificate,
    load_private_key,
)

SOURCE_PASSWORD = "source-password"
PROJECT_PASSWORD = "project-password"
ROOT_PASSWORD = "root-password"


@pytest.fixture
def root_ca(tmp_path: Path) -> Path:
    """An existing self-signed CA made elsewhere, with an encrypted PKCS#8 key."""
    folder = tmp_path / "existing"
    result = create_ca(
        folder,
        common_name="Customer CA",
        country_name="DE",
        state_name="Bavaria",
        locality_name="Munich",
        organization_name="Customer GmbH",
        key_password=SOURCE_PASSWORD,
    )
    assert result["success"], result["error"]
    return folder


@pytest.fixture
def corporate(tmp_path: Path) -> dict[str, Path]:
    """A corporate PKI: a root kept offline and an intermediate CA handed to us."""
    usb = tmp_path / "corporate-usb"
    usb.mkdir()
    folder = tmp_path / "corporate"
    result = create_ca(
        folder,
        common_name="Corp Issuing CA",
        two_level=True,
        key_password=SOURCE_PASSWORD,
        root_key_folder=usb,
        root_key_password=ROOT_PASSWORD,
    )
    assert result["success"], result["error"]
    return {
        "cert": folder / "ca_cert.pem",
        "key": folder / "ca_key.pem",
        "root": folder / "root" / "root_ca_cert.pem",
        "root_crl": folder / "root" / "root_ca_crl.crl",
        "crl": folder / "ca_crl.pem",
    }


def _import(tmp_path: Path, **arguments: object) -> dict:
    return import_ca(tmp_path / "project" / "certs" / "ca", **arguments)


# ----------------------------------------------------------- formats


def test_import_a_root_ca_from_pem(tmp_path: Path, root_ca: Path) -> None:
    result = _import(
        tmp_path,
        cert_path=root_ca / "ca_cert.pem",
        key_path=root_ca / "ca_key.pem",
        source_password=SOURCE_PASSWORD,
        key_password=PROJECT_PASSWORD,
    )
    assert result["success"], result["error"]
    assert result["kind"] == "root"
    assert result["warnings"] == []
    assert result["files"] == ["ca_cert.pem", "ca_key.pem"]
    ca = tmp_path / "project" / "certs" / "ca"
    _key, cert = load_ca(ca, PROJECT_PASSWORD)
    assert cert == load_certificate(root_ca / "ca_cert.pem")
    assert is_private_key_encrypted(ca / "ca_key.pem")
    with pytest.raises(ValueError):
        load_private_key(ca / "ca_key.pem", SOURCE_PASSWORD)  # re-encrypted with the project password
    assert load_root_ca_certificate(ca) is None
    crl = load_crl(ca)
    assert crl is not None and crl.is_signature_valid(cert.public_key())
    # The source was not touched.
    assert load_private_key(root_ca / "ca_key.pem", SOURCE_PASSWORD)


def test_import_der_files_and_pkcs1_keys(tmp_path: Path, root_ca: Path) -> None:
    key = load_private_key(root_ca / "ca_key.pem", SOURCE_PASSWORD)
    cert = load_certificate(root_ca / "ca_cert.pem")
    der_cert = tmp_path / "ca.cer"
    der_cert.write_bytes(cert.public_bytes(serialization.Encoding.DER))
    der_key = tmp_path / "ca.der"
    der_key.write_bytes(
        key.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    )
    legacy_key = tmp_path / "legacy.key"
    legacy_key.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.TraditionalOpenSSL,
            serialization.BestAvailableEncryption(SOURCE_PASSWORD.encode()),
        )
    )
    assert b"Proc-Type: 4,ENCRYPTED" in legacy_key.read_bytes()
    assert is_private_key_encrypted(legacy_key)
    with pytest.raises(PasswordRequiredError):
        load_any_private_key(legacy_key)

    first = import_ca(tmp_path / "a", cert_path=der_cert, key_path=der_key)
    second = import_ca(tmp_path / "b", cert_path=der_cert, key_path=legacy_key, source_password=SOURCE_PASSWORD)
    assert first["success"], first["error"]
    assert second["success"], second["error"]


def test_import_an_intermediate_ca_from_a_pfx_with_its_chain(tmp_path: Path, corporate: dict[str, Path]) -> None:
    key = load_private_key(corporate["key"], SOURCE_PASSWORD)
    cert = load_certificate(corporate["cert"])
    root = load_certificate(corporate["root"])
    pfx = tmp_path / "corp.pfx"
    pfx.write_bytes(
        pkcs12.serialize_key_and_certificates(
            b"Corp", key, cert, [root], serialization.BestAvailableEncryption(SOURCE_PASSWORD.encode())
        )
    )
    result = _import(
        tmp_path,
        cert_path=pfx,
        source_password=SOURCE_PASSWORD,
        key_password=PROJECT_PASSWORD,
        root_crl_path=corporate["root_crl"],
    )
    assert result["success"], result["error"]
    assert result["kind"] == "intermediate"
    assert result["root_subject"].endswith("CN=Corp Issuing CA Root")
    assert result["warnings"] == []
    ca = tmp_path / "project" / "certs" / "ca"
    assert load_root_ca_certificate(ca) == root
    assert (ca / "ca_chain.pem").read_bytes().count(b"BEGIN CERTIFICATE") == 2
    assert load_crl(ca / "root", "root_ca") is not None
    assert not list(ca.rglob("*root*key*"))  # the corporate root key never comes in


def test_certificates_from_an_imported_intermediate_chain_to_the_corporate_root(
    tmp_path: Path, corporate: dict[str, Path]
) -> None:
    result = _import(
        tmp_path,
        cert_path=corporate["cert"],
        key_path=corporate["key"],
        source_password=SOURCE_PASSWORD,
        root_cert_path=corporate["root"],
        root_crl_path=corporate["root_crl"],
    )
    assert result["success"], result["error"]
    ca = tmp_path / "project" / "certs" / "ca"
    server = create_server_certificate(tmp_path / "server", ca, common_name="plc", san_list=["URI:urn:plc:app"])
    assert server["success"], server["error"]
    load_certificate(server["cert_path"]).verify_directly_issued_by(load_certificate(corporate["cert"]))
    if shutil.which("openssl"):
        verify = subprocess.run(
            [
                "openssl",
                "verify",
                "-CAfile",
                str(corporate["root"]),
                "-untrusted",
                str(ca / "ca_cert.pem"),
                server["cert_path"],
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert verify.returncode == 0, verify.stdout + verify.stderr


def test_import_an_ecc_ca(tmp_path: Path) -> None:
    source = tmp_path / "ecc"
    assert create_ca(source, key_type="nistP384")["success"]
    result = _import(tmp_path, cert_path=source / "ca_cert.pem", key_path=source / "ca_key.pem")
    assert result["success"], result["error"]


# ----------------------------------------------------------- CRL


def test_existing_crl_keeps_its_entries_and_numbering(tmp_path: Path, root_ca: Path) -> None:
    issued = create_server_certificate(
        tmp_path / "old-server", root_ca, common_name="old", san_list=["URI:urn:old:app"], ca_password=SOURCE_PASSWORD
    )
    revoke_certificate(root_ca, load_certificate(issued["cert_path"]), SOURCE_PASSWORD)
    revoke_certificate(
        root_ca,
        load_certificate(
            create_server_certificate(
                tmp_path / "old-2",
                root_ca,
                common_name="old2",
                san_list=["URI:urn:old2:app"],
                ca_password=SOURCE_PASSWORD,
            )["cert_path"]
        ),
        SOURCE_PASSWORD,
    )
    old_crl = load_crl(root_ca)
    old_number = old_crl.extensions.get_extension_for_class(x509.CRLNumber).value.crl_number
    der_crl = tmp_path / "old.crl"
    der_crl.write_bytes(old_crl.public_bytes(serialization.Encoding.DER))

    result = _import(
        tmp_path,
        cert_path=root_ca / "ca_cert.pem",
        key_path=root_ca / "ca_key.pem",
        source_password=SOURCE_PASSWORD,
        crl_path=der_crl,
    )
    assert result["success"], result["error"]
    new_crl = load_crl(tmp_path / "project" / "certs" / "ca")
    assert new_crl.extensions.get_extension_for_class(x509.CRLNumber).value.crl_number == old_number + 1
    assert {entry.serial_number for entry in new_crl} == {entry.serial_number for entry in old_crl}
    assert len(list(new_crl)) == 2


# ----------------------------------------------------------- blocking rules


def _self_signed(
    tmp_path: Path,
    name: str,
    key: rsa.RSAPrivateKey | ec.EllipticCurvePrivateKey | None = None,
    ca: bool = True,
    days: int = 3650,
    start: datetime | None = None,
    usage: x509.KeyUsage | None = None,
) -> tuple[Path, Path]:
    key = key or rsa.generate_private_key(65537, 2048)
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
    start = start or datetime.now(UTC) - timedelta(minutes=5)
    builder = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(start)
        .not_valid_after(start + timedelta(days=days))
        .add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True)
    )
    if usage is not None:
        builder = builder.add_extension(usage, critical=True)
    cert = builder.sign(key, hashes.SHA256())
    cert_path, key_path = tmp_path / f"{name}.pem", tmp_path / f"{name}_key.pem"
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(
        key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    )
    return cert_path, key_path


SIGN_ONLY = x509.KeyUsage(
    digital_signature=True,
    content_commitment=False,
    key_encipherment=False,
    data_encipherment=False,
    key_agreement=False,
    key_cert_sign=False,
    crl_sign=True,
    encipher_only=False,
    decipher_only=False,
)
CERT_SIGN_ONLY = x509.KeyUsage(
    digital_signature=True,
    content_commitment=False,
    key_encipherment=False,
    data_encipherment=False,
    key_agreement=False,
    key_cert_sign=True,
    crl_sign=False,
    encipher_only=False,
    decipher_only=False,
)


@pytest.mark.parametrize(
    ("options", "message"),
    [
        ({"ca": False}, "not a CA"),
        ({"usage": SIGN_ONLY}, "keyCertSign"),
        ({"days": 10, "start": datetime.now(UTC) - timedelta(days=20)}, "expired"),
        ({"start": datetime.now(UTC) + timedelta(days=2)}, "not valid yet"),
        ({"key": rsa.generate_private_key(65537, 1024)}, "1024-bit RSA"),
        ({"key": ec.generate_private_key(ec.SECP521R1())}, "not used by OPC UA"),
    ],
)
def test_blocking_rules(tmp_path: Path, options: dict, message: str) -> None:
    cert, key = _self_signed(tmp_path, "bad", **options)
    result = _import(tmp_path, cert_path=cert, key_path=key)
    assert not result["success"]
    assert message in result["error"]
    assert not (tmp_path / "project").exists()


def test_key_must_match_the_certificate(tmp_path: Path, root_ca: Path) -> None:
    _cert, other_key = _self_signed(tmp_path, "other")
    result = _import(tmp_path, cert_path=root_ca / "ca_cert.pem", key_path=other_key)
    assert "does not belong" in result["error"]


def test_intermediate_needs_its_root(tmp_path: Path, corporate: dict[str, Path], root_ca: Path) -> None:
    common = {"cert_path": corporate["cert"], "key_path": corporate["key"], "source_password": SOURCE_PASSWORD}
    assert "choose the root CA certificate" in _import(tmp_path, **common)["error"]
    wrong = _import(tmp_path, root_cert_path=root_ca / "ca_cert.pem", **common)
    assert "did not sign this CA" in wrong["error"]


def test_crls_must_be_signed_by_their_ca(tmp_path: Path, root_ca: Path, corporate: dict[str, Path]) -> None:
    result = _import(
        tmp_path,
        cert_path=root_ca / "ca_cert.pem",
        key_path=root_ca / "ca_key.pem",
        source_password=SOURCE_PASSWORD,
        crl_path=corporate["crl"],
    )
    assert "CRL was not signed by this CA" in result["error"]
    result = _import(
        tmp_path,
        cert_path=corporate["cert"],
        key_path=corporate["key"],
        source_password=SOURCE_PASSWORD,
        root_cert_path=corporate["root"],
        root_crl_path=root_ca / "ca_crl.pem",
    )
    assert "root CRL was not signed" in result["error"]


def test_passwords_are_checked(tmp_path: Path, root_ca: Path) -> None:
    common = {"cert_path": root_ca / "ca_cert.pem", "key_path": root_ca / "ca_key.pem"}
    assert "protected by a password" in _import(tmp_path, **common)["error"]
    assert "wrong password" in _import(tmp_path, source_password="nope-nope", **common)["error"]
    short = _import(tmp_path, source_password=SOURCE_PASSWORD, key_password="short", **common)
    assert "at least 8" in short["error"]


def test_an_existing_ca_is_never_replaced(tmp_path: Path, root_ca: Path, ca_folder: Path) -> None:
    before = (ca_folder / "ca_cert.pem").read_bytes()
    result = import_ca(
        ca_folder, cert_path=root_ca / "ca_cert.pem", key_path=root_ca / "ca_key.pem", source_password=SOURCE_PASSWORD
    )
    assert "immutable" in result["error"]
    assert (ca_folder / "ca_cert.pem").read_bytes() == before


# ----------------------------------------------------------- warnings


def test_warnings_do_not_block(tmp_path: Path) -> None:
    cert, key = _self_signed(tmp_path, "weak", days=200, usage=CERT_SIGN_ONLY)
    result = _import(tmp_path, cert_path=cert, key_path=key)
    assert result["success"], result["error"]
    text = " ".join(result["warnings"])
    assert "expires on" in text
    assert "cRLSign" in text


def test_sha1_signature_warns(tmp_path: Path, root_ca: Path) -> None:
    # cryptography refuses to sign with SHA-1, so only the reported algorithm is replaced.
    source = read_ca_source(root_ca / "ca_cert.pem", root_ca / "ca_key.pem", SOURCE_PASSWORD)

    real = source.cert

    class Sha1Certificate:
        signature_hash_algorithm = hashes.SHA1()

        def __getattr__(self, name: str) -> object:
            return getattr(real, name)

    source.cert = Sha1Certificate()  # type: ignore[assignment]
    assert any("SHA-1" in warning for warning in inspect_ca(source).warnings)


def test_intermediate_without_root_crl_warns(tmp_path: Path, corporate: dict[str, Path]) -> None:
    result = _import(
        tmp_path,
        cert_path=corporate["cert"],
        key_path=corporate["key"],
        source_password=SOURCE_PASSWORD,
        root_cert_path=corporate["root"],
    )
    assert result["success"], result["error"]
    assert any("root CRL" in warning for warning in result["warnings"])


# ----------------------------------------------------------- project


def test_imported_ca_sets_the_project_defaults_and_log(project: Path, root_ca: Path) -> None:
    result = import_ca(
        project / "certs" / "ca",
        cert_path=root_ca / "ca_cert.pem",
        key_path=root_ca / "ca_key.pem",
        source_password=SOURCE_PASSWORD,
    )
    assert result["success"], result["error"]
    record_imported_ca(project, result)
    config = load_project_config(project)
    assert config["ca_origin"] == "imported"
    assert config["ca_source_files"] == ["ca_cert.pem", "ca_key.pem"]
    assert (config["country"], config["state"], config["locality"]) == ("DE", "Bavaria", "Munich")
    assert config["organization"] == "Customer GmbH"
    assert config["common_name_ca"] == "Customer CA"
    rows = get_certificate_log(project)
    assert [(row["certificate_name"], row["status"]) for row in rows] == [("ca_cert", "imported")]

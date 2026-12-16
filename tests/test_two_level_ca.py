"""Tests for two-level projects: a root CA that signs the intermediate (issuing) CA."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.serialization import pkcs12

from opcuacertmanager.core.ca import (
    ca_chain,
    create_ca,
    load_crl,
    load_root_ca_certificate,
    refresh_crl,
    root_common_name,
)
from opcuacertmanager.core.csr import sign_csr
from opcuacertmanager.core.server_cert import create_server_certificate
from opcuacertmanager.core.user_cert import create_user_certificate
from opcuacertmanager.utils.cert_export import load_certificate
from tests.test_csr import _write_csr

PASSWORD = "ca-password"


@pytest.fixture
def two_level(tmp_path: Path) -> Path:
    folder = tmp_path / "ca"
    result = create_ca(folder, common_name="Plant CA", validity_days=1000, two_level=True, key_password=PASSWORD)
    assert result["success"], result["error"]
    assert result["root_subject"].endswith("CN=Plant CA Root")
    assert result["issuer"] == result["root_subject"]
    return folder


def test_root_signs_the_intermediate(two_level: Path) -> None:
    root = load_root_ca_certificate(two_level)
    intermediate = load_certificate(two_level / "ca_cert.pem")
    assert root is not None
    intermediate.verify_directly_issued_by(root)
    assert root.extensions.get_extension_for_class(x509.BasicConstraints).value.path_length == 1
    assert intermediate.extensions.get_extension_for_class(x509.BasicConstraints).value.path_length == 0
    root_ski = root.extensions.get_extension_for_class(x509.SubjectKeyIdentifier).value.digest
    aki = intermediate.extensions.get_extension_for_class(x509.AuthorityKeyIdentifier).value
    assert aki.key_identifier == root_ski
    assert intermediate.not_valid_after_utc <= root.not_valid_after_utc
    assert (root.not_valid_after_utc - intermediate.not_valid_after_utc).days >= 999  # root lives twice as long
    assert [cert.subject for cert in ca_chain(two_level)] == [intermediate.subject, root.subject]
    chain_file = (two_level / "ca_chain.pem").read_bytes()
    assert chain_file.count(b"BEGIN CERTIFICATE") == 2
    root_crl = load_crl(two_level / "root", "root_ca")
    assert root_crl is not None and root_crl.is_signature_valid(root.public_key())
    assert (two_level / "root" / "root_ca_crl.crl").is_file()


def test_certificates_chain_to_the_root(two_level: Path, tmp_path: Path) -> None:
    result = create_server_certificate(
        tmp_path / "server",
        two_level,
        san_list=["URI:urn:srv:app"],
        ca_password=PASSWORD,
        create_pfx=True,
        pfx_password="pfx-password",
    )
    assert result["success"], result["error"]
    assert result["warnings"] == []
    bundle = pkcs12.load_pkcs12(Path(result["pfx_path"]).read_bytes(), b"pfx-password")
    assert len(bundle.additional_certs) == 2  # intermediate and root
    if shutil.which("openssl"):
        verify = subprocess.run(
            [
                "openssl",
                "verify",
                "-CAfile",
                str(two_level / "root" / "root_ca_cert.pem"),
                "-untrusted",
                str(two_level / "ca_cert.pem"),
                result["cert_path"],
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert verify.returncode == 0, verify.stdout + verify.stderr


def test_refresh_crl_re_signs_both_lists(two_level: Path) -> None:
    refresh_crl(two_level, PASSWORD)
    for folder, prefix in ((two_level, "ca"), (two_level / "root", "root_ca")):
        crl = load_crl(folder, prefix)
        assert crl is not None
        assert crl.extensions.get_extension_for_class(x509.CRLNumber).value.crl_number == 2

    # With the root key moved offline only the intermediate CRL is re-signed.
    (two_level / "root" / "root_ca_key.pem").rename(two_level.parent / "offline_root_key.pem")
    refresh_crl(two_level, PASSWORD)
    assert load_crl(two_level).extensions.get_extension_for_class(x509.CRLNumber).value.crl_number == 3
    root_crl = load_crl(two_level / "root", "root_ca")
    assert root_crl.extensions.get_extension_for_class(x509.CRLNumber).value.crl_number == 2


def test_two_level_ca_is_immutable(two_level: Path) -> None:
    (two_level / "ca_cert.pem").unlink()
    (two_level / "ca_key.pem").unlink()
    result = create_ca(two_level, two_level=True)
    assert "immutable" in result["error"]


def test_ecc_two_level_ca(tmp_path: Path) -> None:
    result = create_ca(tmp_path / "ca", key_type="nistP384", two_level=True)
    assert result["success"], result["error"]
    root = load_root_ca_certificate(tmp_path / "ca")
    intermediate = load_certificate(tmp_path / "ca" / "ca_cert.pem")
    assert isinstance(intermediate.signature_hash_algorithm, hashes.SHA384)
    intermediate.verify_directly_issued_by(root)


def test_single_ca_has_no_root(tmp_path: Path, ca_folder: Path) -> None:
    assert load_root_ca_certificate(ca_folder) is None
    assert len(ca_chain(ca_folder)) == 1
    assert not (ca_folder / "ca_chain.pem").exists()


def test_root_common_name_fits_64_characters() -> None:
    assert root_common_name("Plant CA") == "Plant CA Root"
    assert len(root_common_name("x" * 64)) == 64


def test_failed_input_writes_nothing(tmp_path: Path) -> None:
    result = create_ca(tmp_path / "ca", two_level=True, country_name="ESP")
    assert not result["success"]
    assert not (tmp_path / "ca" / "root").exists()
    assert "at least 8" in create_ca(tmp_path / "ca2", two_level=True, key_password="short")["error"]


def test_signed_requests_and_user_certificates_chain_to_the_root(two_level: Path, tmp_path: Path) -> None:
    root = load_root_ca_certificate(two_level)
    intermediate = load_certificate(two_level / "ca_cert.pem")
    assert root is not None
    intermediate.verify_directly_issued_by(root)

    csr_path, _ = _write_csr(tmp_path / "plc.csr")
    signed = sign_csr(csr_path, tmp_path / "signed", two_level, ca_password=PASSWORD)
    assert signed["success"], signed["error"]
    load_certificate(signed["cert_path"]).verify_directly_issued_by(intermediate)

    user = create_user_certificate(
        tmp_path / "user",
        two_level,
        common_name="operator",
        ca_password=PASSWORD,
        create_pfx=True,
        pfx_password="pfx-password",
    )
    assert user["success"], user["error"]
    load_certificate(user["cert_path"]).verify_directly_issued_by(intermediate)
    bundle = pkcs12.load_pkcs12(Path(user["pfx_path"]).read_bytes(), b"pfx-password")
    assert [c.certificate.subject for c in bundle.additional_certs] == [intermediate.subject, root.subject]

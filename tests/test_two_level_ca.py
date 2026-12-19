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
    move_root_key,
    refresh_crl,
    resign_root_crl,
    root_common_name,
    root_key_in_project,
)
from opcuacertmanager.core.csr import sign_csr
from opcuacertmanager.core.server_cert import create_server_certificate
from opcuacertmanager.core.user_cert import create_user_certificate
from opcuacertmanager.utils.cert_export import load_certificate, load_private_key, same_public_key, write_private_key
from tests.test_csr import _write_csr

PASSWORD = "ca-password"
ROOT_PASSWORD = "root-password"


def _usb(tmp_path: Path) -> Path:
    """A folder outside the project that stands for the USB stick holding the root key."""
    folder = tmp_path / "usb"
    folder.mkdir(exist_ok=True)
    return folder


def _two_level(tmp_path: Path, **options: object) -> dict:
    arguments: dict = {"two_level": True, "root_key_folder": _usb(tmp_path), "root_key_password": ROOT_PASSWORD}
    arguments.update(options)
    return create_ca(tmp_path / "ca", **arguments)


@pytest.fixture
def two_level(tmp_path: Path) -> Path:
    folder = tmp_path / "ca"
    result = _two_level(tmp_path, common_name="Plant CA", validity_days=1000, key_password=PASSWORD)
    assert result["success"], result["error"]
    assert result["root_key_path"] == str(_usb(tmp_path).resolve() / "Plant_CA_root_ca_key.pem")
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


def test_root_key_never_stays_in_the_project(two_level: Path, tmp_path: Path) -> None:
    assert not root_key_in_project(two_level)
    assert sorted(path.name for path in (two_level / "root").iterdir()) == [
        "root_ca_cert.pem",
        "root_ca_crl.crl",
        "root_ca_crl.pem",
    ]
    assert not list(two_level.rglob("*root*key*"))
    root_key = _usb(tmp_path) / "Plant_CA_root_ca_key.pem"
    assert b"ENCRYPTED PRIVATE KEY" in root_key.read_bytes()
    assert b"ENCRYPTED PRIVATE KEY" in (two_level / "ca_key.pem").read_bytes()
    with pytest.raises(ValueError):
        load_private_key(root_key, PASSWORD)  # the issuing CA's password does not open the root key
    assert load_private_key(root_key, ROOT_PASSWORD)


def test_refresh_crl_re_signs_the_issuing_crl_and_the_root_key_re_signs_the_root_crl(
    two_level: Path, tmp_path: Path
) -> None:
    refresh_crl(two_level, PASSWORD)
    assert load_crl(two_level).extensions.get_extension_for_class(x509.CRLNumber).value.crl_number == 2
    root_crl = load_crl(two_level / "root", "root_ca")
    assert root_crl.extensions.get_extension_for_class(x509.CRLNumber).value.crl_number == 1

    root_key = _usb(tmp_path) / "Plant_CA_root_ca_key.pem"
    resign_root_crl(two_level, root_key, ROOT_PASSWORD)
    root_crl = load_crl(two_level / "root", "root_ca")
    assert root_crl.extensions.get_extension_for_class(x509.CRLNumber).value.crl_number == 2
    assert root_crl.is_signature_valid(load_root_ca_certificate(two_level).public_key())
    with pytest.raises(ValueError):
        resign_root_crl(two_level, root_key, "wrong-password")
    with pytest.raises(ValueError, match="not the key"):
        resign_root_crl(two_level, two_level / "ca_key.pem", PASSWORD)


@pytest.mark.parametrize(
    ("options", "message"),
    [
        ({"root_key_folder": None}, "folder outside the project"),
        ({"root_key_password": None}, "needs a password"),
        ({"root_key_password": "short"}, "at least 8"),
        ({"key_password": ROOT_PASSWORD}, "different passwords"),
    ],
)
def test_two_level_ca_needs_a_separate_root_key_and_password(tmp_path: Path, options: dict, message: str) -> None:
    result = _two_level(tmp_path, **{"key_password": PASSWORD, **options})
    assert not result["success"]
    assert message in result["error"]
    assert not (tmp_path / "ca").exists() or not any((tmp_path / "ca").iterdir())
    assert not any(_usb(tmp_path).iterdir())


def test_root_key_folder_must_be_outside_the_project(project: Path) -> None:
    inside = project / "keys"
    inside.mkdir()
    result = create_ca(
        project / "certs" / "ca",
        two_level=True,
        root_key_folder=inside,
        root_key_password=ROOT_PASSWORD,
        key_password=PASSWORD,
    )
    assert "outside the project" in result["error"]


def test_an_existing_root_key_is_never_overwritten(tmp_path: Path) -> None:
    existing = _usb(tmp_path) / "Plant_CA_root_ca_key.pem"
    existing.write_text("another project's root key")
    result = _two_level(tmp_path, common_name="Plant CA", key_password=PASSWORD)
    assert "already exists" in result["error"]
    assert existing.read_text() == "another project's root key"


def test_root_key_of_a_1_0_0_project_is_moved_out(tmp_path: Path) -> None:
    # Projects made by 1.0.0 kept the root key next to the CA, with the same password.
    result = _two_level(tmp_path, common_name="Old Plant", key_password=PASSWORD)
    assert result["success"], result["error"]
    ca = tmp_path / "ca"
    Path(result["root_key_path"]).rename(ca / "root" / "root_ca_key.pem")
    old = load_private_key(ca / "root" / "root_ca_key.pem", ROOT_PASSWORD)
    write_private_key(old, ca / "root" / "root_ca_key.pem", PASSWORD)
    assert root_key_in_project(ca)

    with pytest.raises(ValueError, match="different passwords"):
        move_root_key(ca, _usb(tmp_path), PASSWORD, PASSWORD)
    assert root_key_in_project(ca)
    moved = move_root_key(ca, _usb(tmp_path), PASSWORD, ROOT_PASSWORD)
    assert not root_key_in_project(ca)
    assert moved["root_key_path"].endswith("Old_Plant_root_ca_key.pem")
    assert same_public_key(load_private_key(moved["root_key_path"], ROOT_PASSWORD).public_key(), old.public_key())


def test_two_level_ca_is_immutable(two_level: Path) -> None:
    (two_level / "ca_cert.pem").unlink()
    (two_level / "ca_key.pem").unlink()
    result = create_ca(two_level, two_level=True)
    assert "immutable" in result["error"]


def test_ecc_two_level_ca(tmp_path: Path) -> None:
    result = _two_level(tmp_path, key_type="nistP384")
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
    result = _two_level(tmp_path, country_name="ESP")
    assert not result["success"]
    assert not (tmp_path / "ca" / "root").exists()
    assert not any(_usb(tmp_path).iterdir())
    assert "at least 8" in _two_level(tmp_path, key_password="short")["error"]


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

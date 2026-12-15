"""Tests for OPC UA user certificates (OPC 10000-6, Table 51)."""

from __future__ import annotations

from pathlib import Path

import pytest
from cryptography import x509
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from opcuacertmanager.core import inventory
from opcuacertmanager.core.batch_generator import BatchGenerator, CertType
from opcuacertmanager.core.project_manager import get_certificate_log
from opcuacertmanager.core.user_cert import create_user_certificate
from opcuacertmanager.utils.cert_export import load_certificate

HEADER = "cert_name;Type;Country;State/Province;Locality;Organization;CN;SAN;Validity days;key size"


def test_user_certificate_profile(tmp_path: Path, ca_folder: Path, ca_cert: x509.Certificate) -> None:
    result = create_user_certificate(
        tmp_path / "user", ca_folder, common_name="operator1", organization_name="Plant", certificate_name="op1"
    )
    assert result["success"], result["error"]
    assert result["warnings"] == []
    assert result["user_cert_path"] == result["cert_path"]
    cert = load_certificate(result["cert_path"])
    cert.verify_directly_issued_by(ca_cert)

    assert cert.subject.get_attributes_for_oid(NameOID.COMMON_NAME)[0].value == "operator1"
    assert cert.subject.get_attributes_for_oid(NameOID.ORGANIZATION_NAME)[0].value == "Plant"
    constraints = cert.extensions.get_extension_for_class(x509.BasicConstraints)
    assert constraints.critical and not constraints.value.ca and constraints.value.path_length is None
    cert.extensions.get_extension_for_class(x509.AuthorityKeyIdentifier)
    usage = cert.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value
    assert list(usage) == [ExtendedKeyUsageOID.CLIENT_AUTH]
    with pytest.raises(x509.ExtensionNotFound):
        cert.extensions.get_extension_for_class(x509.SubjectAlternativeName)


def test_user_certificate_with_ecc_and_pfx(tmp_path: Path) -> None:
    from opcuacertmanager.core.ca import create_ca

    assert create_ca(tmp_path / "ca", key_type="nistP256")["success"]
    result = create_user_certificate(
        tmp_path / "user", tmp_path / "ca", key_type="nistP256", create_pfx=True, pfx_password="pfx-password"
    )
    assert result["success"], result["error"]
    assert result["warnings"] == []
    assert Path(result["pfx_path"]).is_file()


def test_batch_user_rows(project: Path, ca_folder: Path, write_csv) -> None:
    csv_path = write_csv(
        "Op1;user;AR;BA;CS;Co;operator1;;365;2048",
        "Srv;server;AR;BA;CS;Co;srv;URI:urn:srv;365;2048",
        "Bad;user;AR;BA;CS;Co;bad;URI:urn:bad;365;2048",
        header=HEADER,
    )
    generator = BatchGenerator(
        project,
        ca_folder,
        project / "certs" / "server",
        CertType.SERVER,
        folders={kind: project / "certs" / kind.value for kind in CertType},
    )
    count, errors = generator.load_from_csv(csv_path)
    assert count == 2
    assert errors[0].cert_name == "Bad" and "leave SAN empty" in errors[0].errors[0]
    results = {result.certificate_name: result for result in generator.generate_all()}
    assert all(result.success for result in results.values()), [r.error for r in results.values()]
    assert results["Op1"].certificate_type == "user"
    assert Path(results["Op1"].file_path).parent == project / "certs" / "user"
    kinds = {entry["certificate_name"]: entry["certificate_type"] for entry in get_certificate_log(project)}
    assert kinds["Op1"] == "user"
    assert inventory.counts(inventory.certificates(project))["user"] == 1


def test_batch_default_type_user_needs_no_uri(project: Path, ca_folder: Path, write_csv) -> None:
    csv_path = write_csv("Op2;AR;BA;CS;Co;operator2;;365;2048")
    generator = BatchGenerator(project, ca_folder, project / "certs" / "user", CertType.USER)
    count, errors = generator.load_from_csv(csv_path)
    assert (count, errors) == (1, [])
    [result] = generator.generate_all()
    assert result.success, result.error


def test_server_rows_still_need_a_uri(write_csv) -> None:
    from opcuacertmanager.core.batch_generator import read_batch_csv

    _, errors = read_batch_csv(write_csv("NoUri;AR;BA;CS;Co;x;;365;2048"))
    assert "exactly one URI" in errors[0].errors[0]

"""Tests for opcuacertmanager.core.batch_generator."""

from __future__ import annotations

from pathlib import Path

import pytest
from cryptography import x509

from opcuacertmanager.core.batch_generator import BatchGenerator, CertType, import_batch_csv, read_batch_csv
from opcuacertmanager.core.project_manager import get_certificate_log

REPO_ROOT = Path(__file__).resolve().parent.parent

ROW_A = "Server_A;AR;Buenos Aires;Coronel Suarez;MyCompany;a.local;URI:urn:a,DNS:a.local,IP:10.0.0.1;365;2048"
ROW_B = "Server_B;AR;Buenos Aires;Coronel Suarez;MyCompany;b.local;URI:urn:b,DNS:b.local;730;2048"
ROW_C = "Server_C;ES;Madrid;Madrid;MyCompany;c.local;URI:urn:c;30;2048"


def _generator(project: Path, ca_folder: Path, cert_type: CertType = CertType.SERVER, **kwargs) -> BatchGenerator:
    return BatchGenerator(project, ca_folder, project / "certs" / cert_type.value, cert_type, **kwargs)


def test_each_row_gets_its_own_files(project: Path, ca_folder: Path, write_csv) -> None:
    generator = _generator(project, ca_folder)
    count, errors = generator.load_from_csv(write_csv(ROW_A, ROW_B, ROW_C))
    results = generator.generate_all()

    assert (count, errors) == (3, [])
    assert all(result.success for result in results), [result.error for result in results]
    files = sorted(path.name for path in (project / "certs" / "server").iterdir())
    assert files == [
        "Server_A.pem",
        "Server_A_key.pem",
        "Server_B.pem",
        "Server_B_key.pem",
        "Server_C.pem",
        "Server_C_key.pem",
    ]
    cert_a = x509.load_pem_x509_certificate((project / "certs" / "server" / "Server_A.pem").read_bytes())
    assert cert_a.subject.rfc4514_string().startswith("CN=a.local")


def test_rows_are_logged(project: Path, ca_folder: Path, write_csv) -> None:
    generator = _generator(project, ca_folder, CertType.CLIENT)
    generator.load_from_csv(write_csv(ROW_A, ROW_B))
    generator.generate_all()

    entries = [entry for entry in get_certificate_log(project) if entry["certificate_type"] == "client"]
    assert [entry["certificate_name"] for entry in entries] == ["Server_A", "Server_B"]
    assert all(entry["status"] == "created" for entry in entries)


def test_der_export(project: Path, ca_folder: Path, write_csv) -> None:
    generator = _generator(project, ca_folder, export_format="DER", cert_extension=".crt")
    generator.load_from_csv(write_csv(ROW_A))
    [result] = generator.generate_all()
    assert result.success
    assert Path(result.file_path).name == "Server_A.crt"
    x509.load_der_x509_certificate(Path(result.file_path).read_bytes())


def test_existing_files_are_not_overwritten(project: Path, ca_folder: Path, write_csv) -> None:
    csv_path = write_csv(ROW_A)
    first = _generator(project, ca_folder)
    first.load_from_csv(csv_path)
    first.generate_all()
    original = (project / "certs" / "server" / "Server_A.pem").read_bytes()

    second = _generator(project, ca_folder)
    second.load_from_csv(csv_path)
    [result] = second.generate_all()

    assert not result.success
    assert "already exists" in result.error
    assert (project / "certs" / "server" / "Server_A.pem").read_bytes() == original


@pytest.mark.parametrize(
    ("row", "expected"),
    [
        ("X;AR;BA;CS;Co;;URI:urn:x;365;2048", "Missing required field: CN"),
        ("X;AR;BA;CS;Co;x;URI:urn:x;abc;2048", "Validity days must be a number"),
        ("X;AR;BA;CS;Co;x;URI:urn:x;0;2048", "Validity days must be greater than 0"),
        ("X;AR;BA;CS;Co;x;URI:urn:x;365;1024", "key size must be 2048, 3072, or 4096"),
        ("X;ARG;BA;CS;Co;x;URI:urn:x;365;2048", "Country must be a two-letter code"),
        ("../evil;AR;BA;CS;Co;x;URI:urn:x;365;2048", "certificate_name must be a simple filename"),
        ("X;AR;BA;CS;Co;x;URI:urn:x,IP:300.1.1.1;365;2048", "not a valid IP address"),
        ("X;AR;BA;CS;Co;x;URI:urn:x,email:a@b.c;365;2048", "must start with DNS:, IP:, or URI:"),
        ("X;AR;BA;CS;Co;x;DNS:x;365;2048", "exactly one URI"),
        ("X;AR;BA;CS;Co;x;URI:urn:x,URI:urn:y;365;2048", "exactly one URI"),
    ],
)
def test_invalid_rows_are_reported_and_skipped(row: str, expected: str, write_csv) -> None:
    certificates, errors = read_batch_csv(write_csv(ROW_A, row))
    assert [cert["certificate_name"] for cert in certificates] == ["Server_A"]
    assert len(errors) == 1
    assert errors[0].row_number == 3
    assert any(expected in message for message in errors[0].errors), errors[0].errors


def test_duplicate_names_are_rejected(write_csv) -> None:
    certificates, errors = read_batch_csv(write_csv(ROW_A, ROW_A.replace("a.local", "other.local")))
    assert len(certificates) == 1
    assert "Duplicate cert_name" in errors[0].errors[0]


def test_excel_bom_and_blank_lines_are_accepted(write_csv) -> None:
    certificates, errors = read_batch_csv(write_csv(ROW_A, "", ROW_B, encoding="utf-8-sig"))
    assert errors == []
    assert [cert["certificate_name"] for cert in certificates] == ["Server_A", "Server_B"]


def test_wrong_header_raises(write_csv) -> None:
    with pytest.raises(ValueError, match="missing column"):
        read_batch_csv(write_csv("a,1", header="certificate_name,cantidad"))


def test_import_batch_csv_alias(write_csv) -> None:
    assert import_batch_csv(write_csv(ROW_A))[0] == read_batch_csv(write_csv(ROW_A))[0]


def test_documented_example_csv_is_valid() -> None:
    certificates, errors = read_batch_csv(REPO_ROOT / "docs" / "batch_certificates_example.csv")
    assert errors == []
    assert len(certificates) >= 2


def test_cancel_skips_remaining(project: Path, ca_folder: Path, write_csv) -> None:
    generator = _generator(project, ca_folder)
    generator.load_from_csv(write_csv(ROW_A, ROW_B, ROW_C))
    generator.set_progress_callback(
        lambda progress: generator.cancel() if progress.current == 1 and not progress.cancelled else None
    )
    results = generator.generate_all()
    summary = generator.get_summary()
    assert len(results) == 1
    assert summary["cancelled"] and summary["skipped"] == 2


def test_progress_callback_and_summary(project: Path, ca_folder: Path, write_csv) -> None:
    generator = _generator(project, ca_folder)
    generator.load_from_csv(write_csv(ROW_A, ROW_B))
    messages: list[str] = []
    generator.set_progress_callback(lambda progress: messages.append(progress.current_message))
    generator.generate_all()
    assert messages[-1].startswith("Batch completed: 2 successes")
    assert generator.get_summary()["success_rate"] == 100


def test_load_from_list_uses_defaults(project: Path, ca_folder: Path) -> None:
    generator = _generator(project, ca_folder, country="AR", organization="Acme")
    item = {"certificate_name": "plc_01", "common_name": "plc-01", "san_list": ["URI:urn:plc-01"]}
    assert generator.load_from_list([item]) == 1
    [cert] = generator.certificates
    assert (cert.country, cert.organization) == ("AR", "Acme")
    [result] = generator.generate_all()
    assert result.success and Path(result.file_path).name == "plc_01.pem"


def test_encrypted_ca_and_pfx_in_batch(tmp_path: Path, write_csv) -> None:
    from opcuacertmanager.core.ca import create_ca
    from opcuacertmanager.core.project_manager import create_project_structure

    project = create_project_structure(tmp_path / "secure", "Secure")
    ca = project / "certs" / "ca"
    create_ca(ca, key_password="ca-secret-1")
    csv_path = write_csv(ROW_A)

    no_password = _generator(project, ca)
    no_password.load_from_csv(csv_path)
    [failed] = no_password.generate_all()
    assert not failed.success and "password" in failed.error

    generator = _generator(project, ca, ca_password="ca-secret-1", create_pfx=True, pfx_password="pfx-secret-1")
    generator.load_from_csv(csv_path)
    [result] = generator.generate_all()
    assert result.success, result.error
    assert (project / "certs" / "server" / "Server_A.pfx").is_file()


def test_type_column_routes_rows(project: Path, ca_folder: Path, write_csv) -> None:
    header = "cert_name;Type;Country;State/Province;Locality;Organization;CN;SAN;Validity days;key size"
    csv_path = write_csv(
        "Srv;server;AR;BA;CS;Co;srv;URI:urn:srv;365;2048",
        "Cli;client;AR;BA;CS;Co;cli;URI:urn:cli;365;2048",
        "Def;;AR;BA;CS;Co;def;URI:urn:def;365;2048",
        "Bad;router;AR;BA;CS;Co;bad;URI:urn:bad;365;2048",
        header=header,
    )
    generator = BatchGenerator(
        project,
        ca_folder,
        project / "batch_out",
        CertType.CLIENT,
        folders={CertType.SERVER: project / "certs" / "server", CertType.CLIENT: project / "certs" / "client"},
    )
    count, errors = generator.load_from_csv(csv_path)
    assert count == 3
    assert "Type must be 'server', 'client', or 'user'" in errors[0].errors[0]

    results = {result.certificate_name: result for result in generator.generate_all()}
    assert all(result.success for result in results.values())
    assert Path(results["Srv"].file_path).parent == project / "certs" / "server"
    assert results["Srv"].certificate_type == "server"
    assert Path(results["Cli"].file_path).parent == project / "batch_out"
    assert Path(results["Def"].file_path).parent == project / "batch_out"
    assert results["Def"].certificate_type == "client"


def test_documented_example_mixes_servers_and_clients(project: Path, ca_folder: Path) -> None:
    generator = BatchGenerator(
        project,
        ca_folder,
        project / "certs" / "server",
        CertType.SERVER,
        folders={CertType.CLIENT: project / "certs" / "client"},
    )
    generator.load_from_csv(REPO_ROOT / "docs" / "batch_certificates_example.csv")
    results = generator.generate_all()
    assert [result.certificate_type for result in results] == ["server", "server", "client", "client"]
    assert all(result.success for result in results), [result.error for result in results]

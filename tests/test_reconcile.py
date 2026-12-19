"""Tests for repairing the certificate log from the files on disk (CRL as the source of truth)."""

from __future__ import annotations

from pathlib import Path

from opcuacertmanager.core.ca import revoke_certificate
from opcuacertmanager.core.client_cert import create_client_certificate
from opcuacertmanager.core.inventory import certificates
from opcuacertmanager.core.project_manager import get_certificate_log, log_certificate
from opcuacertmanager.core.reconcile import certificate_files, reconcile_log
from opcuacertmanager.core.server_cert import create_server_certificate
from opcuacertmanager.utils.cert_export import load_certificate


def _server(project: Path, ca_folder: Path, name: str = "plc-1", **options: object) -> dict:
    result = create_server_certificate(
        project / "certs" / "server",
        ca_folder,
        common_name=name,
        san_list=[f"URI:urn:{name}:app"],
        certificate_name=name,
        **options,
    )
    assert result["success"], result["error"]
    return result


def _log(project: Path, result: dict, status: str = "created", path: str | None = None) -> None:
    log_certificate(
        project,
        Path(result["cert_path"]).stem,
        "server",
        path or result["cert_path"],
        result["expires_at"],
        result["subject"],
        result["issuer"],
        status,
    )


def test_files_on_disk_are_found_without_keys_pfx_or_archives(project: Path, ca_folder: Path) -> None:
    _server(project, ca_folder, create_pfx=True, pfx_password="pfx-password")
    client = create_client_certificate(
        project / "certs" / "client",
        ca_folder,
        common_name="hmi",
        san_list=["URI:urn:hmi:app"],
        export_format="DER",
        cert_extension=".cer",
    )
    assert client["success"], client["error"]
    archive = project / "certs" / "server" / "archive" / "plc-1_old"
    archive.mkdir(parents=True)
    (archive / "plc-1.pem").write_bytes(Path(project / "certs" / "server" / "plc-1.pem").read_bytes())
    found = [(kind, path.name) for kind, path, _cert in certificate_files(project)]
    assert found == [("server", "plc-1.pem"), ("client", Path(client["cert_path"]).name)]


def test_missing_created_row_is_added_once(project: Path, ca_folder: Path) -> None:
    result = _server(project, ca_folder)
    repairs = reconcile_log(project)
    assert [(r.name, r.kind, r.status) for r in repairs] == [("plc-1", "server", "created")]
    assert [r.status for r in certificates(project)] == ["created"]
    assert reconcile_log(project) == []
    assert get_certificate_log(project)[-1]["file_path"] == result["cert_path"]


def test_revocation_missing_from_the_log_is_repaired_from_the_crl(project: Path, ca_folder: Path) -> None:
    result = _server(project, ca_folder)
    _log(project, result)
    revoke_certificate(ca_folder, load_certificate(result["cert_path"]))
    # The log write after the revocation failed: the log still says "created".
    assert [r.status for r in certificates(project)] == ["created"]

    repairs = reconcile_log(project)
    assert [r.status for r in repairs] == ["revoked"]
    assert [r.status for r in certificates(project)] == ["revoked"]
    assert certificates(project)[0].name == "plc-1"
    assert reconcile_log(project) == []


def test_a_consistent_log_is_left_alone(project: Path, ca_folder: Path) -> None:
    result = _server(project, ca_folder)
    _log(project, result)
    other = _server(project, ca_folder, "plc-2")
    _log(project, other)
    revoke_certificate(ca_folder, load_certificate(other["cert_path"]))
    _log(project, other, "revoked")
    before = get_certificate_log(project)
    assert reconcile_log(project) == []
    assert get_certificate_log(project) == before


def test_moved_project_rows_match_by_file_name(project: Path, ca_folder: Path) -> None:
    result = _server(project, ca_folder)
    _log(project, result, path=str(Path("/old/place/certs/server") / Path(result["cert_path"]).name))
    assert reconcile_log(project) == []


def test_deleted_rows_are_respected(project: Path, ca_folder: Path) -> None:
    result = _server(project, ca_folder)
    _log(project, result)
    _log(project, result, "deleted")
    assert reconcile_log(project) == []

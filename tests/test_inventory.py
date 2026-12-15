"""CA status and certificate counts shown in the header, sidebar, and Overview."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from opcuacertmanager.core import inventory
from opcuacertmanager.core.project_manager import log_certificate


def _log(project: Path, name: str, kind: str, days: int, status: str = "created") -> None:
    expires = (datetime.now(UTC) + timedelta(days=days)).isoformat()
    log_certificate(project, name, kind, str(project / f"{name}.pem"), expires, f"CN={name}", "CN=CA", status)


def test_ca_status(project: Path) -> None:
    assert inventory.ca_status(project).state == "missing"


def test_ca_status_valid_and_expiring(ca_folder: Path, project: Path) -> None:
    status = inventory.ca_status(project)
    assert status.state == "valid"
    assert status.common_name == "Test CA"
    assert status.not_after is not None
    later = status.not_after - timedelta(days=30)
    assert inventory.ca_status(project, now=later).state == "expiring"
    assert inventory.ca_status(project, now=status.not_after + timedelta(days=1)).state == "expired"


def test_ca_status_unreadable(ca_folder: Path, project: Path) -> None:
    (ca_folder / "ca_cert.pem").write_text("not a certificate", encoding="utf-8")
    assert inventory.ca_status(project).state == "unreadable"


def test_counts_and_expiring(project: Path) -> None:
    _log(project, "s1", "server", 365)
    _log(project, "s2", "server", 20)
    _log(project, "c1", "client", -2)
    _log(project, "c2", "client", 100)
    _log(project, "c2", "client", 100, "revoked")
    log_certificate(project, "ca_cert", "ca", "x", "2036-01-01", "", "", "created")
    records = inventory.certificates(project)
    assert [record.name for record in records] == ["s1", "s2", "c1", "c2"]
    assert inventory.counts(records) == {"server": 2, "client": 1, "user": 0, "revoked": 1}
    assert [record.name for record in inventory.expiring(records)] == ["c1", "s2"]
    assert records[0].days_left() in (364, 365)

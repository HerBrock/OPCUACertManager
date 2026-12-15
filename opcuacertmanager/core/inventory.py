"""
What a project holds: the state of its CA and of the certificates it issued.

Read from the CA folder and the certificate log; used by the Overview screen,
the header, and the sidebar counts. Nothing here writes files.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from cryptography import x509
from cryptography.x509.oid import NameOID

from opcuacertmanager.core.ca import CA_CERT_FILE
from opcuacertmanager.core.project_manager import get_ca_folder, get_certificate_log

CA_WARNING_DAYS = 180  # the CA signs everything: warn early
CERT_WARNING_DAYS = 60
CERTIFICATE_KINDS = ("server", "client", "user")


@dataclass(frozen=True)
class CAStatus:
    """``state`` is ``missing``, ``unreadable``, ``valid``, ``expiring``, or ``expired``."""

    state: str
    common_name: str = ""
    not_after: datetime | None = None
    days_left: int = 0


@dataclass(frozen=True)
class CertificateRecord:
    """The latest log row of one certificate file."""

    name: str
    kind: str
    path: str
    status: str  # created, revoked, or deleted
    expires_at: datetime | None
    subject: str
    timestamp: str

    def days_left(self, now: datetime | None = None) -> int | None:
        if self.expires_at is None:
            return None
        return (self.expires_at - (now or datetime.now(UTC))).days


def _parse_date(text: str) -> datetime | None:
    try:
        value = datetime.fromisoformat(text)
    except ValueError:
        return None
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def ca_status(project_path: str | Path, now: datetime | None = None) -> CAStatus:
    """Read the project CA certificate and say whether it is usable."""
    path = get_ca_folder(project_path) / CA_CERT_FILE
    if not path.is_file():
        return CAStatus("missing")
    try:
        cert = x509.load_pem_x509_certificate(path.read_bytes())
    except (OSError, ValueError):
        return CAStatus("unreadable")
    names = cert.subject.get_attributes_for_oid(NameOID.COMMON_NAME)
    common_name = str(names[0].value) if names else ""
    not_after = cert.not_valid_after_utc
    days_left = (not_after - (now or datetime.now(UTC))).days
    if days_left < 0:
        state = "expired"
    elif days_left <= CA_WARNING_DAYS:
        state = "expiring"
    else:
        state = "valid"
    return CAStatus(state, common_name, not_after, days_left)


def certificates(project_path: str | Path) -> list[CertificateRecord]:
    """Return the latest state of every server, client, and user certificate in the log, oldest first."""
    latest: dict[str, CertificateRecord] = {}
    for row in get_certificate_log(project_path):
        kind = row.get("certificate_type", "")
        if kind not in CERTIFICATE_KINDS:
            continue
        path = row.get("file_path", "")
        key = path or f"{kind}:{row.get('certificate_name', '')}"
        latest.pop(key, None)  # keep the order of the latest event
        latest[key] = CertificateRecord(
            name=row.get("certificate_name", ""),
            kind=kind,
            path=path,
            status=row.get("status", ""),
            expires_at=_parse_date(row.get("expires_at", "")),
            subject=row.get("subject", ""),
            timestamp=row.get("timestamp", ""),
        )
    return list(latest.values())


def active(records: list[CertificateRecord]) -> list[CertificateRecord]:
    """Certificates that were created and not revoked or deleted."""
    return [record for record in records if record.status == "created"]


def counts(records: list[CertificateRecord]) -> dict[str, int]:
    """Number of active certificates per kind, plus ``revoked``."""
    result = dict.fromkeys((*CERTIFICATE_KINDS, "revoked"), 0)
    for record in records:
        if record.status == "created":
            result[record.kind] += 1
        elif record.status == "revoked":
            result["revoked"] += 1
    return result


def expiring(
    records: list[CertificateRecord], days: int = CERT_WARNING_DAYS, now: datetime | None = None
) -> list[CertificateRecord]:
    """Active certificates that expire within ``days`` (or already expired), soonest first."""
    now = now or datetime.now(UTC)
    soon = [record for record in active(records) if (left := record.days_left(now)) is not None and left <= days]
    return sorted(soon, key=lambda record: record.expires_at or now)

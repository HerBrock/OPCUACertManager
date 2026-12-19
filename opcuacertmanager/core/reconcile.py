"""
Repair the certificate log from the files on disk.

The files are the truth: a certificate exists once its file is written, and
it is revoked once its serial number is in the CA's CRL. ``certificate_log.csv``
is history, which the inventory reads for speed. When a log write fails
halfway (for example because the CSV is open in Excel, which locks it on
Windows), the two disagree; :func:`reconcile_log` appends the missing rows the
next time the project opens.

It only works in one direction: the CRL can repair the log, never the reverse.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from cryptography import x509

from opcuacertmanager.core.ca import format_name, load_crl
from opcuacertmanager.core.project_manager import (
    get_ca_folder,
    get_certificate_log,
    load_project_config,
    log_certificate,
)
from opcuacertmanager.core.renewal import ARCHIVE_FOLDER

CERTIFICATE_SUFFIXES = (".pem", ".cer", ".crt", ".der")
KIND_FOLDERS = {"server": "server_folder", "client": "client_folder", "user": "user_folder"}


@dataclass(frozen=True)
class Repair:
    """One row appended to the log."""

    name: str
    kind: str
    path: str
    status: str  # created or revoked


def _load_certificate(path: Path) -> x509.Certificate | None:
    """Return the certificate in ``path``, or None for keys, PFX files, and anything else."""
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if b"-----BEGIN CERTIFICATE-----" in data:
        try:
            return x509.load_pem_x509_certificate(data)
        except ValueError:
            return None
    if data.startswith(b"-----"):
        return None
    try:
        return x509.load_der_x509_certificate(data)
    except ValueError:
        return None


def certificate_files(project_path: str | Path) -> list[tuple[str, Path, x509.Certificate]]:
    """Every server, client, and user certificate file of the project, without archived ones."""
    project = Path(project_path)
    config = load_project_config(project)
    found = []
    for kind, setting in KIND_FOLDERS.items():
        folder = Path(config.get(setting) or f"certs/{kind}")
        folder = folder if folder.is_absolute() else project / folder
        if not folder.is_dir():
            continue
        for path in sorted(folder.rglob("*")):
            if path.suffix.lower() not in CERTIFICATE_SUFFIXES or ARCHIVE_FOLDER in path.relative_to(folder).parts:
                continue
            cert = _load_certificate(path)
            if cert is not None and not _is_ca(cert):
                found.append((kind, path, cert))
    return found


def _is_ca(cert: x509.Certificate) -> bool:
    try:
        return cert.extensions.get_extension_for_class(x509.BasicConstraints).value.ca
    except x509.ExtensionNotFound:
        return False


def _same_file(logged: str, path: Path) -> bool:
    try:
        return Path(logged).resolve() == path.resolve()
    except (OSError, ValueError):
        return False


def _same_expiry(logged: str, cert: x509.Certificate) -> bool:
    """True when the logged expiry is the certificate's; a renewed file has a new expiry."""
    try:
        return datetime.fromisoformat(logged) == cert.not_valid_after_utc
    except ValueError:
        return False


def reconcile_log(project_path: str | Path) -> list[Repair]:
    """
    Append the log rows that the files on disk prove are missing.

    For every certificate file, its real state is ``revoked`` when its serial
    number is in the CRL and ``created`` otherwise. When the latest log row of
    that file says something else, or there is no row at all, a row with the
    real state is appended, and so is a ``created`` row when the file was
    renewed (its expiry differs from the logged one). A file whose latest row says ``deleted`` is
    left alone. Rows of a project that was moved to another folder
    are matched by certificate type and file name.

    Raises:
        OSError: The log cannot be written (for example, it is still locked).

    Returns:
        The rows that were appended; empty when the log already agreed.
    """
    rows = get_certificate_log(project_path)
    crl = load_crl(get_ca_folder(project_path))
    repairs = []
    for kind, path, cert in certificate_files(project_path):
        revoked = crl is not None and crl.get_revoked_certificate_by_serial_number(cert.serial_number) is not None
        state = "revoked" if revoked else "created"
        matching = [row for row in rows if row.get("file_path") and _same_file(row["file_path"], path)]
        if not matching:
            matching = [
                row
                for row in rows
                if row.get("certificate_type") == kind
                and Path(row.get("file_path") or row.get("certificate_name", "")).name == path.name
            ]
        latest = matching[-1] if matching else None
        if latest is not None and (
            latest.get("status") == "deleted"  # deliberately marked as deleted
            or (latest.get("status") == state and _same_expiry(latest.get("expires_at", ""), cert))
        ):
            continue
        name = latest.get("certificate_name", "") if latest else ""
        log_certificate(
            project_path,
            name or path.stem,
            kind,
            str(path),
            cert.not_valid_after_utc.isoformat(),
            format_name(cert.subject),
            format_name(cert.issuer),
            state,
        )
        repairs.append(Repair(name or path.stem, kind, str(path), state))
    return repairs

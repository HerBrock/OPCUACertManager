"""
Batch certificate generation.

Reads a semicolon-delimited CSV file, validates every row, and creates one
server, client, or user certificate per valid row, signed by the project CA.

CSV format (see ``docs/batch_certificates_example.csv``)::

    cert_name;Type;Country;State/Province;Locality;Organization;CN;SAN;Validity days;key size
    Kepware_Server;server;AR;Buenos Aires;Coronel Suarez;MyCompany;kepware-server.local;URI:urn:kepware-server.local:Kepware.KEPServerEX.V6,DNS:kepware-server.local,IP:192.168.1.100;365;2048

``Type`` is optional (column or value): rows without it use the type chosen
in the application. User rows have no ApplicationUri: their SAN stays empty
and their CN is the user's name. ``key size`` is an RSA key size (2048, 3072, 4096) or the
name of an OPC UA ECC curve (nistP256, nistP384, brainpoolP256r1,
brainpoolP384r1). Each row's ``cert_name`` becomes the output filename
(``<cert_name><extension>`` and ``<cert_name>_key.pem``). Existing files are
never overwritten by a batch run: such rows are reported as failures.
"""

from __future__ import annotations

import csv
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

from cryptography import x509

from opcuacertmanager.core.application_cert import parse_san_entry, validate_certificate_name
from opcuacertmanager.core.client_cert import create_client_certificate
from opcuacertmanager.core.keys import RSA, parse_key_label
from opcuacertmanager.core.project_manager import log_certificate
from opcuacertmanager.core.server_cert import create_server_certificate
from opcuacertmanager.core.user_cert import create_user_certificate

CSV_DELIMITER = ";"

CSV_COLUMNS = [
    "cert_name",
    "Type",
    "Country",
    "State/Province",
    "Locality",
    "Organization",
    "CN",
    "SAN",
    "Validity days",
    "key size",
]

OPTIONAL_COLUMNS = ["Type"]
REQUIRED_COLUMNS = [column for column in CSV_COLUMNS if column not in OPTIONAL_COLUMNS]
# SAN is checked separately: it holds exactly one URI, or nothing for user certificates.
REQUIRED_VALUES = [column for column in REQUIRED_COLUMNS if column != "SAN"]


class CertType(Enum):
    """Certificate type enumeration."""

    SERVER = "server"
    CLIENT = "client"
    USER = "user"


@dataclass
class BatchCertificate:
    """A certificate to be generated in batch mode."""

    certificate_name: str
    certificate_type: CertType
    country: str = "ES"
    state: str = "Madrid"
    locality: str = "Madrid"
    organization: str = "MiEmpresa"
    common_name: str = ""
    san_list: list[str] | None = None
    validity_days: int = 365
    key_size: int = 2048
    key_type: str = RSA


@dataclass
class BatchResult:
    """Result of a single certificate generation."""

    certificate_name: str
    certificate_type: str
    success: bool
    file_path: str | None
    error: str | None = None
    warnings: list[str] = field(default_factory=list)


@dataclass
class BatchProgress:
    """Progress information for batch generation."""

    total: int
    current: int
    successes: int
    failures: int
    skipped: int
    cancelled: bool
    current_message: str


@dataclass
class ValidationError:
    """Validation errors found in one CSV row."""

    row_number: int
    cert_name: str
    errors: list[str]


def parse_san_field(san_field: str) -> list[str] | None:
    """Split a comma-separated SAN field into a list (None when empty)."""
    entries = [entry.strip() for entry in (san_field or "").split(",") if entry.strip()]
    return entries or None


def validate_row(row: dict[str, str | None], row_number: int, default_type: str = "server") -> ValidationError | None:
    """
    Validate a single CSV row.

    Args:
        row: Row values keyed by CSV column name.
        row_number: Line number in the CSV file (the header is line 1).
        default_type: The type of a row whose ``Type`` is empty.

    Returns:
        A ValidationError when the row is invalid, otherwise None.
    """
    errors: list[str] = []

    def value(column: str) -> str:
        return (row.get(column) or "").strip()

    cert_name = value("cert_name")

    for column in REQUIRED_VALUES:
        if not value(column):
            errors.append(f"Missing required field: {column}")

    if cert_name:
        try:
            validate_certificate_name(cert_name)
        except ValueError as error:
            errors.append(str(error))

    cert_type = value("Type").lower()
    if cert_type and cert_type not in {item.value for item in CertType}:
        errors.append("Type must be 'server', 'client', or 'user' (or empty)")

    country = value("Country")
    if country and len(country) != 2:
        errors.append("Country must be a two-letter code (for example AR or ES)")

    key_size = value("key size")
    if key_size:
        try:
            parse_key_label(key_size)
        except ValueError:
            errors.append(
                "key size must be 2048, 3072, or 4096 (RSA) or an ECC curve: "
                "nistP256, nistP384, brainpoolP256r1, brainpoolP384r1"
            )

    validity = value("Validity days")
    if validity:
        try:
            if int(validity) <= 0:
                errors.append("Validity days must be greater than 0")
        except ValueError:
            errors.append("Validity days must be a number")

    san_entries = parse_san_field(value("SAN")) or []
    if (cert_type or default_type) == CertType.USER.value:
        if san_entries:
            errors.append("User certificates have no SAN: leave SAN empty")
        san_entries = []
    uri_count = 0
    for entry in san_entries:
        try:
            if isinstance(parse_san_entry(entry), x509.UniformResourceIdentifier):
                uri_count += 1
        except ValueError as error:
            errors.append(str(error))
    if (cert_type or default_type) != CertType.USER.value and uri_count != 1:
        errors.append(f"SAN must contain exactly one URI: entry with the OPC UA ApplicationUri (found {uri_count})")

    if errors:
        return ValidationError(
            row_number=row_number,
            cert_name=cert_name or f"Row {row_number}",
            errors=errors,
        )
    return None


def read_batch_csv(csv_path: str | Path, default_type: str = "server") -> tuple[list[dict], list[ValidationError]]:
    """
    Read and validate a batch CSV file.

    The file is read as UTF-8 and a byte-order mark (as written by Excel) is
    accepted. Rows that repeat an earlier ``cert_name`` are rejected so that a
    batch never writes two certificates to the same file.

    Args:
        csv_path: Path to the CSV file.
        default_type: The type of rows whose ``Type`` is empty (see :func:`validate_row`).

    Returns:
        Tuple of (valid certificate dicts, validation errors).
    """
    certificates: list[dict] = []
    validation_errors: list[ValidationError] = []
    seen_names: dict[str, int] = {}

    with open(Path(csv_path), encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file, delimiter=CSV_DELIMITER)
        header = [name.strip() for name in (reader.fieldnames or [])]
        missing = [column for column in REQUIRED_COLUMNS if column not in header]
        if missing:
            raise ValueError(
                "The CSV header is missing column(s): "
                + ", ".join(missing)
                + f". Expected: {CSV_DELIMITER.join(CSV_COLUMNS)}"
            )
        reader.fieldnames = header

        for row_number, row in enumerate(reader, start=2):
            if not any((value or "").strip() for value in row.values() if isinstance(value, str)):
                continue  # Ignore blank lines.

            error = validate_row(row, row_number, default_type)
            cert_name = (row.get("cert_name") or "").strip()
            key = cert_name.lower()
            if error is None and key in seen_names:
                error = ValidationError(
                    row_number=row_number,
                    cert_name=cert_name,
                    errors=[f"Duplicate cert_name (already used in row {seen_names[key]})"],
                )
            if error:
                validation_errors.append(error)
                continue

            seen_names[key] = row_number
            key_type, key_size = parse_key_label(row["key size"])
            certificates.append(
                {
                    "certificate_name": cert_name,
                    "country": row["Country"].strip(),
                    "state": row["State/Province"].strip(),
                    "locality": row["Locality"].strip(),
                    "organization": row["Organization"].strip(),
                    "common_name": row["CN"].strip(),
                    "san_list": parse_san_field(row.get("SAN") or ""),
                    "validity_days": int(row["Validity days"].strip()),
                    "key_size": key_size,
                    "key_type": key_type,
                    "cert_type": (row.get("Type") or "").strip().lower() or None,
                }
            )

    return certificates, validation_errors


def import_batch_csv(csv_path: str | Path) -> tuple[list[dict], list[ValidationError]]:
    """Backward-compatible alias of :func:`read_batch_csv`."""
    return read_batch_csv(csv_path)


class BatchGenerator:
    """Generate many server or client certificates from a list or a CSV file."""

    def __init__(
        self,
        project_path: str | Path,
        ca_folder: str | Path,
        output_folder: str | Path,
        cert_type: CertType,
        country: str = "ES",
        state: str = "Madrid",
        locality: str = "Madrid",
        organization: str = "MiEmpresa",
        validity_days: int = 365,
        key_size: int = 2048,
        export_format: str = "PEM",
        cert_extension: str | None = None,
        ca_password: str | None = None,
        key_password: str | None = None,
        create_pfx: bool = False,
        pfx_password: str | None = None,
        folders: dict[CertType, str | Path] | None = None,
    ) -> None:
        """
        Initialize the batch generator.

        Args:
            project_path: Project folder (used for the certificate log).
            ca_folder: Folder containing ``ca_key.pem`` and ``ca_cert.pem``.
            output_folder: Folder where certificates of ``cert_type`` are written.
            cert_type: Type used for rows that do not set their own ``Type``.
            country: Default country for :meth:`load_from_list`.
            state: Default state or province for :meth:`load_from_list`.
            locality: Default locality for :meth:`load_from_list`.
            organization: Default organization for :meth:`load_from_list`.
            validity_days: Default validity for :meth:`load_from_list`.
            key_size: Default RSA key size for :meth:`load_from_list`.
            export_format: Certificate encoding, ``"PEM"`` or ``"DER"``.
            cert_extension: Certificate filename extension (.pem, .cer, .crt).
            ca_password: Password of the CA key, if it is encrypted.
            key_password: Encrypt every generated private key with this password.
            create_pfx: Also write a ``.pfx`` bundle for every certificate.
            pfx_password: Password for the ``.pfx`` bundles.
            folders: Output folder per type, for CSV rows whose ``Type`` differs
                from ``cert_type``. ``output_folder`` always wins for ``cert_type``.
        """
        self.project_path = Path(project_path)
        self.ca_folder = ca_folder
        self.output_folder = output_folder
        self.cert_type = cert_type
        self.country = country
        self.state = state
        self.locality = locality
        self.organization = organization
        self.validity_days = validity_days
        self.key_size = key_size
        self.export_format = export_format
        self.cert_extension = cert_extension
        self.ca_password = ca_password
        self.key_password = key_password
        self.create_pfx = create_pfx
        self.pfx_password = pfx_password
        self.folders: dict[CertType, str | Path] = dict(folders or {})

        self.certificates: list[BatchCertificate] = []
        self.results: list[BatchResult] = []
        self.validation_errors: list[ValidationError] = []
        self.progress = BatchProgress(0, 0, 0, 0, 0, False, "")
        self.progress_callback: Callable[[BatchProgress], None] | None = None

    def set_progress_callback(self, callback: Callable[[BatchProgress], None]) -> None:
        """Register a function that receives progress updates."""
        self.progress_callback = callback

    def _update_progress(self, message: str) -> None:
        """Update the progress message and notify the callback."""
        self.progress.current_message = message
        if self.progress_callback:
            self.progress_callback(self.progress)

    def _reset_progress(self) -> None:
        """Reset counters for a new list of certificates."""
        self.progress = BatchProgress(len(self.certificates), 0, 0, 0, 0, False, "")

    def validate_row(self, row: dict[str, str | None], row_number: int) -> ValidationError | None:
        """Validate a single CSV row (see :func:`validate_row`)."""
        return validate_row(row, row_number, self.cert_type.value)

    def load_from_csv(self, csv_path: str | Path) -> tuple[int, list[ValidationError]]:
        """
        Load and validate certificates from a CSV file.

        Returns:
            Tuple of (number of valid certificates, validation errors).
        """
        rows, self.validation_errors = read_batch_csv(csv_path, self.cert_type.value)
        self.certificates = [
            BatchCertificate(certificate_type=CertType(row.pop("cert_type") or self.cert_type.value), **row)
            for row in rows
        ]
        self._reset_progress()
        self._update_progress(
            f"Loaded {len(self.certificates)} valid certificates from CSV ({len(self.validation_errors)} invalid rows)"
        )
        return len(self.certificates), self.validation_errors

    def get_validation_summary(self) -> str:
        """Return a human-readable summary of the validation errors."""
        if not self.validation_errors:
            return "All rows are valid."
        lines = [f"Found {len(self.validation_errors)} invalid row(s):"]
        for error in self.validation_errors:
            lines.append(f"  Row {error.row_number} ({error.cert_name}):")
            lines.extend(f"    - {message}" for message in error.errors)
        return "\n".join(lines)

    def load_from_list(self, cert_list: list[dict]) -> int:
        """
        Load certificates from dictionaries.

        Missing subject values fall back to the defaults given to the constructor.

        Returns:
            Number of certificates loaded.
        """
        self.certificates = [
            BatchCertificate(
                certificate_name=str(item.get("certificate_name", "")).strip(),
                certificate_type=CertType(item.get("cert_type") or self.cert_type.value),
                country=item.get("country", self.country),
                state=item.get("state", self.state),
                locality=item.get("locality", self.locality),
                organization=item.get("organization", self.organization),
                common_name=item.get("common_name", ""),
                san_list=item.get("san_list"),
                validity_days=item.get("validity_days", self.validity_days),
                key_size=item.get("key_size", self.key_size),
                key_type=item.get("key_type", RSA),
            )
            for item in cert_list
        ]
        self._reset_progress()
        self._update_progress(f"Loaded {len(self.certificates)} certificates")
        return len(self.certificates)

    def generate_all(self) -> list[BatchResult]:
        """Generate every loaded certificate and return the results."""
        self.results = []
        self._reset_progress()

        for cert in self.certificates:
            if self.progress.cancelled:
                self.progress.skipped = len(self.certificates) - self.progress.current
                break

            result = self._generate_certificate(cert)
            self.results.append(result)
            self.progress.current += 1
            if result.success:
                self.progress.successes += 1
            else:
                self.progress.failures += 1
            status = "OK" if result.success else f"FAILED ({result.error})"
            self._update_progress(f"Generated {cert.certificate_name}: {status}")

        self._update_progress(
            f"Batch completed: {self.progress.successes} successes, "
            f"{self.progress.failures} failures, {self.progress.skipped} skipped"
        )
        return self.results

    def _generate_certificate(self, cert: BatchCertificate) -> BatchResult:
        """Generate, save, and log a single certificate."""
        certificate_type = cert.certificate_type.value
        try:
            validate_certificate_name(cert.certificate_name)
            common_args: dict[str, Any] = {
                "ca_folder": str(self.ca_folder),
                "key_size": cert.key_size,
                "key_type": cert.key_type,
                "country_name": cert.country,
                "state_name": cert.state,
                "locality_name": cert.locality,
                "organization_name": cert.organization,
                "common_name": cert.common_name,
                "san_list": cert.san_list,
                "validity_days": cert.validity_days,
                "export_format": self.export_format,
                "cert_extension": self.cert_extension,
                "certificate_name": cert.certificate_name,
                "overwrite": False,
                "ca_password": self.ca_password,
                "key_password": self.key_password,
                "create_pfx": self.create_pfx,
                "pfx_password": self.pfx_password,
            }
            folder = self.folder_for(cert.certificate_type)
            if cert.certificate_type == CertType.SERVER:
                result = create_server_certificate(server_folder=folder, **common_args)
            elif cert.certificate_type == CertType.USER:
                del common_args["san_list"]
                result = create_user_certificate(user_folder=folder, **common_args)
            else:
                result = create_client_certificate(client_folder=folder, **common_args)
            cert_path = result.get("cert_path")

            log_warnings: list[str] = []
            if result["success"]:
                try:
                    log_certificate(
                        project_folder=self.project_path,
                        certificate_name=cert.certificate_name,
                        certificate_type=certificate_type,
                        file_path=str(cert_path),
                        expires_at=result["expires_at"],
                        subject=result["subject"],
                        issuer=result["issuer"],
                        status="created",
                    )
                except OSError as error:
                    # The files exist; the log is repaired when the project opens again.
                    log_warnings.append(f"The certificate log could not be updated: {error}")

            return BatchResult(
                certificate_name=cert.certificate_name,
                certificate_type=certificate_type,
                success=result["success"],
                file_path=cert_path,
                error=result.get("error"),
                warnings=[*(result.get("warnings") or []), *log_warnings],
            )
        except Exception as error:  # noqa: BLE001 - report any failure per row
            return BatchResult(
                certificate_name=cert.certificate_name,
                certificate_type=certificate_type,
                success=False,
                file_path=None,
                error=str(error),
            )

    def folder_for(self, cert_type: CertType) -> str | Path:
        """Return the output folder for certificates of ``cert_type``."""
        if cert_type == self.cert_type:
            return self.output_folder
        return self.folders.get(cert_type, self.output_folder)

    def cancel(self) -> None:
        """Stop the batch after the certificate currently being generated."""
        self.progress.cancelled = True
        self._update_progress("Batch generation cancelled by user")

    def get_summary(self) -> dict:
        """Return summary statistics for the last run."""
        total = self.progress.total
        return {
            "total": total,
            "successes": self.progress.successes,
            "failures": self.progress.failures,
            "skipped": self.progress.skipped,
            "cancelled": self.progress.cancelled,
            "success_rate": self.progress.successes / total * 100 if total else 0,
        }

"""
Sign certificate signing requests (CSR) from OPC UA devices.

Some products create their own key pair and only export a request (PKCS#10,
``.csr``, PEM or DER): the private key never leaves the device. The project CA
signs the request and the device imports the certificate.

The request decides the public key, the subject, and the Subject Alternative
Names. The CA decides everything else, so the certificate gets the same OPC UA
profile as one created here (see :mod:`opcuacertmanager.core.application_cert`):
KeyUsage for the key type, the Extended Key Usage of the chosen kind, key
identifiers, and ``CA:FALSE``. Extensions the request asks for, other than the
SAN, are ignored.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from cryptography import x509
from cryptography.hazmat.primitives.asymmetric.types import CertificatePublicKeyTypes
from cryptography.x509.oid import NameOID

from opcuacertmanager.core.application_cert import (
    CLIENT_EKU,
    SERVER_EKU,
    build_san_entries,
    format_name,
    sign_public_key,
    validate_certificate_name,
    validate_positive_days,
)
from opcuacertmanager.core.ca import load_ca
from opcuacertmanager.core.keys import issuer_mismatch, key_label, key_type_of
from opcuacertmanager.utils.cert_export import (
    ExportFormat,
    load_certificate,
    resolve_certificate_extension,
    same_public_key,
    serialize_certificate,
)

CSR_KINDS = ("server", "client", "user")
EXTENDED_KEY_USAGE = {"server": SERVER_EKU, "client": CLIENT_EKU, "user": CLIENT_EKU}


@dataclass
class CsrInfo:
    """What a request asks for, to show it before signing."""

    subject: str
    common_name: str
    key: str
    application_uris: list[str] = field(default_factory=list)
    dns_names: list[str] = field(default_factory=list)
    ip_addresses: list[str] = field(default_factory=list)

    @property
    def san_list(self) -> list[str]:
        """The SAN entries as ``URI:...``, ``DNS:...``, and ``IP:...`` strings."""
        return (
            [f"URI:{uri}" for uri in self.application_uris]
            + [f"DNS:{name}" for name in self.dns_names]
            + [f"IP:{address}" for address in self.ip_addresses]
        )


def load_csr(path: str | Path) -> x509.CertificateSigningRequest:
    """
    Load a PEM or DER request and check its signature.

    Raises:
        ValueError: The file is not a request, or its signature is invalid
            (the request was changed after the device signed it).
    """
    data = Path(path).read_bytes()
    try:
        csr = x509.load_pem_x509_csr(data) if b"-----BEGIN" in data else x509.load_der_x509_csr(data)
    except ValueError as error:
        raise ValueError(f"{Path(path).name} is not a certificate signing request (PKCS#10).") from error
    if not csr.is_signature_valid:
        raise ValueError(f"The signature of {Path(path).name} is not valid: the request was changed or is damaged.")
    return csr


def _public_key(csr: x509.CertificateSigningRequest) -> CertificatePublicKeyTypes:
    key = csr.public_key()
    key_type_of(key)  # raises ValueError for key types OPC UA does not use
    return key


def inspect_csr(csr: x509.CertificateSigningRequest) -> CsrInfo:
    """Return the subject, key, and SAN entries of a request."""
    names = csr.subject.get_attributes_for_oid(NameOID.COMMON_NAME)
    try:
        key = key_label(*key_type_of(csr.public_key()))
    except ValueError as error:
        key = str(error)
    info = CsrInfo(
        subject=format_name(csr.subject),
        common_name=str(names[0].value) if names else "",
        key=key,
    )
    try:
        san = csr.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    except x509.ExtensionNotFound:
        return info
    info.application_uris = san.get_values_for_type(x509.UniformResourceIdentifier)
    info.dns_names = san.get_values_for_type(x509.DNSName)
    info.ip_addresses = [str(address) for address in san.get_values_for_type(x509.IPAddress)]
    return info


def csr_problems(csr: x509.CertificateSigningRequest, kind: str) -> list[str]:
    """
    Return why the request cannot be signed as ``kind`` (empty when it can).

    Server and client requests need a Common Name and exactly one ApplicationUri;
    user requests need a Common Name (their SAN is left out of the certificate).
    """
    if kind not in CSR_KINDS:
        return [f"The certificate type must be one of {', '.join(CSR_KINDS)}."]
    problems = []
    info = inspect_csr(csr)
    if not info.common_name.strip():
        problems.append("The request has no Common Name (CN).")
    try:
        key_type_of(csr.public_key())
    except ValueError as error:
        problems.append(str(error))
    if kind != "user" and len(info.application_uris) != 1:
        problems.append(
            "OPC UA certificates need exactly one ApplicationUri (URI: SAN entry); "
            f"the request has {len(info.application_uris)}. Fix the ApplicationUri on the device and export the "
            "request again."
        )
    return problems


def default_certificate_name(common_name: str, default: str = "signed_cert") -> str:
    """Create a safe file name from a Common Name."""
    name = common_name.strip().replace(" ", "_")
    safe = "".join(character for character in name if character.isalnum() or character in "._-")
    return safe or default


def sign_csr(
    csr_path: str | Path,
    output_folder: str | Path,
    ca_folder: str | Path,
    kind: str = "server",
    validity_days: int = 365,
    export_format: ExportFormat = "PEM",
    cert_extension: str | None = None,
    certificate_name: str | None = None,
    overwrite: bool = True,
    ca_password: str | None = None,
) -> dict[str, Any]:
    """
    Sign a device's request with the project CA and write the certificate.

    Only ``<certificate_name><extension>`` is written: the private key stays
    on the device. The default name comes from the request's Common Name.

    Returns:
        ``success``, ``cert_path``, ``key_path`` (always None), ``pfx_path``
        (None), ``expires_at``, ``subject``, ``issuer``, ``serial_number``,
        ``warnings``, and ``error``, like the other certificate functions.
    """
    try:
        validate_positive_days(validity_days)
        csr = load_csr(csr_path)
        problems = csr_problems(csr, kind)
        if problems:
            raise ValueError(" ".join(problems))
        info = inspect_csr(csr)
        name = certificate_name or default_certificate_name(info.common_name)
        validate_certificate_name(name)

        ca_private_key, ca_cert = load_ca(ca_folder, ca_password)
        folder = Path(output_folder)
        cert_path = folder / f"{name}{resolve_certificate_extension(export_format, cert_extension)}"
        if not overwrite and cert_path.exists():
            raise FileExistsError(f"Output file already exists: {cert_path}")

        public_key = _public_key(csr)
        san_entries = [] if kind == "user" else build_san_entries(info.san_list, require_uri=True)
        cert = sign_public_key(
            public_key, csr.subject, san_entries, ca_private_key, ca_cert, validity_days, EXTENDED_KEY_USAGE[kind]
        )
        folder.mkdir(parents=True, exist_ok=True)
        cert_path.write_bytes(serialize_certificate(cert, export_format))

        warnings = _check_written(cert_path, public_key, ca_cert)
        mismatch = issuer_mismatch(key_type_of(public_key)[0], ca_private_key)
        if mismatch:
            warnings.insert(0, mismatch)
        if kind == "user" and info.san_list:
            warnings.append("The request's SAN entries were left out: user certificates have no SAN.")
        return {
            "success": True,
            "cert_path": str(cert_path),
            "key_path": None,
            "pfx_path": None,
            "expires_at": cert.not_valid_after_utc.isoformat(),
            "subject": format_name(cert.subject),
            "issuer": format_name(cert.issuer),
            "serial_number": format(cert.serial_number, "x"),
            "warnings": warnings,
            "error": None,
        }
    except Exception as error:  # noqa: BLE001 - returned to the UI as a message
        return {
            "success": False,
            "cert_path": None,
            "key_path": None,
            "pfx_path": None,
            "expires_at": None,
            "subject": None,
            "issuer": None,
            "serial_number": None,
            "warnings": [],
            "error": str(error),
        }


def _check_written(cert_path: Path, public_key: CertificatePublicKeyTypes, ca_cert: x509.Certificate) -> list[str]:
    """Re-read the certificate and check its chain, key, and validity."""
    try:
        cert = load_certificate(cert_path)
    except Exception as error:  # noqa: BLE001 - reported to the user
        return [f"The written certificate cannot be read back: {error}"]
    problems = []
    try:
        cert.verify_directly_issued_by(ca_cert)
    except Exception:  # noqa: BLE001
        problems.append("The certificate signature does not verify against the CA.")
    if not same_public_key(cert.public_key(), public_key):
        problems.append("The certificate does not carry the request's public key.")
    if not cert.not_valid_before_utc <= datetime.now(UTC) <= cert.not_valid_after_utc:
        problems.append("The certificate is not valid at the current time.")
    return problems

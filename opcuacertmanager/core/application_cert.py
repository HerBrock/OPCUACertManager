"""
OPC UA application instance certificates signed by the project CA.

The profile follows OPC UA Part 6 (application instance certificate):

- BasicConstraints ``CA:FALSE`` (critical).
- KeyUsage (critical): digitalSignature, nonRepudiation, keyEncipherment,
  dataEncipherment for RSA keys; digitalSignature only for ECC keys.
- ExtendedKeyUsage serverAuth and/or clientAuth (optional for ECC, but kept,
  because products use it to tell servers from clients).
- SubjectAltName with exactly one ``URI`` (the ApplicationUri) plus the
  host names (``DNS``) and IP addresses (``IP``) the application is reached at.
- Subject and Authority Key Identifiers.
- RSA 2048, 3072, or 4096 bits, or an ECC key on an OPC UA curve (see
  :mod:`opcuacertmanager.core.keys`), signed with the hash that fits the CA key.

Server and client certificates differ only in their default Extended Key
Usage, see :mod:`opcuacertmanager.core.server_cert` and :mod:`opcuacertmanager.core.client_cert`.
"""

from __future__ import annotations

import ipaddress
import re
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives.asymmetric.types import CertificatePublicKeyTypes
from cryptography.x509.oid import ExtendedKeyUsageOID

from opcuacertmanager.core.ca import (
    CLOCK_SKEW_ALLOWANCE,
    VALID_KEY_SIZES,
    build_subject,
    ca_chain,
    format_name,
    load_ca,
)
from opcuacertmanager.core.keys import (
    RSA,
    PrivateKey,
    generate_private_key,
    is_ecc,
    issuer_mismatch,
    key_type_of,
    signature_hash,
    validate_key_type,
)
from opcuacertmanager.utils.cert_export import (
    ExportFormat,
    export_pfx,
    load_certificate,
    load_private_key,
    resolve_certificate_extension,
    same_public_key,
    serialize_certificate,
    validate_password,
    write_private_key,
)

SERVER_EKU = (ExtendedKeyUsageOID.SERVER_AUTH, ExtendedKeyUsageOID.CLIENT_AUTH)
CLIENT_EKU = (ExtendedKeyUsageOID.CLIENT_AUTH,)

_URI_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*:\S+$")


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


def validate_key_size(key_size: int) -> None:
    """Validate the supported RSA key sizes."""
    if key_size not in VALID_KEY_SIZES:
        raise ValueError(f"key_size must be one of {VALID_KEY_SIZES}; received {key_size}.")


def validate_positive_days(validity_days: int) -> None:
    """Validate a positive certificate validity period."""
    if validity_days <= 0:
        raise ValueError("validity_days must be greater than zero.")


def validate_certificate_name(certificate_name: str) -> None:
    """Reject names that are empty or could escape the output folder."""
    name = (certificate_name or "").strip()
    if not name or "/" in name or "\\" in name or ".." in name or Path(name).name != name:
        raise ValueError("certificate_name must be a simple filename without path separators or '..'.")


def validate_application_uri(uri: str) -> None:
    """Check that an ApplicationUri looks like a URI (``urn:...``, ``http://...``)."""
    if not _URI_PATTERN.match(uri or ""):
        raise ValueError(f"'{uri}' is not a valid ApplicationUri. Use a URI such as urn:host:company:product.")


def parse_san_entry(entry: str) -> x509.GeneralName:
    """
    Convert ``DNS:name``, ``IP:address``, or ``URI:uri`` into a SAN entry.

    Raises:
        ValueError: Unknown prefix, empty value, invalid IP address, or invalid URI.
    """
    prefix, separator, value = entry.strip().partition(":")
    prefix = prefix.strip().upper()
    value = value.strip()
    if not separator or prefix not in {"DNS", "IP", "URI"}:
        raise ValueError(f"SAN entry '{entry}' must start with DNS:, IP:, or URI:")
    if not value:
        raise ValueError(f"SAN entry '{entry}' has no value")
    if prefix == "DNS":
        return x509.DNSName(value)
    if prefix == "IP":
        try:
            return x509.IPAddress(ipaddress.ip_address(value))
        except ValueError as error:
            raise ValueError(f"SAN entry '{entry}' is not a valid IP address") from error
    validate_application_uri(value)
    return x509.UniformResourceIdentifier(value)


def build_san_entries(san_list: Sequence[str] | None, require_uri: bool = True) -> list[x509.GeneralName]:
    """
    Parse a list of SAN strings.

    Args:
        san_list: Entries such as ``["URI:urn:host:app", "DNS:host", "IP:10.0.0.5"]``.
        require_uri: Require exactly one ``URI:`` entry (the OPC UA ApplicationUri).
    """
    entries = [parse_san_entry(item) for item in san_list or [] if item.strip()]
    uris = [entry for entry in entries if isinstance(entry, x509.UniformResourceIdentifier)]
    if require_uri and len(uris) != 1:
        raise ValueError(
            f"OPC UA certificates need exactly one URI: SAN entry with the ApplicationUri (found {len(uris)})."
        )
    return entries


def suggest_application_uri(common_name: str, product: str = "opcua") -> str:
    """Suggest an ApplicationUri such as ``urn:kepware-server.local:opcua``."""
    host = re.sub(r"[^A-Za-z0-9.\-]", "-", common_name.strip()) or "host"
    return f"urn:{host}:{product}"


# ---------------------------------------------------------------------------
# Building and writing
# ---------------------------------------------------------------------------


def generate_key(key_size: int = 2048, key_type: str = RSA) -> PrivateKey:
    """Generate an application key: RSA of ``key_size`` bits, or ECC on the curve ``key_type``."""
    return generate_private_key(key_type, key_size)


def application_key_usage(key: PrivateKey | CertificatePublicKeyTypes) -> x509.KeyUsage:
    """Return the OPC UA KeyUsage for an application key (OPC 10000-6, Table 50)."""
    rsa_key = not is_ecc(key_type_of(key)[0])
    return x509.KeyUsage(
        digital_signature=True,
        content_commitment=rsa_key,
        key_encipherment=rsa_key,
        data_encipherment=rsa_key,
        key_agreement=False,
        key_cert_sign=False,
        crl_sign=False,
        encipher_only=False,
        decipher_only=False,
    )


def build_application_certificate(
    private_key: PrivateKey,
    ca_private_key: PrivateKey,
    ca_cert: x509.Certificate,
    country_name: str,
    state_name: str,
    locality_name: str,
    organization_name: str,
    common_name: str,
    san_list: Sequence[str] | None,
    validity_days: int,
    extended_key_usage: Sequence[x509.ObjectIdentifier],
    require_application_uri: bool = True,
) -> x509.Certificate:
    """Build an application certificate signed by the CA."""
    subject = build_subject(country_name, state_name, locality_name, organization_name, common_name)
    san_entries = build_san_entries(san_list, require_uri=require_application_uri)
    return sign_public_key(
        private_key.public_key(), subject, san_entries, ca_private_key, ca_cert, validity_days, extended_key_usage
    )


def sign_public_key(
    public_key: CertificatePublicKeyTypes,
    subject: x509.Name,
    san_entries: Sequence[x509.GeneralName],
    ca_private_key: PrivateKey,
    ca_cert: x509.Certificate,
    validity_days: int,
    extended_key_usage: Sequence[x509.ObjectIdentifier],
) -> x509.Certificate:
    """
    Issue an OPC UA end-entity certificate for ``public_key``.

    Used for keys generated here and for keys of certificate signing requests
    (CSR), whose private key never leaves the device. Adds the profile
    extensions described in the module docstring; ``san_entries`` may be
    empty (user certificates).
    """
    validate_positive_days(validity_days)
    now = datetime.now(UTC)
    not_after = now + timedelta(days=validity_days)
    if not_after > ca_cert.not_valid_after_utc:
        raise ValueError(
            "The certificate would outlive the CA "
            f"(CA valid until {ca_cert.not_valid_after_utc:%Y-%m-%d}). Reduce the validity."
        )

    try:
        ca_ski = ca_cert.extensions.get_extension_for_class(x509.SubjectKeyIdentifier).value
        aki = x509.AuthorityKeyIdentifier.from_issuer_subject_key_identifier(ca_ski)
    except x509.ExtensionNotFound:  # CAs created before 0.3.0
        aki = x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_private_key.public_key())

    builder = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(ca_cert.subject)
        .public_key(public_key)
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - CLOCK_SKEW_ALLOWANCE)
        .not_valid_after(not_after)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(application_key_usage(public_key), critical=True)
        .add_extension(x509.ExtendedKeyUsage(list(extended_key_usage)), critical=False)
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(public_key), critical=False)
        .add_extension(aki, critical=False)
    )
    if san_entries:
        builder = builder.add_extension(x509.SubjectAlternativeName(san_entries), critical=False)
    return builder.sign(ca_private_key, signature_hash(ca_private_key))


def self_check(
    cert_path: Path,
    key_path: Path,
    ca_cert: x509.Certificate,
    key_password: str | None = None,
) -> list[str]:
    """
    Re-read the written files and check them.

    Returns:
        A list of problems; empty when the certificate loads, is signed by the
        CA, matches its private key, and is currently valid.
    """
    problems: list[str] = []
    try:
        cert = load_certificate(cert_path)
        key = load_private_key(key_path, key_password)
    except Exception as error:  # noqa: BLE001 - reported to the user
        return [f"The written files cannot be read back: {error}"]
    try:
        cert.verify_directly_issued_by(ca_cert)
    except Exception:  # noqa: BLE001
        problems.append("The certificate signature does not verify against the CA.")
    if not same_public_key(key.public_key(), cert.public_key()):
        problems.append("The private key does not match the certificate.")
    now = datetime.now(UTC)
    if not cert.not_valid_before_utc <= now <= cert.not_valid_after_utc:
        problems.append("The certificate is not valid at the current time.")
    return problems


def create_application_certificate(
    output_folder: str | Path,
    ca_folder: str | Path,
    extended_key_usage: Sequence[x509.ObjectIdentifier],
    default_name: str,
    key_size: int = 2048,
    country_name: str = "ES",
    state_name: str = "Madrid",
    locality_name: str = "Madrid",
    organization_name: str = "MyCompany",
    common_name: str = "opcua-application",
    san_list: Sequence[str] | None = None,
    validity_days: int = 365,
    export_format: ExportFormat = "PEM",
    cert_extension: str | None = None,
    certificate_name: str | None = None,
    overwrite: bool = True,
    ca_password: str | None = None,
    key_password: str | None = None,
    pfx_password: str | None = None,
    create_pfx: bool = False,
    require_application_uri: bool = True,
    key_type: str = RSA,
) -> dict:
    """
    Create, sign, save, and verify an application certificate.

    ``key_type`` is ``"RSA"`` (with ``key_size`` bits) or an ECC curve such
    as ``"nistP256"``; an ECC certificate signed by a CA with another key type
    is still written, with a warning.

    Files written to ``output_folder``:

    - ``<certificate_name><extension>``: the certificate (PEM or DER).
    - ``<certificate_name>_key.pem``: the private key (encrypted with ``key_password`` if given).
    - ``<certificate_name>.pfx``: PKCS#12 bundle with key and CA chain, when ``create_pfx``.

    Returns:
        ``success``, ``cert_path``, ``key_path``, ``pfx_path``,
        ``expires_at``, ``subject``, ``issuer``, ``serial_number``,
        ``warnings`` (self-check problems and key type mismatches), and ``error``.
    """
    if certificate_name is None:
        certificate_name = default_name
    try:
        validate_key_type(key_type, key_size)
        validate_positive_days(validity_days)
        validate_certificate_name(certificate_name)
        validate_password(key_password)
        if create_pfx:
            validate_password(pfx_password)

        ca_private_key, ca_cert = load_ca(ca_folder, ca_password)

        folder = Path(output_folder)
        extension = resolve_certificate_extension(export_format, cert_extension)
        cert_path = folder / f"{certificate_name}{extension}"
        key_path = folder / f"{certificate_name}_key.pem"
        pfx_path = folder / f"{certificate_name}.pfx"
        targets = [cert_path, key_path] + ([pfx_path] if create_pfx else [])
        if not overwrite:
            existing = [path for path in targets if path.exists()]
            if existing:
                raise FileExistsError(f"Output file already exists: {existing[0]}")

        private_key = generate_key(key_size, key_type)
        cert = build_application_certificate(
            private_key,
            ca_private_key,
            ca_cert,
            country_name,
            state_name,
            locality_name,
            organization_name,
            common_name,
            san_list,
            validity_days,
            extended_key_usage,
            require_application_uri,
        )

        folder.mkdir(parents=True, exist_ok=True)
        cert_path.write_bytes(serialize_certificate(cert, export_format))
        write_private_key(private_key, key_path, key_password)
        if create_pfx:
            export_pfx(cert, private_key, pfx_path, pfx_password, ca_chain(ca_folder), friendly_name=common_name)

        return {
            "success": True,
            "cert_path": str(cert_path),
            "key_path": str(key_path),
            "pfx_path": str(pfx_path) if create_pfx else None,
            "expires_at": cert.not_valid_after_utc.isoformat(),
            "subject": format_name(cert.subject),
            "issuer": format_name(cert.issuer),
            "serial_number": format(cert.serial_number, "x"),
            "warnings": [
                *([mismatch] if (mismatch := issuer_mismatch(key_type, ca_private_key)) else []),
                *self_check(cert_path, key_path, ca_cert, key_password),
            ],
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

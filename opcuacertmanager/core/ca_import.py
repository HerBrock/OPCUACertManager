"""
Create a project CA from an existing CA instead of generating one.

The CA comes from the user's files: a certificate and a private key (PEM or
DER, PKCS#8 or PKCS#1, plain or encrypted), or a PFX/PKCS#12 bundle with the
certificate, key, and chain. It may be a self-signed **root** CA, or an
**intermediate** CA signed by an external root (for example a customer's
corporate PKI); then the root certificate is needed too, and its CRL if there
is one.

The imported CA is written with exactly the files of a created CA (see
:mod:`opcuacertmanager.core.ca`), so the rest of the application cannot tell
the difference. The source files are never changed.

Rules are in ``docs/CA_IMPORT_SPEC.md``: :func:`inspect_ca` lists what blocks
the import (``errors``) and what only deserves a warning (``warnings``).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID

from opcuacertmanager.core.ca import (
    CA_CERT_FILE,
    CA_KEY_FILE,
    CHAIN_FILE,
    ROOT_CERT_FILE,
    ROOT_FOLDER,
    _crl_state,
    format_name,
    write_crl,
)
from opcuacertmanager.core.keys import RSA, RSA_KEY_SIZES, PrivateKey, key_label, key_type_of
from opcuacertmanager.core.project_manager import load_project_config, log_certificate, save_project_config
from opcuacertmanager.utils.cert_export import (
    PasswordRequiredError,
    same_public_key,
    validate_password,
    write_private_key,
)

PFX_SUFFIXES = (".pfx", ".p12")
WARNING_DAYS = 365
ROOT = "root"
INTERMEDIATE = "intermediate"


# ---------------------------------------------------------------- reading


def is_pfx(path: str | Path) -> bool:
    """True for a ``.pfx`` or ``.p12`` file."""
    return Path(path).suffix.lower() in PFX_SUFFIXES


def _password_bytes(password: str | None) -> bytes | None:
    return password.encode("utf-8") if password else None


def load_any_certificate(path: str | Path) -> x509.Certificate:
    """Load a PEM or DER certificate (the first one of a PEM file with several)."""
    data = Path(path).read_bytes()
    try:
        if b"-----BEGIN" in data:
            return x509.load_pem_x509_certificate(data)
        return x509.load_der_x509_certificate(data)
    except ValueError as error:
        raise ValueError(f"{Path(path).name} is not a certificate in PEM or DER format.") from error


def load_any_private_key(path: str | Path, password: str | None = None) -> PrivateKey:
    """
    Load a private key in any common format: PEM PKCS#8 or PKCS#1 (``RSA PRIVATE KEY``,
    ``EC PRIVATE KEY``, also the legacy ``Proc-Type: 4,ENCRYPTED``) or DER.

    Raises:
        PasswordRequiredError: The key is encrypted and no password was given.
        ValueError: Wrong password, not a private key, or not RSA or ECC.
    """
    name = Path(path).name
    data = Path(path).read_bytes()
    loader = serialization.load_pem_private_key if b"-----BEGIN" in data else serialization.load_der_private_key
    try:
        key = loader(data, password=_password_bytes(password))
    except TypeError as error:
        if password:
            raise ValueError(f"{name} is not encrypted; leave the password empty.") from error
        raise PasswordRequiredError(f"{name} is protected by a password.") from error
    except ValueError as error:
        raise ValueError(f"Cannot open {name}: wrong password or not a private key.") from error
    try:
        key_type_of(key)  # type: ignore[arg-type]
    except ValueError as error:
        raise ValueError(f"{name}: {error}") from error
    return key  # type: ignore[return-value]


def load_any_crl(path: str | Path) -> x509.CertificateRevocationList:
    """Load a PEM or DER CRL."""
    data = Path(path).read_bytes()
    try:
        if b"-----BEGIN" in data:
            return x509.load_pem_x509_crl(data)
        return x509.load_der_x509_crl(data)
    except ValueError as error:
        raise ValueError(f"{Path(path).name} is not a CRL in PEM or DER format.") from error


def read_pfx(path: str | Path, password: str | None) -> tuple[PrivateKey, x509.Certificate, list[x509.Certificate]]:
    """
    Read the key, certificate, and chain of a PFX/PKCS#12 file.

    Raises:
        PasswordRequiredError: The file needs a password and none was given.
        ValueError: Wrong password, or the file has no key or certificate.
    """
    name = Path(path).name
    try:
        key, cert, chain = pkcs12.load_key_and_certificates(Path(path).read_bytes(), _password_bytes(password))
    except ValueError as error:
        if not password:
            raise PasswordRequiredError(f"{name} is protected by a password.") from error
        raise ValueError(f"Cannot open {name}: wrong password or not a PFX file.") from error
    if key is None or cert is None:
        raise ValueError(f"{name} must contain the CA certificate and its private key.")
    try:
        key_type_of(key)  # type: ignore[arg-type]
    except ValueError as error:
        raise ValueError(f"{name}: {error}") from error
    return key, cert, list(chain)  # type: ignore[return-value]


# -------------------------------------------------------------- inspection


@dataclass
class Inspection:
    """What :func:`inspect_ca` found. The import is only possible when ``errors`` is empty."""

    kind: str  # "root" or "intermediate"
    subject: str
    issuer: str
    key: str  # such as "RSA 2048 bits" or "ECC nistP256"
    not_before: datetime
    not_after: datetime
    root_subject: str | None = None
    revoked_count: int = 0
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass
class CASource:
    """Everything read from the user's files, before anything is written."""

    key: PrivateKey
    cert: x509.Certificate
    root: x509.Certificate | None
    crl: x509.CertificateRevocationList | None
    root_crl: x509.CertificateRevocationList | None
    files: list[str]


def _is_self_signed(cert: x509.Certificate) -> bool:
    if cert.issuer != cert.subject:
        return False
    try:
        cert.verify_directly_issued_by(cert)
    except Exception:  # noqa: BLE001 - any failure means "not self-signed"
        return False
    return True


def _issued_by(cert: x509.Certificate, issuer: x509.Certificate) -> bool:
    try:
        cert.verify_directly_issued_by(issuer)
    except Exception:  # noqa: BLE001 - any failure means "not issued by"
        return False
    return True


def _basic_constraints(cert: x509.Certificate) -> x509.BasicConstraints | None:
    try:
        return cert.extensions.get_extension_for_class(x509.BasicConstraints).value
    except x509.ExtensionNotFound:
        return None


def _key_usage(cert: x509.Certificate) -> x509.KeyUsage | None:
    try:
        return cert.extensions.get_extension_for_class(x509.KeyUsage).value
    except x509.ExtensionNotFound:
        return None


def read_ca_source(
    cert_path: str | Path,
    key_path: str | Path | None = None,
    source_password: str | None = None,
    root_cert_path: str | Path | None = None,
    crl_path: str | Path | None = None,
    root_crl_path: str | Path | None = None,
) -> CASource:
    """
    Read the CA from the user's files. ``cert_path`` may be a PFX file, which
    also holds the key and usually the root certificate.

    Raises:
        PasswordRequiredError, ValueError, OSError: A file cannot be read.
    """
    chain: list[x509.Certificate] = []
    if is_pfx(cert_path):
        key, cert, chain = read_pfx(cert_path, source_password)
        files = [Path(cert_path).name]
    else:
        if key_path is None or not str(key_path).strip():
            raise ValueError("Choose the CA private key file.")
        cert = load_any_certificate(cert_path)
        key = load_any_private_key(key_path, source_password)
        files = [Path(cert_path).name, Path(key_path).name]
    root = load_any_certificate(root_cert_path) if root_cert_path else None
    if root is None and not _is_self_signed(cert):
        root = next((candidate for candidate in chain if _issued_by(cert, candidate)), None)
    crl = load_any_crl(crl_path) if crl_path else None
    root_crl = load_any_crl(root_crl_path) if root_crl_path else None
    files += [Path(path).name for path in (root_cert_path, crl_path, root_crl_path) if path]
    return CASource(key, cert, root, crl, root_crl, files)


def inspect_ca(source: CASource, now: datetime | None = None) -> Inspection:
    """Check the CA against the import rules; see ``docs/CA_IMPORT_SPEC.md``."""
    now = now or datetime.now(UTC)
    cert, key = source.cert, source.key
    errors: list[str] = []
    warnings: list[str] = []

    try:
        key_type, key_size = key_type_of(cert.public_key())
        key_text = key_label(key_type, key_size)
        if key_type == RSA and key_size not in RSA_KEY_SIZES:
            sizes = ", ".join(str(size) for size in RSA_KEY_SIZES)
            errors.append(f"The CA has a {key_size}-bit RSA key; OPC UA uses {sizes} bits.")
    except ValueError as error:
        key_text = "?"
        errors.append(f"The CA key cannot be used for OPC UA: {error}")

    constraints = _basic_constraints(cert)
    if constraints is None or not constraints.ca:
        errors.append("The certificate is not a CA (Basic Constraints CA=true is missing).")
    usage = _key_usage(cert)
    if usage is None:
        warnings.append("The CA has no Key Usage extension; strict OPC UA stacks may reject it.")
    else:
        if not usage.key_cert_sign:
            errors.append("The CA's Key Usage does not allow signing certificates (keyCertSign).")
        if not usage.crl_sign:
            warnings.append("The CA's Key Usage does not allow signing CRLs (cRLSign); strict clients reject its CRL.")
    if not same_public_key(key.public_key(), cert.public_key()):
        errors.append("The private key does not belong to the CA certificate.")
    if now < cert.not_valid_before_utc:
        errors.append(f"The CA is not valid yet (from {cert.not_valid_before_utc:%Y-%m-%d}).")
    elif now > cert.not_valid_after_utc:
        errors.append(f"The CA expired on {cert.not_valid_after_utc:%Y-%m-%d}.")
    elif cert.not_valid_after_utc - now < timedelta(days=WARNING_DAYS):
        warnings.append(f"The CA expires on {cert.not_valid_after_utc:%Y-%m-%d}; certificates cannot outlive it.")
    if isinstance(cert.signature_hash_algorithm, hashes.SHA1):
        warnings.append("The CA certificate is signed with SHA-1, which current OPC UA policies reject.")

    kind = ROOT if _is_self_signed(cert) else INTERMEDIATE
    root_subject = None
    if kind == INTERMEDIATE:
        root = source.root
        if root is None:
            errors.append("The CA is signed by another CA: choose the root CA certificate that signed it.")
        else:
            root_subject = format_name(root.subject)
            if not _issued_by(cert, root):
                errors.append("The root certificate did not sign this CA.")
            elif not _is_self_signed(root):
                errors.append("Only a CA signed directly by a self-signed root CA can be imported.")
            root_constraints = _basic_constraints(root)
            if root_constraints is None or not root_constraints.ca:
                errors.append("The root certificate is not a CA.")
            if now > root.not_valid_after_utc:
                errors.append(f"The root CA expired on {root.not_valid_after_utc:%Y-%m-%d}.")
        if constraints is not None and constraints.ca and constraints.path_length not in (None, 0):
            warnings.append(
                f"The CA allows {constraints.path_length} more CA level(s) below it; this application only "
                "issues end certificates."
            )
        if source.root_crl is None:
            warnings.append("No root CRL was given: devices that check the whole chain may reject the certificates.")
        elif root is not None and not source.root_crl.is_signature_valid(root.public_key()):  # type: ignore[arg-type]
            errors.append("The root CRL was not signed by the root CA.")

    revoked = 0
    if source.crl is not None:
        if not source.crl.is_signature_valid(cert.public_key()):  # type: ignore[arg-type]
            errors.append("The CRL was not signed by this CA.")
        revoked = len(list(source.crl))

    return Inspection(
        kind=kind,
        subject=format_name(cert.subject),
        issuer=format_name(cert.issuer),
        key=key_text,
        not_before=cert.not_valid_before_utc,
        not_after=cert.not_valid_after_utc,
        root_subject=root_subject,
        revoked_count=revoked,
        errors=errors,
        warnings=warnings,
    )


# ------------------------------------------------------------------ import


def import_ca(
    ca_folder: str | Path,
    cert_path: str | Path,
    key_path: str | Path | None = None,
    source_password: str | None = None,
    key_password: str | None = None,
    root_cert_path: str | Path | None = None,
    crl_path: str | Path | None = None,
    root_crl_path: str | Path | None = None,
) -> dict[str, Any]:
    """
    Import an existing CA as the project CA.

    Writes ``ca_cert.pem``, ``ca_key.pem`` (PKCS#8, encrypted with
    ``key_password`` when given), and the CRL; for an intermediate CA also
    ``root/root_ca_cert.pem``, ``ca_chain.pem``, and the root CRL when given.
    An imported CRL keeps its entries and is re-signed with the next CRL
    number, so devices that hold the old list accept the new one.

    Returns:
        The keys of :func:`opcuacertmanager.core.ca.create_ca` plus ``kind``,
        ``files`` (source file names), and ``warnings``. ``success`` is False
        with ``error`` (every blocking rule, one per line) when the CA cannot
        be imported; nothing is written then.
    """
    result: dict[str, Any] = {
        "success": False,
        "ca_key_path": None,
        "ca_cert_path": None,
        "crl_path": None,
        "expires_at": None,
        "subject": None,
        "issuer": None,
        "root_cert_path": None,
        "root_key_path": None,
        "chain_path": None,
        "root_expires_at": None,
        "root_subject": None,
        "kind": None,
        "files": [],
        "warnings": [],
        "error": None,
    }
    try:
        folder = Path(ca_folder).resolve()
        if any(path.exists() for path in (folder / CA_KEY_FILE, folder / CA_CERT_FILE)):
            raise FileExistsError(f"A CA already exists in {folder}. The project CA is immutable.")
        validate_password(key_password)
        source = read_ca_source(cert_path, key_path, source_password, root_cert_path, crl_path, root_crl_path)
        inspection = inspect_ca(source)
        if inspection.errors:
            raise ValueError("\n".join(inspection.errors))

        folder.mkdir(parents=True, exist_ok=True)
        cert = source.cert
        write_private_key(source.key, folder / CA_KEY_FILE, key_password)
        (folder / CA_CERT_FILE).write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        if source.crl is not None:
            entries, number = _crl_state(source.crl)
        else:
            entries, number = [], 0
        crl_file = write_crl(folder, source.key, cert, entries, number + 1)

        root = source.root if inspection.kind == INTERMEDIATE else None
        if root is not None:
            root_folder = folder / ROOT_FOLDER
            root_folder.mkdir(exist_ok=True)
            (root_folder / ROOT_CERT_FILE).write_bytes(root.public_bytes(serialization.Encoding.PEM))
            (folder / CHAIN_FILE).write_bytes(
                b"".join(item.public_bytes(serialization.Encoding.PEM) for item in (cert, root))
            )
            if source.root_crl is not None:
                for encoding, suffix in ((serialization.Encoding.PEM, "pem"), (serialization.Encoding.DER, "crl")):
                    (root_folder / f"root_ca_crl.{suffix}").write_bytes(source.root_crl.public_bytes(encoding))

        result.update(
            success=True,
            ca_key_path=str(folder / CA_KEY_FILE),
            ca_cert_path=str(folder / CA_CERT_FILE),
            crl_path=str(crl_file),
            expires_at=cert.not_valid_after_utc.isoformat(),
            subject=inspection.subject,
            issuer=inspection.issuer,
            root_cert_path=str(folder / ROOT_FOLDER / ROOT_CERT_FILE) if root else None,
            chain_path=str(folder / CHAIN_FILE) if root else None,
            root_expires_at=root.not_valid_after_utc.isoformat() if root else None,
            root_subject=inspection.root_subject,
            kind=inspection.kind,
            files=source.files,
            warnings=inspection.warnings,
        )
    except Exception as error:  # noqa: BLE001 - returned to the UI as a message
        result["error"] = str(error)
    return result


def _subject_value(cert_subject: x509.Name, oid: x509.ObjectIdentifier) -> str:
    values = cert_subject.get_attributes_for_oid(oid)
    return str(values[0].value) if values else ""


def record_imported_ca(project_path: str | Path, result: dict[str, Any]) -> None:
    """
    Remember in the project that its CA was imported, take the project's default
    subject from the CA, and log it with status ``imported``.
    """
    cert = x509.load_pem_x509_certificate(Path(result["ca_cert_path"]).read_bytes())
    config = load_project_config(project_path)
    config.update(
        ca_origin="imported",
        ca_imported_at=datetime.now(UTC).isoformat(),
        ca_source_files=result.get("files", []),
        ca_kind=result.get("kind"),
    )
    for setting, oid in (
        ("country", NameOID.COUNTRY_NAME),
        ("state", NameOID.STATE_OR_PROVINCE_NAME),
        ("locality", NameOID.LOCALITY_NAME),
        ("organization", NameOID.ORGANIZATION_NAME),
        ("common_name_ca", NameOID.COMMON_NAME),
    ):
        if value := _subject_value(cert.subject, oid):
            config[setting] = value
    save_project_config(project_path, config)
    if result.get("root_cert_path"):
        log_certificate(
            project_path,
            "root_ca_cert",
            "ca",
            result["root_cert_path"],
            result["root_expires_at"],
            result["root_subject"],
            result["root_subject"],
            "imported",
        )
    log_certificate(
        project_path,
        "ca_cert",
        "ca",
        result["ca_cert_path"],
        result["expires_at"],
        result["subject"],
        result["issuer"],
        "imported",
    )


__all__ = [
    "INTERMEDIATE",
    "ROOT",
    "CASource",
    "Inspection",
    "import_ca",
    "inspect_ca",
    "is_pfx",
    "load_any_certificate",
    "load_any_crl",
    "load_any_private_key",
    "read_ca_source",
    "read_pfx",
    "record_imported_ca",
]

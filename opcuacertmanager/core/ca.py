"""
Project Certificate Authority: creation, loading, and its revocation list.

Files in the CA folder:

- ``ca_cert.pem``: self-signed CA certificate.
- ``ca_key.pem``: CA private key (PKCS#8 PEM, optionally password-protected).
- ``ca_crl.pem`` and ``ca_crl.crl``: the Certificate Revocation List in PEM
  and DER. OPC UA applications that trust the CA usually need its CRL too.

A project can also have a two-level CA. Then the files above belong to an
*intermediate* CA, which issues every certificate exactly as a single CA
does, and the CA folder also holds:

- ``ca_chain.pem``: the intermediate and the root certificate, in that order.
- ``root/root_ca_cert.pem``, ``root/root_ca_crl.pem``, and ``root/root_ca_crl.crl``:
  the self-signed root CA, which only signs the intermediate CA and its own CRL.

The root CA's private key never stays in the project: it is written to a
folder the user chooses (a USB stick kept in a safe), protected by its own
mandatory password, which must differ from the issuing CA's password. It is
only needed to re-sign the root CRL (:func:`resign_root_crl`). Projects made
by 1.0.0 kept it in ``root/root_ca_key.pem``; :func:`move_root_key` takes it out.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.x509.oid import NameOID

from opcuacertmanager.core.keys import (
    RSA,
    RSA_KEY_SIZES,
    PrivateKey,
    generate_private_key,
    key_type_of,
    signature_hash,
)
from opcuacertmanager.utils.cert_export import (
    KeyProtectionError,
    is_private_key_encrypted,
    load_private_key,
    same_public_key,
    validate_password,
    write_private_key,
)

VALID_KEY_SIZES = RSA_KEY_SIZES
CA_KEY_FILE = "ca_key.pem"
CA_CERT_FILE = "ca_cert.pem"
CRL_PEM_FILE = "ca_crl.pem"
CRL_DER_FILE = "ca_crl.crl"
CHAIN_FILE = "ca_chain.pem"
ROOT_FOLDER = "root"
ROOT_KEY_FILE = "root_ca_key.pem"
ROOT_CERT_FILE = "root_ca_cert.pem"
ROOT_CRL_PEM_FILE = "root_ca_crl.pem"
ROOT_CRL_DER_FILE = "root_ca_crl.crl"

# Certificates start this much in the past so that devices whose clock is a
# little behind do not reject a certificate that was just issued.
CLOCK_SKEW_ALLOWANCE = timedelta(minutes=5)
MAX_ROOT_DAYS = 36500


def generate_ca_key(key_size: int = 2048, key_type: str = RSA) -> PrivateKey:
    """
    Generate a CA private key.

    Args:
        key_size: RSA key size in bits (2048, 3072, or 4096); ignored for ECC.
        key_type: ``"RSA"`` or an OPC UA ECC curve name such as ``"nistP256"``.

    Raises:
        ValueError: If the key type or size is not supported.
    """
    return generate_private_key(key_type, key_size)


def build_subject(
    country_name: str,
    state_name: str,
    locality_name: str,
    organization_name: str,
    common_name: str,
) -> x509.Name:
    """Build a distinguished name; empty optional parts are left out."""
    if not common_name.strip():
        raise ValueError("Common Name is required.")
    if len(country_name.strip()) != 2:
        raise ValueError("Country must be a two-letter code (for example AR or ES).")
    parts = [
        (NameOID.COUNTRY_NAME, country_name.strip().upper()),
        (NameOID.STATE_OR_PROVINCE_NAME, state_name.strip()),
        (NameOID.LOCALITY_NAME, locality_name.strip()),
        (NameOID.ORGANIZATION_NAME, organization_name.strip()),
        (NameOID.COMMON_NAME, common_name.strip()),
    ]
    return x509.Name([x509.NameAttribute(oid, value) for oid, value in parts if value])


def build_ca_certificate(
    private_key: PrivateKey,
    country_name: str = "ES",
    state_name: str = "Madrid",
    locality_name: str = "Madrid",
    organization_name: str = "MiEmpresa",
    common_name: str = "My OPC UA CA",
    validity_days: int = 3650,
    path_length: int = 0,
    issuer_key: PrivateKey | None = None,
    issuer_cert: x509.Certificate | None = None,
) -> x509.Certificate:
    """
    Build a CA certificate, self-signed or signed by ``issuer_key``/``issuer_cert``.

    With the default ``path_length`` 0 the CA may sign application
    certificates but not other CAs; a root CA of a two-level project has 1.
    The certificate carries Subject and Authority Key Identifiers so that
    OPC UA stacks can build the chain, and is signed with SHA-256, or SHA-384
    for a 384-bit ECC signer.
    """
    if validity_days <= 0:
        raise ValueError("Validity days must be greater than zero.")

    subject = build_subject(country_name, state_name, locality_name, organization_name, common_name)
    now = datetime.now(UTC)
    not_after = now + timedelta(days=validity_days)
    ski = x509.SubjectKeyIdentifier.from_public_key(private_key.public_key())
    signer, issuer, aki_source = private_key, subject, ski
    if issuer_key is not None and issuer_cert is not None:
        signer, issuer = issuer_key, issuer_cert.subject
        aki_source = x509.SubjectKeyIdentifier.from_public_key(issuer_key.public_key())
        not_after = min(not_after, issuer_cert.not_valid_after_utc)

    return (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(private_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - CLOCK_SKEW_ALLOWANCE)
        .not_valid_after(not_after)
        .add_extension(x509.BasicConstraints(ca=True, path_length=path_length), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                content_commitment=False,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=True,
                crl_sign=True,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(ski, critical=False)
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_subject_key_identifier(aki_source),
            critical=False,
        )
        .sign(signer, signature_hash(signer))
    )

    """Return a readable subject or issuer string such as ``C=AR, O=Acme, CN=host``."""


def format_name(name: x509.Name) -> str:
    aliases = {
        NameOID.COUNTRY_NAME: "C",
        NameOID.STATE_OR_PROVINCE_NAME: "ST",
        NameOID.LOCALITY_NAME: "L",
        NameOID.ORGANIZATION_NAME: "O",
        NameOID.COMMON_NAME: "CN",
    }
    return ", ".join(f"{aliases.get(attr.oid, attr.oid.dotted_string)}={_attribute_text(attr.value)}" for attr in name)


def _attribute_text(value: str | bytes) -> str:
    """Return a name attribute value as text (rare binary values as hex)."""
    return value if isinstance(value, str) else value.hex()


def create_ca(
    ca_folder: str | Path,
    key_size: int = 2048,
    country_name: str = "ES",
    state_name: str = "Madrid",
    locality_name: str = "Madrid",
    organization_name: str = "MiEmpresa",
    common_name: str = "My OPC UA CA",
    validity_days: int = 3650,
    overwrite: bool = False,
    key_password: str | None = None,
    key_type: str = RSA,
    two_level: bool = False,
    root_key_folder: str | Path | None = None,
    root_key_password: str | None = None,
) -> dict[str, Any]:
    """
    Create and save the project CA and an empty CRL.

    With ``two_level`` a root CA is created first, with the same subject (its
    Common Name ends in " Root"), key type, and twice the validity. It signs
    the intermediate CA, which is written as the project CA and issues every
    certificate. The root certificate and CRL go to the ``root`` subfolder;
    the root key goes to ``root_key_folder``, outside the project, encrypted
    with ``root_key_password``, and is written before anything else so that a
    failure leaves no half-made CA.

    The project CA is immutable: if ``ca_key.pem`` or ``ca_cert.pem`` already
    exists in ``ca_folder`` the call fails unless ``overwrite`` is True.

    Args:
        ca_folder: Destination folder for the CA files.
        key_size: RSA key size (2048, 3072, or 4096); ignored for ECC.
        country_name: Two-letter country code.
        state_name: State or province (optional).
        locality_name: City or locality (optional).
        organization_name: Organization name.
        common_name: CA common name.
        validity_days: Validity period in days.
        overwrite: Replace an existing CA. Only for tests and tooling.
        key_password: Encrypts ``ca_key.pem`` when given (at least 8 characters).
            For a two-level CA it must differ from ``root_key_password``.
        key_type: ``"RSA"`` or an ECC curve (``nistP256``, ``nistP384``,
            ``brainpoolP256r1``, ``brainpoolP384r1``). ECC certificates
            should be issued by a CA on the same curve.
        two_level: Create a root CA and an intermediate (issuing) CA.
        root_key_folder: Two-level only, required: where the root key goes.
            Must be outside the project folder.
        root_key_password: Two-level only, required: the root key's password.

    Returns:
        ``success``, ``ca_key_path``, ``ca_cert_path``, ``crl_path``,
        ``expires_at``, ``subject``, ``issuer``, ``error``, ``warnings``, and
        for a two-level CA ``root_cert_path``, ``root_key_path``, ``chain_path``,
        ``root_expires_at``, and ``root_subject`` (None otherwise).
    """
    try:
        folder_path = Path(ca_folder).resolve()
        key_path = folder_path / CA_KEY_FILE
        cert_path = folder_path / CA_CERT_FILE
        root_path = folder_path / ROOT_FOLDER
        existing = [key_path, cert_path, root_path / ROOT_CERT_FILE]
        if not overwrite and any(path.exists() for path in existing):
            raise FileExistsError(f"A CA already exists in {folder_path}. The project CA is immutable.")
        validate_password(key_password)
        warnings: list[str] = []
        root_key_path: Path | None = None
        if two_level:
            root_key_path = _root_key_destination(folder_path, root_key_folder, common_name)
            _check_root_password(root_key_password, key_password)

        def build(key: PrivateKey, name: str, days: int, **options: Any) -> x509.Certificate:
            return build_ca_certificate(
                key, country_name, state_name, locality_name, organization_name, name, days, **options
            )

        build_subject(country_name, state_name, locality_name, organization_name, common_name)  # fail early
        folder_path.mkdir(parents=True, exist_ok=True)

        root_key: PrivateKey | None = None
        root_cert: x509.Certificate | None = None
        if two_level:
            root_key = generate_ca_key(key_size, key_type)
            root_cert = build(
                root_key, root_common_name(common_name), min(validity_days * 2, MAX_ROOT_DAYS), path_length=1
            )
        private_key = generate_ca_key(key_size, key_type)
        certificate = build(private_key, common_name, validity_days, issuer_key=root_key, issuer_cert=root_cert)

        if root_key is not None and root_cert is not None and root_key_path is not None:
            warnings += _write_root_key(root_key, root_key_path, root_key_password)
            root_path.mkdir(parents=True, exist_ok=True)
            (root_path / ROOT_CERT_FILE).write_bytes(root_cert.public_bytes(serialization.Encoding.PEM))
            write_crl(root_path, root_key, root_cert, [], crl_number=1, prefix="root_ca")
            (folder_path / CHAIN_FILE).write_bytes(
                b"".join(cert.public_bytes(serialization.Encoding.PEM) for cert in (certificate, root_cert))
            )
        write_private_key(private_key, key_path, key_password)
        cert_path.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
        crl_path = write_crl(folder_path, private_key, certificate, [], crl_number=1)

        return {
            "success": True,
            "ca_key_path": str(key_path),
            "ca_cert_path": str(cert_path),
            "crl_path": str(crl_path),
            "expires_at": certificate.not_valid_after_utc.isoformat(),
            "subject": format_name(certificate.subject),
            "issuer": format_name(certificate.issuer),
            "root_cert_path": str(root_path / ROOT_CERT_FILE) if root_cert else None,
            "root_key_path": str(root_key_path) if root_cert else None,
            "chain_path": str(folder_path / CHAIN_FILE) if root_cert else None,
            "root_expires_at": root_cert.not_valid_after_utc.isoformat() if root_cert else None,
            "root_subject": format_name(root_cert.subject) if root_cert else None,
            "warnings": warnings,
            "error": None,
        }
    except Exception as error:  # noqa: BLE001 - returned to the UI as a message
        return {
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
            "warnings": [],
            "error": str(error),
        }


def root_key_file_name(common_name: str) -> str:
    """File name of a root CA key outside the project, such as ``Plant_1_CA_root_ca_key.pem``."""
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", common_name.strip()).strip("._") or "project"
    return f"{slug[:60]}_root_ca_key.pem"


def _project_root(ca_folder: Path) -> Path:
    """The project folder that holds ``ca_folder`` (the folder with project_config.json), or the CA folder."""
    for folder in (ca_folder, *ca_folder.parents):
        if (folder / "project_config.json").is_file():
            return folder
    return ca_folder


def _root_key_destination(ca_folder: Path, root_key_folder: str | Path | None, common_name: str) -> Path:
    """Check the folder chosen for the root key and return the key's path in it."""
    if root_key_folder is None or not str(root_key_folder).strip():
        raise ValueError("A two-level CA needs a folder outside the project for the root CA key.")
    folder = Path(root_key_folder).resolve()
    if not folder.is_dir():
        raise ValueError(f"The folder for the root CA key does not exist: {folder}")
    if folder.is_relative_to(_project_root(ca_folder)):
        raise ValueError("The root CA key must be saved outside the project folder, for example on a USB stick.")
    path = folder / root_key_file_name(common_name)
    if path.exists():
        raise FileExistsError(f"{path} already exists. Choose another folder; a root key is never overwritten.")
    return path


def _check_root_password(root_password: str | None, key_password: str | None) -> None:
    if not root_password:
        raise ValueError("The root CA key needs a password.")
    validate_password(root_password)
    if key_password is not None and key_password == root_password:
        raise ValueError("The root CA key and the issuing CA key need different passwords.")


def _write_root_key(root_key: PrivateKey, path: Path, password: str | None) -> list[str]:
    """Write the root key outside the project. Removable media without permissions get a warning."""
    try:
        write_private_key(root_key, path, password)
    except KeyProtectionError:
        write_private_key(root_key, path, password, protect=False)
        return [
            f"{path.parent} does not support file permissions (for example a FAT32 USB stick): "
            "the root key is protected by its password only. Keep the medium in a safe place."
        ]
    return []


def resign_root_crl(ca_folder: str | Path, root_key_path: str | Path, root_password: str | None) -> Path:
    """
    Re-sign the root CA's CRL with the root key loaded from outside the project.

    Raises:
        FileNotFoundError: The project has no root CA.
        PasswordRequiredError, ValueError: Wrong password, or the key is not the root CA's.
    """
    root_cert = load_root_ca_certificate(ca_folder)
    if root_cert is None:
        raise FileNotFoundError("This project has a single CA, without a root CA.")
    root_key = load_private_key(root_key_path, root_password)
    if not same_public_key(root_key.public_key(), root_cert.public_key()):
        raise ValueError(f"{Path(root_key_path).name} is not the key of this project's root CA.")
    root_folder = Path(ca_folder) / ROOT_FOLDER
    entries, number = _crl_state(load_crl(root_folder, "root_ca"))
    return write_crl(root_folder, root_key, root_cert, entries, number + 1, prefix="root_ca")


def move_root_key(
    ca_folder: str | Path, destination: str | Path, old_password: str | None, new_password: str
) -> dict[str, Any]:
    """
    Take the root key of a project made by 1.0.0 out of the project.

    The key is written to ``destination`` encrypted with ``new_password``
    (mandatory, different from the issuing CA key's password ``old_password``
    when that key has one), read back and checked, and only then deleted from
    the project.

    Returns:
        ``root_key_path`` and ``warnings``.
    """
    folder = Path(ca_folder).resolve()
    source = folder / ROOT_FOLDER / ROOT_KEY_FILE
    root_cert = load_root_ca_certificate(folder)
    if root_cert is None or not source.is_file():
        raise FileNotFoundError("This project has no root CA key to move.")
    root_key = load_private_key(source, old_password)
    if not same_public_key(root_key.public_key(), root_cert.public_key()):
        raise ValueError(f"{ROOT_KEY_FILE} is not the key of this project's root CA.")
    issuing_password = old_password if ca_key_is_encrypted(folder) else None
    _check_root_password(new_password, issuing_password)
    names = root_cert.subject.get_attributes_for_oid(NameOID.COMMON_NAME)
    common_name = str(names[0].value).removesuffix(" Root") if names else folder.name
    path = _root_key_destination(folder, destination, common_name)
    warnings = _write_root_key(root_key, path, new_password)
    if not same_public_key(load_private_key(path, new_password).public_key(), root_cert.public_key()):
        path.unlink(missing_ok=True)
        raise ValueError("The copied root key could not be read back; the original was kept.")
    source.unlink()
    return {"root_key_path": str(path), "warnings": warnings}


def root_key_in_project(ca_folder: str | Path) -> bool:
    """True when a root CA key made by 1.0.0 is still inside the project."""
    return (Path(ca_folder) / ROOT_FOLDER / ROOT_KEY_FILE).is_file()


def root_common_name(common_name: str) -> str:
    """Common Name of the root CA of a two-level project, such as ``Plant 1 CA Root`` (at most 64 characters)."""
    return f"{common_name.strip()[:59]} Root"


def load_root_ca_certificate(ca_folder: str | Path) -> x509.Certificate | None:
    """Return the root CA certificate of a two-level project, or None for a single CA."""
    path = Path(ca_folder) / ROOT_FOLDER / ROOT_CERT_FILE
    if not path.is_file():
        return None
    return x509.load_pem_x509_certificate(path.read_bytes())


def ca_chain(ca_folder: str | Path) -> list[x509.Certificate]:
    """The issuing CA certificate followed by its root, if any: the chain to put in a PFX file."""
    chain = [x509.load_pem_x509_certificate((Path(ca_folder) / CA_CERT_FILE).read_bytes())]
    root = load_root_ca_certificate(ca_folder)
    if root is not None:
        chain.append(root)
    return chain


def ca_key_is_encrypted(ca_folder: str | Path) -> bool:
    """Return True if the CA private key in ``ca_folder`` is password-protected."""
    key_path = Path(ca_folder) / CA_KEY_FILE
    return key_path.is_file() and is_private_key_encrypted(key_path)


def ca_key_type(ca_folder: str | Path) -> tuple[str, int] | None:
    """Return ``(key_type, key_size)`` of the CA in ``ca_folder``, or None when there is no readable CA."""
    try:
        certificate = x509.load_pem_x509_certificate((Path(ca_folder) / CA_CERT_FILE).read_bytes())
        return key_type_of(certificate.public_key())
    except (OSError, ValueError):
        return None


def load_ca(ca_folder: str | Path, password: str | None = None) -> tuple[PrivateKey, x509.Certificate]:
    """
    Load the CA key and certificate.

    Raises:
        FileNotFoundError: The CA files are missing.
        PasswordRequiredError: The CA key is encrypted and no password was given.
        ValueError: Wrong password, or the key does not match the certificate.
    """
    folder = Path(ca_folder)
    key_path = folder / CA_KEY_FILE
    cert_path = folder / CA_CERT_FILE
    if not key_path.is_file() or not cert_path.is_file():
        raise FileNotFoundError(f"CA files not found in {folder}")

    private_key = load_private_key(key_path, password)
    certificate = x509.load_pem_x509_certificate(cert_path.read_bytes())
    if not same_public_key(private_key.public_key(), certificate.public_key()):
        raise ValueError("ca_key.pem does not belong to ca_cert.pem.")
    return private_key, certificate


# ---------------------------------------------------------------------------
# Certificate Revocation List
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RevokedEntry:
    """One revoked certificate in the CRL."""

    serial_number: int
    revocation_date: datetime
    reason: x509.ReasonFlags | None = None


def build_crl(
    ca_key: PrivateKey,
    ca_cert: x509.Certificate,
    revoked: list[RevokedEntry],
    crl_number: int,
) -> x509.CertificateRevocationList:
    """
    Build a CRL signed by the CA.

    ``nextUpdate`` is the CA expiry date: this offline CA publishes a new CRL
    only when a certificate is revoked, and clients must not treat the list as
    expired in between.
    """
    now = datetime.now(UTC)
    builder = (
        x509.CertificateRevocationListBuilder()
        .issuer_name(ca_cert.subject)
        .last_update(now - CLOCK_SKEW_ALLOWANCE)
        .next_update(max(ca_cert.not_valid_after_utc, now + timedelta(days=1)))
        .add_extension(x509.CRLNumber(crl_number), critical=False)
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()),
            critical=False,
        )
    )
    for entry in revoked:
        revoked_builder = (
            x509.RevokedCertificateBuilder().serial_number(entry.serial_number).revocation_date(entry.revocation_date)
        )
        if entry.reason is not None:
            revoked_builder = revoked_builder.add_extension(x509.CRLReason(entry.reason), critical=False)
        builder = builder.add_revoked_certificate(revoked_builder.build())
    return builder.sign(ca_key, signature_hash(ca_key))


def write_crl(
    ca_folder: str | Path,
    ca_key: PrivateKey,
    ca_cert: x509.Certificate,
    revoked: list[RevokedEntry],
    crl_number: int,
    prefix: str = "ca",
) -> Path:
    """Build the CRL and write it as ``<prefix>_crl.pem`` and ``<prefix>_crl.crl``; return the PEM path."""
    crl = build_crl(ca_key, ca_cert, revoked, crl_number)
    folder = Path(ca_folder)
    pem_path = folder / f"{prefix}_crl.pem"
    pem_path.write_bytes(crl.public_bytes(serialization.Encoding.PEM))
    (folder / f"{prefix}_crl.crl").write_bytes(crl.public_bytes(serialization.Encoding.DER))
    return pem_path


def load_crl(ca_folder: str | Path, prefix: str = "ca") -> x509.CertificateRevocationList | None:
    """Return the project's CRL (or the root CA's, with ``prefix="root_ca"``), or None if it is missing."""
    path = Path(ca_folder) / f"{prefix}_crl.pem"
    if not path.is_file():
        return None
    return x509.load_pem_x509_crl(path.read_bytes())


def _crl_state(crl: x509.CertificateRevocationList | None) -> tuple[list[RevokedEntry], int]:
    """Return the revoked entries and the current CRL number."""
    if crl is None:
        return [], 0
    entries = []
    for revoked in crl:
        try:
            reason = revoked.extensions.get_extension_for_class(x509.CRLReason).value.reason
        except x509.ExtensionNotFound:
            reason = None
        entries.append(RevokedEntry(revoked.serial_number, revoked.revocation_date_utc, reason))
    try:
        number = crl.extensions.get_extension_for_class(x509.CRLNumber).value.crl_number
    except x509.ExtensionNotFound:
        number = 0
    return entries, number


def refresh_crl(ca_folder: str | Path, ca_password: str | None = None) -> Path:
    """
    Re-sign the CRL with the same entries (creates it for CAs made before 0.3.0).

    In a two-level project made by 1.0.0 whose root key is still in the
    ``root`` folder, the root CRL is re-signed too. Otherwise use
    :func:`resign_root_crl` with the root key from its offline storage.
    """
    ca_key, ca_cert = load_ca(ca_folder, ca_password)
    entries, number = _crl_state(load_crl(ca_folder))
    path = write_crl(ca_folder, ca_key, ca_cert, entries, number + 1)
    root_folder = Path(ca_folder) / ROOT_FOLDER
    root_cert = load_root_ca_certificate(ca_folder)
    if root_cert is not None and (root_folder / ROOT_KEY_FILE).is_file():
        root_key = load_private_key(root_folder / ROOT_KEY_FILE, ca_password)
        root_entries, root_number = _crl_state(load_crl(root_folder, "root_ca"))
        write_crl(root_folder, root_key, root_cert, root_entries, root_number + 1, prefix="root_ca")
    return path


def is_revoked(ca_folder: str | Path, cert: x509.Certificate) -> bool:
    """Return True if ``cert`` is listed in the project's CRL."""
    crl = load_crl(ca_folder)
    return crl is not None and crl.get_revoked_certificate_by_serial_number(cert.serial_number) is not None


def revoke_certificate(
    ca_folder: str | Path,
    cert: x509.Certificate,
    ca_password: str | None = None,
    reason: x509.ReasonFlags | None = x509.ReasonFlags.unspecified,
) -> Path:
    """
    Add a certificate issued by this CA to the CRL and re-publish it.

    Raises:
        ValueError: The certificate was not issued by this CA, or is already revoked.
    """
    ca_key, ca_cert = load_ca(ca_folder, ca_password)
    try:
        cert.verify_directly_issued_by(ca_cert)
    except Exception as error:
        raise ValueError("The certificate was not issued by this project's CA.") from error

    entries, number = _crl_state(load_crl(ca_folder))
    if any(entry.serial_number == cert.serial_number for entry in entries):
        raise ValueError("The certificate is already revoked.")
    entries.append(RevokedEntry(cert.serial_number, datetime.now(UTC), reason))
    return write_crl(ca_folder, ca_key, ca_cert, entries, number + 1)

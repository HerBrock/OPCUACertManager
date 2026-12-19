"""
Renewal of certificates issued by the project CA.

A renewed certificate keeps the subject, the Subject Alternative Name (so the
ApplicationUri, host names, and IP addresses), and the Extended Key Usage of
the old one, and gets a new serial number, a new validity, and the current
OPC UA profile extensions. It is written with the same file names, so the
application finds it where it found the old one; the old files are moved to
``archive/<name>_<date>`` next to them first.

By default a new key pair is generated, which is the safer choice. With
``new_key=False`` the old public key is signed again; that is the only way to
renew a certificate signed from a device request (CSR), whose private key
stays on the device.

OPC UA peers usually trust a certificate itself, not only its CA, so a renewed
certificate must be installed on the application and in the trust lists of
its peers again. The old certificate stays valid until it expires, unless it
is revoked, so the change can be made without downtime.
"""

from __future__ import annotations

import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from cryptography import x509
from cryptography.hazmat.primitives.asymmetric.types import CertificatePublicKeyTypes

from opcuacertmanager.core.application_cert import CLIENT_EKU, generate_key, self_check, sign_public_key
from opcuacertmanager.core.ca import ca_chain, format_name, load_ca, revoke_certificate
from opcuacertmanager.core.keys import key_type_of
from opcuacertmanager.utils.cert_export import (
    ExportFormat,
    export_pfx,
    load_certificate,
    load_private_key,
    serialize_certificate,
    validate_password,
    write_private_key,
)

ARCHIVE_FOLDER = "archive"


def certificate_files(cert_path: str | Path) -> dict[str, Path]:
    """The files that belong to a certificate: ``cert``, ``key``, and ``pfx`` (they may not exist)."""
    path = Path(cert_path)
    return {
        "cert": path,
        "key": path.with_name(f"{path.stem}_key.pem"),
        "pfx": path.with_name(f"{path.stem}.pfx"),
    }


def original_validity_days(cert: x509.Certificate) -> int:
    """The validity the certificate was issued with, in whole days."""
    return max(1, round((cert.not_valid_after_utc - cert.not_valid_before_utc).total_seconds() / 86400))


def renewal_info(cert_path: str | Path) -> dict[str, Any]:
    """
    What the renewal dialog needs to know about a certificate.

    Returns:
        ``validity_days`` (as originally issued), ``has_key`` (the private key
        file is next to the certificate), ``has_pfx``, ``key_type`` and
        ``key_size``, ``expires_at``, and ``subject``.
    """
    files = certificate_files(cert_path)
    cert = load_certificate(files["cert"])
    key_type, key_size = key_type_of(cert.public_key())
    return {
        "validity_days": original_validity_days(cert),
        "has_key": files["key"].is_file(),
        "has_pfx": files["pfx"].is_file(),
        "key_type": key_type,
        "key_size": key_size,
        "expires_at": cert.not_valid_after_utc,
        "subject": format_name(cert.subject),
    }


def _archive(files: list[Path], stamp: str) -> Path | None:
    existing = [path for path in files if path.is_file()]
    if not existing:
        return None
    base = existing[0].parent / ARCHIVE_FOLDER / f"{existing[0].stem}_{stamp}"
    # Two renewals within the same second get separate folders instead of overwriting each other.
    folder, counter = base, 1
    while folder.exists():
        counter += 1
        folder = base.with_name(f"{base.name}_{counter}")
    folder.mkdir(parents=True)
    for path in existing:
        shutil.move(str(path), folder / path.name)
    return folder


def renew_certificate(
    cert_path: str | Path,
    ca_folder: str | Path,
    validity_days: int | None = None,
    new_key: bool = True,
    key_password: str | None = None,
    pfx_password: str | None = None,
    revoke_old: bool = False,
    ca_password: str | None = None,
) -> dict[str, Any]:
    """
    Issue a new certificate that replaces ``cert_path``.

    Args:
        cert_path: The certificate to renew (PEM or DER); the new one keeps its format.
        ca_folder: The project CA folder.
        validity_days: Validity of the new certificate; by default the one the old certificate had.
        new_key: Generate a new key pair of the same type and size. Without it the old public key is signed again.
        key_password: Password for the new private key (``new_key``), or of the existing key
            (needed only to rebuild the ``.pfx`` without ``new_key``).
        pfx_password: Rebuild the ``.pfx`` with this password. Without it an existing ``.pfx`` is only archived.
        revoke_old: Add the old certificate to the CRL.
        ca_password: Password of the CA key.

    Returns:
        ``success``, ``cert_path``, ``key_path`` (None when the key was kept), ``pfx_path``,
        ``archive_folder``, ``expires_at``, ``subject``, ``issuer``, ``serial_number``,
        ``revoked`` (the old certificate was revoked), ``warnings``, and ``error``.
    """
    files = certificate_files(cert_path)
    try:
        if new_key:
            validate_password(key_password)
        if pfx_password is not None:
            validate_password(pfx_password)
        raw = files["cert"].read_bytes()
        export_format: ExportFormat = "PEM" if raw.lstrip().startswith(b"-----BEGIN") else "DER"
        old = load_certificate(files["cert"])
        try:
            is_ca = old.extensions.get_extension_for_class(x509.BasicConstraints).value.ca
        except x509.ExtensionNotFound:
            is_ca = False
        if is_ca:
            raise ValueError("A CA certificate cannot be renewed here.")
        try:
            san_entries = list(old.extensions.get_extension_for_class(x509.SubjectAlternativeName).value)
        except x509.ExtensionNotFound:
            san_entries = []
        try:
            usages = list(old.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value)
        except x509.ExtensionNotFound:
            usages = list(CLIENT_EKU)

        ca_private_key, ca_cert = load_ca(ca_folder, ca_password)
        days = validity_days if validity_days is not None else original_validity_days(old)

        warnings: list[str] = []
        private_key = None
        public_key: CertificatePublicKeyTypes
        if new_key:
            key_type, key_size = key_type_of(old.public_key())
            private_key = generate_key(key_size, key_type)
            public_key = private_key.public_key()
        else:
            public_key = old.public_key()
            if pfx_password is not None:
                if not files["key"].is_file():
                    raise FileNotFoundError(f"The private key {files['key'].name} is needed to rebuild the .pfx file.")
                private_key = load_private_key(files["key"], key_password)

        # Build before touching any file, so a failure leaves the old files in place.
        cert = sign_public_key(public_key, old.subject, san_entries, ca_private_key, ca_cert, days, usages)

        had_pfx = files["pfx"].is_file()
        stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
        archive_folder = _archive([files["cert"], files["pfx"], *([files["key"]] if new_key else [])], stamp)

        files["cert"].write_bytes(serialize_certificate(cert, export_format))
        if new_key:
            assert private_key is not None
            write_private_key(private_key, files["key"], key_password)
        pfx_path = None
        if pfx_password is not None and private_key is not None:
            common_names = old.subject.get_attributes_for_oid(x509.NameOID.COMMON_NAME)
            friendly = str(common_names[0].value) if common_names else files["cert"].stem
            export_pfx(cert, private_key, files["pfx"], pfx_password, ca_chain(ca_folder), friendly_name=friendly)
            pfx_path = str(files["pfx"])

        if had_pfx and pfx_path is None:
            warnings.append(f"The old {files['pfx'].name} was archived and not rebuilt: no PFX password was given.")
        if new_key:
            warnings.extend(self_check(files["cert"], files["key"], ca_cert, key_password))

        revoked = False
        if revoke_old:
            try:
                revoke_certificate(ca_folder, old, ca_password)
                revoked = True
            except ValueError as error:
                warnings.append(f"The old certificate was not revoked: {error}")

        return {
            "success": True,
            "cert_path": str(files["cert"]),
            "key_path": str(files["key"]) if new_key else None,
            "pfx_path": pfx_path,
            "archive_folder": str(archive_folder) if archive_folder else None,
            "expires_at": cert.not_valid_after_utc.isoformat(),
            "subject": format_name(cert.subject),
            "issuer": format_name(cert.issuer),
            "serial_number": format(cert.serial_number, "x"),
            "old_expires_at": old.not_valid_after_utc.isoformat(),
            "old_subject": format_name(old.subject),
            "old_issuer": format_name(old.issuer),
            "revoked": revoked,
            "warnings": warnings,
            "error": None,
        }
    except Exception as error:  # noqa: BLE001 - returned to the UI as a message
        return {
            "success": False,
            "cert_path": None,
            "key_path": None,
            "pfx_path": None,
            "archive_folder": None,
            "expires_at": None,
            "subject": None,
            "issuer": None,
            "serial_number": None,
            "revoked": False,
            "warnings": [],
            "error": str(error),
        }

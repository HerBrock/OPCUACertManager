"""
Serialization of certificates, private keys, and PKCS#12 bundles.

This is the single place where the application turns cryptography objects
into bytes on disk:

- Certificates: PEM (Base64 text) or DER (binary), with a ``.pem``, ``.cer``,
  or ``.crt`` filename.
- Private keys: PKCS#8 PEM, optionally encrypted with a password.
- PKCS#12 (``.pfx``): certificate, private key, and CA chain in one file, for
  products that import identities on Windows.
"""

from __future__ import annotations

import functools
import os
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.hazmat.primitives.asymmetric.types import PublicKeyTypes
from cryptography.hazmat.primitives.serialization import pkcs12

ExportFormat = Literal["PEM", "DER"]
PrivateKey = rsa.RSAPrivateKey | ec.EllipticCurvePrivateKey
VALID_CERT_EXTENSIONS = (".pem", ".cer", ".crt", ".der")
MIN_PASSWORD_LENGTH = 8


def serialize_certificate(cert: x509.Certificate, export_format: ExportFormat = "PEM") -> bytes:
    """Return a certificate as PEM text or DER binary."""
    if export_format == "PEM":
        return cert.public_bytes(serialization.Encoding.PEM)
    if export_format == "DER":
        return cert.public_bytes(serialization.Encoding.DER)
    raise ValueError("export_format must be 'PEM' or 'DER'.")


def resolve_certificate_extension(export_format: ExportFormat, cert_extension: str | None) -> str:
    """Return a validated filename extension (default ``.pem`` for PEM, ``.cer`` for DER)."""
    extension = (cert_extension or (".pem" if export_format == "PEM" else ".cer")).lower()
    if not extension.startswith("."):
        extension = f".{extension}"
    if extension not in VALID_CERT_EXTENSIONS:
        raise ValueError(f"cert_extension must be one of {VALID_CERT_EXTENSIONS}.")
    return extension


def validate_password(password: str | None) -> None:
    """Reject passwords that are too short to protect a private key."""
    if password is not None and len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Passwords must have at least {MIN_PASSWORD_LENGTH} characters.")


def serialize_private_key(private_key: PrivateKey, password: str | None = None) -> bytes:
    """Return a private key as PKCS#8 PEM, encrypted when a password is given."""
    validate_password(password)
    encryption: serialization.KeySerializationEncryption = (
        serialization.BestAvailableEncryption(password.encode("utf-8")) if password else serialization.NoEncryption()
    )
    return private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=encryption,
    )


class KeyProtectionError(OSError):
    """A file holding a private key could not be limited to the current user."""


@functools.cache
def _windows_user_sid() -> str:
    """Return the security identifier (SID) of the current Windows user."""
    output = subprocess.run(
        ["whoami", "/user", "/fo", "csv", "/nh"],
        capture_output=True,
        text=True,
        check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    ).stdout
    return output.strip().rsplit(",", 1)[-1].strip('"')


def restrict_permissions(path: Path) -> None:
    """
    Limit an existing file to the current user.

    On Windows the file's access control list is replaced: inherited entries
    are removed and only the current user keeps full control (``icacls``).
    On other systems the mode becomes ``0600``.

    Raises:
        KeyProtectionError: The permissions could not be changed, for example
            on a FAT32 USB stick, which has no access control lists.
    """
    try:
        if sys.platform == "win32":
            subprocess.run(
                ["icacls", str(path), "/inheritance:r", "/grant:r", f"*{_windows_user_sid()}:F"],
                capture_output=True,
                check=True,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        else:
            os.chmod(path, 0o600)
    except (OSError, subprocess.CalledProcessError) as error:
        raise KeyProtectionError(f"Could not limit {Path(path).name} to the current user: {error}") from error


def write_secret_file(path: str | Path, data: bytes, protect: bool = True) -> Path:
    """
    Write a file that holds a private key so that only the current user can read it.

    The file is created empty and locked first, and the secret is written only
    afterwards, so it is never readable by others, not even for a moment.
    An existing file is replaced.

    Args:
        path: Destination file.
        data: The bytes to write.
        protect: Lock the file to the current user. When False (for example
            a key exported to removable media) the file is written as is.

    Raises:
        KeyProtectionError: ``protect`` is True and the file could not be locked.
            The file is removed again, so no unprotected key is left behind.
    """
    path = Path(path)
    path.unlink(missing_ok=True)
    if sys.platform == "win32" or not protect:
        path.touch()
    else:
        os.close(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
    if protect:
        try:
            restrict_permissions(path)
        except KeyProtectionError:
            path.unlink(missing_ok=True)
            raise
    with path.open("r+b") as file:
        file.write(data)
    return path


def write_private_key(
    private_key: PrivateKey, path: str | Path, password: str | None = None, protect: bool = True
) -> Path:
    """Write a private key (see :func:`serialize_private_key`) readable by the current user only."""
    return write_secret_file(path, serialize_private_key(private_key, password), protect)


def load_private_key(path: str | Path, password: str | None = None) -> PrivateKey:
    """
    Load a PEM private key.

    Raises:
        PasswordRequiredError: The key is encrypted and no password was given.
        ValueError: The password is wrong or the file is not a private key.
    """
    data = Path(path).read_bytes()
    try:
        key = serialization.load_pem_private_key(data, password=password.encode("utf-8") if password else None)
    except TypeError as error:
        if password:
            raise ValueError(f"{Path(path).name} is not encrypted; leave the password empty.") from error
        raise PasswordRequiredError(f"{Path(path).name} is protected by a password.") from error
    except ValueError as error:
        raise ValueError(f"Cannot open {Path(path).name}: wrong password or invalid key.") from error
    if not isinstance(key, rsa.RSAPrivateKey | ec.EllipticCurvePrivateKey):
        raise ValueError(f"{Path(path).name} is not an RSA or ECC private key.")
    return key


def is_private_key_encrypted(path: str | Path) -> bool:
    """Return True if the PEM private key at ``path`` is password-protected."""
    data = Path(path).read_bytes()
    # PKCS#8 says so in its label; legacy PKCS#1 PEM in a "Proc-Type: 4,ENCRYPTED" header.
    return b"ENCRYPTED PRIVATE KEY" in data or b"Proc-Type: 4,ENCRYPTED" in data


class PasswordRequiredError(ValueError):
    """Raised when an encrypted private key is opened without a password."""


def export_pfx(
    cert: x509.Certificate,
    private_key: PrivateKey,
    output_path: str | Path,
    password: str | None,
    ca_certs: Sequence[x509.Certificate] = (),
    friendly_name: str | None = None,
) -> Path:
    """
    Write a PKCS#12 (.pfx) file with the certificate, its key, and the CA chain.

    Args:
        cert: The certificate.
        private_key: Its private key.
        output_path: Destination file.
        password: Password protecting the bundle. Most products require one.
        ca_certs: Issuer certificates to include.
        friendly_name: Display name shown by Windows certificate stores.
    """
    validate_password(password)
    encryption: serialization.KeySerializationEncryption = (
        serialization.BestAvailableEncryption(password.encode("utf-8")) if password else serialization.NoEncryption()
    )
    data = pkcs12.serialize_key_and_certificates(
        name=(friendly_name or "").encode("utf-8") or None,
        key=private_key,
        cert=cert,
        cas=list(ca_certs) or None,
        encryption_algorithm=encryption,
    )
    return write_secret_file(output_path, data)


def load_certificate(path: str | Path) -> x509.Certificate:
    """Load a certificate in PEM or DER encoding."""
    data = Path(path).read_bytes()
    if b"-----BEGIN CERTIFICATE-----" in data:
        return x509.load_pem_x509_certificate(data)
    try:
        return x509.load_der_x509_certificate(data)
    except ValueError as error:
        raise ValueError(f"Cannot load certificate: {path}") from error


def convert_certificate(
    input_path: str | Path,
    output_path: str | Path,
    output_format: ExportFormat,
) -> str:
    """Convert a certificate file between PEM and DER and return the output path."""
    input_path = Path(input_path)
    if not input_path.exists():
        raise FileNotFoundError(f"Certificate file not found: {input_path}")
    output_path = Path(output_path)
    output_path.write_bytes(serialize_certificate(load_certificate(input_path), output_format))
    return str(output_path)


def same_public_key(first: PublicKeyTypes, second: PublicKeyTypes) -> bool:
    """Return True if two public keys of any algorithm are the same key."""
    encoding = serialization.Encoding.DER
    key_format = serialization.PublicFormat.SubjectPublicKeyInfo
    return first.public_bytes(encoding, key_format) == second.public_bytes(encoding, key_format)

"""
Key types for the CA and the OPC UA certificates.

OPC UA has two families of security policies (OPC 10000-7):

- RSA policies (``Basic256Sha256``, ``Aes128_Sha256_RsaOaep``,
  ``Aes256_Sha256_RsaPss``): RSA keys of 2048 to 4096 bits, signed with SHA-256.
- ECC policies (``ECC_nistP256``, ``ECC_nistP384``, ``ECC_brainpoolP256r1``,
  ``ECC_brainpoolP384r1``): an elliptic curve key on the curve of the policy,
  signed with ECDSA and SHA-256 (256-bit curves) or SHA-384 (384-bit curves).

A key type is ``"RSA"`` (with a separate key size) or the name of an ECC
curve as OPC UA spells it. Certificates are signed with the hash that fits the
*signer's* key, so an ECC certificate should be issued by a CA on the same
curve: :func:`issuer_mismatch` returns a warning otherwise.
"""

from __future__ import annotations

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.hazmat.primitives.asymmetric.types import PublicKeyTypes

from opcuacertmanager.utils.cert_export import PrivateKey

RSA = "RSA"
RSA_KEY_SIZES = (2048, 3072, 4096)

# OPC UA curve name -> cryptography curve class.
ECC_CURVES: dict[str, type[ec.EllipticCurve]] = {
    "nistP256": ec.SECP256R1,
    "nistP384": ec.SECP384R1,
    "brainpoolP256r1": ec.BrainpoolP256R1,
    "brainpoolP384r1": ec.BrainpoolP384R1,
}
KEY_TYPES = (RSA, *ECC_CURVES)

# Every choice offered to the user, as (key_type, key_size); key_size is only
# meaningful for RSA.
__all__ = [
    "ECC_CURVES",
    "KEY_CHOICES",
    "KEY_TYPES",
    "RSA",
    "RSA_KEY_SIZES",
    "PrivateKey",
    "generate_private_key",
    "is_ecc",
    "issuer_mismatch",
    "key_label",
    "key_type_of",
    "parse_key_label",
    "signature_hash",
    "validate_key_type",
]

KEY_CHOICES: tuple[tuple[str, int], ...] = (
    *((RSA, size) for size in RSA_KEY_SIZES),
    *((curve, 0) for curve in ECC_CURVES),
)


def validate_key_type(key_type: str, key_size: int = 2048) -> None:
    """Raise ValueError for an unknown key type or an unsupported RSA key size."""
    if key_type not in KEY_TYPES:
        raise ValueError(f"Key type must be one of {', '.join(KEY_TYPES)}; received {key_type!r}.")
    if key_type == RSA and key_size not in RSA_KEY_SIZES:
        sizes = ", ".join(str(size) for size in RSA_KEY_SIZES)
        raise ValueError(f"RSA key size must be one of {sizes} bits; received {key_size}.")


def generate_private_key(key_type: str = RSA, key_size: int = 2048) -> PrivateKey:
    """Generate an RSA key of ``key_size`` bits or an ECC key on the curve ``key_type``."""
    validate_key_type(key_type, key_size)
    if key_type == RSA:
        return rsa.generate_private_key(public_exponent=65537, key_size=key_size)
    return ec.generate_private_key(ECC_CURVES[key_type]())


def key_type_of(key: PublicKeyTypes | PrivateKey) -> tuple[str, int]:
    """Return ``(key_type, key_size)`` of a key; ``key_size`` is 0 for ECC keys."""
    if isinstance(key, rsa.RSAPublicKey | rsa.RSAPrivateKey):
        return RSA, key.key_size
    if isinstance(key, ec.EllipticCurvePublicKey | ec.EllipticCurvePrivateKey):
        for name, curve in ECC_CURVES.items():
            if isinstance(key.curve, curve):
                return name, 0
        raise ValueError(f"The elliptic curve {key.curve.name} is not used by OPC UA.")
    raise ValueError(f"Unsupported key algorithm: {type(key).__name__}.")


def is_ecc(key_type: str) -> bool:
    """Return True for an ECC key type."""
    return key_type in ECC_CURVES


def key_label(key_type: str, key_size: int = 0) -> str:
    """Return a readable label such as ``RSA 2048`` or ``ECC nistP256``."""
    return f"RSA {key_size}" if key_type == RSA else f"ECC {key_type}"


def parse_key_label(label: str | int) -> tuple[str, int]:
    """
    Parse a key choice written by a person or stored in a file.

    Accepts ``"RSA 2048"``, ``"2048"`` (RSA), ``2048``, ``"ECC nistP256"``,
    and ``"nistP256"`` (curve names are not case-sensitive).

    Raises:
        ValueError: The text does not name a supported key.
    """
    text = str(label).strip()
    words = text.split()
    if len(words) == 2 and words[0].upper() in {RSA, "ECC"}:
        prefix, text = words[0].upper(), words[1]
        if (prefix == RSA) != text.isdigit():
            raise ValueError(f"'{label}' is not a supported key.")
    if text.isdigit():
        key_size = int(text)
        validate_key_type(RSA, key_size)
        return RSA, key_size
    for name in ECC_CURVES:
        if name.lower() == text.lower():
            return name, 0
    choices = ", ".join(str(size) for size in RSA_KEY_SIZES) + ", " + ", ".join(ECC_CURVES)
    raise ValueError(f"'{label}' is not a supported key. Use one of: {choices}.")


def signature_hash(signer_key: PrivateKey) -> hashes.SHA256 | hashes.SHA384:
    """Return the hash OPC UA expects with the signer's key: SHA-384 for 384-bit curves, else SHA-256."""
    if isinstance(signer_key, ec.EllipticCurvePrivateKey) and signer_key.curve.key_size >= 384:
        return hashes.SHA384()
    return hashes.SHA256()


def issuer_mismatch(key_type: str, issuer_key: PublicKeyTypes | PrivateKey) -> str | None:
    """
    Return a warning when a certificate is signed by a CA with another key type.

    An OPC UA security policy checks every signature in the chain with its own
    algorithm, so most products reject an ECC certificate issued by an RSA CA
    or by a CA on another curve, and an RSA certificate issued by an ECC CA.
    RSA certificates and CAs of different sizes work together.
    """
    issuer_type, _ = key_type_of(issuer_key)
    if issuer_type == key_type:
        return None
    issuer = "an RSA" if issuer_type == RSA else f"an ECC {issuer_type}"
    certificate = "RSA" if key_type == RSA else f"ECC {key_type}"
    return (
        f"This {certificate} certificate is signed by {issuer} CA. Most OPC UA products need "
        "the certificate and its CA to use the same key type; create the CA with the same key type."
    )

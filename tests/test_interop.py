"""Interoperability: open a real OPC UA secure session with generated certificates.

Uses the asyncua stack (``pip install asyncua``); skipped when it is not installed.
"""

from __future__ import annotations

import asyncio
import socket
from dataclasses import dataclass
from pathlib import Path

import pytest

asyncua = pytest.importorskip("asyncua")

from asyncua import Client, Server, ua  # noqa: E402
from asyncua.crypto.security_policies import (  # noqa: E402
    SecurityPolicyAes128Sha256RsaOaep,
    SecurityPolicyAes256Sha256RsaPss,
    SecurityPolicyBasic256Sha256,
)
from asyncua.crypto.truststore import TrustStore  # noqa: E402
from asyncua.crypto.validator import CertificateValidator, CertificateValidatorOptions  # noqa: E402

from opcuacertmanager.core.ca import create_ca, revoke_certificate  # noqa: E402
from opcuacertmanager.core.client_cert import create_client_certificate  # noqa: E402
from opcuacertmanager.core.server_cert import create_server_certificate  # noqa: E402
from opcuacertmanager.utils.cert_export import load_certificate  # noqa: E402

pytestmark = pytest.mark.interop


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


POLICIES = {
    "Basic256Sha256": (SecurityPolicyBasic256Sha256, ua.SecurityPolicyType.Basic256Sha256_SignAndEncrypt),
    "Aes128_Sha256_RsaOaep": (
        SecurityPolicyAes128Sha256RsaOaep,
        ua.SecurityPolicyType.Aes128Sha256RsaOaep_SignAndEncrypt,
    ),
    "Aes256_Sha256_RsaPss": (
        SecurityPolicyAes256Sha256RsaPss,
        ua.SecurityPolicyType.Aes256Sha256RsaPss_SignAndEncrypt,
    ),
}


@dataclass
class Setup:
    """A running-ready server and a client that trusts the same CA."""

    server: Server
    client: Client


async def _setup(
    tmp_path: Path,
    revoke_client: bool = False,
    policy: str = "Basic256Sha256",
    key_size: int = 2048,
    two_level: bool = False,
) -> Setup:
    """Create the CA, both certificates, the trust store, and the server and client objects.

    Nothing here is expected to fail: any error is a broken test setup and must
    fail the test, so callers keep this outside ``pytest.raises``.
    """
    ca = tmp_path / "ca"
    usb = tmp_path / "usb"
    usb.mkdir()
    result = create_ca(
        ca,
        common_name="Interop CA",
        key_size=key_size,
        two_level=two_level,
        root_key_folder=usb if two_level else None,
        root_key_password="root-password" if two_level else None,
    )
    assert result["success"], result["error"]
    server_cert = create_server_certificate(
        tmp_path / "server",
        ca,
        common_name="localhost",
        san_list=["URI:urn:interop:server", "DNS:localhost", "IP:127.0.0.1"],
        export_format="DER",
        cert_extension=".cer",
        key_size=key_size,
    )
    client_cert = create_client_certificate(
        tmp_path / "client",
        ca,
        common_name="interop-client",
        san_list=["URI:urn:interop:client", "DNS:localhost"],
        export_format="DER",
        cert_extension=".cer",
        key_size=key_size,
    )
    assert server_cert["success"], server_cert["error"]
    assert client_cert["success"], client_cert["error"]
    if revoke_client:
        revoke_certificate(ca, load_certificate(client_cert["cert_path"]))

    trusted = tmp_path / "trusted"
    crls = tmp_path / "crl"
    trusted.mkdir()
    crls.mkdir()
    (trusted / "ca.pem").write_bytes((ca / "ca_cert.pem").read_bytes())
    # asyncua only reads CRL files named *.pem or *.der.
    (crls / "ca_crl.pem").write_bytes((ca / "ca_crl.pem").read_bytes())
    if two_level:
        (trusted / "root.pem").write_bytes((ca / "root" / "root_ca_cert.pem").read_bytes())
        (crls / "root_ca_crl.pem").write_bytes((ca / "root" / "root_ca_crl.pem").read_bytes())
    store = TrustStore([trusted], [crls])
    await store.load()

    client_policy, server_policy = POLICIES[policy]
    url = f"opc.tcp://127.0.0.1:{_free_port()}/interop"
    server = Server()
    await server.init()
    server.set_endpoint(url)
    await server.set_application_uri("urn:interop:server")
    server.set_security_policy([server_policy])
    await server.load_certificate(server_cert["cert_path"])
    await server.load_private_key(server_cert["key_path"])
    server.set_certificate_validator(
        CertificateValidator(
            CertificateValidatorOptions.TRUSTED_VALIDATION | CertificateValidatorOptions.PEER_CLIENT,
            store,
        )
    )
    client = Client(url, timeout=10)
    client.application_uri = "urn:interop:client"
    await client.set_security(
        client_policy,
        certificate=client_cert["cert_path"],
        private_key=client_cert["key_path"],
        server_certificate=server_cert["cert_path"],
        mode=ua.MessageSecurityMode.SignAndEncrypt,
    )
    return Setup(server, client)


async def _read_server_state(setup: Setup) -> str:
    async with setup.server, setup.client:
        return str(await setup.client.nodes.server_state.read_value())


@pytest.mark.parametrize(
    ("policy", "key_size", "two_level"),
    [
        ("Basic256Sha256", 2048, False),
        ("Aes128_Sha256_RsaOaep", 2048, False),
        ("Aes256_Sha256_RsaPss", 2048, False),
        ("Basic256Sha256", 4096, False),
        ("Basic256Sha256", 2048, True),
    ],
)
def test_secure_session_with_generated_certificates(
    tmp_path: Path, policy: str, key_size: int, two_level: bool
) -> None:
    async def run() -> str:
        setup = await _setup(tmp_path, policy=policy, key_size=key_size, two_level=two_level)
        return await _read_server_state(setup)

    assert asyncio.run(run()) == str(ua.ServerState.Running)


def test_revoked_client_is_rejected(tmp_path: Path) -> None:
    async def run() -> None:
        setup = await _setup(tmp_path, revoke_client=True)
        async with setup.server:
            # Only the connection may fail, and only because the client certificate is revoked.
            with pytest.raises(ua.uaerrors.BadCertificateRevoked):
                async with setup.client:
                    pass

    asyncio.run(run())

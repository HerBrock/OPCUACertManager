"""Interoperability: open a real OPC UA secure session with generated certificates.

Uses the asyncua stack (``pip install asyncua``); skipped when it is not installed.
"""

from __future__ import annotations

import asyncio
import socket
from pathlib import Path

import pytest

asyncua = pytest.importorskip("asyncua")

from asyncua import Client, Server, ua  # noqa: E402
from asyncua.crypto.security_policies import SecurityPolicyBasic256Sha256  # noqa: E402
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


async def _session(tmp_path: Path, revoke_client: bool) -> str:
    ca = tmp_path / "ca"
    assert create_ca(ca, common_name="Interop CA")["success"]
    server_cert = create_server_certificate(
        tmp_path / "server",
        ca,
        common_name="localhost",
        san_list=["URI:urn:interop:server", "DNS:localhost", "IP:127.0.0.1"],
        export_format="DER",
        cert_extension=".cer",
    )
    client_cert = create_client_certificate(
        tmp_path / "client",
        ca,
        common_name="interop-client",
        san_list=["URI:urn:interop:client", "DNS:localhost"],
        export_format="DER",
        cert_extension=".cer",
    )
    if revoke_client:
        revoke_certificate(ca, load_certificate(client_cert["cert_path"]))

    trusted = tmp_path / "trusted"
    crls = tmp_path / "crl"
    trusted.mkdir()
    crls.mkdir()
    (trusted / "ca.pem").write_bytes((ca / "ca_cert.pem").read_bytes())
    # asyncua only reads CRL files named *.pem or *.der.
    (crls / "ca_crl.pem").write_bytes((ca / "ca_crl.pem").read_bytes())
    store = TrustStore([trusted], [crls])
    await store.load()

    url = f"opc.tcp://127.0.0.1:{_free_port()}/interop"
    server = Server()
    await server.init()
    server.set_endpoint(url)
    await server.set_application_uri("urn:interop:server")
    server.set_security_policy([ua.SecurityPolicyType.Basic256Sha256_SignAndEncrypt])
    await server.load_certificate(server_cert["cert_path"])
    await server.load_private_key(server_cert["key_path"])
    server.set_certificate_validator(
        CertificateValidator(
            CertificateValidatorOptions.TRUSTED_VALIDATION | CertificateValidatorOptions.PEER_CLIENT,
            store,
        )
    )
    async with server:
        client = Client(url, timeout=10)
        client.application_uri = "urn:interop:client"
        await client.set_security(
            SecurityPolicyBasic256Sha256,
            certificate=client_cert["cert_path"],
            private_key=client_cert["key_path"],
            server_certificate=server_cert["cert_path"],
            mode=ua.MessageSecurityMode.SignAndEncrypt,
        )
        async with client:
            return str(await client.nodes.server_state.read_value())


def test_secure_session_with_generated_certificates(tmp_path: Path) -> None:
    assert asyncio.run(_session(tmp_path, revoke_client=False)) == str(ua.ServerState.Running)


def test_revoked_client_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(Exception):  # noqa: B017 - asyncua raises several error types
        asyncio.run(_session(tmp_path, revoke_client=True))

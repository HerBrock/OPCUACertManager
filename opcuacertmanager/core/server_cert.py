"""Create OPC UA server certificates signed by the project CA.

Server certificates carry both serverAuth and clientAuth, because many OPC UA
servers also open client connections (aggregation, redundancy, discovery).

See :mod:`opcuacertmanager.core.application_cert` for the full certificate profile.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from opcuacertmanager.core.application_cert import SERVER_EKU, create_application_certificate
from opcuacertmanager.utils.cert_export import ExportFormat


def create_server_certificate(
    server_folder: str | Path = "certs/server",
    ca_folder: str | Path = "certs/ca",
    key_size: int = 2048,
    country_name: str = "ES",
    state_name: str = "Madrid",
    locality_name: str = "Madrid",
    organization_name: str = "MyCompany",
    common_name: str = "opcua-server.local",
    san_list: Sequence[str] | None = None,
    validity_days: int = 365,
    export_format: ExportFormat = "PEM",
    cert_extension: str | None = None,
    certificate_name: str = "server_cert",
    overwrite: bool = True,
    ca_password: str | None = None,
    key_password: str | None = None,
    pfx_password: str | None = None,
    create_pfx: bool = False,
    require_application_uri: bool = True,
    key_type: str = "RSA",
) -> dict:
    """Create, sign, save, and verify an OPC UA server certificate.

    ``san_list`` must contain exactly one ``URI:`` entry (the ApplicationUri)
    unless ``require_application_uri`` is False. The result dictionary is the
    one of :func:`~opcuacertmanager.core.application_cert.create_application_certificate`,
    plus ``server_cert_path`` and ``server_key_path``.
    """
    result = create_application_certificate(
        output_folder=server_folder,
        ca_folder=ca_folder,
        extended_key_usage=SERVER_EKU,
        default_name="server_cert",
        key_size=key_size,
        country_name=country_name,
        state_name=state_name,
        locality_name=locality_name,
        organization_name=organization_name,
        common_name=common_name,
        san_list=san_list,
        validity_days=validity_days,
        export_format=export_format,
        cert_extension=cert_extension,
        certificate_name=certificate_name,
        overwrite=overwrite,
        ca_password=ca_password,
        key_password=key_password,
        pfx_password=pfx_password,
        create_pfx=create_pfx,
        require_application_uri=require_application_uri,
        key_type=key_type,
    )
    result["server_cert_path"] = result["cert_path"]
    result["server_key_path"] = result["key_path"]
    return result

"""Create OPC UA client certificates signed by the project CA.

Client certificates carry clientAuth.

See :mod:`opcuacertmanager.core.application_cert` for the full certificate profile.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from opcuacertmanager.core.application_cert import CLIENT_EKU, create_application_certificate
from opcuacertmanager.utils.cert_export import ExportFormat


def create_client_certificate(
    client_folder: str | Path = "certs/client",
    ca_folder: str | Path = "certs/ca",
    key_size: int = 2048,
    country_name: str = "ES",
    state_name: str = "Madrid",
    locality_name: str = "Madrid",
    organization_name: str = "MyCompany",
    common_name: str = "opcua-client",
    san_list: Sequence[str] | None = None,
    validity_days: int = 365,
    export_format: ExportFormat = "PEM",
    cert_extension: str | None = None,
    certificate_name: str = "client_cert",
    overwrite: bool = True,
    ca_password: str | None = None,
    key_password: str | None = None,
    pfx_password: str | None = None,
    create_pfx: bool = False,
    require_application_uri: bool = True,
    key_type: str = "RSA",
) -> dict:
    """Create, sign, save, and verify an OPC UA client certificate.

    ``san_list`` must contain exactly one ``URI:`` entry (the ApplicationUri)
    unless ``require_application_uri`` is False. The result dictionary is the
    one of :func:`~opcuacertmanager.core.application_cert.create_application_certificate`,
    plus ``client_cert_path`` and ``client_key_path``.
    """
    result = create_application_certificate(
        output_folder=client_folder,
        ca_folder=ca_folder,
        extended_key_usage=CLIENT_EKU,
        default_name="client_cert",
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
    result["client_cert_path"] = result["cert_path"]
    result["client_key_path"] = result["key_path"]
    return result

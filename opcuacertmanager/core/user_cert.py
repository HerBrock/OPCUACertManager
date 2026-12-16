"""Create OPC UA user certificates signed by the project CA.

A user certificate identifies a person or a service account, not an
application: an OPC UA client sends it in an ``X509IdentityToken`` to log in
to a server, instead of a user name and password. The server maps the
certificate (usually by its thumbprint or subject) to a user with its roles.

OPC 10000-6, Table 51 asks for:

- Subject: the Common Name is the user's name; an Organization should be given.
- Authority Key Identifier.
- BasicConstraints ``CA:FALSE`` without a path length.

The other fields follow the application certificate profile (see
:mod:`opcuacertmanager.core.application_cert`): the same KeyUsage, so that every
product accepts the key, and ExtendedKeyUsage clientAuth. A user certificate has
no ApplicationUri and no Subject Alternative Name.
"""

from __future__ import annotations

from pathlib import Path

from opcuacertmanager.core.application_cert import CLIENT_EKU, create_application_certificate
from opcuacertmanager.core.keys import RSA
from opcuacertmanager.utils.cert_export import ExportFormat


def create_user_certificate(
    user_folder: str | Path = "certs/user",
    ca_folder: str | Path = "certs/ca",
    key_size: int = 2048,
    country_name: str = "ES",
    state_name: str = "Madrid",
    locality_name: str = "Madrid",
    organization_name: str = "MyCompany",
    common_name: str = "operator",
    validity_days: int = 365,
    export_format: ExportFormat = "PEM",
    cert_extension: str | None = None,
    certificate_name: str = "user_cert",
    overwrite: bool = True,
    ca_password: str | None = None,
    key_password: str | None = None,
    pfx_password: str | None = None,
    create_pfx: bool = False,
    key_type: str = RSA,
) -> dict:
    """Create, sign, save, and verify an OPC UA user certificate.

    ``common_name`` is the user's name as the server should see it. The
    result dictionary is the one of
    :func:`~opcuacertmanager.core.application_cert.create_application_certificate`,
    plus ``user_cert_path`` and ``user_key_path``.
    """
    result = create_application_certificate(
        output_folder=user_folder,
        ca_folder=ca_folder,
        extended_key_usage=CLIENT_EKU,
        default_name="user_cert",
        key_size=key_size,
        country_name=country_name,
        state_name=state_name,
        locality_name=locality_name,
        organization_name=organization_name,
        common_name=common_name,
        san_list=None,
        validity_days=validity_days,
        export_format=export_format,
        cert_extension=cert_extension,
        certificate_name=certificate_name,
        overwrite=overwrite,
        ca_password=ca_password,
        key_password=key_password,
        pfx_password=pfx_password,
        create_pfx=create_pfx,
        require_application_uri=False,
        key_type=key_type,
    )
    result["user_cert_path"] = result["cert_path"]
    result["user_key_path"] = result["key_path"]
    return result

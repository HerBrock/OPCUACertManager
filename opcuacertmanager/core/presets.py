"""
Product presets and deployment packages.

A preset holds what one OPC UA product expects from its certificate: the
certificate type, a fixed ApplicationUri when the product has one, the key,
and the file format. It fills the certificate form; nothing is stored with
the certificate.

A deployment package is a ZIP file with everything one application needs,
laid out like the product's certificate stores: its certificate and private
key, the CA certificates, the CRLs, and a ``README.txt`` with the install
steps. The text of the README is passed in by the caller, so it can follow the
language of the interface.

The facts behind each preset are in the User Guide chapter "Installing
certificates in OPC UA products"; check them against the product's own
documentation for its version.
"""

from __future__ import annotations

import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from cryptography import x509
from cryptography.hazmat.primitives import serialization

from opcuacertmanager.core.ca import (
    CA_CERT_FILE,
    CRL_DER_FILE,
    ROOT_CERT_FILE,
    ROOT_CRL_DER_FILE,
    ROOT_FOLDER,
    load_root_ca_certificate,
)
from opcuacertmanager.core.renewal import certificate_files
from opcuacertmanager.utils.cert_export import ExportFormat, load_certificate

GENERIC = "generic"

# Roles of the files in a package; a preset's layout maps each role to a folder.
OWN_CERT = "own_cert"
OWN_KEY = "own_key"
OWN_PFX = "own_pfx"
CA_CERTS = "ca_certs"
CRLS = "crls"


@dataclass(frozen=True)
class Preset:
    """What one product expects. ``application_uri`` is empty when it follows the Common Name."""

    key: str
    product: str
    kind: str  # server, client, or "" for any (generic)
    application_uri: str = ""
    export_format: ExportFormat = "DER"
    extension: str = ".der"
    key_label: str = "RSA 2048"
    protect_key: bool = False
    create_pfx: bool = False
    layout: dict[str, str] = field(default_factory=dict)


_STORE_LAYOUT = {
    OWN_CERT: "own/certs",
    OWN_KEY: "own/private",
    OWN_PFX: "own",
    CA_CERTS: "trusted/certs",
    CRLS: "trusted/crl",
}

PRESETS: dict[str, Preset] = {
    preset.key: preset
    for preset in (
        Preset(
            GENERIC,
            "Generic OPC UA application",
            "",
            export_format="DER",
            layout=_STORE_LAYOUT,
        ),
        Preset(
            "ewon_server",
            "Ewon Flexy (OPC UA server)",
            "server",
            application_uri="urn:localhost:ewon:ewontags",
            layout={OWN_CERT: "own", OWN_KEY: "own", OWN_PFX: "own", CA_CERTS: "trusted", CRLS: "trusted"},
        ),
        Preset(
            "ewon_client",
            "Ewon Flexy (OPC UA client, IO server)",
            "client",
            application_uri="urn:HMS:IOServer:Client:C0",
            layout={OWN_CERT: "own", OWN_KEY: "own", OWN_PFX: "own", CA_CERTS: "trusted", CRLS: "trusted"},
        ),
        Preset(
            "kepware_server",
            "Kepware KEPServerEX (OPC UA server)",
            "server",
            layout={
                OWN_CERT: "instance",
                OWN_KEY: "instance",
                OWN_PFX: "instance",
                CA_CERTS: "trusted",
                CRLS: "trusted",
            },
        ),
        Preset(
            "ignition_server",
            "Ignition (OPC UA server)",
            "server",
            export_format="PEM",
            extension=".pem",
            create_pfx=True,
            layout={OWN_CERT: "server", OWN_KEY: "server", OWN_PFX: "server", CA_CERTS: "trusted", CRLS: "trusted"},
        ),
        Preset(
            "uaexpert_client",
            "UaExpert (OPC UA client)",
            "client",
            layout=_STORE_LAYOUT,
        ),
    )
}


def presets_for(kind: str) -> list[Preset]:
    """The presets for a certificate type (``server`` or ``client``), generic first."""
    return [preset for preset in PRESETS.values() if preset.kind in ("", kind)]


def _encode(cert: x509.Certificate, export_format: ExportFormat) -> bytes:
    encoding = serialization.Encoding.DER if export_format == "DER" else serialization.Encoding.PEM
    return cert.public_bytes(encoding)


def package_contents(cert_path: str | Path, ca_folder: str | Path, preset: Preset) -> dict[str, bytes]:
    """
    The files of a deployment package, by their path inside the ZIP file.

    The certificate and the CA certificates are written in the preset's format;
    the private key and the ``.pfx`` are copied as they are (a protected key
    stays protected). CRLs are DER (``.crl``).
    """
    files = certificate_files(cert_path)
    cert = load_certificate(files["cert"])
    ca = Path(ca_folder)
    extension = preset.extension if preset.export_format == "DER" else ".pem"
    layout = preset.layout or _STORE_LAYOUT
    stem = files["cert"].stem

    def place(role: str, name: str) -> str:
        folder = layout.get(role, "")
        return f"{folder}/{name}" if folder else name

    contents: dict[str, bytes] = {place(OWN_CERT, f"{stem}{preset.extension}"): _encode(cert, preset.export_format)}
    if files["key"].is_file():
        contents[place(OWN_KEY, files["key"].name)] = files["key"].read_bytes()
    if files["pfx"].is_file():
        contents[place(OWN_PFX, files["pfx"].name)] = files["pfx"].read_bytes()

    ca_cert = load_certificate(ca / CA_CERT_FILE)
    contents[place(CA_CERTS, f"ca_cert{extension}")] = _encode(ca_cert, preset.export_format)
    if (ca / CRL_DER_FILE).is_file():
        contents[place(CRLS, CRL_DER_FILE)] = (ca / CRL_DER_FILE).read_bytes()
    root = load_root_ca_certificate(ca)
    if root is not None:
        contents[place(CA_CERTS, f"{Path(ROOT_CERT_FILE).stem}{extension}")] = _encode(root, preset.export_format)
        root_crl = ca / ROOT_FOLDER / ROOT_CRL_DER_FILE
        if root_crl.is_file():
            contents[place(CRLS, root_crl.name)] = root_crl.read_bytes()
    return contents


def write_package(
    cert_path: str | Path,
    ca_folder: str | Path,
    preset: Preset,
    output_path: str | Path,
    readme: str = "",
) -> dict[str, Any]:
    """
    Write a deployment package (ZIP) for the certificate at ``cert_path``.

    Returns:
        ``success``, ``path``, ``files`` (paths inside the ZIP), ``has_key``
        (the package holds a private key), and ``error``.
    """
    try:
        contents = package_contents(cert_path, ca_folder, preset)
        if readme:
            contents["README.txt"] = readme.replace("\n", "\r\n").encode("utf-8-sig")
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, data in sorted(contents.items()):
                archive.writestr(name, data)
        has_key = any(name.endswith(("_key.pem", ".pfx")) for name in contents)
        return {"success": True, "path": str(output), "files": sorted(contents), "has_key": has_key, "error": None}
    except Exception as error:  # noqa: BLE001 - returned to the UI as a message
        return {"success": False, "path": None, "files": [], "has_key": False, "error": str(error)}

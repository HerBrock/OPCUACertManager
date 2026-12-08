# OPC UA Certificate Manager

A desktop application for creating the X.509 certificates that OPC UA servers and clients need, signed by your own project Certificate Authority (CA).

It targets industrial OPC UA products such as Kepware KEPServerEX, Inductive Automation Ignition, and HMS Ewon, and is written in Python with a Tkinter interface.

**Status:** alpha, see the [changelog](CHANGELOG.md) for released versions · **License:** [GNU AGPL-3.0](LICENSE.txt)

## Features

- **Projects.** Each project is a folder with its own CA, certificates, settings, and an append-only certificate log.
- **One CA per project.** The CA is created once and can never be replaced, so every certificate in a project chains to the same root.
- **OPC UA application certificates** for servers and clients that follow the OPC UA Part 6 profile: ApplicationUri, host names and IP addresses in the Subject Alternative Name, the required key usages, and key identifiers. RSA 2048 or 4096-bit keys.
- **Certificate Revocation List (CRL)** published with the CA, and revocation of any issued certificate from the certificate log.
- **Password-protected private keys** (optional, recommended for the CA) and **PFX/PKCS#12** export for Windows-based products.
- **PEM or DER output** with `.pem`, `.cer`, `.crt`, or `.der` filenames.
- **Self-check** of every issued certificate: chain, key pair, and validity are verified after the files are written.
- **Batch generation** of server and client certificates from one semicolon-separated CSV file, with per-row validation. Start from the [sample CSV](docs/batch_certificates_example.csv); every column is explained in the [Batch CSV reference](docs/BATCH_CSV.md).
- **Certificate log** viewer with CSV export.
- **English and Spanish** user interface, and light or dark theme.

## Requirements

- Python 3.14 or later, with Tkinter (included in the python.org installers for Windows and macOS; on Linux install `python3-tk`).
- [`cryptography`](https://cryptography.io/) 41.0 or later.

## Installation

Windows (PowerShell):

```powershell
git clone https://github.com/HerBrock/OPCUACertManager.git
cd OPCUACertManager
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Linux and macOS:

```bash
git clone https://github.com/HerBrock/OPCUACertManager.git
cd OPCUACertManager
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Running the application

Run from the repository root:

```bash
python -m src
```

The start screen lets you create a project or open an existing one. To open a project directly, run `python -m src.ui.main_window` and use **Files → Open Project**.

## Quick start

1. Click **Create New Project**, enter a name, and choose a parent folder.
2. Fill in the CA dialog (Common Name, Organization, and a two-letter Country code are required), choose a CA password, and click **Create CA**.
3. Open the **Server Certificate** or **Client Certificate** tab, enter the Common Name, the ApplicationUri configured in your OPC UA product, and its host names and IP addresses, then click **Create**.
4. Install the certificate and its `_key.pem` (or the `.pfx`) in your OPC UA product, and add `ca_cert.pem` and `ca_crl.pem` to the trusted issuers of every application that must trust it.

The [User Guide](docs/USER_GUIDE.md) explains each screen and how to install certificates in Ewon Flexy, KEPServerEX, Ignition, and UaExpert. It is also built into the application (**Help → User Manual**, F1), in English or Spanish. To issue many certificates at once, see the [Batch CSV reference](docs/BATCH_CSV.md).

## Project layout on disk

```text
<project>/
├── config_proyecto.json        # Project settings (output folders, default subject values)
├── registro_certificados.csv   # Certificate log (append-only)
└── certs/
    ├── ca/        ca_cert.pem, ca_key.pem, ca_crl.pem, ca_crl.crl
    ├── server/    <name>.pem|.cer|.crt|.der, <name>_key.pem, optional <name>.pfx
    └── client/    <name>.pem|.cer|.crt|.der, <name>_key.pem, optional <name>.pfx
```

Global settings (`config.json`) and the recent-projects list are stored per user: `%APPDATA%\OPCUACertManager` on Windows, `~/Library/Application Support/OPCUACertManager` on macOS, and `~/.config/opcuacertmanager` on Linux. Files from version 0.2.x are copied there automatically the first time.

## Security

- Protect `ca_key.pem` with a password: it can sign certificates that every product trusting your CA will accept. Back it up offline and never share it. A lost CA password cannot be recovered.
- Application keys can also be password-protected. Products that cannot read encrypted PEM keys usually accept a password-protected `.pfx` instead.
- On Linux and macOS, key and `.pfx` files are created with owner-only permissions (`0600`). On Windows, keep projects in a folder that only you can read.
- Never commit project folders or private keys to Git. The repository's `.gitignore` excludes `*_key.pem` and `*.pfx`.

## Documentation

| Document | Contents |
|---|---|
| [User Guide](docs/USER_GUIDE.md) | Using the application, installing certificates in products, troubleshooting |
| [Batch CSV reference](docs/BATCH_CSV.md) | Every column of the batch CSV, explained with the sample file |
| [Guía de usuario (español)](docs/es/USER_GUIDE.md) | Spanish translation of the User Guide and the Batch CSV reference, also shown in the application |
| [Architecture](docs/ARCHITECTURE.md) | Modules, data flow, file formats, design rules |
| [Development Guide](docs/DEVELOPMENT.md) | Setting up, testing, coding style, releasing |
| [Roadmap](docs/ROADMAP.md) | Planned fixes, features, and best practices |
| [UI Modernization Plan](docs/UI_MODERNIZATION_PLAN.md) | Decisions, brand, in-app help, and phases for the new Windows interface |
| [Changelog](CHANGELOG.md) | Release history |

## Contributing

Run the tests before opening a pull request:

```bash
pip install -r requirements-dev.txt
ruff check src tests tools
python -m pytest
```

See the [Development Guide](docs/DEVELOPMENT.md) for details.

## License

This project is licensed under the GNU Affero General Public License v3.0. See [LICENSE.txt](LICENSE.txt).

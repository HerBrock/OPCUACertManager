# OPC UA Certificate Manager

A desktop application for creating the X.509 certificates that OPC UA servers and clients need, signed by your own project Certificate Authority (CA).

It targets industrial OPC UA products such as Kepware KEPServerEX, Inductive Automation Ignition, and HMS Ewon, and is written in Python with a Tkinter interface.

**Version:** 0.2.0 (alpha) · **License:** [GNU AGPL-3.0](LICENSE.txt)

## Features

- **Projects.** Each project is a folder with its own CA, certificates, settings, and an append-only certificate log.
- **One CA per project.** The CA is created once and can never be replaced, so every certificate in a project chains to the same root.
- **Server and client certificates** signed by the project CA, with Subject Alternative Names (`URI:`, `DNS:`, `IP:`), RSA 2048 or 4096-bit keys, and configurable validity.
- **PEM or DER output** with `.pem`, `.cer`, or `.crt` filenames.
- **Batch generation** from a semicolon-separated CSV file, with per-row validation.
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
2. Fill in the CA dialog (Common Name, Organization, and a two-letter Country code are required) and click **Create CA**.
3. Open the **Server Certificate** or **Client Certificate** tab, enter the Common Name and the SAN entries, and click **Create**.
4. Copy the certificate and its `_key.pem` file to your OPC UA product, and import `ca_cert.pem` into the product's trusted issuers list.

The [User Guide](docs/USER_GUIDE.md) explains each screen, the batch CSV format, and product-specific tips.

## Project layout on disk

```text
<project>/
├── config_proyecto.json        # Project settings (output folders, default subject values)
├── registro_certificados.csv   # Certificate log (append-only)
└── certs/
    ├── ca/        ca_cert.pem, ca_key.pem
    ├── server/    <name>.pem|.cer|.crt and <name>_key.pem
    └── client/    <name>.pem|.cer|.crt and <name>_key.pem
```

## Security

- Private keys (`*_key.pem`) are written **unencrypted**. On Linux and macOS they are created with owner-only permissions (`0600`). On Windows, keep projects in a folder that only you can read.
- `ca_key.pem` can sign certificates that every product trusting your CA will accept. Back it up offline and never share it.
- Never commit project folders or private keys to Git. The repository's `.gitignore` excludes `*_key.pem`.

## Documentation

| Document | Contents |
|---|---|
| [User Guide](docs/USER_GUIDE.md) | Using the application, batch CSV format, troubleshooting |
| [Architecture](docs/ARCHITECTURE.md) | Modules, data flow, file formats, design rules |
| [Development Guide](docs/DEVELOPMENT.md) | Setting up, testing, coding style, releasing |
| [Roadmap](docs/ROADMAP.md) | Planned fixes, features, and best practices |
| [UI Improvements](docs/UI_IMPROVEMENTS.md) | Proposed visual and usability changes |
| [Changelog](CHANGELOG.md) | Release history |

## Contributing

Run the tests before opening a pull request:

```bash
pip install pytest ruff
ruff check src tests
python -m pytest
```

See the [Development Guide](docs/DEVELOPMENT.md) for details.

## License

This project is licensed under the GNU Affero General Public License v3.0. See [LICENSE.txt](LICENSE.txt).

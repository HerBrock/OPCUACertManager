<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/brand/logo-dark-128.png">
    <img src="assets/brand/logo-128.png" width="96" height="96" alt="OPC UA Certificate Manager logo">
  </picture>
</p>

# OPC UA Certificate Manager

**Secure identities for industrial machines, in a few clicks.**

[![Tests](https://github.com/HerBrock/OPCUACertManager/actions/workflows/tests.yml/badge.svg)](https://github.com/HerBrock/OPCUACertManager/actions/workflows/tests.yml)
![Python 3.14](https://img.shields.io/badge/python-3.14-blue)
![Windows](https://img.shields.io/badge/platform-Windows-0078D6)
[![License: AGPL-3.0](https://img.shields.io/badge/license-AGPL--3.0-green)](LICENSE.txt)
[![Latest release](https://img.shields.io/github/v/release/HerBrock/OPCUACertManager)](https://github.com/HerBrock/OPCUACertManager/releases/latest)

**[⬇ Download for Windows](https://github.com/HerBrock/OPCUACertManager/releases/latest/download/OPCUACertManager-windows-x64.exe)** (one `.exe`, no installation needed) · [all releases](https://github.com/HerBrock/OPCUACertManager/releases) · [how to install](#download)

> [!NOTE]
> This is a learning project. I use it to learn GitHub, Claude Code, VS Code, and Visual Studio while building a tool I need at work. Every suggestion is welcome: open an [issue](https://github.com/HerBrock/OPCUACertManager/issues) or a pull request.

## What is it?

Factories run on machines, controllers, and software that exchange data over a network. **OPC UA** is the standard many of them use to talk to each other. To keep that conversation private and to make sure each side is who it claims to be, every machine and program needs a **digital certificate**: an electronic ID card, signed by an authority that the others trust.

Creating those certificates by hand is slow and error-prone: it usually means command-line tools, long commands, and settings that are easy to get wrong. **OPC UA Certificate Manager** is a desktop application that does it for you. It creates your own trusted authority for a plant or project, and issues correct certificates for every server and client, one at a time or hundreds at once from a spreadsheet.

## Who is it for?

- **Automation and controls engineers** who commission OPC UA systems such as HMS Ewon, Kepware KEPServerEX, Inductive Automation Ignition, or UaExpert.
- **System integrators and maintenance teams** who need to keep track of which certificates exist, when they expire, and which ones must be revoked.
- **Anyone securing an OPC UA network** who wants a simple tool instead of a full PKI system.

## How it works

```mermaid
flowchart LR
    A["1. Create a project<br/>with its own Certificate Authority"] --> B["2. Issue certificates<br/>for servers and clients"]
    B --> C["3. Install them<br/>in each machine or program"]
    C --> D["Encrypted, trusted<br/>OPC UA connections"]
```

1. **Create a project.** The application creates a Certificate Authority (CA) for it: the trusted signer of every certificate in the project.
2. **Issue certificates.** Fill in a short form for one machine, or import a spreadsheet (CSV) to create many at once.
3. **Install them** in your OPC UA products. The built-in manual explains where each file goes, with guides for common products.

## Highlights

- **Correct by design**: certificates follow the OPC UA standard (Part 6) and are verified after they are written.
- **Batch generation** from a CSV file, with every row checked before anything is created.
- **Revocation**: withdraw a certificate that was lost or exposed, and publish the updated revocation list.
- **Certificate history**: a log of everything issued or revoked in each project, exportable to Excel.
- **Protected keys**: optional password protection, and PFX files for Windows products.
- **Built-in manual** in English and Spanish, with search and context help (F1).

## Download

| Platform | File |
|---|---|
| **Windows 10/11 (64-bit)** | [**OPCUACertManager-windows-x64.exe**](https://github.com/HerBrock/OPCUACertManager/releases/latest/download/OPCUACertManager-windows-x64.exe) |
| Checksum | [OPCUACertManager-windows-x64.exe.sha256](https://github.com/HerBrock/OPCUACertManager/releases/latest/download/OPCUACertManager-windows-x64.exe.sha256) |
| Older versions and release notes | [Releases](https://github.com/HerBrock/OPCUACertManager/releases) |

The link always downloads the latest version. It is one file that needs no installation and no Python: download it and run it.

1. Check the download: in PowerShell, `Get-FileHash OPCUACertManager-windows-x64.exe` must show the value written in the `.sha256` file.
2. Run it. The executable is not code-signed, so Windows SmartScreen may warn the first time; choose **More info → Run anyway** if the checksum matches.
3. The start screen lets you create your first project. Press **F1** at any time to open the manual.

Each release also carries the same file under a versioned name, `OPCUACertManager-<version>-windows-x64.exe`.

## Run from source

You need Windows and [Python 3.14](https://www.python.org/downloads/). In PowerShell:

```powershell
git clone https://github.com/HerBrock/OPCUACertManager.git
cd OPCUACertManager
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m opcuacertmanager
```

## Documentation

| Document | For |
|---|---|
| [User Guide](docs/USER_GUIDE.md) ([español](docs/es/USER_GUIDE.md)) | Using the application and installing certificates in OPC UA products |
| [Batch CSV reference](docs/BATCH_CSV.md) ([español](docs/es/BATCH_CSV.md)) | Every column of the batch file, explained with the [sample CSV](docs/batch_certificates_example.csv) |
| [Roadmap](docs/ROADMAP.md) | What is done and what comes next |
| [Changelog](CHANGELOG.md) | Release history |

<details>
<summary><strong>Technical details</strong></summary>

### Features

- One Certificate Authority per project, created once and never replaced, so every certificate in a project chains to the same root; optionally two levels, a root CA that signs an intermediate CA.
- OPC UA application certificates for servers and clients: exactly one ApplicationUri, host names and IP addresses in the Subject Alternative Name, server and client Extended Key Usages, and key identifiers.
- OPC UA user certificates, to log in to a server with a certificate instead of a user name and password.
- Signing of certificate requests (CSR) from devices that keep their private key.
- RSA (2048, 3072, or 4096 bits) or ECC keys (nistP256, nistP384, brainpoolP256r1, brainpoolP384r1) for the OPC UA RSA and ECC security policies, with the KeyUsage and signature hash each one requires.
- Certificate Revocation List published with the CA, in PEM and DER.
- PEM or DER output with `.pem`, `.cer`, `.crt`, or `.der` filenames; PFX/PKCS#12 export with the CA chain.
- Self-check of every issued certificate: chain, key pair, and validity.
- Batch generation of servers, clients, and users from one semicolon-separated CSV file.
- Tested against a real OPC UA stack: the test suite opens a `SignAndEncrypt` session with [asyncua](https://github.com/FreeOpcUa/opcua-asyncio) using generated certificates and checks that a revoked client is rejected.

### Built with

Python 3.14 · Tkinter · [cryptography](https://cryptography.io/) · pytest · ruff · mypy · GitHub Actions (Linux and Windows)

### Project layout on disk

```text
<project>/
├── project_config.json         # Project settings
├── certificate_log.csv         # Certificate log (append-only)
└── certs/
    ├── ca/        ca_cert.pem, ca_key.pem, ca_crl.pem, ca_crl.crl
    ├── server/    <name>.pem|.cer|.crt|.der, <name>_key.pem, optional <name>.pfx
    └── client/    <name>.pem|.cer|.crt|.der, <name>_key.pem, optional <name>.pfx
```

Settings and the recent-projects list are stored per user in `%APPDATA%\OPCUACertManager`.

### Developer documentation

- [Architecture](docs/ARCHITECTURE.md): modules, data flow, certificate profiles, design rules.
- [Development Guide](docs/DEVELOPMENT.md): setup, tests, coding conventions, versioning, and releases.
- [Testing](docs/TESTING.md): test layers, feature coverage, and the manual release checklist.
- [UI Modernization Plan](docs/UI_MODERNIZATION_PLAN.md): decisions, brand, and phases for the new interface.

</details>

## Security

Private keys are secrets. Protect the CA key with a password (the default), back it up offline, and never commit project folders or `*_key.pem` / `.pfx` files to Git. See [Security recommendations](docs/USER_GUIDE.md#security-recommendations).

## Contributing

Issues and pull requests are welcome. Before opening a pull request:

```bash
pip install -r requirements-dev.txt
ruff check opcuacertmanager tests tools
ruff format --check opcuacertmanager tests tools
mypy
python -m pytest --cov
```

See the [Development Guide](docs/DEVELOPMENT.md) for details.

## License

[GNU Affero General Public License v3.0](LICENSE.txt). Created by [HerBrock](https://github.com/HerBrock).

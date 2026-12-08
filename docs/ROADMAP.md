# Roadmap

Plan for testing every feature, fixing the remaining defects, and bringing the project up to good engineering practice. Versions are targets, not dates; each milestone ends with all tests green and the manual release checklist passed.

| Milestone | Theme | Status |
|---|---|---|
| 0.2.1 | Critical fixes and a test suite | Done |
| 0.3.0 | OPC UA compliance and key security | Planned |
| 0.4.0 | Packaging, code quality, and per-user data | Planned |
| 0.5.0 | User interface and usability ([UI Improvements](UI_IMPROVEMENTS.md)) | Planned |
| 1.0.0 | Certificate lifecycle and verified interoperability | Planned |

## 0.2.1: Critical fixes and a test suite (done)

- [x] Batch generation used the same filename for every row, so each certificate overwrote the previous one. It now uses `cert_name`, honours the export format, and never overwrites files.
- [x] `create_ca()` replaced an existing CA silently. It now refuses.
- [x] Batch CSV validation: unsafe or duplicate `cert_name`, invalid SAN entries, country codes that are not two letters, wrong header, Excel byte-order mark.
- [x] The UI asks before overwriting a server or client certificate and lists failed batch rows.
- [x] Private keys are written with owner-only permissions on POSIX.
- [x] `has_valid_ca()` follows the configured `ca_folder`.
- [x] Fixed `cert_export.export_private_key()`, garbled language names, the settings callback key, the empty `requirements.txt`, and the outdated example CSV.
- [x] Added 80 pytest tests and a GitHub Actions workflow (ruff and pytest on Linux and Windows).
- [x] Rewrote the README and the documents in `docs/`; aligned the license metadata with `LICENSE.txt` (AGPL-3.0).

## 0.3.0: OPC UA compliance and key security

Goal: certificates that strict OPC UA stacks (for example the OPC Foundation .NET stack, UaExpert, open62541) accept without warnings.

- [ ] Add SubjectKeyIdentifier to every certificate and AuthorityKeyIdentifier to issued certificates.
- [ ] Application certificate KeyUsage: digitalSignature, nonRepudiation, keyEncipherment, dataEncipherment, as required by OPC UA Part 6.
- [ ] Require one `URI:` SAN (the ApplicationUri) for server and client certificates; validate it in the UI and CSV.
- [ ] Offer a single "application" certificate type with both serverAuth and clientAuth, which many OPC UA products expect.
- [ ] Generate and publish a CRL for the CA (`ca_crl.pem` and `.crl`), and refresh it when a certificate is revoked.
- [ ] Set CA BasicConstraints `pathLen=0`.
- [ ] Back-date `notBefore` by 5 minutes to tolerate clock drift on PLCs and HMIs.
- [ ] Optional password-encrypted private keys, and mandatory encryption for `ca_key.pem`.
- [ ] Export PFX/PKCS#12 (certificate, key, and CA chain) for Windows-based products.
- [ ] Self-check after every issue: reload the files, verify the chain and key pair, and report problems.

Tests to add: extension and KeyUsage assertions per profile, CRL parsing and signature, PFX round trip, password-protected key loading, `openssl verify -CAfile` on generated chains.

## 0.4.0: Packaging, code quality, and per-user data

- [ ] Rename the top-level package from `src` to `opcuacertmanager` and restore a working `opcuacertmanager` console command (`pip install .` currently cannot import `src`).
- [ ] Move `config.json` and `proyectos_recientes.json` to the per-user data folder (`%APPDATA%\OPCUACertManager` on Windows, `~/.config/opcuacertmanager` elsewhere) and remove `config.json` from Git.
- [ ] Migrate Spanish file and field names (`config_proyecto.json`, `registro_certificados.csv`, `nombre_certificado`, `sujeto`, ...) to English with automatic upgrade of existing projects.
- [ ] Replace the result dictionaries with a typed `CertificateResult` dataclass.
- [ ] Use `cert_export.py` as the single serialization module and remove the duplicated helpers.
- [ ] Widen ruff rules (pycodestyle, bugbear, pyupgrade, simplify) and format with `ruff format`.
- [ ] Add mypy (strict on `src/core`) and a coverage gate of 85 % on `src/core` and `src/utils`.
- [ ] Add pre-commit hooks for ruff, mypy, and a check that blocks `*_key.pem` files.
- [ ] Clean the Visual Studio project file (remove `__pycache__` and `docs/Comandos.txt` entries) and delete the duplicate `.gitignore.txt`.
- [ ] Decide whether Python 3.11 to 3.13 can be supported; nothing in the code needs 3.14 today.
- [ ] Build a Windows executable with PyInstaller in a release workflow and attach it to GitHub releases.
- [ ] Use the `logging` module (file log in the user data folder) instead of only the on-screen activity log.

## 0.5.0: User interface and usability

Implement the proposals in [UI Improvements](UI_IMPROVEMENTS.md): full translation, consistent theming, forms with inline validation, a certificate inventory view, and non-blocking generation.

## 1.0.0: Certificate lifecycle and verified interoperability

- [ ] Certificate inventory: list every certificate in the project with status (valid, expiring, expired, revoked).
- [ ] Expiry warnings when a project opens (for example 30 days before expiry).
- [ ] Renew a certificate with the same subject and SAN, and revoke a certificate (updates the CRL and the log).
- [ ] Import an existing CA (certificate and key) into a new project.
- [ ] Certificate signing requests: sign a CSR produced by an OPC UA product, so its private key never leaves the device.
- [ ] Interoperability verified against Kepware, Ignition, Ewon, UaExpert, and an automated `asyncua` test (below).

## Test plan

Testing grows in four layers. Each feature in the table must be covered by at least the layers marked.

| Layer | Tool | Runs | Purpose |
|---|---|---|---|
| Unit | pytest | Every commit (CI) | Core functions in isolation |
| Integration | pytest | Every commit (CI) | Project, CA, certificates, batch, and log working together on disk |
| UI smoke | pytest + Tkinter (xvfb on Linux) | Every commit (CI) | Windows build without errors; main actions work with dialogs stubbed |
| Interoperability | `openssl verify` in CI; `asyncua` server/client in CI; real products by hand | CI and each release | Certificates accepted by real OPC UA stacks |

### Feature coverage

| Feature | Unit | Integration | UI smoke | Interop | Status |
|---|---|---|---|---|---|
| Create project, validate structure | x | x | | | Covered |
| Recent projects list | x | | | | Covered |
| Create CA, immutability | x | x | x | | Covered |
| Server certificate (SAN, formats, sizes) | x | x | x | planned | Covered except interop |
| Client certificate | x | x | | planned | Covered except interop |
| Overwrite protection | x | | x | | Covered |
| Batch CSV validation | x | | | | Covered |
| Batch generation, logging, cancel | | x | | | Covered |
| Certificate log and export | x | x | | | Covered |
| Global settings and translations | x | | | | Covered; settings dialog UI planned |
| Start screen and project dialogs | | | x | | Partly covered (build only) |
| Theme switching | | | | | Planned |
| `openssl verify` of every generated chain | | | | x | Planned (0.3.0) |
| OPC UA secure session with generated certificates (`asyncua`, Basic256Sha256 and Aes128_Sha256_RsaOaep) | | | | x | Planned (0.3.0) |
| CRL, PFX, encrypted keys | x | x | | x | Planned (0.3.0) |
| Renew, revoke, expiry warnings, CSR signing | x | x | x | x | Planned (1.0.0) |

### Automated interoperability test (planned)

A pytest test, marked `interop` and run in CI:

1. Create a project, CA, one server certificate, and one client certificate with the core API.
2. Start an `asyncua` server with the server certificate, trusting the CA.
3. Connect an `asyncua` client with the client certificate using `SignAndEncrypt`.
4. Read a node, then assert that a client with a certificate from another CA is rejected.

### Manual release checklist

Run on Windows before every release:

- [ ] Create a project, cancel the CA dialog, reopen the project, create the CA from the tab.
- [ ] Create server and client certificates in PEM `.pem` and DER `.cer`; inspect them with `openssl x509 -text -noout`.
- [ ] Create the same certificate twice: the overwrite question appears, and "No" keeps the old file.
- [ ] Import `docs/batch_certificates_example.csv`, plus a CSV saved by Excel with one invalid row; generate; check files, summary, and log.
- [ ] Switch theme and language, restart, and check every tab and dialog.
- [ ] Export the certificate log and open it in Excel.
- [ ] Install the CA and a server certificate in Kepware or Ignition and connect with UaExpert using a generated client certificate.

## Best practices adopted

| Area | Practice |
|---|---|
| Source control | Conventional Commits; feature branches into `Develop`; pull requests with passing CI; tags `vX.Y.Z`. |
| Testing | Every bug fix with a regression test; tests write only to temporary folders; UI tests stub message boxes. |
| Security | No private keys or personal files in Git; owner-only key files; no silent overwrites; input validated in the core layer. |
| Code | Type hints and docstrings on public functions; no Tkinter in core; `pathlib` and explicit encodings. |
| Documentation | README for users; `docs/` for detail; CHANGELOG updated in every pull request. |

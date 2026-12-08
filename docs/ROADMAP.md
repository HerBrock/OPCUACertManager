# Roadmap

Plan for testing every feature, fixing the remaining defects, and bringing the project up to good engineering practice. Each milestone is a planned MINOR version (see [Versioning and releases](DEVELOPMENT.md#versioning-and-releases)). Versions are targets, not dates; each milestone ends with all tests green and the manual release checklist passed.

| Milestone | Theme | Status |
|---|---|---|
| 0.2.1 | Critical fixes and a test suite | Done |
| 0.3.0 | OPC UA compliance, key security, and repository cleanup | Done, not yet released |
| 0.4.0 | Packaging and code quality | Planned |
| 0.5.0 | User interface, brand, and in-app help ([UI Modernization Plan](UI_MODERNIZATION_PLAN.md)) | Planned |
| 0.6.0 | Every OPC UA certificate type | Planned |
| 1.0.0 | Certificate lifecycle, verified interoperability, and the Windows `.exe` | Planned |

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

## 0.3.0: OPC UA compliance, key security, and repository cleanup (done, not yet released)

Certificates now pass OpenSSL chain and CRL checks and open a `SignAndEncrypt` session with the `asyncua` OPC UA stack in CI.

- [x] SubjectKeyIdentifier on every certificate and AuthorityKeyIdentifier on all of them.
- [x] Application KeyUsage: digitalSignature, nonRepudiation, keyEncipherment, dataEncipherment (OPC UA Part 6).
- [x] Exactly one `URI:` SAN (the ApplicationUri) required, with its own field in the UI and validation in the CSV.
- [x] Optional `Type` column in the batch CSV, so one file can create server and client certificates; documented field by field in [Batch CSV reference](BATCH_CSV.md).
- [x] Server certificates carry serverAuth and clientAuth; client certificates clientAuth.
- [x] CRL published with the CA (`ca_crl.pem`, `ca_crl.crl`); revocation from the certificate log; "Create CRL" for older projects.
- [x] CA BasicConstraints `pathLen=0`.
- [x] `notBefore` back-dated 5 minutes; application certificates cannot outlive the CA.
- [x] Optional password-encrypted private keys; the CA option is on by default. CA password asked once per session.
- [x] PFX/PKCS#12 export with the CA chain.
- [x] Self-check after every issue (reload, chain, key pair, validity).
- [x] Global settings and recent projects moved to the per-user data folder, with automatic migration; default language follows the system.
- [x] Removed unused files (`src/utils/logger.py`, `.gitignore.txt`, tracked `config.json`); cleaned `.gitignore`, `.gitattributes`, and the Visual Studio project; added `requirements-dev.txt`.

Still open from this theme: making a CA password mandatory (today it can be unticked), and a dedicated "application" type for products that want one certificate for both roles (server certificates already cover this).

## 0.4.0: Packaging and code quality

- [ ] Rename the top-level package from `src` to `opcuacertmanager` and restore a working `opcuacertmanager` console command (`pip install .` currently cannot import `src`).
- [ ] Migrate Spanish file and field names (`config_proyecto.json`, `registro_certificados.csv`, `nombre_certificado`, `sujeto`, ...) to English with automatic upgrade of existing projects.
- [ ] Replace the result dictionaries with a typed `CertificateResult` dataclass.
- [ ] Widen ruff rules (pycodestyle, bugbear, pyupgrade, simplify) and format with `ruff format`.
- [ ] Add mypy (strict on `src/core`) and a coverage gate of 85 % on `src/core` and `src/utils`.
- [ ] Add pre-commit hooks for ruff, mypy, and a check that blocks `*_key.pem` files.
- [ ] Decide whether Python 3.11 to 3.13 can be supported; nothing in the code needs 3.14 today.
- [ ] Add a file log in the user data folder with the `logging` module, in addition to the on-screen activity log.

## 0.5.0: User interface and usability

Implement the [UI Modernization Plan](UI_MODERNIZATION_PLAN.md) in phases, for Windows 10 and 11: logo and violet and cyan blue brand, sv-ttk theme following Windows, full translation, in-app help with a searchable documentation browser, forms with inline validation, non-blocking generation, sidebar navigation, and the certificate inventory.

## 0.6.0: Every OPC UA certificate type

The application must cover all certificates an OPC UA installation needs, not only RSA application certificates.

- [ ] ECC application certificates for the OPC UA 1.05 ECC security policies (`nistP256`, `nistP384`, `brainpoolP256r1`, `brainpoolP384r1`), with ECC CAs.
- [ ] RSA 3072-bit keys, and SHA-384/SHA-512 signatures where a profile needs them.
- [ ] A combined "application" type (client and server in one certificate) as a named choice.
- [ ] User identity certificates for the `X509IdentityToken` (user authentication by certificate).
- [ ] HTTPS certificates for OPC UA over HTTPS and for Global Discovery Server web endpoints.
- [ ] Intermediate (sub-)CAs: a root CA kept offline that signs one issuing CA per site or plant.
- [ ] Sign certificate signing requests (CSR) created by devices, so their private keys never leave them (moved here from 1.0.0).
- [ ] Each type documented with when to use it, which products need it, and an interoperability test.

## 1.0.0: Certificate lifecycle, verified interoperability, and the Windows `.exe`

- [ ] Build a Windows executable with PyInstaller in a release workflow and attach it to GitHub releases (after the application is polished, verified, and documented).

- [ ] Certificate inventory: list every certificate in the project with status (valid, expiring, expired, revoked).
- [ ] Expiry warnings when a project opens (for example 30 days before expiry).
- [ ] Renew a certificate with the same subject and SAN (and optionally revoke the old one).
- [ ] Import an existing CA (certificate and key) into a new project.
- [ ] Interoperability verified by hand against Kepware, Ignition, Ewon, and UaExpert.
- [ ] Product profiles: presets per product (encoding, extension, PFX, ApplicationUri pattern, file names) so a certificate for Kepware or Ignition is one click.
- [ ] "Deployment package": export a ZIP per application with its certificate, key or PFX, `ca_cert`, the CRL, and a short README of where each file goes.
- [ ] Project dashboard on open: counts per status and certificates expiring soon.
- [ ] Duplicate an existing certificate's settings into the form ("issue similar").
- [ ] Remember the last values used per project (organization, country, validity, format).

## Test plan

Testing grows in four layers. Each feature in the table must be covered by at least the layers marked.

| Layer | Tool | Runs | Purpose |
|---|---|---|---|
| Unit | pytest | Every commit (CI) | Core functions in isolation |
| Integration | pytest | Every commit (CI) | Project, CA, certificates, batch, and log working together on disk |
| UI smoke | pytest + Tkinter (xvfb on Linux) | Every commit (CI) | Windows open without errors; main actions work with dialogs stubbed |
| Interoperability | `asyncua` server/client in CI; `openssl verify` and real products by hand | CI and each release | Certificates accepted by real OPC UA stacks |

### Feature coverage

| Feature | Unit | Integration | UI smoke | Interop | Status |
|---|---|---|---|---|---|
| Create project, validate structure | x | x | | | Covered |
| Recent projects list | x | | | | Covered |
| Create CA, immutability, CA password | x | x | x | | Covered |
| Server certificate (profile, SAN, formats, sizes) | x | x | x | x | Covered |
| Client certificate | x | x | x | x | Covered |
| Overwrite protection | x | | x | | Covered |
| Batch CSV validation, `Type` column, sample file | x | x | | | Covered |
| Batch generation, logging, cancel | | x | | | Covered |
| Certificate log and export | x | x | | | Covered |
| Global settings and translations | x | | | | Covered; settings dialog UI planned |
| Start screen and project dialogs | | | x | | Partly covered (build only) |
| Theme switching | | | | | Planned |
| `openssl verify` of chains with the CRL | | | | manual | Checked for 0.3.0; automate in CI |
| OPC UA secure session (`asyncua`, Basic256Sha256 SignAndEncrypt) and revoked-client rejection | | | | x | Covered |
| CRL, revocation, PFX, encrypted keys | x | x | x | x | Covered |
| ECC, user, HTTPS, intermediate CA certificates, CSR signing | x | x | x | x | Planned (0.6.0) |
| Renew, expiry warnings, product profiles | x | x | x | x | Planned (1.0.0) |

### Automated interoperability test

`tests/test_interop.py` (marker `interop`) creates a CA, a server certificate, and a client certificate with the core API; starts an `asyncua` server that trusts the CA and its CRL; connects an `asyncua` client with `Basic256Sha256` `SignAndEncrypt`; and reads a node. A second test revokes the client certificate and checks that the server rejects it. Next steps: add the `Aes128_Sha256_RsaOaep` and `Aes256_Sha256_RsaPss` policies and 4096-bit keys.

### Manual release checklist

Run on Windows before every release:

- [ ] Create a project, cancel the CA dialog, reopen the project, create the CA from the tab.
- [ ] Create server and client certificates in PEM `.pem` and DER `.cer`, with and without key password and PFX; inspect them with `openssl x509 -text -noout` and `openssl verify -crl_check`.
- [ ] Revoke a certificate from the log; check the CRL count in the CA tab.
- [ ] Open a project created with 0.2.x: settings are migrated and **Create CRL** publishes a CRL.
- [ ] Create the same certificate twice: the overwrite question appears, and "No" keeps the old file.
- [ ] Import `docs/batch_certificates_example.csv` (two servers and two clients go to their own folders), plus a CSV saved by Excel with one invalid row; generate; check files, summary, and log.
- [ ] Switch theme and language, restart, and check every tab and dialog.
- [ ] Export the certificate log and open it in Excel.
- [ ] On a real Ewon Flexy, confirm the fixed ApplicationUris documented in the User Guide (`urn:localhost:ewon:ewontags` for the server, `urn:HMS:IOServer:Client:C0` for the client) and a Basic256Sha256 Sign & Encrypt connection.
- [ ] Install the CA and a server certificate in Kepware or Ignition and connect with UaExpert using a generated client certificate.

## Best practices adopted

| Area | Practice |
|---|---|
| Source control | Conventional Commits; feature branches into `Develop`; pull requests with passing CI; tags `vX.Y.Z`. |
| Testing | Every bug fix with a regression test; tests write only to temporary folders; UI tests stub message boxes. |
| Security | No private keys or personal files in Git; owner-only key files; no silent overwrites; input validated in the core layer. |
| Code | Type hints and docstrings on public functions; no Tkinter in core; `pathlib` and explicit encodings. |
| Documentation | README for users; `docs/` for detail; CHANGELOG updated in every pull request. |

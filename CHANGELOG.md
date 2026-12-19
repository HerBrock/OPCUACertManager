# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.1.1] - 2026-12-19

### Changed

- README: the download link at the top is replaced by a **Download** section with a direct link to the latest Windows executable and its checksum, and how to check and run it; building from source has its own section. Each release now also carries the executable as `OPCUACertManager-windows-x64.exe`, a fixed name that `releases/latest/download/` can link to.

## [1.1.0] - 2026-12-19

### Added

- New project from an existing CA: the **New CA** step of a new project now offers **Create a new CA** or **Import an existing CA**. The certificate and key can be PEM, DER, or a `.pfx`/`.p12` (which may also carry the key and the root certificate); both a self-signed root and an intermediate signed by an external root are accepted, with the root certificate and optional CRLs. Before anything is written, a summary shows what was read; blocking problems (not a CA, key does not match, expired, wrong root, CRL signed by another key, unsupported key) stop the import, and minor ones (no cRLSign, close to expiry, SHA-1, no root CRL) ask for confirmation. The key is stored with the project password, an imported CRL keeps its revoked entries and continues its numbering, and the project defaults (country, organization, ...) are taken from the CA subject. An existing CA is never replaced. See `core/ca_import.py` and the manual section "Importing an existing CA".

### Security

- Two-level CA: the root CA key no longer stays in the project. When the CA is created, it is written to a folder the user chooses outside the project (ideally a USB stick kept in a safe), as `<Common Name>_root_ca_key.pem`, with its own **mandatory** password that must differ from the issuing CA key's password. Folders inside the project are refused and an existing key file is never overwritten. **Re-sign Root CRL...** on the CA screen loads the key from there when the root CRL needs re-signing; **Re-sign CRL** now re-signs the issuing CA's CRL only. Projects made with 1.0.0 show a warning and **Move Root Key Out...**, which moves the key out with a new password and deletes it from the project after reading the copy back.
- Creating a CA without a password for its key now needs an explicit confirmation.
- Private key and `.pfx` files are now really limited to the current user on Windows: their access control list keeps only the current user (`icacls`), where before `chmod` only toggled the read-only flag and every user of the PC could read them. On other systems the file is created with mode `0600` before the key is written, so it is never readable by others. If a key file cannot be protected, the operation fails with a clear error and no unprotected key is left on disk.

### Fixed

- Form sections (Identity, Subject, Key and validity, Output) can be opened and closed with the keyboard: the header is now a button that Tab reaches and Space or Enter toggles; it still shows − when open and + when folded.
- A failed write to `certificate_log.csv` (for example, open in Excel) no longer crashes a revocation, renewal, or creation, nor hides its result: the files and the CRL are the truth, the user is told the log will be repaired, and every project open now repairs the log from the certificate files and the CRL (`core/reconcile.py`). Batch rows report the failed log write as a warning.
- Removed the unused `restrict_key_permissions` alias from `core/ca.py`.
- Two renewals of the same certificate within one second no longer share an archive folder; the second one gets a numbered folder instead of overwriting the first.
- Type check with newer `mypy` releases (`askdirectory` can return an empty tuple).

### Tests

- The help-topic and sidebar-title checks are built from `ui.views.__all__`, so they now cover the Sign Requests and Certificates screens, and run for Spanish too.
- Dialog tests that fill in the fields and press OK: password (length, repeat), renewal (bad validity, options), deployment package, settings (save and failed save), new project and new CA dialogs, and the start screen's create and open flows. Shared `root` and `dialogs` fixtures moved to `tests/conftest.py`.
- The revoked-client interoperability test can now fail: the CA, certificates, and server are set up outside the expected error, and only `BadCertificateRevoked` on connect counts as a pass.
- Interoperability tests for the `Aes128_Sha256_RsaOaep` and `Aes256_Sha256_RsaPss` policies, 4096-bit keys, and a two-level CA.
- Renewal tests for keeping the key while rebuilding the `.pfx`, and for the missing-key error.

### Changed

- The revoke confirmation says that devices keep accepting a revoked certificate until the new CRL is copied to each of them (the CRL's next update is the CA expiry, by design).
- CI: GitHub Actions pinned to full commit SHAs, and the Windows job now measures coverage with the same 75 % gate as Linux.
- README: a **Download for Windows** link and a latest-release badge at the top, both pointing to the latest GitHub release.

## [1.0.0] - 2026-12-19

### Added

- Two-level CA for new projects: **Two levels** in the CA form creates a root CA (in `certs/ca/root`, twice the validity, path length 1) that signs an intermediate CA, which issues every certificate as the single CA did. `ca_chain.pem` holds both certificates, `.pfx` files include both, **Re-sign CRL** also re-signs the root CRL while the root key is present, and the CA screen shows the root and where its key is. The root key can be moved offline. User Guide section "Two-level CA" (English and Spanish). Existing projects keep their single CA.
- **Certificates** screen (sidebar, Ctrl+8): every server, client, and user certificate of the project with its state (valid, expires in *n* days, expired; revoked and deleted on request), soonest expiry first, with **Renew...**, **Revoke Selected...**, and **Open Folder**. The Certificate Log moves to Ctrl+9.
- Expiry warnings: a status bar message when a project with certificates expiring within 60 days is opened, and their number next to **Certificates** in the sidebar.
- Certificate renewal (`core/renewal.py`): a new certificate with the same subject, ApplicationUri, host names, IP addresses, and Extended Key Usage, a new key pair by default (CSR-signed certificates keep their key), the same file names and format, and optionally a new `.pfx` and revocation of the old certificate. The old files are moved to `archive/<name>_<date>`. User Guide chapter "Certificates, expiry, and renewal" (English and Spanish).
- Product presets: a **Product** list in the Servers and Clients screens fills the form for Ewon Flexy (server and client, with their fixed ApplicationUris), Kepware KEPServerEX, Ignition, and UaExpert. User Guide section "Product presets" (English and Spanish).
- Deployment packages: **Deployment Package...** in the Certificates screen saves a ZIP file with the certificate (in the product's format), its key and `.pfx`, the CA certificates, the CRLs, and a `README.txt` with the install steps for the chosen product, in the folders the product uses (`core/presets.py`).
- Windows executable: every published GitHub release gets `OPCUACertManager-X.Y.Z-windows-x64.exe` (one file, no Python needed) and its SHA-256 checksum, built by the **Windows executable** workflow with PyInstaller (`packaging/`). The executable has a `--self-test` option that the workflow runs before attaching it, and opens a project folder given as its first argument.
- Screenshots in the User Guide (English and Spanish, one per screen), also shown in the in-app help (scaled to fit; a click opens the picture at full size) and bundled in the executable. `tools/take_screenshots.py` builds a demo project in a temporary folder and takes them again, so they can be refreshed for every release.

### Fixed

- The batch screen hint now says that the `Type` column accepts `user` too.

## [0.6.0] - 2026-12-16

### Added

- ECC keys for the OPC UA ECC security policies: the **Key** list of the CA, Servers, and Clients screens now offers ECC nistP256, nistP384, brainpoolP256r1, and brainpoolP384r1 next to RSA. ECC certificates follow the OPC UA profile for ECC keys (KeyUsage digitalSignature only) and are signed with ECDSA SHA-256, or SHA-384 for 384-bit curves. The batch CSV `key size` column accepts the curve names too.
- RSA 3072-bit keys.
- A warning when a certificate's key type does not match its CA (an ECC certificate under an RSA CA, or the other way round), shown after creation and in the batch activity log. With an ECC CA, the Servers and Clients screens start with the CA's curve.
- User Guide section "Choosing a key type" (English and Spanish), with the security policies each key works with.
- OPC UA user certificates (OPC 10000-6, Table 51), for clients that log in to a server with a certificate instead of a user name and password: a new **Users** screen in the sidebar, the `user` type in the batch CSV (with an empty `SAN`), a user count and a **New User Certificate** shortcut in the Overview, and the `certs/user` project folder. A user certificate has the user name as Common Name, clientAuth, and no ApplicationUri or SAN.
- User Guide chapter "Issuing a user certificate" (English and Spanish), which also explains that a server certificate already works as a combined client and server certificate.
- Signing of device certificate requests (CSR, PKCS#10, PEM or DER): a new **Sign Requests** screen shows what the request asks for (subject, key, ApplicationUri, host names, IP addresses), checks it, and signs it as a server, client, or user certificate. The public key, subject, and SAN come from the request; validity, key usages, and the other extensions follow the OPC UA profile. The private key never leaves the device. User Guide chapter "Signing a device request (CSR)" (English and Spanish).

### Changed

- The sidebar has two new screens, **Users** and **Sign Requests**, before **Batch**; the shortcuts are now Ctrl+1 to Ctrl+8.
- The **Key size** field is now **Key** and shows the algorithm (`RSA 2048`, `ECC nistP256`, ...). Existing projects keep their RSA defaults.
- Private keys of any supported type load and export to PFX; the helper module `opcuacertmanager/core/keys.py` holds the key types.

## [0.5.0] - 2026-12-10

### Added

- New interface: sv-ttk (Sun Valley) theme in the graphite and green brand, following the Windows light or dark mode, with the Interlock logo in the header and start screen.
- Left sidebar navigation (Overview, CA, Server, Client, Batch, Certificate Log) with badges, Ctrl+1...Ctrl+6 shortcuts, and a **Preferences** button at the bottom for theme, language, and export format.
- Overview screen with the CA status, certificate counts, and certificates that expire soon.
- Inline validation: every field shows a mark and a message, and **Create** stays disabled until the form is valid. Forms are split into foldable sections with summaries.
- F1 on a field opens the manual section that explains it; tooltips on buttons.
- Status bar with progress, **Open Folder**, **Copy Path**, and a foldable activity log.
- Batch screen: **Save Sample CSV**, a **Stop** button, and a status per row.

### Changed

- The CA and certificates are created in the background, so the window no longer freezes.
- The whole interface is translated into Spanish (menus, dialogs, messages, and errors); changing the language applies at once.
- **Options → Settings** is now **Preferences**, at the bottom of the sidebar.
- The classic menu bar is gone, because Windows always draws it light: **File** opens from the bottom of the sidebar, above **Preferences**, and **Help** from the right of the header. The Windows title bar follows the dark theme too.
- User Guide (English and Spanish) rewritten for the new screens.

## [0.4.0] - 2026-12-10

### Added

- Logo and brand: the "Interlock" logo and the graphite and green palette in `assets/brand/` (SVG sources, PNG exports, and a Windows `.ico`). The application icon now shows in the title bar and taskbar of every window. The widgets keep the plain theme until the 0.5.0 redesign.

### Changed

- One **Options → Settings** dialog replaces Preferences and Global Settings. The theme can be Same as Windows (new default), Light, or Dark, and applies as soon as it is saved.
- **Help → Batch CSV Reference** removed; the **CSV Format Help** button in the Batch tab still opens it.
- Interface code reorganized for the coming redesign: `opcuacertmanager/ui/theme.py` (colours, fonts, named styles), `opcuacertmanager/ui/widgets.py` (form builder, activity log, tables), `opcuacertmanager/ui/context.py` (shared state and events), and one module per screen in `opcuacertmanager/ui/views/`. Until the 0.5.0 redesign the light and dark themes are plain and neutral (no brand colours). The dark theme now also covers text boxes and the activity log, and fonts no longer assume Windows.
- README note that this is a learning project and that suggestions are welcome.
- The application package is now `opcuacertmanager` instead of `src`: start it with `python -m opcuacertmanager`, or with the `opcuacertmanager` command after `pip install -e .`.
- Project and user files have English names: `project_config.json` (was `config_proyecto.json`), `certificate_log.csv` (was `registro_certificados.csv`), and `recent_projects.json` (was `proyectos_recientes.json`). The certificate log header is in English too (`timestamp, certificate_name, certificate_type, file_path, expires_at, subject, issuer, status`). Existing projects and recent-project lists are renamed automatically the first time they are opened; the log rows are kept, and a file is never overwritten.
- Spanish identifiers in the code (`nombre_certificado`, `tipo`, `sujeto`, ...) renamed to English, including the keys of the dictionaries returned by `create_ca()` and the certificate functions (`expires_at`, `subject`, `issuer`).
- Stricter code checks in CI: a wider Ruff rule set (bugbear, pyupgrade, simplify, naming, and more), `ruff format` for a single code style, `mypy` type checking with every function annotated, and a minimum total test coverage of 75 % (`fail_under` in `pyproject.toml`). `mypy` is now a development dependency.
- Key checks compare the encoded public keys instead of RSA numbers, so they will also work for the ECC certificates planned for 0.6.0; the CA tab names the key type it shows. The duplicate subject formatter in `application_cert.py` was removed (`format_name()` lives in `ca.py`).
- `docs/ROADMAP.md` shortened and limited to OPC UA certificates (HTTPS certificates dropped); the test plan and release checklist moved to `docs/TESTING.md`.

## [0.3.0] - 2026-12-09

### Added

- OPC UA Part 6 application certificate profile: KeyUsage digitalSignature, nonRepudiation, keyEncipherment, dataEncipherment; Subject and Authority Key Identifiers; exactly one ApplicationUri (`URI:` SAN) required; server certificates carry serverAuth and clientAuth.
- Certificate Revocation List published with the CA (`ca_crl.pem`, `ca_crl.crl`), revocation from the Certificate Log tab, and **Create CRL / Re-sign CRL** in the CA tab.
- Optional password protection for the CA key (on by default) and for application keys; the CA password is asked once per session.
- Optional PFX/PKCS#12 export with the CA chain.
- Self-check after every certificate is written (chain, key pair, validity).
- ApplicationUri field with **Suggest from CN**, **Open Folder** buttons, and a File column in the certificate log.
- In-app user manual: **Help → User Manual** (F1), **Help → Batch CSV Reference**, a **User Manual (F1)** button on the start screen, and a **CSV Format Help** button in the Batch tab. The help window has a contents tree, search with highlighting, links between topics, and Back/Forward; F1 opens the topic of the current tab. It shows the Markdown in `docs/`, so the manual has a single source, and it follows the language setting: a Spanish translation is in `docs/es/`.
- User Guide: detailed batch and certificate log chapters, and installation steps for Ewon Flexy (with its fixed ApplicationUris), KEPServerEX, Ignition, and UaExpert.
- `.der` as a certificate file extension.
- Optional `Type` column (`server` or `client`) in the batch CSV, so one file can create both kinds; rows of the other type go to that type's project folder.
- `docs/BATCH_CSV.md`, a field-by-field reference built on the sample CSV, and `docs/UI_MODERNIZATION_PLAN.md`, the phased plan for the 0.5.0 interface (replaces `docs/UI_IMPROVEMENTS.md`).
- Interoperability tests that open an OPC UA `SignAndEncrypt` session with `asyncua` and check that a revoked client is rejected; `requirements-dev.txt`.

### Changed

- CA: `pathLenConstraint = 0` and key identifiers. All certificates start 5 minutes in the past; application certificates cannot outlive the CA.
- Empty State and Locality are left out of the subject instead of being written as "Unknown".
- Global settings and the recent-projects list moved to the per-user data folder; files from 0.2.x are migrated automatically. The default language follows the operating system.
- `cert_export.py` is the single serialization module; server and client certificates share `application_cert.py`.
- Batch CSV rows must contain exactly one `URI:` entry. The sample CSV now has two servers and two clients with realistic ApplicationUris; the Ewon row uses the Flexy's required client ApplicationUri `urn:HMS:IOServer:Client:C0`.
- README rewritten as a short landing page for non-specialists, with technical details in a collapsible section.
- Regenerated every document in `docs/`; the User Guide gained a "Getting help" section and explains every button.
- The version has one source of truth, `src/__version__.py`, read by `pyproject.toml`; `tools/bump_version.py` prepares a release. The version changes only at release time.

### Removed

- The `[tool.commitizen]` settings in `pyproject.toml`, replaced by `tools/bump_version.py`.
- Unused `src/utils/logger.py`, the duplicate `.gitignore.txt`, and the tracked `config.json`.
- `cert_export.export_cert_and_key()`, `get_format_from_extension()`, and `get_valid_extensions()` (unused).

### Fixed (from the review of 0.2.0)

- Batch generation wrote every row to the same `server_cert.pem` or `client_cert.pem`, so only the last certificate survived. Each row now uses its `cert_name`, honours the default export format, and never overwrites existing files.
- `create_ca()` silently replaced an existing CA; it now refuses, so the CA is immutable in the core layer as well as in the UI.
- Batch CSV files saved by Excel (UTF-8 with byte-order mark) were rejected.
- `has_valid_ca()` ignored the configured `ca_folder`.
- `cert_export.export_private_key()` raised `TypeError`.
- Garbled language names ("Español", "Français", "Português") in the settings dialog.
- The settings dialog sent `export_format` instead of `default_export_format`, and the "language changed" message appeared on every save.
- `requirements.txt` was empty.
- `docs/batch_certificates_example.csv` used the obsolete comma format.

### Added (from the review of 0.2.0)

- Batch validation of unsafe or duplicate `cert_name`, SAN syntax, IP addresses, two-letter country codes, and the CSV header.
- The UI asks before overwriting a server or client certificate and lists failed batch rows with the reason.
- `python -m src` starts the application.
- Test suite (80 pytest tests) and a GitHub Actions workflow running ruff and pytest on Linux and Windows.
- `docs/ROADMAP.md` and `docs/UI_IMPROVEMENTS.md`.

### Changed (from the review of 0.2.0)

- Rewrote `README.md`, `docs/USER_GUIDE.md`, `docs/ARCHITECTURE.md`, and `docs/DEVELOPMENT.md` to match the current application.
- License metadata in `pyproject.toml` and the About dialog now match `LICENSE.txt` (GNU AGPL-3.0).
- Removed the broken `opcuacertmanager` console script from `pyproject.toml` until the package is renamed.

### Security

- `.pfx` files are written with owner-only permissions and ignored by Git.
- Private keys are written with owner-only permissions (`0600`) on Linux and macOS.
- `proyectos_recientes.json` (which contained local folder paths) is no longer tracked in Git.

## [0.2.0] - 2026-09-10

### Added

- **Dark Mode / Light Mode**: Toggle between dark and light themes in Global Settings
- **Certificate Export Formats**: Support for PEM and DER formats (.pem, .cer, .crt)
- **Enhanced Batch CSV Format**: Full certificate parameters per row with validation
  - Format: `cert_name;Country;State/Province;Locality;Organization;CN;SAN;Validity days;key size`
  - Validation before processing with detailed error messages
  - Invalid rows are skipped with warnings
- **Output Path Management**: Display and change certificate output paths
  - Path shown in Label with Browse button
  - Path persisted in project configuration
- **Internationalization (i18n)**: Multi-language support
  - English and Spanish translations
  - Easy to add more languages
  - Translation files in `locales/` folder
- **Global Settings Dialog**: Centralized configuration
  - Theme selection (Light/Dark)
  - Language selection
  - Default export format


### Changed

- **batch_generator.py**: Complete rewrite for v0.2.0 CSV format
  - New validation system with detailed error reporting
  - Support for per-certificate parameters
  - Better error handling
- **config.py**: Extended with global settings
  - Added `theme`, `language`, `default_export_format` keys
  - Helper functions for accessing settings
- **menu_bar.py**: Enabled Global Settings menu item
- **Code organization**: Better separation of concerns
  - `utils/i18n.py` - Translation system
  - `utils/cert_export.py` - Export format utilities
  - `ui/settings_dialog.py` - Settings UI

### Fixed

- Version number corrected from v1.0.0 to v0.1.1 (typo fix)
- Improved error messages in batch generation
- Better validation feedback for users

### Deprecated

- None

### Removed

- None

### Security

- Private keys always exported as PEM (never DER) for security
- Validation prevents creation of certificates with invalid parameters

## [0.1.1] - 2026-09-09

### Fixed

- Documentation updates
- Minor bug fixes

## [0.1.0] - 2026-09-02

### Added

- Initial release with project-based workflow
- CA, server, and client certificate generation
- Batch certificate generation from CSV
- Real-time activity log
- Recent projects management
- Professional menu bar (Files, Options, Help)
- Immutable CA per project (created at project creation)
- Certificate log viewer with export functionality
- Semantic versioning (SEMVER) implementation

### Changed

- Complete codebase restructure (core/, ui/, utils/)
- Separated business logic from UI layer
- Fixed critical bug: folder paths now persist after Browse selection

### Fixed

- UI bug where StringVar was not updating after folder selection
- CA immutability enforcement at project level

### Security

- Private keys (`*_key.pem`) properly ignored in `.gitignore`
- CA validation before allowing certificate generation

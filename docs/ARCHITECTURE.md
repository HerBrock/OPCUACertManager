# Architecture

OPC UA Certificate Manager is a single-process desktop application with three layers. The user interface calls the core layer; the core layer never imports Tkinter, so it can be tested and reused without a display.

```text
┌───────────────────────────────────────────────────────────────┐
│ UI layer (opcuacertmanager/ui, Tkinter/ttk)                   │
│ main_window · navigation · views/ · theme · widgets ·         │
│ context · start_screen · menu_bar · settings_dialog · help    │
└───────────────┬───────────────────────────────────────────────┘
                │ calls functions, reads result dictionaries
┌───────────────▼───────────────────────────────────────────────┐
│ Core layer (opcuacertmanager/core)                            │
│ ca · keys · application_cert · server_cert · client_cert ·    │
│ user_cert · csr · batch_generator · project_manager ·         │
│ inventory                                                     │
└───────────────┬───────────────────────────────────────────────┘
                │
┌───────────────▼───────────────────────────────────────────────┐
│ Utilities (opcuacertmanager/utils)                            │
│ config · paths · i18n · validation · help_docs · cert_export  │
└───────────────────────────────────────────────────────────────┘
```

## Modules

| Module | Responsibility |
|---|---|
| `opcuacertmanager/__main__.py` | Entry point for `python -m opcuacertmanager`. |
| `opcuacertmanager/ui/main_window.py` | `CertApp`: the shell (header, sidebar, current screen, activity log, status bar), F1 help, preferences, and `main()`. A language change calls `rebuild()`, which builds the window again on the same screen. |
| `opcuacertmanager/ui/navigation.py` | `Header` (project, CA status, Help) and `Sidebar` (one entry per view with counts, Preferences at the bottom, Ctrl+1..6 and arrow keys). Only the sidebar knows how views are shown. |
| `opcuacertmanager/ui/views/` | One module per screen: `overview_view`, `ca_view` (also `CAForm`, shared with the new-project CA dialog), `certificate_view` (server, client, and user), `csr_view` (sign device requests), `batch_view`, `log_view`. Each `View` subclass has a `key`, a `title_key`, `requires_ca`, its F1 topic (`help_manual`, `help_anchor`), and builds itself in `self.body`, which scrolls. |
| `opcuacertmanager/ui/context.py` | `AppContext`, shared by every view: project path and settings, `t()`, the activity log and status bar (`report()`), background work (`run_task()`), folder pickers, the CA password cache, and a small event bus (`CA_CREATED`, `CA_CHANGED`, `LOG_CHANGED`, `BUSY_CHANGED`, `THEME_CHANGED`) so views do not call each other. |
| `opcuacertmanager/ui/theme.py` | The single place for colours, fonts, spacing, and named ttk styles. `apply_theme()` loads the Sun Valley theme (`sv-ttk`) with the brand sprite sheets of `ui/assets/`, sets the brand palette for light, dark, or "same as Windows", and recolours classic Tk widgets registered with `register_widget(widget, background, foreground)`. sv-ttk labels always show the window background, so the header, sidebar, and status bar use classic Tk widgets. |
| `opcuacertmanager/ui/widgets.py` | Reusable building blocks: `Form` (foldable sections with summaries, label + field + validity mark rows, inline validation, F1 per field, Enter to submit), `ActivityLog`, `StatusBar`, `Tooltip`, `ScrollableFrame`, and `make_table()`. |
| `opcuacertmanager/ui/start_screen.py` | Start screen, new-project dialog, and CA dialog. |
| `opcuacertmanager/ui/menu_bar.py` | File and Help drop-down menus, opened from the sidebar and the header (no classic menu bar, which Windows draws light). |
| `opcuacertmanager/ui/settings_dialog.py` | Preferences dialog (theme, language, default export format), opened from the bottom of the sidebar. |
| `opcuacertmanager/ui/dialogs.py` | Password dialogs and "open in file manager". |
| `opcuacertmanager/ui/help_window.py` | In-app user manual: contents tree, search, links, history, and a renderer for the manual's Markdown. `open_help()` reuses one window per application. |
| `opcuacertmanager/core/ca.py` | CA key and certificate, `load_ca()`, and the CRL (`write_crl`, `revoke_certificate`, `refresh_crl`, `is_revoked`). Refuses to replace an existing CA. With `two_level=True` it also creates a root CA in `ca/root/` that signs the project CA, which then works as an intermediate; `ca_chain()` returns the chain for PFX files. |
| `opcuacertmanager/core/keys.py` | Key types: RSA sizes and the OPC UA ECC curves, key generation, the signature hash for a signer (SHA-384 for 384-bit curves, else SHA-256), and the CA/certificate key type mismatch warning. |
| `opcuacertmanager/core/application_cert.py` | The OPC UA application certificate profile: SAN parsing and validation, building, writing, PFX, and the self-check. |
| `opcuacertmanager/core/server_cert.py` | `create_server_certificate()`: application certificate with serverAuth and clientAuth. |
| `opcuacertmanager/core/client_cert.py` | `create_client_certificate()`: application certificate with clientAuth. |
| `opcuacertmanager/core/csr.py` | Load, inspect, check, and sign device certificate requests (PKCS#10) with `sign_public_key()` from `application_cert.py`; the request gives the key, subject, and SAN, the CA the rest of the profile. |
| `opcuacertmanager/core/user_cert.py` | `create_user_certificate()`: OPC UA user certificate (OPC 10000-6, Table 51): clientAuth, no ApplicationUri and no SAN. |
| `opcuacertmanager/core/batch_generator.py` | CSV reading and validation, and the `BatchGenerator` loop. Each row's optional `Type` selects server or client and its output folder. |
| `opcuacertmanager/core/project_manager.py` | Project folders, project configuration, certificate log, and the recent-projects list. |
| `opcuacertmanager/core/inventory.py` | Read-only view of a project: CA status (valid, expiring, expired, missing), the latest state of each certificate from the log, counts, and what expires soon. |
| `opcuacertmanager/core/renewal.py` | `renew_certificate()`: re-issue a certificate with the same subject, SAN, and Extended Key Usage, with a new key (or the same public key for CSR-signed certificates), in the same files; the old files go to `archive/<name>_<date>`. |
| `opcuacertmanager/core/presets.py` | Product presets (`PRESETS`, `presets_for()`: certificate type, fixed ApplicationUri, key, format, and store layout) and `write_package()`, the deployment ZIP with certificate, key, CA, CRLs, and a README. |
| `opcuacertmanager/utils/config.py` | Global settings in `config.json`; default language from the operating system. |
| `opcuacertmanager/utils/paths.py` | Per-user data folder and migration of files from older versions. |
| `opcuacertmanager/utils/help_docs.py` | Loads the manual from `docs/` (`USER_GUIDE.md`, `BATCH_CSV.md`), splits it into topics, parses its Markdown, and searches it. |
| `opcuacertmanager/utils/i18n.py` | `Translator` that reads `opcuacertmanager/locales/<code>.json`, with English as fallback, and `tr(key, **values)`, used for every visible text. |
| `opcuacertmanager/utils/validation.py` | The checks the forms run while the user types (Common Name, ApplicationUri, host names, IP addresses, country, days); each returns a translated message or `None`. |
| `opcuacertmanager/utils/cert_export.py` | All serialization: certificates (PEM/DER), private keys (optionally encrypted), PKCS#12, loading and conversion. |

## Design rules

1. **Core without UI.** Nothing in `opcuacertmanager/core` or `opcuacertmanager/utils` imports Tkinter.
2. **Results, not exceptions, at the UI boundary.** `create_ca()`, `create_server_certificate()`, and `create_client_certificate()` return a dictionary with `success`, the output paths (`cert_path`, `key_path`, `pfx_path`), `expires_at`, `subject`, `issuer`, `serial_number`, `warnings` (self-check), and `error`. The UI shows `error` when `success` is false.
3. **Immutable CA.** `create_ca()` fails when `ca_key.pem` or `ca_cert.pem` exists (the `overwrite` argument exists only for tests and tools). The UI also disables CA creation once a CA exists.
4. **No silent overwrites.** Certificate functions accept `overwrite`. The UI asks the user before passing `overwrite=True`; batch runs always pass `overwrite=False`.
5. **Safe filenames.** `validate_certificate_name()` rejects names with path separators or `..` so files cannot be written outside the output folder.
6. **Append-only log.** Every created certificate is appended to `certificate_log.csv`; revocations and deletions are recorded as new rows with status `revoked` or `deleted`.
7. **Verify what was written.** After writing, the files are read back and checked (signature, key pair, validity).
8. **Secrets stay in memory.** The CA password is cached only in the running window and never written to disk.
9. **The window never freezes.** Key generation runs in a worker thread (`AppContext.run_task()`, the batch loop); dialogs are shown before the work starts, and results are handed back to the Tk thread by polling, never by calling Tk from the worker.
10. **Every text is translated.** Visible strings come from `tr()` and the locale files; tests fail on a missing key, a hard-coded label, or a locale that differs in keys or placeholders.

## Certificate profiles

| Certificate | Key usage | Extended key usage | Other |
|---|---|---|---|
| CA | digitalSignature, keyCertSign, cRLSign (critical) | none | BasicConstraints `CA:TRUE, pathlen:0` (critical), SKI, AKI, self-signed |
| Server | digitalSignature, nonRepudiation, keyEncipherment, dataEncipherment (critical) | serverAuth, clientAuth | BasicConstraints `CA:FALSE` (critical), SKI, AKI, SAN with exactly one URI |
| Client | digitalSignature, nonRepudiation, keyEncipherment, dataEncipherment (critical) | clientAuth | BasicConstraints `CA:FALSE` (critical), SKI, AKI, SAN with exactly one URI |

Certificates use RSA keys (2048, 3072, or 4096 bits) or ECC keys on an OPC UA curve (see `core/keys.py`); each is signed with SHA-256, or SHA-384 when the signing CA key is a 384-bit curve. Application certificates with ECC keys carry KeyUsage digitalSignature only (OPC 10000-6, Table 50). Certificates start 5 minutes in the past to tolerate clock drift, and application certificates may not outlive the CA. Private keys are PKCS#8 PEM, encrypted with the best available algorithm when a password is given.

The CRL carries a CRL number and the CA's key identifier. Its `nextUpdate` is the CA's expiry date: this is an offline CA that re-publishes the list only when a certificate is revoked, so the list must not expire in between.

## Data flow

Creating a project:

```text
StartScreen._create_new_project()
  → project_manager.create_project_structure()   folders, project_config.json, empty log
  → project_manager.add_recent_project()
  → CreateCADialog → ca.create_ca() → project_manager.log_certificate()
  → main_window.main(project_path)              opens CertApp
```

Creating a server or client certificate:

```text
CertApp._create_application_certificate(kind)
  → project_manager.has_valid_ca()               CA folder from project_config.json
  → CertApp._confirm_overwrite()                 asks only if the files exist
  → CertApp._get_ca_password()                   only if ca_key.pem is encrypted; cached
  → server_cert / client_cert.create_*()         → application_cert.create_application_certificate()
        load CA, validate SAN, generate key, sign, write cert/key/pfx, self_check()
  → project_manager.log_certificate()
```

Revoking a certificate:

```text
CertApp._revoke_selected()
  → ca.revoke_certificate()                      verify issuer, add serial, CRL number + 1, write CRL
  → project_manager.log_certificate(..., "revoked")
```

Batch generation:

```text
CertApp._import_batch_csv()
  → BatchGenerator.load_from_csv() → read_batch_csv()   validate every row, collect errors
CertApp._start_batch_generation()                       worker thread
  → BatchGenerator.generate_all()                       per row: Type → folder_for() → create_*_certificate()
  → progress callback → root.after() → progress bar
```

## Files and formats

| File | Location | Format |
|---|---|---|
| `config.json` | User data folder | Global settings: theme, language, default export format, default subject values. |
| `recent_projects.json` | User data folder | List of `{path, name, last_opened}`. |
| `ca_crl.pem`, `ca_crl.crl` | CA folder | The CA's revocation list in PEM and DER. |
| `project_config.json` | Project folder | Project name, creation time, `ca_folder`, `server_folder`, `client_folder`, and default subject values. Relative folders are resolved against the project folder. |
| `certificate_log.csv` | Project folder | Comma-separated log with header `timestamp, certificate_name, certificate_type, file_path, expires_at, subject, issuer, status`. |
| Batch CSV | Anywhere | Semicolon-separated, UTF-8; columns in [Batch CSV reference](BATCH_CSV.md). |
| `opcuacertmanager/locales/<code>.json` | Application | Nested translation keys; every locale must have the same keys as `en.json`. |

Some file and field names are in Spanish for compatibility with existing projects. Renaming them requires a migration step and is tracked in the [roadmap](ROADMAP.md).

## In-app help

The manual in `docs/` is the only copy of the user documentation: the help window reads `docs/USER_GUIDE.md` and `docs/BATCH_CSV.md` at run time (or their Spanish translations in `docs/es/` when the language is Spanish), so the repository and the application never disagree. Translated headings carry the English anchors in `<a id="..."></a>` lines. A packaged executable must include the `docs/` folder; `help_docs.docs_dir()` already looks for it inside a PyInstaller bundle.

## Threading

Tkinter runs on the main thread. Batch generation runs in a daemon worker thread and reports progress through `root.after()`. Single certificates are generated on the main thread, which briefly freezes the window for 4096-bit keys.

The user data folder is `%APPDATA%\OPCUACertManager` (Windows), `~/Library/Application Support/OPCUACertManager` (macOS), or `$XDG_CONFIG_HOME/opcuacertmanager` (Linux). The environment variable `OPCUACERTMANAGER_HOME` overrides it.

## References

- [OPC UA Part 6: Mappings, application instance certificate](https://reference.opcfoundation.org/Core/Part6/)
- [OPC UA Part 4: Services, certificate validation](https://reference.opcfoundation.org/Core/Part4/)
- [cryptography X.509 documentation](https://cryptography.io/en/latest/x509/)
- [RFC 5280: Internet X.509 PKI certificate and CRL profile](https://www.rfc-editor.org/rfc/rfc5280)

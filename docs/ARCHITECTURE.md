# Architecture

OPC UA Certificate Manager is a single-process desktop application with three layers. The user interface calls the core layer; the core layer never imports Tkinter, so it can be tested and reused without a display.

```text
┌───────────────────────────────────────────────────────────────┐
│ UI layer (src/ui, Tkinter/ttk)                                │
│ start_screen · main_window · menu_bar · settings_dialog       │
└───────────────┬───────────────────────────────────────────────┘
                │ calls functions, reads result dictionaries
┌───────────────▼───────────────────────────────────────────────┐
│ Core layer (src/core)                                         │
│ ca · server_cert · client_cert · batch_generator ·            │
│ project_manager                                               │
└───────────────┬───────────────────────────────────────────────┘
                │
┌───────────────▼───────────────────────────────────────────────┐
│ Utilities (src/utils)                                         │
│ config · i18n · cert_export · logger                          │
└───────────────────────────────────────────────────────────────┘
```

## Modules

| Module | Responsibility |
|---|---|
| `src/__main__.py` | Entry point for `python -m src`. |
| `src/ui/main_window.py` | `CertApp` main window (CA, server, client, batch, and log tabs) and `main()`. |
| `src/ui/start_screen.py` | Start screen, new-project dialog, and CA dialog. |
| `src/ui/menu_bar.py` | Files, Options, and Help menus. |
| `src/ui/settings_dialog.py` | Global settings dialog (theme, language, default export format). |
| `src/core/ca.py` | RSA key generation and the self-signed CA certificate. Refuses to replace an existing CA. |
| `src/core/server_cert.py` | Server certificates, plus shared helpers: SAN parsing, validation, serialization, `load_ca_from_disk()`. |
| `src/core/client_cert.py` | Client certificates (reuses the helpers in `server_cert.py`). |
| `src/core/batch_generator.py` | CSV reading and validation, and the `BatchGenerator` loop. |
| `src/core/project_manager.py` | Project folders, project configuration, certificate log, and the recent-projects list. |
| `src/utils/config.py` | Global settings in `config.json`. |
| `src/utils/i18n.py` | `Translator` that reads `src/locales/<code>.json`, with English as fallback. |
| `src/utils/cert_export.py` | Stand-alone PEM/DER export and conversion helpers (not yet used by the UI). |
| `src/utils/logger.py` | Console and file logging setup. |

## Design rules

1. **Core without UI.** Nothing in `src/core` or `src/utils` imports Tkinter.
2. **Results, not exceptions, at the UI boundary.** `create_ca()`, `create_server_certificate()`, and `create_client_certificate()` return a dictionary with `success`, the output paths, `fecha_expiracion`, `sujeto`, `emisor`, and `error`. The UI shows `error` when `success` is false.
3. **Immutable CA.** `create_ca()` fails when `ca_key.pem` or `ca_cert.pem` exists (the `overwrite` argument exists only for tests and tools). The UI also disables CA creation once a CA exists.
4. **No silent overwrites.** Certificate functions accept `overwrite`. The UI asks the user before passing `overwrite=True`; batch runs always pass `overwrite=False`.
5. **Safe filenames.** `validate_certificate_name()` rejects names with path separators or `..` so files cannot be written outside the output folder.
6. **Append-only log.** Every created certificate is appended to `registro_certificados.csv`; deletions are recorded as new rows with status `deleted`.

## Certificate profiles

| Certificate | Key usage | Extended key usage | Other |
|---|---|---|---|
| CA | digitalSignature, keyCertSign, cRLSign (critical) | none | BasicConstraints `CA:TRUE` (critical), self-signed |
| Server | digitalSignature, keyEncipherment (critical) | serverAuth | BasicConstraints `CA:FALSE` (critical), optional SAN |
| Client | digitalSignature, keyEncipherment (critical) | clientAuth | BasicConstraints `CA:FALSE` (critical), optional SAN |

All certificates use RSA (2048 or 4096 bits) and SHA-256 signatures. Private keys are unencrypted PKCS#8 PEM. The [roadmap](ROADMAP.md) lists the changes needed to match the OPC UA Part 6 application certificate profile fully (key identifiers, nonRepudiation and dataEncipherment, mandatory ApplicationUri, and a CRL).

## Data flow

Creating a project:

```text
StartScreen._create_new_project()
  → project_manager.create_project_structure()   folders, config_proyecto.json, empty log
  → project_manager.add_recent_project()
  → CreateCADialog → ca.create_ca() → project_manager.log_certificate()
  → main_window.main(project_path)              opens CertApp
```

Creating a server or client certificate:

```text
CertApp._create_server_certificate()
  → project_manager.has_valid_ca()               CA folder from config_proyecto.json
  → CertApp._confirm_overwrite()                 asks only if the files exist
  → server_cert.create_server_certificate()      load CA, generate key, sign, write files
  → project_manager.log_certificate()
```

Batch generation:

```text
CertApp._import_batch_csv()
  → BatchGenerator.load_from_csv() → read_batch_csv()   validate every row, collect errors
CertApp._start_batch_generation()                       worker thread
  → BatchGenerator.generate_all()                       one create_*_certificate() per row
  → progress callback → root.after() → progress bar
```

## Files and formats

| File | Location | Format |
|---|---|---|
| `config.json` | Application folder (repository root) | Global settings: theme, language, default export format, default subject values. |
| `proyectos_recientes.json` | Application folder | List of `{path, name, last_opened}`; not tracked in Git. |
| `config_proyecto.json` | Project folder | Project name, creation time, `ca_folder`, `server_folder`, `client_folder`, and default subject values. Relative folders are resolved against the project folder. |
| `registro_certificados.csv` | Project folder | Comma-separated log with header `timestamp, nombre_certificado, tipo, ruta_completa, fecha_expiracion, sujeto, emisor, estado`. |
| `src/locales/<code>.json` | Application | Nested translation keys; every locale must have the same keys as `en.json`. |

Some file and field names are in Spanish for compatibility with existing projects. Renaming them requires a migration step and is tracked in the [roadmap](ROADMAP.md).

## Threading

Tkinter runs on the main thread. Batch generation runs in a daemon worker thread and reports progress through `root.after()`. Single certificates are generated on the main thread, which briefly freezes the window for 4096-bit keys.

## References

- [OPC UA Part 6: Mappings, application instance certificate](https://reference.opcfoundation.org/Core/Part6/)
- [OPC UA Part 4: Services, certificate validation](https://reference.opcfoundation.org/Core/Part4/)
- [cryptography X.509 documentation](https://cryptography.io/en/latest/x509/)
- [RFC 5280: Internet X.509 PKI certificate and CRL profile](https://www.rfc-editor.org/rfc/rfc5280)

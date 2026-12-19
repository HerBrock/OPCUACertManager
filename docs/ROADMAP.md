# Roadmap

Where the project is going. Each milestone is a planned minor version (see [Versioning and releases](DEVELOPMENT.md#versioning-and-releases)); versions are targets, not dates. Details of each finished version are in the [CHANGELOG](../CHANGELOG.md), and the test plan is in [Testing](TESTING.md).

| Version | Focus | Status |
|---|---|---|
| 0.2.1 | Critical fixes and a test suite | Done |
| 0.3.0 | OPC UA compliance, key security, in-app manual | Done |
| 0.4.0 | Code ready for the new interface; code quality | Done |
| 0.5.0 | New interface, brand, and help | Done |
| 0.6.0 | Every OPC UA certificate type | Done |
| 1.0.0 | Certificate lifecycle and the Windows `.exe` | Done |
| 1.1.0 | Hardening from the external review; projects from an existing CA | Done |

## 0.4.0: Code ready for the new interface

- [x] One settings dialog (**Options → Settings**) with a theme that follows Windows by default.
- [x] Simpler Help menu.
- [x] Interface split into a theme, shared widgets, and one module per screen, so the redesign does not touch the certificate logic.
- [x] English names for the package and for project files, with automatic upgrade of existing projects.
- [x] Stricter linting, type checks, and a coverage gate.

## 0.5.0: New interface

- [x] [UI Modernization Plan](UI_MODERNIZATION_PLAN.md) carried out: sv-ttk theme in the graphite and green brand, following Windows light or dark.
- [x] Left sidebar navigation with an Overview screen and **Preferences** (theme, language, export format).
- [x] Whole interface translated into Spanish.
- [x] Inline validation, F1 help per field, and certificate creation that does not freeze the window.

## 0.6.0: Every OPC UA certificate type

The application only makes certificates for OPC UA; certificates for other uses are out of scope.

- [x] ECC certificates for the OPC UA ECC security policies (nistP256, nistP384, brainpoolP256r1, brainpoolP384r1), and RSA 3072.
- [x] OPC UA user certificates (log in to a server with a certificate) and combined client and server certificates (a server certificate already carries serverAuth and clientAuth).
- [x] Signing of device certificate requests (CSR).

## 1.0.0: Lifecycle and release

- [x] Intermediate CAs (moved from 0.6.0): an optional root CA and intermediate CA in new projects.
- [x] Certificate inventory, expiry warnings, and renewal.
- [x] Product presets (Ewon, Kepware, Ignition, UaExpert) and per-application deployment packages.
- [x] Interoperability checked by hand with real products.
- [x] Windows `.exe` attached to each GitHub release.

## 1.1.0: Hardening and projects from an existing CA

- [x] Fixes from the external review: the root CA key of a two-level CA kept outside the project with its own password, private keys limited to the current user on Windows, a certificate log that repairs itself, keyboard-friendly forms, and more tests.
- [x] Import an existing root or intermediate CA (PEM, DER, PFX) when creating a project, with its CRL. See the [specification](CA_IMPORT_SPEC.md).

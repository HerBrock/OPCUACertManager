# Roadmap

Where the project is going. Each milestone is a planned minor version (see [Versioning and releases](DEVELOPMENT.md#versioning-and-releases)); versions are targets, not dates. Details of each finished version are in the [CHANGELOG](../CHANGELOG.md), and the test plan is in [Testing](TESTING.md).

| Version | Focus | Status |
|---|---|---|
| 0.2.1 | Critical fixes and a test suite | Done |
| 0.3.0 | OPC UA compliance, key security, in-app manual | Done |
| 0.4.0 | Code ready for the new interface; code quality | Done |
| 0.5.0 | New interface, brand, and help | Planned |
| 0.6.0 | Every OPC UA certificate type | Planned |
| 1.0.0 | Certificate lifecycle and the Windows `.exe` | Planned |

## 0.4.0: Code ready for the new interface

- [x] One settings dialog (**Options → Settings**) with a theme that follows Windows by default.
- [x] Simpler Help menu.
- [x] Interface split into a theme, shared widgets, and one module per screen, so the redesign does not touch the certificate logic.
- [x] English names for the package and for project files, with automatic upgrade of existing projects.
- [x] Stricter linting, type checks, and a coverage gate.

## 0.5.0: New interface

Carry out the [UI Modernization Plan](UI_MODERNIZATION_PLAN.md): apply the graphite and green brand (logo and icon already added in 0.4.0), sv-ttk theme, sidebar navigation, field help, inline validation, and non-blocking generation.

## 0.6.0: Every OPC UA certificate type

The application only makes certificates for OPC UA; certificates for other uses are out of scope.

- [ ] ECC certificates for the OPC UA ECC security policies.
- [ ] OPC UA user certificates (log in to a server with a certificate) and combined client and server certificates.
- [ ] Intermediate CAs and signing of device certificate requests (CSR).

## 1.0.0: Lifecycle and release

- [ ] Certificate inventory, expiry warnings, and renewal.
- [ ] Product presets (Ewon, Kepware, Ignition, UaExpert) and per-application deployment packages.
- [ ] Interoperability checked by hand with real products.
- [ ] Windows `.exe` attached to each GitHub release.

# Specification: create a project from an existing CA

Status: agreed with the project owner on 2026-12-17. Target version: **1.1.0** (after the 1.0.0 release).

## Goal

When creating a new project, the user can choose between **Create a new CA** (today's behaviour) and **Import an existing CA**. An imported CA becomes the project CA and from then on the project works exactly like any other project: every rule that applies to a created CA (key protection, CRL, inventory, renewal, presets, batch) applies to it too.

## Scope

- Import is only offered while creating a new project. A project's CA is never replaced, and projects that already exist are not changed.
- Supported CA kinds:
  - a self-signed **root CA**;
  - an **intermediate CA** signed by an external root (for example a customer's corporate PKI). The root certificate is also requested, and its CRL if there is one.
- Out of scope for 1.1.0: importing certificates that the CA issued outside the application (they are not shown in the inventory and cannot be revoked from the app), and keeping the CA key offline.

## Input formats

| Content | Formats |
|---|---|
| CA certificate | PEM, DER (`.pem`, `.crt`, `.cer`, `.der`) |
| CA private key | PEM PKCS#8 (plain or encrypted), PEM PKCS#1 (`RSA PRIVATE KEY`, `EC PRIVATE KEY`, including legacy `Proc-Type: 4,ENCRYPTED`), DER PKCS#8 |
| Certificate, key and chain together | PFX / PKCS#12 (`.pfx`, `.p12`) |
| Root certificate (intermediate CA only) | PEM, DER, or taken from the PFX chain |
| Existing CRL (optional) | PEM, DER (`.crl`) |

Encrypted sources ask for the source password. The PFX password is asked for once.

## Key protection

1. The key is opened with the source password.
2. It is copied into the project as `certs/ca/ca_key.pem` (PKCS#8 PEM), encrypted with the project key password, which may be the same as the source password. As today, the user may leave the password empty after a warning.
3. Owner-only permissions are applied as for a created CA. The source files are never modified or deleted.

## Validation

The import is **blocked** when:

- the certificate is not a CA (`BasicConstraints CA=true` missing);
- `KeyUsage` lacks `keyCertSign`;
- the private key does not belong to the certificate;
- the CA has expired or is not yet valid;
- the key algorithm is not usable for OPC UA: RSA other than 2048, 3072 or 4096 bits, or an elliptic curve other than nistP256, nistP384, brainpoolP256r1 or brainpoolP384r1;
- for an intermediate CA: the root certificate does not verify the intermediate, or the root is not a CA;
- an imported CRL was not signed by the CA (or by the root, for the root CRL).

The import **warns** (the user may continue) when:

- the CA expires in less than one year (certificates are capped at the CA expiry date);
- the CA certificate is signed with SHA-1;
- `KeyUsage` lacks `cRLSign` (the project CRL cannot be trusted by strict clients);
- an intermediate CA has a path length constraint other than 0 or none (informational);
- an intermediate CA has no root CRL (devices that check the whole chain may reject it).

## Files written

Same layout as a created CA, so the rest of the application needs no change:

- `certs/ca/ca_cert.pem`, `certs/ca/ca_key.pem`.
- Intermediate CA: `certs/ca/root/root_ca_cert.pem` (no root key), `certs/ca/ca_chain.pem`, and `root/root_ca_crl.pem` + `.crl` when a root CRL was given. **Re-sign CRL** already skips the root CRL when the root key is absent.
- CRL: if an existing CRL is imported, its entries are kept and the new CRL is re-signed with the **next CRL number**, so devices that already hold the old CRL accept the new one. Without one, an empty CRL with number 1 is created.

## Project configuration and log

- `project_config.json` gets `"ca_origin": "imported"` (absent or `"created"` for other projects), the import date, and the source file names (names only, not full paths).
- The project defaults (country, state, locality, organization) are taken from the CA subject.
- `certificate_log.csv` records the CA with status `imported`.
- The CA screen shows "Imported CA" and, for an intermediate, the external root.

## User interface

- The CA dialog that follows **New Project** gets two choices: **Create a new CA** and **Import an existing CA**.
- Import form: CA certificate or PFX file, key file (hidden for PFX), source password, kind (root / intermediate, detected automatically from the certificate and editable only when ambiguous), root certificate and root CRL (intermediate only), existing CRL (optional), project key password.
- A summary before confirming: subject, issuer, key type, validity, warnings.
- The work runs in the background like CA creation, so the window does not freeze.
- Fully translated (English and Spanish).

## Batch

No change. Batch does not create projects; the existing key type mismatch warning compares against the imported CA.

## Code impact

- `core/ca.py`: new `import_ca()` returning the same result dictionary as `create_ca()`, plus warnings.
- `utils/cert_export.py`: key loading for PEM PKCS#1/PKCS#8, DER, PFX; fix the encrypted-key detection for legacy PEM.
- `core/project_manager.py`: `ca_origin` and defaults from the CA subject.
- `ui/start_screen.py`, `ui/views/ca_view.py`: create/import choice and import form.
- Locales, User Guide (English and Spanish) section "Import an existing CA", CHANGELOG.

## Tests

- Every input format, plain and encrypted, RSA and ECC.
- Every blocking and warning rule.
- Intermediate CA with and without root CRL; PFX with chain.
- CRL import keeps the entries and increments the number.
- Issuing a server, client and user certificate, signing a CSR, renewing, revoking and building a deployment package with an imported CA.
- UI smoke test of the import form; `test_help` covers the new button.

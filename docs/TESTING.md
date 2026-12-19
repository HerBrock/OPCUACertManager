# Testing

How the project is tested, and the manual checks to run on Windows before every release. Run the automated suite as described in [Development](DEVELOPMENT.md).

## Test layers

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
| Settings and translations | x | | | | Covered |
| Start screen and project dialogs | | | x | | Partly covered (build only) |
| Form validation, sections, background creation | x | | x | | Covered |
| Overview counts, CA status, expiring certificates | x | | x | | Covered |
| Theme switching and live language change | x | | x | | Covered |
| `openssl verify` of chains with the CRL | | | | manual | Checked for 0.3.0; automate in CI |
| OPC UA secure session (`asyncua`, Basic256Sha256 SignAndEncrypt) and revoked-client rejection | | | | x | Covered |
| CRL, revocation, PFX, encrypted keys | x | x | x | x | Covered |
| ECC, user certificates, CSR signing | x | x | x | x | Covered (0.6.0) |
| Two-level CA (root and intermediate) | x | x | x | x | Covered (1.0.0) |
| Certificates screen, expiry warnings, renewal | x | x | x | | Covered (1.0.0) |
| Product presets and deployment packages | x | x | x | | Covered (1.0.0); real devices by hand |
| Windows executable (bundle contents, start-up, main window) | x | | x | x | Covered: `--self-test` in the release workflow and `tests/test_packaging.py` |

### Automated interoperability test

`tests/test_interop.py` (marker `interop`) creates a CA, a server certificate, and a client certificate with the core API; starts an `asyncua` server that trusts the CA and its CRL; connects an `asyncua` client with `SignAndEncrypt`; and reads a node. It runs with the `Basic256Sha256`, `Aes128_Sha256_RsaOaep`, and `Aes256_Sha256_RsaPss` policies, with 4096-bit keys, and with a two-level CA. A second test revokes the client certificate and expects exactly `BadCertificateRevoked` on connect; the setup runs outside that check, so a broken setup fails the test instead of passing it. ECC policies are not covered yet: `asyncua` does not support them.

### Manual release checklist

Run on Windows before every release:

- [ ] Create a project, cancel the CA dialog, reopen the project, create the CA from the CA screen with a 4096-bit key: the window keeps responding.
- [ ] Create server and client certificates in PEM `.pem` and DER `.cer`, with and without key password and PFX; inspect them with `openssl x509 -text -noout` and `openssl verify -crl_check`.
- [ ] Revoke a certificate from the log; check the CRL count in the CA screen and the counts in the Overview.
- [ ] Type wrong values (IP `10.0.0.300`, country `ESP`, validity `0`): each shows a message under the field and Create stays disabled; F1 in a field opens its section of the manual.
- [ ] Open a project created with 0.2.x: settings are migrated and **Create CRL** publishes a CRL.
- [ ] Open a project created with 0.3.x: its files are renamed to `project_config.json` and `certificate_log.csv` and the log keeps every row.
- [ ] Create the same certificate twice: the overwrite question appears, and "No" keeps the old file.
- [ ] Import `docs/batch_certificates_example.csv` (two servers and two clients go to their own folders), plus a CSV saved by Excel with one invalid row; generate; check files, summary, and log.
- [ ] In Preferences switch theme (Light, Dark, Same as Windows) and language: the window changes at once and stays on the same screen; check every screen and dialog in both languages, and that no English text is left in Spanish.
- [ ] Export the certificate log and open it in Excel.
- [ ] On a real Ewon Flexy, confirm the fixed ApplicationUris documented in the User Guide (`urn:localhost:ewon:ewontags` for the server, `urn:HMS:IOServer:Client:C0` for the client) and a Basic256Sha256 Sign & Encrypt connection.
- [ ] Install the CA and a server certificate in Kepware or Ignition and connect with UaExpert using a generated client certificate.

## Best practices adopted

| Area | Practice |
|---|---|
| Source control | Conventional Commits; feature branches into `Develop`; pull requests with passing CI; tags `vX.Y.Z`. |
| Testing | Every bug fix with a regression test; tests write only to temporary folders; UI tests stub message boxes. |
| Security | No private keys or personal files in Git; key files readable by the current user only (Windows ACL test in `tests/test_utils.py`); no silent overwrites; input validated in the core layer. |
| Code | Type hints and docstrings on public functions; no Tkinter in core; `pathlib` and explicit encodings. |
| Documentation | README for users; `docs/` for detail; CHANGELOG updated in every pull request. |

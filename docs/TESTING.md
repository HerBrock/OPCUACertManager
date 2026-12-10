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
| Theme switching | | | | | Planned |
| `openssl verify` of chains with the CRL | | | | manual | Checked for 0.3.0; automate in CI |
| OPC UA secure session (`asyncua`, Basic256Sha256 SignAndEncrypt) and revoked-client rejection | | | | x | Covered |
| CRL, revocation, PFX, encrypted keys | x | x | x | x | Covered |
| ECC, user, intermediate CA certificates, CSR signing | x | x | x | x | Planned (0.6.0) |
| Renew, expiry warnings, product profiles | x | x | x | x | Planned (1.0.0) |

### Automated interoperability test

`tests/test_interop.py` (marker `interop`) creates a CA, a server certificate, and a client certificate with the core API; starts an `asyncua` server that trusts the CA and its CRL; connects an `asyncua` client with `Basic256Sha256` `SignAndEncrypt`; and reads a node. A second test revokes the client certificate and checks that the server rejects it. Next steps: add the `Aes128_Sha256_RsaOaep` and `Aes256_Sha256_RsaPss` policies and 4096-bit keys.

### Manual release checklist

Run on Windows before every release:

- [ ] Create a project, cancel the CA dialog, reopen the project, create the CA from the tab.
- [ ] Create server and client certificates in PEM `.pem` and DER `.cer`, with and without key password and PFX; inspect them with `openssl x509 -text -noout` and `openssl verify -crl_check`.
- [ ] Revoke a certificate from the log; check the CRL count in the CA tab.
- [ ] Open a project created with 0.2.x: settings are migrated and **Create CRL** publishes a CRL.
- [ ] Open a project created with 0.3.x: its files are renamed to `project_config.json` and `certificate_log.csv` and the log keeps every row.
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

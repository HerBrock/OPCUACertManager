# User Guide

How to use OPC UA Certificate Manager to create a project Certificate Authority (CA) and issue, export, and revoke OPC UA server and client certificates. For installation, see the [README](../README.md). For batch files, see the [Batch CSV reference](BATCH_CSV.md).

## Contents

1. [Concepts](#concepts)
2. [Starting the application](#starting-the-application)
3. [Getting help](#getting-help)
4. [Creating a project and its CA](#creating-a-project-and-its-ca)
5. [The main window](#the-main-window)
6. [Issuing a server or client certificate](#issuing-a-server-or-client-certificate)
7. [Issuing certificates in batch](#issuing-certificates-in-batch)
8. [Certificate log and revocation](#certificate-log-and-revocation)
9. [Menus and global settings](#menus-and-global-settings)
10. [Installing certificates in OPC UA products](#installing-certificates-in-opc-ua-products)
11. [Files the application writes](#files-the-application-writes)
12. [Troubleshooting](#troubleshooting)
13. [Security recommendations](#security-recommendations)

## Concepts

| Term | Meaning |
|---|---|
| Project | A folder that holds one CA, the certificates it issued, the project settings, and the certificate log. |
| CA (Certificate Authority) | The project's self-signed root certificate. It signs every certificate in the project. It is created once and can never be replaced. |
| Server certificate | Identifies an OPC UA server. It can also be used when that server connects to other servers (Extended Key Usage serverAuth and clientAuth). |
| Client certificate | Identifies an OPC UA client such as an HMI, SCADA, or UaExpert (Extended Key Usage clientAuth). |
| ApplicationUri | The unique URI of an OPC UA application, for example `urn:kepware-server.local:Kepware.KEPServerEX.V6`. It must be identical in the certificate and in the application's configuration. |
| SAN (Subject Alternative Name) | The identities in a certificate: exactly one ApplicationUri (`URI:`), plus host names (`DNS:`) and IP addresses (`IP:`). |
| CRL (Certificate Revocation List) | A file signed by the CA that lists revoked certificates. Applications that trust the CA read it to reject revoked certificates. |
| PEM / DER | Two encodings of the same certificate. PEM is text that starts with `-----BEGIN CERTIFICATE-----`; DER is binary. |
| PFX / PKCS#12 | One password-protected file with a certificate, its private key, and the CA certificate. Common on Windows. |

## Starting the application

From the repository folder, run `python -m src`. The start screen offers:

- **Create New Project**: asks for a name and a parent folder, creates the project, then asks you to create the CA.
- **Open Existing Project**: opens a folder that contains a project.
- **User Manual (F1)**: opens this manual inside the application.
- **Recent Projects**: the last 10 projects you opened, with an **Open** button each. Projects that no longer exist are removed from the list. **Refresh** reloads the list.

## Getting help

This manual is built into the application. Open it with **F1**, with **Help → User Manual**, or with **User Manual (F1)** on the start screen. In the main window, F1 opens the topic for the tab you are on.

| Part of the help window | Use |
|---|---|
| Contents (left) | The topics of the User Guide and the [Batch CSV reference](BATCH_CSV.md). Click a topic or one of its subtopics to open it. |
| Search | Type one or more words, for example `pfx password`. The contents list shows only the topics that contain every word, best match first, and the words are highlighted. **Clear** (or deleting the text) shows all topics again. Ctrl+F jumps to the search box. |
| Links | Underlined text opens another topic. Links to websites open in your browser. |
| Back and Forward | Return to topics you opened before (also Alt+Left and Alt+Right). |
| Esc | Closes the help window. |

**Help → Batch CSV Reference** and the **CSV Format Help** button in the Batch Certificates tab open the batch file reference directly.

## Creating a project and its CA

1. Click **Create New Project**, enter a **Project Name** (no `\ / : * ? " < > |`), and choose the **Parent Folder**. The project folder is `<parent folder>\<project name>`.
2. The CA dialog opens:

| Field | Required | Notes |
|---|---|---|
| Common Name (CN) | Yes | A descriptive name, for example `Plant 1 OPC UA CA`. |
| Organization | Yes | Your company name. |
| Country | Yes | Two-letter code, for example `AR` or `ES`. |
| State/Province, Locality | No | Left out of the certificate when empty. |
| Validity (days) | No | Default 3650 (10 years). Every certificate must expire before the CA. |
| Key Size | No | 2048 or 4096 bits. |
| Protect the CA private key with a password | Recommended (on by default) | After **Create CA** you choose a password of at least 8 characters. The application asks for it once per session, the first time it signs. It cannot be recovered. |

3. Click **Create CA**. The CA certificate, its key, and an empty revocation list are written to `certs\ca`, and the main window opens.

If you cancel the CA dialog the project is still created, without a CA. When you open it later, the Server, Client, and Batch tabs stay disabled until you create the CA in the **CA Certificate** tab.

## The main window

The window has five tabs and an **Activity Log** panel at the bottom that shows what happened in this session. **Clear Log** empties the panel; it does not change the certificate log of the project.

| Tab | Purpose |
|---|---|
| CA Certificate | CA details and CRL status; the CA form when the project has no CA. |
| Server Certificate | Issue one server certificate. |
| Client Certificate | Issue one client certificate. |
| Batch Certificates | Issue many certificates from a CSV file. |
| Certificate Log | Every certificate issued or revoked in the project. |

### CA Certificate tab

If the project has no CA yet, the tab shows the same fields as the CA dialog (see [Creating a project and its CA](#creating-a-project-and-its-ca)) and a **Create CA Certificate** button. Once the CA exists, the tab shows its details instead and the form cannot be used again.

Shows the CA subject, validity dates, key size, whether its key is password-protected, the revocation list with the number of revoked certificates, and the CA folder.

- **Open CA Folder** opens the folder in the file manager.
- **Re-sign CRL** signs the revocation list again with the same entries. Projects created with version 0.2.x show **Create CRL** instead, which publishes their first list.

## Issuing a server or client certificate

The Server Certificate and Client Certificate tabs have the same form.

| Field | Required | What to enter |
|---|---|---|
| Folder | Yes | Where the files are written. **Browse...** changes it; the choice is saved in the project. |
| Country (2 letters), State / Province, Locality, Organization | Country and Organization | Prefilled from the project settings. |
| Common Name (CN) | Yes | Usually the host name of the machine, for example `kepware-server.local`. It also becomes the filename. |
| ApplicationUri (required) | Yes | Copy it from the product's OPC UA configuration. **Suggest from CN** writes `urn:<CN>:opcua` as a starting point. |
| Host names and IPs | Recommended | One per line: `DNS:kepware-server.local`, `IP:192.168.1.100`. Include every name and address clients use in the endpoint URL (`opc.tcp://<here>:4840`). |
| Validity (days) | Yes | Must end before the CA expires. One or two years is common. |
| Key size | Yes | 2048 (most compatible) or 4096. |
| Export format, file extension | Yes | PEM or DER, and `.pem`, `.cer`, or `.crt`. The extension does not change the encoding; check what your product expects. |
| Protect the private key with a password | No | You choose the password after clicking Create. Some products cannot read encrypted keys; use a `.pfx` for them. |
| Also create a .pfx file | No | Writes `<name>.pfx` with the certificate, key, and CA certificate. It uses the key password if you set one; otherwise you choose a PFX password. |

Click **Create Server Certificate** or **Create Client Certificate**. If the CA key is password-protected you are asked for the CA password the first time.

The filename comes from the Common Name: spaces become underscores and characters other than letters, digits, `.`, `_`, and `-` are removed. For CN `kepware-server.local` the files are `kepware-server.local.pem` and `kepware-server.local_key.pem`. If they already exist, the application asks before replacing them.

After writing, the application reads the files back and checks the signature, the key pair, and the validity dates; problems appear in a warning. **Open Folder** opens the output folder.

## Issuing certificates in batch

1. Prepare a CSV file. Start from [`docs/batch_certificates_example.csv`](batch_certificates_example.csv); every column is explained in the [Batch CSV reference](BATCH_CSV.md).
2. In the **Batch Certificates** tab choose the **Default Type** and the **Output Folder**. Rows whose `Type` column is empty use these. Rows of the other type go to the project folder for that type (`certs\server` or `certs\client`).
3. Click **Browse CSV...**, select the file, and click **Import CSV**. **CSV Format Help** opens the [Batch CSV reference](BATCH_CSV.md) in the help window. The preview lists the valid rows with their type. Invalid rows are listed in a warning with their line number and reason, and are not created.
4. Click **Start Batch Generation**. If the CA key is password-protected you are asked for its password. The progress bar shows each certificate; at the end a summary lists any row that failed and why.

Batch certificates use the default export format from **Options → Global Settings**. A batch never overwrites existing files: a row whose files exist is reported as failed.

## Certificate log and revocation

The **Certificate Log** tab lists every event in the project, oldest first: timestamp, certificate name, type, status (`created`, `revoked`, `deleted`), expiration date, subject, and file. The log file `registro_certificados.csv` is append-only.

| Button | Action |
|---|---|
| Refresh | Reload the list. |
| Export to CSV... | Save a copy of the log. |
| Revoke Selected... | Revoke the selected certificate: it is added to the CRL, the CRL number increases, and a `revoked` row is logged. Copy the new `ca_crl.pem` or `ca_crl.crl` to every application. Revocation cannot be undone. |
| Open Folder | Open the folder of the selected certificate. |

## Menus and global settings

| Menu | Item | Shortcut | Action |
|---|---|---|---|
| Files | New Project | Ctrl+N | Return to the start screen. |
| Files | Open Project... | Ctrl+O | Open another project folder. |
| Files | Recent Projects | | Open one of the last 10 projects. |
| Files | Exit | Alt+F4 | Close the application. |
| Options | Global Settings... | | Theme, language, and default export format. |
| Help | User Manual | F1 | Open this manual in the help window, at the topic of the current tab. |
| Help | Batch CSV Reference | | Open the batch CSV reference in the help window. |
| Help | View Logs | | Switch to the Certificate Log tab. |
| Help | About... | | Version and license. |

**Global Settings** are saved in `config.json` in your user data folder (`%APPDATA%\OPCUACertManager` on Windows). On first start the language follows the operating system. Theme changes apply immediately; a language change applies after restarting.

## Installing certificates in OPC UA products

For every OPC UA application:

1. Install its certificate and private key (`<name>.pem` + `<name>_key.pem`, or `<name>.pfx`) as the **application instance certificate**.
2. Add `ca_cert.pem` to its **trusted issuers** (or trusted certificates) and `ca_crl.pem` or `ca_crl.crl` to its **CRL** list. Many OPC UA stacks reject CA-signed certificates when the issuer's CRL is missing.
3. Check that the ApplicationUri configured in the product is exactly the one in the certificate, and that the endpoint URL uses a host name or IP listed in the certificate.
4. After you revoke a certificate, copy the new CRL to every application again.

Products differ: some want DER, some PEM, some a PFX, and some cannot read password-protected PEM keys. Check the product's documentation for the expected files.

## Files the application writes

```text
<project>\
├── config_proyecto.json        project settings: folders and default subject values
├── registro_certificados.csv   certificate log (append-only)
└── certs\
    ├── ca\        ca_cert.pem, ca_key.pem, ca_crl.pem, ca_crl.crl
    ├── server\    <name>.pem|.cer|.crt, <name>_key.pem, <name>.pfx (optional)
    └── client\    <name>.pem|.cer|.crt, <name>_key.pem, <name>.pfx (optional)

%APPDATA%\OPCUACertManager\     (Linux: ~/.config/opcuacertmanager)
├── config.json                 global settings
└── proyectos_recientes.json    recent projects
```

## Troubleshooting

| Message or problem | Cause and solution |
|---|---|
| Server, Client, and Batch tabs are disabled | The project has no CA. Create it in the CA Certificate tab. |
| "A CA already exists ... immutable" | The CA folder already has a CA. Create a new project for a different CA. |
| "Country must be a two-letter code" | Use a two-letter code such as `AR`. |
| "exactly one URI: SAN entry" | Enter the ApplicationUri once. Do not add another `URI:` in the host names box or the CSV. |
| "is not a valid ApplicationUri" | Use a URI with a scheme, for example `urn:host:company:product`. |
| "is not a valid IP address" | Fix the `IP:` entry. |
| "The certificate would outlive the CA" | Reduce the validity so the certificate expires before the CA. |
| "protected by a password" / "wrong password" | Enter the CA or key password. It cannot be recovered; without it, create a new project. |
| CSV import: "The CSV header is missing column(s)" | Copy the header line from the example file. The separator must be `;`. |
| A batch row fails with "Output file already exists" | Remove or rename the existing files, or change `cert_name`. |
| A client rejects the server certificate | Trust `ca_cert.pem` on the client, install the CRL, check both clocks, and make sure the endpoint host is in the certificate. |
| The product reports an ApplicationUri mismatch | Make the ApplicationUri field match the product's configuration exactly. |
| "revocation status unknown" | Install `ca_crl.pem` or `ca_crl.crl`. For projects from 0.2.x, click **Create CRL** first. |

## Security recommendations

- Protect the CA key with a password and keep the password in a password manager.
- Treat every `_key.pem` and `.pfx` file as a secret. Keep projects in a folder only you can read, and back up `ca_key.pem` offline.
- Use the shortest validity your maintenance allows, for example one or two years for applications.
- Never commit project folders to Git or send private keys by email.
- If a private key is exposed, revoke its certificate, distribute the new CRL, and issue a new certificate. If `ca_key.pem` is exposed, create a new project and replace every certificate.

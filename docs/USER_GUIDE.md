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
9. [Menus and settings](#menus-and-settings)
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

From the repository folder, run `python -m opcuacertmanager`. The start screen offers:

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

The manual is shown in the language selected in **Options → Settings**: English, or Spanish (`docs/es/`). Other languages show the English manual.

The **CSV Format Help** button in the Batch Certificates tab opens the batch file reference directly.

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

With a CA, the tab shows its subject, validity dates, key size, whether its key is password-protected, the revocation list with the number of revoked certificates, and the CA folder.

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
| Export format, file extension | Yes | PEM or DER, and `.pem`, `.cer`, `.crt`, or `.der`. The extension does not change the encoding; check what your product expects. |
| Protect the private key with a password | No | You choose the password after clicking Create. Some products cannot read encrypted keys; use a `.pfx` for them. |
| Also create a .pfx file | No | Writes `<name>.pfx` with the certificate, key, and CA certificate. It uses the key password if you set one; otherwise you choose a PFX password. |

Click **Create Server Certificate** or **Create Client Certificate**. If the CA key is password-protected you are asked for the CA password the first time.

The filename comes from the Common Name: spaces become underscores and characters other than letters, digits, `.`, `_`, and `-` are removed. For CN `kepware-server.local` the files are `kepware-server.local.pem` and `kepware-server.local_key.pem`. If they already exist, the application asks before replacing them.

After writing, the application reads the files back and checks the signature, the key pair, and the validity dates; problems appear in a warning. **Open Folder** opens the output folder.

## Issuing certificates in batch

Batch mode creates many server and client certificates in one run from a CSV file, all signed by the project CA. Use it to commission a plant or a fleet of devices, or to keep the definition of every certificate in one file that you can review and keep under version control.

### Before you start

- The project must have a CA. If the CA key is password-protected, have the password ready.
- Prepare the CSV file. Start from the sample [`batch_certificates_example.csv`](batch_certificates_example.csv), which creates two servers and two clients. Every column is explained in the [Batch CSV reference](BATCH_CSV.md); **CSV Format Help** in the tab opens it.
- Check the export format in **Options → Settings**. A batch writes every certificate in that format (PEM `.pem` or DER `.cer`).
- Get the ApplicationUri of every application from its configuration. A wrong ApplicationUri is the most common reason why a product rejects a certificate.

### Step by step

1. Open the **Batch Certificates** tab.
2. Choose the **Default Type** (`server` or `client`). It applies to rows whose `Type` column is empty, and to every row of a file without a `Type` column.
3. Check the **Output Folder** (**Browse...** changes it). Rows of the default type are written there. Rows of the other type are written to the project folder of that type (`certs\server` or `certs\client`), so one file can mix servers and clients.
4. Click **Browse CSV...** and select the file, or type its path.
5. Click **Import CSV**. Every row is validated before anything is created:
   - valid rows appear in the **Certificate List Preview** with their name, type, CN, validity in days, key size, and status `Valid`;
   - invalid rows are listed in an **Invalid CSV Rows** warning with their line number (the header is line 1) and every problem found, and they are left out of the run;
   - if the header is wrong, the whole file is rejected and nothing is listed.
6. Fix the file and import it again until the preview shows every row you expect. Importing again replaces the preview.
7. Click **Start Batch Generation**. If the CA key is password-protected, enter its password (it is remembered until you close the window). The progress bar and the status line show each certificate as it is created. The window stays usable while the batch runs.
8. When it finishes, the status line shows `Completed: N success(es), M failure(s)` and a **Batch Completed** message lists every failed row with its reason. Failed rows are also written to the Activity Log.
9. Check the result in the **Certificate Log** tab: every created certificate has a `created` row with its file path.

### What each row creates

For a row with `cert_name` `Ewon_Client`:

| File | Content |
|---|---|
| `Ewon_Client.pem` (or `.cer`) | The certificate, in the export format of Settings. |
| `Ewon_Client_key.pem` | The private key, PEM, **not** password-protected. |

The certificate has the same profile as one issued from the Server or Client tab: the subject from the row, the SAN with the ApplicationUri, host names, and IP addresses, and the server or client key usages.

### Differences from issuing one certificate

| Feature | Server and Client tabs | Batch |
|---|---|---|
| Existing files | Asks before replacing them | Never replaced: the row fails with "Output file already exists" |
| Private key password | Optional | Not available: keys are written without a password |
| PFX file | Optional | Not available |
| Export format and extension | Chosen in the form | From Settings (PEM `.pem` or DER `.cer`) |
| File name | From the Common Name | From `cert_name` |

To protect batch keys, or to get a PFX for one of them, issue that certificate again from the Server or Client tab with the same values; the tab asks before replacing the files.

### Running a batch again

A batch never overwrites files, so you can run the same file again safely:

- rows whose files exist fail with "Output file already exists", and the files are not touched;
- rows whose files are missing are created.

To add devices later, add rows to the file and run it again (the existing rows are reported as failed and can be ignored), or keep a separate file with only the new rows. To replace a certificate, delete or move its two files first, or issue it from the Server or Client tab.

### Common problems

| Problem | Solution |
|---|---|
| "The CSV header is missing column(s)" | Copy the header line from the sample file and check that the separator is `;`. See [File rules](BATCH_CSV.md#file-rules). |
| A row is missing from the preview | It is invalid: read the **Invalid CSV Rows** message. The line number counts the header as line 1. |
| "SAN must contain exactly one URI: entry" | Add the ApplicationUri with the `URI:` prefix, or remove the second one. See [The SAN field](BATCH_CSV.md#the-san-field). |
| "The certificate would outlive the CA" | Lower `Validity days` so the certificate ends before the CA. |
| Excel changed the file | See [Editing the file in Excel](BATCH_CSV.md#editing-the-file-in-excel). |

## Certificate log and revocation

The application keeps two logs:

| Log | Where | Content | Kept |
|---|---|---|---|
| Activity Log | Panel at the bottom of the main window | Messages of this session: project loaded, certificates created, warnings, and errors (including failed batch rows). | Until you close the window or click **Clear Log**. |
| Certificate Log | **Certificate Log** tab, file `certificate_log.csv` in the project folder | One row for every certificate created or revoked in the project. | Permanently. It is the project's history. |

### The Certificate Log tab

The list shows the history oldest first. **Help → View Logs** also opens this tab.

| Column | Content |
|---|---|
| Timestamp | Date and time of the event, in UTC. |
| Certificate Name | The file name without extension: the CN for single certificates, `cert_name` for batch rows, `ca_cert` for the CA. |
| Type | `ca`, `server`, or `client`. |
| Status | `created` or `revoked` (older projects may also contain `deleted`). |
| Expiration Date | The certificate's last valid day. |
| Subject | The certificate subject, for example `CN=ewon-flexy, O=MyCompany, C=AR`. |
| File | The full path of the certificate file. |

The log is append-only: an event adds a row and never changes earlier ones. If you issue a certificate with the same name again, a second `created` row is added; the newest row describes the files on disk. After a revocation, the certificate has a `created` row and a later `revoked` row. Failed operations and failed batch rows are not written to this log; they appear in the Activity Log.

| Button | Action |
|---|---|
| Refresh | Reload the list from the file (for example after a batch). |
| Export to CSV... | Save a copy of the whole log to a CSV file of your choice, for example for an audit or a maintenance report. |
| Revoke Selected... | Revoke the certificate in the selected row (see below). |
| Open Folder | Open the folder that holds the selected certificate. |

### Revoking a certificate

Revoke a certificate when its private key may be exposed (a device was lost, a key was sent by email), or when a device is retired and must no longer connect.

1. In the **Certificate Log** tab select the `created` row of the certificate.
2. Click **Revoke Selected...** and confirm. Revocation cannot be undone.
3. Enter the CA password if asked.
4. The application adds the certificate's serial number to the revocation list, increases the CRL number, signs the list again, writes `ca_crl.pem` and `ca_crl.crl` in the CA folder, and adds a `revoked` row to the log. The CA tab shows the new number of revoked certificates.
5. Copy the new `ca_crl.pem` or `ca_crl.crl` to the CRL folder of **every** application that trusts the CA. Until an application has the new list, it still accepts the revoked certificate.
6. Issue a new certificate for the device if it stays in service.

The CA itself cannot be revoked; to replace a CA, create a new project and issue new certificates. Revoking needs the certificate file: if it was moved or deleted, the application reports "File Not Found".

### The log file

`certificate_log.csv` in the project folder is a comma-separated file with the columns `timestamp, certificate_name, certificate_type, file_path, expires_at, subject, issuer, status`. Projects made with version 0.3.x or earlier had Spanish file and column names (`config_proyecto.json`, `registro_certificados.csv`); they are renamed automatically the first time the project is opened, and no row is changed. Open it or the exported copy in Excel or any spreadsheet. Do not edit it by hand while the application is open; to keep a record of a change, add it with the application.

## Menus and settings

| Menu | Item | Shortcut | Action |
|---|---|---|---|
| Files | New Project | Ctrl+N | Return to the start screen. |
| Files | Open Project... | Ctrl+O | Open another project folder. |
| Files | Recent Projects | | Open one of the last 10 projects. |
| Files | Exit | Alt+F4 | Close the application. |
| Options | Settings... | | Theme, language, and default export format. |
| Help | User Manual | F1 | Open this manual in the help window, at the topic of the current tab. |
| Help | View Logs | | Switch to the Certificate Log tab. |
| Help | About... | | Version and license. |

**Settings** are saved in `config.json` in your user data folder (`%APPDATA%\OPCUACertManager` on Windows).

| Setting | Choices | Notes |
|---|---|---|
| Theme | Same as Windows, Light, Dark | Default: Same as Windows. Applies immediately when you save. |
| Language | English, Spanish | On first start it follows the operating system. Applies after restarting. |
| Default export format | PEM (`.pem`), DER (`.cer`) | Used by batch generation and as the default in the certificate forms. |

## Installing certificates in OPC UA products

The steps are the same for every product; only the menu names and the file formats change. Menu paths below are from the products' documentation and can differ between versions: when in doubt, follow the product's manual.

### General procedure

For every OPC UA application (server or client):

1. **Find its ApplicationUri** in the product's OPC UA settings, and the host names and IP addresses used in endpoint URLs (`opc.tcp://<host>:<port>`).
2. **Issue its certificate** in the Server or Client tab (or in a batch) with that ApplicationUri, and choose the format the product expects (see the table below).
3. **Install the application instance certificate**: the certificate plus its private key (`<name>.pem` + `<name>_key.pem`, or `<name>.pfx`), usually in the product's "own" certificate store. The product may need a restart to use it.
4. **Trust the CA**: add `ca_cert.pem` (or a DER copy) to the product's trusted certificates or trusted issuers, so it accepts every certificate signed by your CA.
5. **Install the CRL**: add `ca_crl.pem` or `ca_crl.crl` to the product's CRL folder. Many OPC UA stacks reject CA-signed certificates when the issuer's CRL is missing ("revocation status unknown").
6. **Connect** with security mode Sign or SignAndEncrypt and policy Basic256Sha256 (or newer). If the peer still rejects the connection, look at its "rejected" certificates list: the certificate there shows what it received.
7. After every revocation, copy the new CRL to every application again.

Typical product stores (PKI folders):

| Store | Holds | Typical folder names |
|---|---|---|
| Own | The application's certificate and private key | `own/certs`, `own/private` |
| Trusted | Peers and CAs that are trusted, and their CRLs | `trusted/certs`, `trusted/crl` |
| Issuers | CA certificates used only to build chains, and their CRLs | `issuers/certs`, `issuers/crl` |
| Rejected | Certificates that were refused; move one to Trusted to accept it | `rejected` |

File formats: OPC UA stacks usually store certificates as DER (`.der`) and keys as PEM. Choose DER with extension `.der` for those, PEM for products that ask for PEM, and a `.pfx` for Windows products that import PKCS#12. The extension does not change the content, so name the file the way the product expects. To get the CA in DER, open `ca_cert.pem` in Windows (double-click → **Details** → **Copy to File...** → DER) or use `openssl x509 -in ca_cert.pem -outform DER -out ca_cert.der`.

### Ewon Flexy (HMS)

The Ewon Flexy has an OPC UA server (firmware 11.2 or later) and an OPC UA client in its IO server (Tags → IO Servers → OPCUA). Certificate handling needs firmware 13.1s0 or later. Each side has its own PKI in the `/usr` folder of the device, with the subfolders `own`, `trusted`, `rejected`, and `auth`; the client side uses `/usr/pki_cli`. Files can be managed from the web interface (the "+" button in the certificate list, right-click to trust), over FTP, or from an SD card or USB key. The Flexy supports the policies None, Basic256, and Basic256Sha256; use Basic256Sha256 with Sign and encrypt, and 2048-bit keys.

The Flexy checks the ApplicationUri, and its values are fixed:

| Flexy role | Certificate type | ApplicationUri to enter |
|---|---|---|
| OPC UA server (SCADA or HMI reads the Flexy) | Server | `urn:localhost:ewon:ewontags` |
| OPC UA client (IO server topic reads a PLC or server) | Client | `urn:HMS:IOServer:Client:C0` |

A wrong value makes the connection fail with `BadCertificateUriInvalid` in the Flexy's event log. Add the Flexy's IP address (`IP:`) to the certificate when clients connect to it by address.

Steps for the Flexy as an OPC UA server:

1. Issue a **server** certificate with ApplicationUri `urn:localhost:ewon:ewontags`, the Flexy's IP address and host name, and a 2048-bit key; choose DER `.der` and do not protect the key with a password.
2. Upload the certificate and key to the server's `own` store (web interface or FTP), replacing the self-signed ones, and restart the Flexy.
3. Upload `ca_cert` and the CRL to the `trusted` store, so the Flexy accepts clients whose certificates you issued.
4. On each client, trust your CA (step 4 of the general procedure) and connect with Basic256Sha256 – Sign & Encrypt.

Steps for the Flexy as an OPC UA client: issue a **client** certificate with ApplicationUri `urn:HMS:IOServer:Client:C0`, upload it and its key to `own` in `/usr/pki_cli`, trust `ca_cert` there, and trust your CA in the server the Flexy connects to.

HMS sources: application notes AUG-0064 (OPC UA server) and AUG-0074 (OPC UA client), and the knowledge base article "What happens when an OPCUA Certificate expires?".

### Kepware KEPServerEX

KEPServerEX manages its OPC UA certificates in the **OPC UA Configuration Manager** (right-click the Administration icon in the Windows notification area). In the **Instance Certificates** tab you can import a server instance certificate; in the **Trusted Clients** tab you add the certificates (or your CA) that may connect; the **Trusted Servers** tab is for the OPC UA client driver. Copy the ApplicationUri from the server endpoint information shown there, and choose the format the import dialog asks for (DER certificate and PEM key, or a `.pfx`). Restart the runtime after changing the instance certificate.

### Ignition (Inductive Automation)

In the Gateway web page open **Config → OPC UA → Security**. The **Server** tab manages the certificates that the Ignition OPC UA server trusts, and the **Client** tab the servers trusted by Ignition's OPC UA client connections; untrusted certificates appear under **Quarantined Certificates**, where you can trust them. Upload `ca_cert` there to trust every certificate issued by your CA. Changing Ignition's own server certificate requires restarting the OPC UA module; check the documentation of your Ignition version for importing a CA-signed server certificate.

### UaExpert (Unified Automation)

UaExpert is a client. Open **Settings → Manage Certificates** to see its certificate and the folder of its PKI (**Open Certificate Location**). Issue a **client** certificate with the ApplicationUri UaExpert shows for its own certificate (it includes the PC name). Put the certificate (DER) in `own/certs` and the key (PEM, without password) in `own/private`, using the file names of the existing UaExpert certificate, then restart UaExpert. Put `ca_cert` (DER) in `trusted/certs` and the CRL in `trusted/crl` so UaExpert accepts servers that use your certificates.

## Files the application writes

```text
<project>\
├── project_config.json         project settings: folders and default subject values
├── certificate_log.csv         certificate log (append-only)
└── certs\
    ├── ca\        ca_cert.pem, ca_key.pem, ca_crl.pem, ca_crl.crl
    ├── server\    <name>.pem|.cer|.crt|.der, <name>_key.pem, <name>.pfx (optional)
    └── client\    <name>.pem|.cer|.crt|.der, <name>_key.pem, <name>.pfx (optional)

%APPDATA%\OPCUACertManager\     (Linux: ~/.config/opcuacertmanager)
├── config.json                 settings
└── recent_projects.json        recent projects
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
| A batch row fails with "Output file already exists" | The files were created by an earlier run and were not touched. Ignore the row, or move the files away first to create them again. See [Running a batch again](#running-a-batch-again). |
| `BadCertificateUriInvalid` (Ewon Flexy and others) | The ApplicationUri in the certificate is not the one the product expects. See [Ewon Flexy](#ewon-flexy-hms). |
| A client rejects the server certificate | Trust `ca_cert.pem` on the client, install the CRL, check both clocks, and make sure the endpoint host is in the certificate. |
| The product reports an ApplicationUri mismatch | Make the ApplicationUri field match the product's configuration exactly. |
| "revocation status unknown" | Install `ca_crl.pem` or `ca_crl.crl`. For projects from 0.2.x, click **Create CRL** first. |

## Security recommendations

- Protect the CA key with a password and keep the password in a password manager.
- Treat every `_key.pem` and `.pfx` file as a secret. Keep projects in a folder only you can read, and back up `ca_key.pem` offline.
- Use the shortest validity your maintenance allows, for example one or two years for applications.
- Never commit project folders to Git or send private keys by email.
- If a private key is exposed, revoke its certificate, distribute the new CRL, and issue a new certificate. If `ca_key.pem` is exposed, create a new project and replace every certificate.

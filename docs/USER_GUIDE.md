# User Guide

How to use OPC UA Certificate Manager to create a project Certificate Authority (CA) and issue, export, and revoke OPC UA server, client, and user certificates. For installation, see the [README](../README.md). For batch files, see the [Batch CSV reference](BATCH_CSV.md).

## Contents

1. [Concepts](#concepts)
2. [Starting the application](#starting-the-application)
3. [Getting help](#getting-help)
4. [Creating a project and its CA](#creating-a-project-and-its-ca)
5. [The main window](#the-main-window)
6. [Issuing a server or client certificate](#issuing-a-server-or-client-certificate)
7. [Issuing a user certificate](#issuing-a-user-certificate)
8. [Signing a device request (CSR)](#signing-a-device-request-csr)
9. [Issuing certificates in batch](#issuing-certificates-in-batch)
10. [Certificates, expiry, and renewal](#certificates-expiry-and-renewal)
11. [Certificate log and revocation](#certificate-log-and-revocation)
12. [Menus, preferences, and shortcuts](#menus-and-settings)
13. [Installing certificates in OPC UA products](#installing-certificates-in-opc-ua-products)
14. [Files the application writes](#files-the-application-writes)
15. [Troubleshooting](#troubleshooting)
16. [Security recommendations](#security-recommendations)

## Concepts

| Term | Meaning |
|---|---|
| Project | A folder that holds one CA, the certificates it issued, the project settings, and the certificate log. |
| CA (Certificate Authority) | The project's self-signed root certificate. It signs every certificate in the project. It is created once and can never be replaced. A project can also have two levels: a root CA that only signs an intermediate CA, which then signs every certificate. |
| Server certificate | Identifies an OPC UA server. It can also be used when that server connects to other servers (Extended Key Usage serverAuth and clientAuth). |
| Client certificate | Identifies an OPC UA client such as an HMI, SCADA, or UaExpert (Extended Key Usage clientAuth). |
| User certificate | Identifies a person or service account that logs in to an OPC UA server with a certificate instead of a user name and password. It has no ApplicationUri. |
| ApplicationUri | The unique URI of an OPC UA application, for example `urn:kepware-server.local:Kepware.KEPServerEX.V6`. It must be identical in the certificate and in the application's configuration. |
| SAN (Subject Alternative Name) | The identities in a certificate: exactly one ApplicationUri (`URI:`), plus host names (`DNS:`) and IP addresses (`IP:`). |
| CRL (Certificate Revocation List) | A file signed by the CA that lists revoked certificates. Applications that trust the CA read it to reject revoked certificates. |
| PEM / DER | Two encodings of the same certificate. PEM is text that starts with `-----BEGIN CERTIFICATE-----`; DER is binary. |
| PFX / PKCS#12 | One password-protected file with a certificate, its private key, and the CA certificate. Common on Windows. |

## Starting the application

![The start screen with a recent project](images/manual/en/start.png)

Run `OPCUACertManager-<version>-windows-x64.exe` from the GitHub release (no installation needed), or, from the repository folder, `python -m opcuacertmanager`. To open a project directly, give its folder as the first argument, for example in a Windows shortcut: `OPCUACertManager.exe C:\Projects\PlantA`. Otherwise the start screen offers:

- **Create New Project**: asks for a name and a parent folder, creates the project, then asks you to create the CA.
- **Open Existing Project**: opens a folder that contains a project.
- **User Manual (F1)**: opens this manual inside the application.
- **Recent projects**: the last 10 projects you opened, with an **Open** button each. Projects that no longer exist are removed from the list. **Refresh** reloads the list.

## Getting help

![The help window, open at the batch section](images/manual/en/help.png)

This manual is built into the application. Open it with **F1**, with **Help → Help for This Screen** or **Help → User Manual** at the top right of the main window, or with **User Manual (F1)** on the start screen.

- In the main window, F1 opens the topic of the screen you are on.
- In a form, F1 opens the part of the manual about the field that has the keyboard focus. For example, F1 in **ApplicationUri** opens [Identity](#identity).
- The **CSV Format Help** button of the Batch screen opens the batch file reference.

| Part of the help window | Use |
|---|---|
| Contents (left) | The topics of the User Guide and the [Batch CSV reference](BATCH_CSV.md). Click a topic or one of its subtopics to open it. |
| Search | Type one or more words, for example `pfx password`. The contents list shows only the topics that contain every word, best match first, and the words are highlighted. **Clear** (or deleting the text) shows all topics again. Ctrl+F jumps to the search box. |
| Links | Underlined text opens another topic. Links to websites open in your browser. |
| Back and Forward | Return to topics you opened before (also Alt+Left and Alt+Right). |
| Esc | Closes the help window. |

The manual is shown in the language selected in **Preferences**: English, or Spanish (`docs/es/`). Other languages show the English manual.

## Creating a project and its CA

1. Click **Create New Project**, enter the **Project name** (no `\ / : * ? " < > |`), and type or choose (**Browse...**) the **Parent folder**. The project folder is `<parent folder>\<project name>`. **Create Project** stays disabled until both fields are valid.
2. The CA dialog opens. To use a CA you already have instead, see [Importing an existing CA](#importing-an-existing-ca). The dialog has two sections; click a section title (− open, + folded), or reach it with Tab and press Space or Enter, to fold or unfold it. A folded section shows a one-line summary of its values.

| Section | Field | Required | Notes |
|---|---|---|---|
| Identity | Common Name (CN) | Yes | A descriptive name, for example `Plant 1 OPC UA CA`. At most 64 characters. |
| Identity | Organization, Country, State / Province, Locality | No | Prefilled from the project defaults. Country is a two-letter code such as `AR` or `ES`. Empty fields are left out of the certificate. |
| Key and validity | Validity (days) | Yes | Default 3650 (10 years). Every certificate must expire before the CA. |
| Key and validity | Key | Yes | RSA 2048, 3072, or 4096 bits, or an ECC curve (nistP256, nistP384, brainpoolP256r1, brainpoolP384r1). Every certificate of the project should use the same key type as the CA; see [Choosing a key type](#choosing-a-key-type). |
| Key and validity | Protect the CA private key with a password | Recommended (on by default) | After **Create CA** you choose a password of at least 8 characters. The application asks for it once per session, the first time it signs. It cannot be recovered. Unticking it asks for confirmation: anyone who copies an unencrypted `ca_key.pem` can issue certificates that every device trusts. |
| Key and validity | Two levels | No (off by default) | A root CA signs an intermediate CA, which issues the certificates. See [Two-level CA](#two-level-ca). |

3. Click **Create CA** (or press Enter). A 4096-bit RSA key can take a few seconds; a moving bar shows the work and the window keeps responding. The CA certificate, its key, and an empty revocation list are written to `certs\ca`, and the main window opens.

Fields are checked as you type: a wrong value gets a ✗ mark and a red message under the field, and the create button stays disabled until every field is valid.

If you cancel the CA dialog the project is still created, without a CA. When you open it later, the main window shows the CA screen with the same form, and Servers, Clients, Users, Sign Requests, and Batch stay disabled until the CA exists.

<a id="two-level-ca"></a>
### Two-level CA (root and intermediate)

By default the project CA is a single self-signed CA that signs every certificate. Tick **Two levels: a root CA signs an intermediate CA, which issues the certificates** to create a hierarchy instead:

| CA | Files | Signs | Validity |
|---|---|---|---|
| Root CA | `certs\ca\root\root_ca_cert.pem`, `root_ca_crl.pem`, `root_ca_crl.crl`; the key `<name>_root_ca_key.pem` goes to a folder **outside** the project | Only the intermediate CA and its own CRL | Twice the validity you enter |
| Intermediate CA | `certs\ca\ca_cert.pem`, `ca_key.pem`, `ca_crl.pem`, `ca_crl.crl`, and `ca_chain.pem` (intermediate + root) | Every certificate of the project | The validity you enter |

Both CAs use the same subject and key type; the root's Common Name ends in " Root". Everything else in the application works as with a single CA: the intermediate CA is "the CA" of the Servers, Clients, Users, Sign Requests, Batch, and Certificate Log screens, and `.pfx` files include both CA certificates.

Why use two levels: if the intermediate key is ever lost or exposed, the root can still sign a replacement, and the plant's products keep trusting the root. That only works if the root key is not stolen together with the intermediate key, so the application never keeps it in the project:

1. After **Create CA**, choose a folder **outside** the project for the root key, ideally a USB stick that you then keep in a safe. A folder inside the project is refused, and an existing key file is never overwritten.
2. Choose the root key's password. It is mandatory.
3. Choose the issuing (intermediate) CA key's password. It must be **different** from the root's, so one leaked password does not expose both; unticking **Protect the CA private key** asks for confirmation as for a single CA.

The root key is written as `<Common Name>_root_ca_key.pem`, encrypted with its password, and readable only by you where the folder supports permissions. A FAT32 USB stick does not: the application warns that the key is protected by its password only. The CA screen shows where the root key is, and the status bar shows its path once.

The root key is only needed to re-sign the root CRL: on the CA screen, **Re-sign Root CRL...** asks for the root key file and its password. **Re-sign CRL** re-signs the intermediate CA's CRL only.

Projects made with version 1.0.0 kept the root key in `certs\ca\root\root_ca_key.pem`, with the CA's password. The CA screen then warns and shows **Move Root Key Out...**: it asks for a folder outside the project and a new root password (different from the CA's), writes the key there, reads it back, and only then deletes it from the project.

To install a two-level chain in an OPC UA product: trust `root_ca_cert.pem`, add `ca_cert.pem` to the trusted issuers (or the issuer list), and install both CRLs. Products that only accept one CA file can usually import `ca_chain.pem`.

The choice is made when the project is created and cannot be changed, like the rest of the CA. Projects created before version 0.6.0 have a single CA.

### Importing an existing CA

Instead of creating a CA, the CA dialog can take one you already have: choose **Import an existing CA** at the top of the dialog. Use it when the plant or the customer already has a CA that the products trust, for example a corporate PKI. Importing is only possible while the project has no CA, so an existing project CA is never replaced.

**CA files** section:

| Field | Required | Notes |
|---|---|---|
| CA certificate or PFX file | Yes | PEM or DER (`.pem`, `.crt`, `.cer`, `.der`), or a PFX/P12 file with the certificate, its key, and usually the chain. |
| CA private key | Yes, unless a PFX file is chosen | PEM or DER; PKCS#8 or the older PKCS#1 (`RSA PRIVATE KEY`, `EC PRIVATE KEY`), plain or encrypted. |
| Password of the files | When the key or PFX is encrypted | Only used to read the files. |

**Root CA and CRLs** section (folded):

| Field | When | Notes |
|---|---|---|
| Root CA certificate | Intermediate CA (signed by another CA) | Not needed when the PFX file contains it. Only a CA signed directly by a self-signed root is accepted. The root key is never asked for. |
| Existing CRL of the CA | When the CA already published a CRL | Its revocations are kept, and the new CRL continues its number (devices refuse a CRL with a lower number). Without it, an empty CRL with number 1 is created. |
| Root CA's CRL | Intermediate CA, if you have it | Copied as is: the project cannot re-sign it. Without it, devices that check the whole chain may reject the certificates. |

**Key in the project** section: **Protect the CA private key with a password**, as for a created CA. The project password may be the same as the password of the files.

Click **Import CA**. The application reads the files and checks them before writing anything:

- **The import is refused** when the certificate is not a CA (Basic Constraints), its Key Usage does not allow signing certificates (keyCertSign), the key does not belong to the certificate, the CA (or its root) has expired or is not valid yet, the key is not one OPC UA uses (RSA 2048, 3072, or 4096 bits; nistP256, nistP384, brainpoolP256r1, brainpoolP384r1), the root did not sign the CA, or a CRL was not signed by its CA.
- **A warning is shown, and you decide**, when the CA expires within a year (certificates cannot outlive it), it is signed with SHA-1, its Key Usage lacks cRLSign, an intermediate CA allows more CA levels below it, or the root CRL is missing.

A summary shows the kind of CA (root or intermediate), its subject, key, validity, root, and the number of revocations kept, with any warnings. After **Yes** you choose the project password for the key, and the CA is written with exactly the files of a created CA (`ca_cert.pem`, `ca_key.pem`, `ca_crl.pem`, `ca_crl.crl`; for an intermediate CA also `root\root_ca_cert.pem`, `ca_chain.pem`, and the root CRL). The source files are only read. From then on the project works like any other. The project's default Country, State, Locality, Organization, and CA Common Name are taken from the CA, the certificate log records the CA with the status `imported`, and `project_config.json` notes `"ca_origin": "imported"` and the names of the source files.

Certificates that the CA issued before, outside the application, are not imported: they do not appear in the Certificates screen and cannot be revoked from it.

## The main window

| Part | Content |
|---|---|
| Header (top) | The project name, the CA name and its state (valid until a date, expires soon, expired, or not created yet), and the **Help** menu at the right. |
| Sidebar (left) | The screens: Overview, CA, Servers, Clients, Users, Sign Requests, Batch, Certificates, and Certificate Log. Servers, Clients, and Users show how many certificates of each kind are in use; Certificates shows how many expire within 60 days. At the bottom, **File** opens the project menu (new, open, recent, exit) and **Preferences** the theme and language settings. |
| Screen (centre) | The screen chosen in the sidebar. It scrolls when the window is small. |
| Status bar (bottom) | The result of the last action. After a certificate is created it offers **Open Folder** and **Copy Path**. A moving bar shows that work is running in the background. **Activity Log** shows or hides the log of this session. |

The **Activity log** lists what happened in this session: project loaded, certificates created, warnings, and errors. It opens by itself when an error occurs. **Clear Log** empties it; it does not change the certificate log of the project.

Ctrl+1 to Ctrl+9 open the screens in sidebar order; the Up and Down keys move through the sidebar when it has the keyboard focus.

### Overview

![The Overview screen of a project with a two-level CA](images/manual/en/overview.png)

The first screen of a project with a CA:

- the CA, its state, and the days until it expires (a warning colour from 180 days before);
- the number of server, client, and user certificates in use and the number revoked;
- shortcuts to **New Server Certificate**, **New Client Certificate**, **New User Certificate**, and **Batch from CSV**;
- the certificates that expire in the next 60 days or have expired, soonest first;
- the last eight events of the certificate log.

The counts come from the certificate log: a certificate is in use from its `created` row until a `revoked` row for the same file.

<a id="ca-certificate-tab"></a>
### CA screen

![The CA screen](images/manual/en/ca.png)

If the project has no CA yet, the screen shows the same form as the CA dialog (see [Creating a project and its CA](#creating-a-project-and-its-ca)) plus an **Output** section with the CA folder, and a **Create CA** button. Once the CA exists, the screen shows its details instead and the form cannot be used again.

With a CA, the screen shows its subject, validity dates, key type (for example `RSA 2048 bits` or `ECC nistP256`), whether its key is password-protected, the revocation list with the number of revoked certificates, and the CA folder.

- **Open CA Folder** opens the folder in the file manager.
- **Re-sign CRL** signs the revocation list again with the same entries. Projects created with version 0.2.x show **Create CRL** instead, which publishes their first list.

## Issuing a server or client certificate

![The Servers screen with the Ewon Flexy preset](images/manual/en/server.png)

The Servers and Clients screens have the same form, in four sections. Identity is open; Subject, Key and validity, and Output are folded and show a summary of their values, so most certificates only need the Identity section. A section with a wrong value opens by itself.

### Identity

| Field | Required | What to enter |
|---|---|---|
| Common Name (CN) | Yes | Usually the host name of the machine, for example `kepware-server.local`. It also becomes the file name. At most 64 characters. |
| ApplicationUri | Yes | Copy it from the product's OPC UA configuration. While you type the Common Name it is filled with `urn:<CN>:opcua` as a starting point; once you edit it, it is left alone. **Suggest from Common Name** writes the suggestion again. |
| Host names | Recommended | The DNS names clients use, separated by commas: `kepware-server.local, kepware`. On the Servers screen it follows the Common Name until you edit it. An IP address here is reported as an error. |
| IP addresses | Recommended | The IPv4 or IPv6 addresses clients use, separated by commas: `192.168.1.100`. |

Include every name and address that clients use in the endpoint URL (`opc.tcp://<here>:4840`). Old habits are accepted: `DNS:` and `IP:` prefixes are removed.

<a id="product-presets"></a>
### Product presets

The **Product** list at the top of the Identity section fills the form with what a product expects. **Generic (no preset)** changes nothing.

| Product | Type | ApplicationUri | Key and format |
|---|---|---|---|
| Ewon Flexy, OPC UA server | Server | `urn:localhost:ewon:ewontags` (fixed) | RSA 2048, DER `.der`, key without password |
| Ewon Flexy, OPC UA client (IO server) | Client | `urn:HMS:IOServer:Client:C0` (fixed) | RSA 2048, DER `.der`, key without password |
| Kepware KEPServerEX, OPC UA server | Server | Follows the Common Name; copy the real one from the product | RSA 2048, DER `.der` |
| Ignition, OPC UA server | Server | Follows the Common Name; copy the real one from the product | RSA 2048, PEM `.pem`, with `.pfx` |
| UaExpert, OPC UA client | Client | Follows the Common Name; copy the one UaExpert shows | RSA 2048, DER `.der`, key without password |

A preset only fills fields; change any of them afterwards if your installation needs it. With an ECC CA the key stays on the CA's curve. Nothing is stored with the certificate: the product is chosen again when you make its [deployment package](#deployment-packages).

### Subject

Country (two letters), State / Province, Locality, and Organization, prefilled from the project defaults. **Save as Project Defaults** stores the values in the project, so every new certificate starts with them.

### Key and validity

| Field | Notes |
|---|---|
| Validity (days) | Must end before the CA expires. One or two years is common. At most 36500. |
| Key | RSA 2048 (most compatible), 3072, or 4096, or an ECC curve. Use the CA's key type; see [Choosing a key type](#choosing-a-key-type). |
| Protect the private key with a password | You choose the password after clicking Create. Some products cannot read encrypted keys; use a `.pfx` for them. |

<a id="choosing-a-key-type"></a>
### Choosing a key type

The **Key** list sets the key of the CA or the certificate. It decides which OPC UA security policies the certificate works with.

| Key | Security policies | Signature | When to use it |
|---|---|---|---|
| RSA 2048 | Basic256Sha256, Aes128_Sha256_RsaOaep, Aes256_Sha256_RsaPss | SHA-256 | The default. Every OPC UA product supports it. |
| RSA 3072, RSA 4096 | The same RSA policies | SHA-256 | When a site policy asks for longer keys. Slower to create, and some older devices do not accept them. |
| ECC nistP256 | ECC_nistP256 | ECDSA SHA-256 | Products that support the OPC UA ECC policies (OPC UA 1.05 or later). |
| ECC nistP384 | ECC_nistP384 | ECDSA SHA-384 | As nistP256, with a longer key. |
| ECC brainpoolP256r1 | ECC_brainpoolP256r1 | ECDSA SHA-256 | Products and sites that require Brainpool curves. |
| ECC brainpoolP384r1 | ECC_brainpoolP384r1 | ECDSA SHA-384 | As brainpoolP256r1, with a longer key. |

Rules:

- **Use the same key type for the CA and its certificates.** An OPC UA policy checks every signature in the chain with its own algorithm, so most products reject an ECC certificate signed by an RSA CA, or an RSA certificate signed by an ECC CA. RSA sizes can be mixed. The CA key is chosen when the project is created and cannot be changed, so a project with RSA and ECC devices needs two projects: one with an RSA CA and one with an ECC CA. When the CA uses an ECC curve, the Servers, Clients, and Users screens start with that curve. A certificate whose key does not match the CA is still written, with a warning.
- An ECC certificate has KeyUsage digitalSignature only, as OPC UA requires for ECC keys; an RSA certificate also has nonRepudiation, keyEncipherment, and dataEncipherment.
- An application that offers both RSA and ECC policies needs one certificate of each kind, each with the same ApplicationUri.
- Not every product supports ECC yet. Check the product's list of security policies before choosing an ECC key; the Ewon Flexy, for example, only supports RSA.

### Output

| Field | Notes |
|---|---|
| Folder | Where the files are written. **Browse...** changes it; the choice is saved in the project. |
| Export format, File extension | PEM or DER, and `.pem`, `.cer`, `.crt`, or `.der`. The extension does not change the encoding; check what your product expects. The default format comes from **Preferences**. |
| Also create a .pfx file | Writes `<name>.pfx` with the certificate, key, and CA certificate. It uses the key password if you set one; otherwise you choose a PFX password. |

### Creating the certificate

Click **Create Server Certificate** or **Create Client Certificate**, or press Enter in any field. The button stays disabled, with a "Fix N field(s)" note, while a field is wrong. If the CA key is password-protected you are asked for the CA password the first time.

The key is generated in the background: the status bar shows a moving bar and the window keeps responding. When it finishes, the status bar shows the files created with **Open Folder** and **Copy Path**; Ctrl+Shift+O also opens the folder.

The file name comes from the Common Name: spaces become underscores and characters other than letters, digits, `.`, `_`, and `-` are removed. For CN `kepware-server.local` the files are `kepware-server.local.pem` and `kepware-server.local_key.pem`. If they already exist, the application asks before replacing them.

After writing, the application reads the files back and checks the signature, the key pair, and the validity dates; problems appear in a warning.

## Issuing a user certificate

![The Users screen](images/manual/en/user.png)

A user certificate identifies a person or a service account, not an application. An OPC UA client sends it to log in to a server (an `X509IdentityToken`), instead of a user name and password. The client's own application certificate still secures the connection; the user certificate only says who is logged in. The server maps the certificate to a user and its roles, usually by its thumbprint or its subject.

The **Users** screen has the same form as the Servers and Clients screens, with one difference in the Identity section: it only asks for the **User name (CN)**, the name the server shows, such as `operator1` or `maintenance-service`. A user certificate has no ApplicationUri, host names, or IP addresses. The Subject, Key and validity, and Output sections are the same; the Organization should be filled in.

Click **Create User Certificate**. The files are written to `certs\user` by default, with the same names and checks as other certificates. The certificate follows the OPC UA user certificate profile (OPC 10000-6, Table 51): the user name as Common Name, an Authority Key Identifier, and BasicConstraints `CA:FALSE`. It has the same KeyUsage as an application certificate and the Extended Key Usage clientAuth, so that products accept it in any place that checks these fields.

To use it:

1. Give the person the certificate and its private key, as a password-protected `.pfx` or as `<name>.pem` + `<name>_key.pem`. Clients such as UaExpert ask for both when you choose certificate authentication for a connection.
2. On the server, trust the CA (or the user certificate itself) in the store for user certificates, which is often separate from the store for application certificates. Products built on the OPC Foundation .NET stack, for example, have the stores `TrustedUserCertificates` and `UserIssuerCertificates`; the product's manual has the exact place.
3. Map the user certificate to a user or role in the server's user management.

A revoked user certificate is listed in the CRL like any other certificate, so install the new CRL on the server after revoking one.

There is no separate type for a combined client and server certificate: a **server** certificate already carries both serverAuth and clientAuth, so the same certificate works when a server also connects to other servers as a client.

## Signing a device request (CSR)

![The Sign Requests screen with a PLC request loaded](images/manual/en/csr.png)

Some devices create their own key pair and only export a certificate signing request (CSR, PKCS#10): a `.csr`, `.req`, `.p10`, `.pem`, or `.der` file. The private key never leaves the device. The **Sign Requests** screen signs such a request with the project CA; you then import the certificate (and the CA certificate and CRL) into the device.

1. On the device, set its ApplicationUri, host names, and IP addresses, and export the request. Many products have a "Create CSR" or "Certificate request" button in their OPC UA security settings.
2. Click **Browse CSR...** and select the file, or type its path in **Request file (CSR)**. The screen shows what the request asks for: the subject, the key, the ApplicationUri, the host names, and the IP addresses. A request that was changed after the device signed it is rejected.
3. Choose the **Certificate type**: server, client, or user. It sets the Extended Key Usage, as on the other screens.
4. Check the **Validity (days)**, the output **Folder** (the project folder of the type), and the **Export format**; most devices import DER.
5. Click **Sign Request**. Only the certificate is written, named after the request's Common Name. It is listed in the certificate log like any other certificate and can be revoked the same way.

What the certificate contains:

| Comes from the request | Decided by the CA |
|---|---|
| The public key, the subject, and the SAN (ApplicationUri, host names, IP addresses) | The validity, the KeyUsage for the key type, the Extended Key Usage of the type, the key identifiers, and `CA:FALSE`. Other extensions in the request are ignored. |

A server or client request must have a Common Name and exactly one ApplicationUri; otherwise fix it on the device and export the request again. For a user certificate the request's SAN is left out, with a warning. The key must be RSA or one of the OPC UA ECC curves, and should match the CA's key type (see [Choosing a key type](#choosing-a-key-type)).

## Issuing certificates in batch

Batch mode creates many server, client, and user certificates in one run from a CSV file, all signed by the project CA. Use it to commission a plant or a fleet of devices, or to keep the definition of every certificate in one file that you can review and keep under version control.

### Before you start

- The project must have a CA. If the CA key is password-protected, have the password ready.
- Prepare the CSV file. **Save Sample CSV...** in the Batch screen writes the sample [`batch_certificates_example.csv`](batch_certificates_example.csv), which creates two servers and two clients, and selects it. Every column is explained in the [Batch CSV reference](BATCH_CSV.md); **CSV Format Help** opens it.
- Check the default export format in **Preferences**. A batch writes every certificate in that format (PEM `.pem` or DER `.cer`).
- Get the ApplicationUri of every application from its configuration. A wrong ApplicationUri is the most common reason why a product rejects a certificate.

### Step by step

![The Batch screen after Import CSV, with four rows ready](images/manual/en/batch.png)

1. Open the **Batch** screen.
2. Choose the **Default type** (server, client, or user). It applies to rows whose `Type` column is empty, and to every row of a file without a `Type` column.
3. Check the **Output folder** (**Browse...** changes it). Rows of the default type are written there. Rows of another type are written to the project folder of that type (`certs\server`, `certs\client`, or `certs\user`), so one file can mix servers, clients, and users.
4. Click **Browse CSV...** and select the file, or type its path in **CSV file**.
5. Click **Import CSV**. Every row is validated before anything is created:
   - valid rows appear in the list with their name, type, CN, validity in days, key, and the status `Ready`;
   - invalid rows are listed in an **Invalid CSV Rows** warning with their line number (the header is line 1) and every problem found, and they are left out of the run;
   - if the header is wrong, the whole file is rejected and nothing is listed.
6. Fix the file and import it again until the list shows every row you expect. Importing again replaces the list.
7. Click **Start Batch Generation**. If the CA key is password-protected, enter its password (it is remembered until you close the window). The progress bar counts the certificates, and the status of each row changes to `Created` (green) or `Failed: <reason>` (red) as it is processed. The window stays usable while the batch runs. **Stop** ends the run after the certificate being created; the remaining rows are marked `Skipped`.
8. When it finishes, the status line and the status bar show `Batch finished: N created, M failed, K skipped`, and a **Batch Finished** message lists every failed row with its reason. Failed rows are also written to the Activity log.
9. Check the result in the **Certificate Log** screen: every created certificate has a `created` row with its file path.

### What each row creates

For a row with `cert_name` `Ewon_Client`:

| File | Content |
|---|---|
| `Ewon_Client.pem` (or `.cer`) | The certificate, in the default export format of Preferences. |
| `Ewon_Client_key.pem` | The private key, PEM, **not** password-protected. |

The certificate has the same profile as one issued from the Servers or Clients screen: the subject from the row, the SAN with the ApplicationUri, host names, and IP addresses, and the server or client key usages. A user row has no SAN (leave the column empty) and its CN is the user name; the certificate is the same as one from the Users screen.

### Differences from issuing one certificate

| Feature | Servers, Clients, and Users screens | Batch |
|---|---|---|
| Existing files | Asks before replacing them | Never replaced: the row fails with "Output file already exists" |
| Private key password | Optional | Not available: keys are written without a password |
| PFX file | Optional | Not available |
| Export format and extension | Chosen in the form | From Preferences (PEM `.pem` or DER `.cer`) |
| File name | From the Common Name | From `cert_name` |

To protect batch keys, or to get a PFX for one of them, issue that certificate again from the Servers, Clients, or Users screen with the same values; the screen asks before replacing the files.

### Running a batch again

A batch never overwrites files, so you can run the same file again safely:

- rows whose files exist fail with "Output file already exists", and the files are not touched;
- rows whose files are missing are created.

To add devices later, add rows to the file and run it again (the existing rows are reported as failed and can be ignored), or keep a separate file with only the new rows. To replace a certificate, delete or move its two files first, or issue it from the Servers, Clients, or Users screen.

### Common problems

| Problem | Solution |
|---|---|
| "The CSV header is missing column(s)" | Copy the header line from the sample file (**Save Sample CSV...**) and check that the separator is `;`. See [File rules](BATCH_CSV.md#file-rules). |
| A row is missing from the list | It is invalid: read the **Invalid CSV Rows** message. The line number counts the header as line 1. |
| "SAN must contain exactly one URI: entry" | Add the ApplicationUri with the `URI:` prefix, or remove the second one. See [The SAN field](BATCH_CSV.md#the-san-field). |
| "The certificate would outlive the CA" | Lower `Validity days` so the certificate ends before the CA. |
| Excel changed the file | See [Editing the file in Excel](BATCH_CSV.md#editing-the-file-in-excel). |

<a id="certificates-expiry-and-renewal"></a>
## Certificates, expiry, and renewal

![The Certificates screen, with one certificate about to expire](images/manual/en/certificates.png)

The **Certificates** screen lists every server, client, and user certificate of the project once, with its current state, soonest expiry first. It is read from the certificate log: the newest row of each certificate file decides its state.

| State | Meaning |
|---|---|
| Valid, *n* days left | In use and more than 60 days from expiry. |
| Expires in *n* days (orange) | In use and expiring within 60 days. Renew it now. |
| Expired (red) | In use but past its last valid day. OPC UA peers reject it. |
| Revoked, Deleted | No longer in use. Shown only with **Show revoked and deleted**. |

Expiry warnings appear in three places: the status bar when a project is opened, the number next to **Certificates** in the sidebar, and the "Expiring in the next 60 days" list of the Overview. The CA gets its own warning in the header from 180 days before it expires.

| Button | Action |
|---|---|
| Renew... | Issue a new certificate that replaces the selected one (double-click a row does the same). |
| Deployment Package... | Save a ZIP file with the certificate, its key, the CA, the CRLs, and install steps for one product (see below). |
| Revoke Selected... | Revoke the selected certificate, as in the [Certificate Log screen](#revoking-a-certificate). |
| Open Folder | Open the folder that holds the selected certificate. |

<a id="deployment-packages"></a>
### Deployment packages

**Deployment Package...** saves a ZIP file with everything one application needs, in the folders its product uses:

- the certificate, in the product's format (converted if needed);
- its private key and `.pfx`, when they are in the project (a certificate signed from a device request has none);
- the CA certificate (and the root CA with a two-level CA) and the CRLs;
- `README.txt` with the install steps for that product, in the language of the interface.

Choose the product, click **Save**, and choose where to save the file. The ZIP file is not encrypted: if the key has no password, anyone with the file can use it. Copy it only to the target device and delete it once the files are installed.

<a id="renewing-a-certificate"></a>
### Renewing a certificate

1. Select the certificate and click **Renew...**.
2. Check the options and click **Renew**:
   - **Validity (days)**: the validity of the new certificate, by default the one the old certificate had. It must end before the CA.
   - **Generate a new key pair (recommended)**: a new private key of the same type and size replaces `<name>_key.pem`. Without it the old public key is signed again. A certificate signed from a device request (CSR) has no private key in the project, so it is always renewed with its own key; the device keeps using its key.
   - **Protect the new private key with a password**: ticked when the old key had a password.
   - **Create the .pfx file again**: ticked when the old certificate had a `.pfx` file. The application asks for its password.
   - **Revoke the old certificate**: adds the old certificate to the CRL at once. Leave it off to replace certificates without downtime: the old certificate stays valid until it expires, and you can revoke it later from the Certificate Log.
3. Enter the CA password and the new passwords if asked.

The new certificate keeps the subject, the ApplicationUri, the host names, the IP addresses, and the Extended Key Usage of the old one, and gets a new serial number and the current OPC UA profile. It is written with the same file names and format, so the application that used the old files finds the new ones in the same place. The old files are moved first to `archive\<name>_<date>` in the same folder. The certificate log gets a new `created` row (and a `revoked` row for the old certificate when it was revoked).

OPC UA applications usually trust each certificate itself, not only its CA. After a renewal, install the new certificate (and the new key, unless it was kept) on the application, and copy the new certificate into the trusted list of every peer that trusted the old one. See [Installing certificates in OPC UA products](#installing-certificates-in-opc-ua-products).

## Certificate log and revocation

The application keeps two logs:

| Log | Where | Content | Kept |
|---|---|---|---|
| Activity log | **Activity Log** button of the status bar | Messages of this session: project loaded, certificates created, warnings, and errors (including failed batch rows). | Until you close the window or click **Clear Log**. |
| Certificate log | **Certificate Log** screen, file `certificate_log.csv` in the project folder | One row for every certificate created or revoked in the project. | Permanently. It is the project's history. |

<a id="the-certificate-log-tab"></a>
### The Certificate Log screen

![The Certificate Log screen with a revoked certificate](images/manual/en/log.png)

The list shows the history oldest first, with the newest row in view; revoked rows are red. **Help → View Logs** also opens this screen.

| Column | Content |
|---|---|
| Timestamp (UTC) | Date and time of the event, in UTC. |
| Certificate Name | The file name without extension: the CN for single certificates, `cert_name` for batch rows, `ca_cert` for the CA. |
| Type | `ca`, `server`, or `client`. |
| Status | `created` or `revoked` (older projects may also contain `deleted`). |
| Expiration Date | The certificate's last valid day. |
| Subject | The certificate subject, for example `CN=ewon-flexy, O=MyCompany, C=AR`. |
| File | The full path of the certificate file. |

The log is append-only: an event adds a row and never changes earlier ones. If you issue a certificate with the same name again, a second `created` row is added; the newest row describes the files on disk. After a revocation, the certificate has a `created` row and a later `revoked` row. Failed operations and failed batch rows are not written to this log; they appear in the Activity log.

| Button | Action |
|---|---|
| Refresh | Reload the list from the file. |
| Export to CSV... | Save a copy of the whole log to a CSV file of your choice, for example for an audit or a maintenance report. |
| Revoke Selected... | Revoke the certificate in the selected row (see below). |
| Open Folder | Open the folder that holds the selected certificate. |

### Revoking a certificate

Revoke a certificate when its private key may be exposed (a device was lost, a key was sent by email), or when a device is retired and must no longer connect.

1. In the **Certificate Log** screen select the `created` row of the certificate.
2. Click **Revoke Selected...** and confirm. Revocation cannot be undone.
3. Enter the CA password if asked.
4. The application adds the certificate's serial number to the revocation list, increases the CRL number, signs the list again, writes `ca_crl.pem` and `ca_crl.crl` in the CA folder, and adds a `revoked` row to the log. The CA screen shows the new number of revoked certificates, and the status bar offers **Open Folder** for the new CRL.
5. Copy the new `ca_crl.pem` or `ca_crl.crl` to the CRL folder of **every** application that trusts the CA. Until an application has the new list, it still accepts the revoked certificate.
6. Issue a new certificate for the device if it stays in service.

The CA itself cannot be revoked; to replace a CA, create a new project and issue new certificates. Revoking needs the certificate file: if it was moved or deleted, the application reports "File Not Found".

### The log file

`certificate_log.csv` in the project folder is a comma-separated file with the columns `timestamp, certificate_name, certificate_type, file_path, expires_at, subject, issuer, status`. Projects made with version 0.3.x or earlier had Spanish file and column names (`config_proyecto.json`, `registro_certificados.csv`); they are renamed automatically the first time the project is opened, and no row is changed. Open it or the exported copy in Excel or any spreadsheet. Do not edit it by hand while the application is open; to keep a record of a change, add it with the application.

The log is history; the certificate files and the CRL are the truth. A certificate exists once its file is written, and it is revoked once its serial number is in `ca_crl.pem`. If the log cannot be written (most often because `certificate_log.csv` is open in Excel, which locks it on Windows), the certificate is still created, renewed, or revoked: the application says so and that the log will be repaired. Each time a project opens, the application compares every certificate file in the server, client, and user folders (archived files excluded) with the log and the CRL, and appends the missing rows: `revoked` for a certificate in the CRL, `created` for a file the log does not know or whose expiry changed (a renewal). Rows marked `deleted` are left alone. The activity log reports how many rows were added. The repair only goes from the files to the log, never the other way: the log can never un-revoke a certificate.

<a id="menus-and-settings"></a>
## Menus, preferences, and shortcuts

![The Preferences window](images/manual/en/preferences.png)

The **File** menu opens from the bottom of the sidebar, just above **Preferences**, and the **Help** menu from the button at the right of the header. The window has no classic menu bar, so the whole window follows the light or dark theme.

| Menu | Item | Shortcut | Action |
|---|---|---|---|
| File | New Project | Ctrl+N | Return to the start screen. |
| File | Open Project... | Ctrl+O | Open another project folder. |
| File | Recent Projects | | Open one of the last 10 projects. |
| File | Exit | Alt+F4 | Close the application. |
| Help | Help for This Screen | F1 | Open this manual at the topic of the current screen or field. |
| Help | User Manual | | Open this manual at the beginning. |
| Help | About... | | Version and license. |

**Preferences** (at the bottom of the sidebar) are saved in `config.json` in your user data folder (`%APPDATA%\OPCUACertManager` on Windows).

| Preference | Choices | Notes |
|---|---|---|
| Theme | Same as Windows, Light, Dark | Default: Same as Windows. Applies immediately when you save. |
| Language | English, Español | On first start it follows the operating system. Applies immediately: the window is rebuilt in the new language and stays on the same screen. |
| Default format | PEM (`.pem`), DER (`.cer`) | Used by batch generation and as the default in the certificate forms. |

Other shortcuts:

| Key | Where | Action |
|---|---|---|
| Ctrl+1 to Ctrl+9 | Main window | Open the screens in sidebar order. |
| Enter | A form field | Create the certificate (or the CA, or the project). |
| Ctrl+Shift+O | Main window | Open the folder of the last file shown in the status bar. |
| F1 | Anywhere | Open the manual at the current screen or field. |

## Installing certificates in OPC UA products

The steps are the same for every product; only the menu names and the file formats change. A [deployment package](#deployment-packages) puts the files of one application in the right folders, with these steps in a README. Menu paths below are from the products' documentation and can differ between versions: when in doubt, follow the product's manual.

### General procedure

For every OPC UA application (server or client):

1. **Find its ApplicationUri** in the product's OPC UA settings, and the host names and IP addresses used in endpoint URLs (`opc.tcp://<host>:<port>`).
2. **Issue its certificate** in the Servers or Clients screen (or in a batch) with that ApplicationUri, and choose the format the product expects (see the table below).
3. **Install the application instance certificate**: the certificate plus its private key (`<name>.pem` + `<name>_key.pem`, or `<name>.pfx`), usually in the product's "own" certificate store. The product may need a restart to use it.
4. **Trust the CA**: add `ca_cert.pem` (or a DER copy) to the product's trusted certificates or trusted issuers, so it accepts every certificate signed by your CA. With a [two-level CA](#two-level-ca), trust `root\root_ca_cert.pem` and add `ca_cert.pem` as an issuer.
5. **Install the CRL**: add `ca_crl.pem` or `ca_crl.crl` to the product's CRL folder (with a two-level CA, also `root\root_ca_crl.crl`). Many OPC UA stacks reject CA-signed certificates when the issuer's CRL is missing ("revocation status unknown").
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
    ├── ca\        ca_cert.pem, ca_key.pem, ca_crl.pem, ca_crl.crl (two levels: also ca_chain.pem)
    │   └── root\  two levels only: root_ca_cert.pem, root_ca_crl.pem, root_ca_crl.crl (the root key is kept outside)
    ├── server\    <name>.pem|.cer|.crt|.der, <name>_key.pem, <name>.pfx (optional)
    ├── client\    <name>.pem|.cer|.crt|.der, <name>_key.pem, <name>.pfx (optional)
    └── user\      <name>.pem|.cer|.crt|.der, <name>_key.pem, <name>.pfx (optional)
        (each certificate folder: archive\<name>_<date>\ holds the files replaced by a renewal)

%APPDATA%\OPCUACertManager\     (Linux: ~/.config/opcuacertmanager)
├── config.json                 settings
└── recent_projects.json        recent projects
```

## Troubleshooting

| Message or problem | Cause and solution |
|---|---|
| Servers, Clients, Users, Sign Requests, and Batch are disabled in the sidebar | The project has no CA. Create it in the CA screen. |
| "A CA already exists ... immutable" | The CA folder already has a CA. Create a new project for a different CA. |
| "Country must be a two-letter code" | Use a two-letter code such as `AR`. |
| "exactly one URI: SAN entry" | Enter the ApplicationUri once. Do not add another `URI:` in the CSV. |
| "is not a valid ApplicationUri" | Use a URI with a scheme, for example `urn:host:company:product`. |
| "is not an IP address" | Fix the address in **IP addresses** or the `IP:` entry of the CSV. |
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

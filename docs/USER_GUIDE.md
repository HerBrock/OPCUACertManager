# User Guide

This guide explains how to use OPC UA Certificate Manager to create a project CA and issue OPC UA server and client certificates. For installation, see the [README](../README.md).

## Concepts

| Term | Meaning |
|---|---|
| Project | A folder that holds one CA, the certificates it issued, the project settings, and the certificate log. |
| CA (Certificate Authority) | The project's self-signed root certificate. It signs every server and client certificate in the project. It is created once and cannot be replaced. |
| Server certificate | Identifies an OPC UA server (Extended Key Usage: server authentication). |
| Client certificate | Identifies an OPC UA client (Extended Key Usage: client authentication). |
| SAN (Subject Alternative Name) | Extra identities in the certificate: the application URI (`URI:`), host names (`DNS:`), and IP addresses (`IP:`). |
| PEM / DER | Two encodings of the same certificate. PEM is Base64 text that starts with `-----BEGIN CERTIFICATE-----`; DER is binary. |

## Starting the application

From the repository root, run `python -m src`. The start screen offers:

- **Create New Project**: asks for a project name and a parent folder, creates the project, and then asks you to configure the CA.
- **Open Existing Project**: opens a folder that contains a valid project.
- **Recent Projects**: the last 10 projects you opened. Projects that no longer exist are removed from the list automatically.

## Creating the CA

The CA dialog appears right after a new project is created.

| Field | Required | Notes |
|---|---|---|
| Common Name (CN) | Yes | A descriptive name, for example `Plant 1 OPC UA CA`. |
| Organization | Yes | Your company name. |
| Country | Yes | Two-letter ISO code, for example `AR` or `ES`. |
| State/Province, Locality | No | Saved as `Unknown` when left empty. |
| Validity (days) | No | Default 3650 (10 years). |
| Key Size | No | 2048 or 4096 bits. |

If you cancel the dialog, the project is still created (without a CA) and you stay on the start screen. When you open that project later, the main window shows a warning, and the Server, Client, and Batch tabs stay disabled until you create the CA in the **CA Certificate** tab.

Once created, the CA cannot be modified or recreated. To use a different CA, create a new project.

## Main window

The main window has five tabs and an **Activity Log** panel at the bottom that shows what happened in this session.

### CA Certificate tab

Shows the CA subject and validity dates. If the project has no CA yet, the tab shows the CA form instead.

### Server Certificate and Client Certificate tabs

1. **Folder**: where the files are written. Click **Browse...** to change it; the choice is saved in the project settings.
2. **Subject fields**: Country, State/Province, Locality, Organization, and Common Name. The defaults come from the project settings.
3. **SAN**: one entry per line (or separated by commas), each with a prefix:
   - `URI:urn:host:vendor:product` is the OPC UA **ApplicationUri**. Most OPC UA products require it, and it must match the URI configured in the application exactly.
   - `DNS:host.local` for each host name clients will use to connect.
   - `IP:192.168.1.100` for each IP address clients will use to connect.
4. **Validity (days)** and **Key size**.
5. **Export format**: PEM or DER, and the filename extension `.pem`, `.cer`, or `.crt`. Encoding and extension are independent; check which encoding your product expects.
6. Click **Create Server Certificate** or **Create Client Certificate**.

The filename is built from the Common Name: spaces become underscores and characters other than letters, digits, `.`, `_`, and `-` are removed. For CN `kepware-server.local` the files are `kepware-server.local.pem` and `kepware-server.local_key.pem`. If those files already exist, the application asks before replacing them.

### Batch Certificates tab

Creates many certificates from a CSV file.

1. Choose the **Certificate Type** (server or client) and the **Output Folder**.
2. Click **Browse CSV...** and select the file, then click **Import CSV**.
3. The preview lists the valid rows. If some rows are invalid, a warning lists each one with its line number and the reason; those rows are not created.
4. Click **Start Batch Generation**. When it finishes, a summary lists any certificate that failed and why.

Batch certificates use the default export format from **Options → Global Settings**. A batch never overwrites existing files: a row whose files already exist is reported as failed.

#### Batch CSV format

The file must be UTF-8 (a byte-order mark, as Excel adds, is accepted), use a semicolon (`;`) as the separator, and start with this header:

```csv
cert_name;Country;State/Province;Locality;Organization;CN;SAN;Validity days;key size
```

| Column | Rule |
|---|---|
| `cert_name` | Output filename without extension. No `/`, `\`, or `..`. Must be unique within the file. |
| `Country` | Two-letter code. |
| `State/Province`, `Locality`, `Organization`, `CN` | Required, free text. |
| `SAN` | Optional. Comma-separated entries, each starting with `URI:`, `DNS:`, or `IP:`. IP addresses must be valid. |
| `Validity days` | Positive whole number. |
| `key size` | `2048` or `4096`. |

Example (also in [`batch_certificates_example.csv`](batch_certificates_example.csv)):

```csv
cert_name;Country;State/Province;Locality;Organization;CN;SAN;Validity days;key size
Kepware_Server;AR;Buenos Aires;Coronel Suarez;MyCompany;kepware-server.local;URI:urn:kepware-server.local:Kepware.KEPServerEX.V6,DNS:kepware-server.local,IP:192.168.1.100;365;2048
UaExpert_Client;AR;Buenos Aires;Coronel Suarez;MyCompany;uaexpert-client;URI:urn:engineering-pc:UnifiedAutomation:UaExpert,DNS:engineering-pc;365;2048
```

Blank lines are ignored.

### Certificate Log tab

Lists every certificate created in the project, newest last, with its type, status, expiration date, and subject. **Refresh** reloads the list and **Export to CSV...** saves a copy. The log file `registro_certificados.csv` is append-only: entries are never removed.

## Menus

| Menu | Item | Shortcut | Action |
|---|---|---|---|
| Files | New Project | Ctrl+N | Return to the start screen. |
| Files | Open Project... | Ctrl+O | Open another project folder. |
| Files | Recent Projects | | Open one of the last 10 projects. |
| Files | Exit | Alt+F4 | Close the application. |
| Options | Global Settings... | | Theme, language, and default export format. |
| Help | Documentation | | Open the README. |
| Help | View Logs | | Switch to the Certificate Log tab. |
| Help | About... | | Version and license. |

**Global Settings** are stored in `config.json` in the application folder. Theme changes apply immediately; a language change applies after restarting the application.

## Installing certificates in OPC UA products

For each server or client application:

1. Install the application's certificate and its private key (`<name>_key.pem`) as the application instance certificate.
2. Add `ca_cert.pem` to the trusted certificates (or trusted issuers) list of every application that must trust it.
3. Make sure the `URI:` SAN matches the application's ApplicationUri, and that the `DNS:`/`IP:` SAN entries match the address used in the endpoint URL.

Some products only accept DER (`.der`/`.cer`) or need the certificate and key combined in a PFX file. Check the product documentation; PFX export is on the [roadmap](ROADMAP.md).

## Troubleshooting

| Problem | Cause and solution |
|---|---|
| Server, Client, and Batch tabs are disabled | The project has no CA. Create it in the CA Certificate tab. |
| "A CA already exists ... immutable" | The CA folder already contains `ca_key.pem` or `ca_cert.pem`. Create a new project for a different CA. |
| "Attribute's length must be >= 2 and <= 2" | Country must be a two-letter code. |
| "does not appear to be an IPv4 or IPv6 address" | An `IP:` SAN entry is not a valid address. |
| CSV import shows "The CSV header is missing column(s)" | The file uses another format or separator. Copy the header from the example above. |
| A batch row fails with "Output file already exists" | Remove or rename the existing files, or change `cert_name`. |
| The client rejects the server certificate | Check that the CA is trusted on the client, the clocks of both machines are correct, and the SAN contains the host name or IP used in the endpoint URL. |
| The product reports an ApplicationUri mismatch | Add or correct the `URI:` SAN entry. |

## Security recommendations

- Treat every `_key.pem` file as a password. Store projects in a folder only you can read and back up `ca_key.pem` offline.
- Use the shortest validity your maintenance process allows, for example one or two years for applications.
- Never commit project folders to Git or send private keys by email.
- If a private key is exposed, stop trusting its certificate on every product and issue a new one. If `ca_key.pem` is exposed, create a new project and CA and replace all certificates.

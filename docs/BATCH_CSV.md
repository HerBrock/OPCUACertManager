# Batch CSV reference

The **Batch** screen creates many server, client, and user certificates in one run from a CSV file. This page explains the file format, field by field, using the sample file that ships with the application: [`docs/batch_certificates_example.csv`](batch_certificates_example.csv). **Save Sample CSV...** in the Batch screen writes a copy of it; edit that copy rather than starting from an empty file.

For the steps in the application, see [Issuing certificates in batch](USER_GUIDE.md#issuing-certificates-in-batch) in the User Guide.

## The sample file

```text
cert_name;Type;Country;State/Province;Locality;Organization;CN;SAN;Validity days;key size
Kepware_Server;server;AR;Buenos Aires;Coronel Suarez;MyCompany;kepware-server.local;URI:urn:kepware-server.local:Kepware.KEPServerEX.V6,DNS:kepware-server.local,IP:192.168.1.100;365;2048
Ignition_Server;server;AR;Buenos Aires;Coronel Suarez;MyCompany;ignition-gateway.local;URI:urn:ignition-gateway.local:ignition,DNS:ignition-gateway.local;730;4096
UaExpert_Client;client;AR;Buenos Aires;Coronel Suarez;MyCompany;uaexpert-client;URI:urn:engineering-pc:UnifiedAutomation:UaExpert,DNS:engineering-pc;365;2048
Ewon_Client;client;AR;Buenos Aires;Coronel Suarez;MyCompany;ewon-flexy;URI:urn:HMS:IOServer:Client:C0,IP:192.168.1.50;365;2048
```

Imported into a project, this file creates two server certificates (a Kepware KEPServerEX server and an Ignition gateway) and two client certificates (UaExpert on an engineering PC and an Ewon Flexy). The test suite imports this exact file on every commit, so it is always valid.

## File rules

| Rule | Details |
|---|---|
| Delimiter | Semicolon (`;`). Commas separate entries inside the `SAN` field, so they cannot be the column delimiter. |
| Encoding | UTF-8. A byte-order mark (what Excel writes for "CSV UTF-8") is accepted. |
| Header | The first line must contain the column names exactly as shown, in any order. `Type` may be left out; every other column is required. |
| One row per certificate | Blank lines are ignored. Quoting with `"` is allowed but not needed. |
| Unique names | A row that repeats an earlier `cert_name` (ignoring letter case) is rejected, because it would write the same files. |
| Line numbers | Error messages count the header as line 1, so the first certificate is line 2. |

## Fields

| Column | Required | Example (first row) | Meaning and rules |
|---|---|---|---|
| `cert_name` | Yes | `Kepware_Server` | Name of the output files: `Kepware_Server.pem` (or `.cer`, `.crt`, `.der`, depending on the export format) and `Kepware_Server_key.pem`. Letters, digits, `.`, `_`, and `-` are safe; path separators (`/`, `\`) and `..` are rejected. It does not appear inside the certificate. |
| `Type` | No | `server` | `server`, `client`, or `user` (any letter case). A server certificate has the Extended Key Usages serverAuth and clientAuth; a client certificate has clientAuth only. A user certificate identifies a person who logs in to a server with it; it has no ApplicationUri, its `CN` is the user name, and its `SAN` must be empty (see [Issuing a user certificate](USER_GUIDE.md#issuing-a-user-certificate)). When the column or the value is empty, the row uses the **Default type** chosen in the Batch screen. |
| `Country` | Yes | `AR` | Two-letter ISO 3166 country code, written to the subject as `C`. It is converted to upper case. |
| `State/Province` | Yes | `Buenos Aires` | State or province, written to the subject as `ST`. |
| `Locality` | Yes | `Coronel Suarez` | City or town, written to the subject as `L`. |
| `Organization` | Yes | `MyCompany` | Company or plant name, written to the subject as `O`. Use the same value as the CA so certificates are easy to identify. |
| `CN` | Yes | `kepware-server.local` | Common Name, written to the subject as `CN`. Most products show it as the certificate's name. Use the host name of the machine, or the application name for clients. |
| `SAN` | Yes (empty for `user` rows) | `URI:urn:kepware-server.local:Kepware.KEPServerEX.V6,DNS:kepware-server.local,IP:192.168.1.100` | Subject Alternative Names, separated by commas. See [The SAN field](#the-san-field). |
| `Validity days` | Yes | `365` | Number of days the certificate is valid, a whole number greater than 0. It must not go past the CA's expiry date; such rows fail when generated. |
| `key size` | Yes | `2048` | The key of the certificate: an RSA size in bits (`2048`, `3072`, or `4096`), or an ECC curve (`nistP256`, `nistP384`, `brainpoolP256r1`, `brainpoolP384r1`; `ECC nistP256` and `RSA 2048` are accepted too, and curve names may be in any letter case). Larger RSA keys are slower to generate and some older devices do not accept them. Use the key type of the project's CA: an ECC row under an RSA CA, or the other way round, is created with a warning in the activity log because most products reject it. See [Choosing a key type](USER_GUIDE.md#choosing-a-key-type). |

## The SAN field

The SAN field identifies the application and the machines it runs on. Each entry starts with a prefix:

| Prefix | How many | Example | Purpose |
|---|---|---|---|
| `URI:` | Exactly one | `URI:urn:kepware-server.local:Kepware.KEPServerEX.V6` | The OPC UA **ApplicationUri**. It must match, character for character, the ApplicationUri configured in the product, or the product rejects the certificate. |
| `DNS:` | Zero or more | `DNS:kepware-server.local` | Host names that clients use to reach a server. A client checks that the host name in the endpoint URL is in this list. |
| `IP:` | Zero or more | `IP:192.168.1.100` | IPv4 or IPv6 addresses that clients use to reach a server. |

Entries without a known prefix, malformed IP addresses, and a missing or second `URI:` entry are reported as errors.

How the sample rows use it:

| Row | ApplicationUri | Why the other entries |
|---|---|---|
| `Kepware_Server` | `urn:kepware-server.local:Kepware.KEPServerEX.V6` (an example in the style of KEPServerEX; copy the real value from the server) | Clients connect by name or by IP address, so both are listed. |
| `Ignition_Server` | `urn:ignition-gateway.local:ignition` | Clients connect by name only. This row also shows a 4096-bit key and a two-year validity. |
| `UaExpert_Client` | `urn:engineering-pc:UnifiedAutomation:UaExpert` (UaExpert's pattern, with the PC name; check it in UaExpert) | A client does not need host names, but listing the PC helps to identify it. |
| `Ewon_Client` | `urn:HMS:IOServer:Client:C0`: the fixed value the Ewon Flexy OPC UA client requires (an Ewon used as a server needs `urn:localhost:ewon:ewontags`) | The device's fixed IP address identifies it. The Flexy works best with 2048-bit keys. |

Check the ApplicationUri in each product before generating. [Installing certificates in OPC UA products](USER_GUIDE.md#installing-certificates-in-opc-ua-products) says where to find it in Ewon Flexy, KEPServerEX, Ignition, and UaExpert.

## Where the files go

- Rows whose type equals the **Default type** are written to the **Output folder** chosen in the Batch screen.
- Rows of the other type are written to the project folder for that type: `certs\server` or `certs\client`.
- Every row writes `<cert_name><extension>` and `<cert_name>_key.pem`. The format (PEM or DER) and the extension come from **Preferences**.
- A batch never overwrites files. If `<cert_name>` files already exist in the target folder, that row fails and the others continue.
- Every certificate created is added to the project's certificate log.

## Validation and errors

All rows are checked when the file is imported. Valid rows appear in the preview; invalid rows are listed in a warning and are skipped. Typical messages:

| Message | Fix |
|---|---|
| `The CSV header is missing column(s): ...` | The whole file is rejected. Copy the header line from the sample file and check that the delimiter is `;`. |
| `Missing required field: Locality` | Fill in the column; only `Type` may be empty. |
| `Type must be 'server', 'client', or 'user' (or empty)` | Use one of the three words. |
| `User certificates have no SAN: leave SAN empty` | Clear the `SAN` value of the user row. |
| `Country must be a two-letter code` | Use `AR`, `ES`, `DE`, and so on. |
| `key size must be 2048, 3072, or 4096 (RSA) or an ECC curve: ...` | Use one of the listed values. |
| `Validity days must be greater than 0` | Use a whole number of days. |
| `SAN must contain exactly one URI: entry...` | Add the product's ApplicationUri with the `URI:` prefix, or remove the extra one. Only server and client rows need it. |
| `Duplicate cert_name (already used in row N)` | Give each row a different name. Names are compared without regard to letter case, because Windows file names are not case-sensitive. |

## Editing the file in Excel

1. Open Excel with a blank workbook and use **Data → From Text/CSV**. Choose the file, set the delimiter to **Semicolon**, and load it. Opening the file by double-click splits it correctly only when the system list separator is `;` (the default in Spanish and many European regional settings).
2. Format the `Validity days` and `key size` columns as numbers and every other column as text, so Excel does not change IP addresses or codes.
3. Save with **File → Save As → CSV UTF-8 (comma delimited)** only if your list separator is `;`; otherwise export from a text editor or LibreOffice Calc, where you choose the delimiter when saving.
4. Open the saved file in a text editor and check that the header and delimiters match the sample.

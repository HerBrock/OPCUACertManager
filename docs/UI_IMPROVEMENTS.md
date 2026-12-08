# UI Improvements

Proposed visual and usability changes for milestone 0.5.0 of the [roadmap](ROADMAP.md). The screenshots show version 0.3.0 on Linux; on Windows the fonts differ but the layout issues are the same.

| Light theme | Dark theme |
|---|---|
| ![Server tab, light theme](images/current-server-tab-light.png) | ![Server tab, dark theme](images/current-server-tab-dark.png) |

## Problems in the current interface

| # | Problem | Where | Status |
|---|---|---|---|
| 1 | The dark theme is incomplete: the SAN box and the Activity Log stay white, so the white log text is invisible; read-only combo boxes show grey text on grey; the tab strip, menus, and the Clear Log button keep light colours. | `main_window.py`, `start_screen.py` | Open |
| 2 | About 35 labels in the main window and almost every label in the start screen are hard-coded in English, so the Spanish setting only translates menus and a few messages. | `src/ui/` | Open |
| 3 | The extension selector sits at the far right, far from the format selector it belongs to. | Server and Client tabs | Fixed in 0.3.0 |
| 4 | Subject fields (Country, State, Locality, Organization) are repeated on every tab although they rarely change within a project. | Server, Client, CA tabs | Open |
| 5 | Errors appear only in modal message boxes after clicking Create; fields are not checked as you type. | All forms | Open |
| 6 | The SAN box gives no hint of the expected `URI:` / `DNS:` / `IP:` syntax, and nothing says that the ApplicationUri is required by OPC UA. | Server and Client tabs | Partly fixed in 0.3.0 (separate ApplicationUri field with suggestion and a hint) |
| 7 | 4096-bit key generation freezes the window for a few seconds with no feedback. | Server and Client tabs | Open |
| 8 | The tab title text is small and uses a fixed font (`Segoe UI`) that does not exist outside Windows. | All tabs | Partly fixed in 0.3.0 (main window headings) |
| 9 | After creating a certificate there is no quick way to open its folder or copy its path. | Server, Client, Batch tabs | Fixed in 0.3.0 (Open Folder buttons) |
| 10 | Theme and language changes need a restart, and the main window has no project or CA summary. | Main window | Open |

## Proposals

### 1. One consistent theme system

- Move all colours, fonts, and spacing into a `src/ui/theme.py` module with a `light` and a `dark` palette, applied to ttk styles **and** to classic Tk widgets (`Text`, `ScrolledText`, `Canvas`, `Menu`, `Listbox`).
- Option: adopt [`sv-ttk`](https://github.com/rdbende/Sun-Valley-ttk-theme) (Windows 11 look, MIT license, pure Python) for both themes instead of custom `clam` colours.
- Follow the system theme by default ("System", "Light", "Dark").
- Use the platform default font (`TkDefaultFont`) scaled for headings instead of a hard-coded family.

### 2. Clear layout

```text
┌──────────────────────────────────────────────────────────────────────┐
│ Project: Plant_1   CA: Plant 1 OPC UA CA (valid until 2036-12-08)  ⚙ │
├───────────────┬──────────────────────────────────────────────────────┤
│ ▸ Certificates│  New server certificate                              │
│   CA          │                                                      │
│   Servers (4) │  Identity                                            │
│   Clients (7) │   Common Name  [kepware-server.local        ]  ✓    │
│   Batch       │   App URI      [urn:kepware-server.local:Kepware] ✓  │
│   Log         │   Host names   [kepware-server.local] [+]            │
│               │   IP addresses [192.168.1.100] [+]                   │
│               │                                                      │
│               │  ▸ Subject (from project defaults)    [Edit]         │
│               │  ▸ Key and validity: RSA 2048 · 365 days   [Edit]    │
│               │  Output: PEM .pem → certs/server  [Change]           │
│               │                                                      │
│               │                       [ Create certificate ]         │
├───────────────┴──────────────────────────────────────────────────────┤
│ ✓ Created kepware-server.local.pem   [Open folder] [Copy path]       │
└──────────────────────────────────────────────────────────────────────┘
```

- A header bar with the project name and CA status (valid, expiring, missing) on every screen.
- A left navigation list instead of five tabs, with counts per certificate type.
- Group each form into sections: **Identity** (CN, ApplicationUri, host names, IPs), **Subject** (collapsed, filled from project defaults), **Key and validity** (collapsed), **Output**.
- Separate fields for ApplicationUri, host names, and IP addresses instead of one free-text SAN box; the app builds the SAN list. Suggest the ApplicationUri from the CN (`urn:<cn>:<product>`).
- Put the format and extension selectors side by side: "PEM (.pem)", "DER (.der/.cer)", "PEM (.crt)", ...
- Replace the bottom Activity Log with a one-line status bar plus a collapsible log panel.

### 3. Validation and feedback

- Validate as the user types: a ✓ or a red message under the field (country code, IP format, URI format, positive days).
- Disable **Create** until the form is valid.
- Run key generation in a worker thread with an indeterminate progress bar, for single certificates too.
- After success: a status bar message with **Open folder** and **Copy path** buttons instead of a modal dialog.

### 4. Certificate inventory (with roadmap 1.0.0)

- A table of every certificate in the project: name, type, CN, ApplicationUri, expiry, status colour (valid, expiring within 30 days, expired, revoked).
- Row actions: show details, open folder, renew, revoke, export as PFX.
- A filter box and sorting by expiry.

### 5. Batch screen

- Drag and drop a CSV onto the window.
- Preview table with a status column per row (valid, invalid and why, will overwrite) and invalid rows highlighted, instead of a separate warning dialog.
- A **Cancel** button while generating, and a **Download template CSV** button.
- Per-batch export format selector (today the batch uses the global default).

### 6. Language and accessibility

- Move every visible string to `src/locales/*.json` (the tests already check that locales share the same keys).
- Apply language changes without restarting by rebuilding the window.
- Keyboard: logical tab order, Enter to create, Ctrl+Shift+O to open the output folder; visible focus outline in both themes.
- Minimum contrast ratio 4.5:1 for text in both palettes.
- Window icon and an application name in the title bar (`OPC UA Certificate Manager — Plant_1`).

## Suggested order

1. Theme module and dark-theme fixes (problems 1 and 8): small, visible, low risk.
2. Full translation (problem 2).
3. Form restructuring with separate SAN fields and inline validation (problems 3 to 6).
4. Threaded generation and the success status bar (problems 7 and 9).
5. Header bar and left navigation (problem 10), then the inventory and the new batch screen.

Each step needs UI smoke tests in `tests/test_ui_smoke.py` and updated screenshots in `docs/images/`.

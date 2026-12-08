# User interface modernization plan

Plan for milestone 0.5.0 of the [roadmap](ROADMAP.md): a modern, consistent, fully translated interface with in-app help, without changing the certificate logic in `src/core`. The screenshots show version 0.3.0 on Linux; on Windows the fonts differ but the layout issues are the same.

| Light theme | Dark theme |
|---|---|
| ![Server tab, light theme](images/current-server-tab-light.png) | ![Server tab, dark theme](images/current-server-tab-dark.png) |

## Goals

1. **Looks current** on Windows 10 and 11: native-looking controls, readable fonts, a complete light and dark theme, and a theme that follows the system by default.
2. **Fewer steps for common work**: the project and CA status always visible, subject fields filled from project defaults, and one click to open or copy what was created.
3. **Errors before clicking Create**: fields are checked as you type.
4. **Fully translated** into English and Spanish, with no restart needed.
5. **Self-explanatory**: a "?" next to every field and a help page per screen, inside the application.
6. **Never freezes**: key generation runs in the background with progress.

## Problems in the current interface

| # | Problem | Where | Status |
|---|---|---|---|
| 1 | The dark theme is incomplete: the SAN box and the Activity Log stay white, so the white log text is invisible; read-only combo boxes show grey text on grey; the tab strip, menus, and some buttons keep light colours. | `main_window.py`, `start_screen.py` | Open |
| 2 | About 35 labels in the main window and almost every label in the start screen are hard-coded in English, so the Spanish setting only translates menus and a few messages. | `src/ui/` | Open |
| 3 | The extension selector sat far from the format selector it belongs to. | Server and Client tabs | Fixed in 0.3.0 |
| 4 | Subject fields (Country, State, Locality, Organization) are repeated on every tab although they rarely change within a project. | Server, Client, CA tabs | Open |
| 5 | Errors appear only in message boxes after clicking Create. | All forms | Open |
| 6 | The SAN syntax was not explained and the ApplicationUri was not visibly required. | Server and Client tabs | Partly fixed in 0.3.0 (ApplicationUri field with suggestion) |
| 7 | 4096-bit key generation freezes the window for a few seconds with no feedback. | Server and Client tabs | Open |
| 8 | Headings used a font (`Segoe UI`) that does not exist outside Windows. | All tabs | Partly fixed in 0.3.0 |
| 9 | No quick way to open the folder of what was created. | Server, Client, Batch tabs | Fixed in 0.3.0 (Open Folder buttons) |
| 10 | Theme and language changes need a restart, and the main window has no project or CA summary. | Main window | Open |
| 11 | There is no help inside the application; **Help → Documentation** opens the README. | All screens | Open |

## Decisions

**Decided (2026-12-08):** the toolkit is Tkinter with the `sv-ttk` theme. The other rows are recommendations until confirmed.


| Decision | Options | Recommendation or choice |
|---|---|---|
| Toolkit | (a) Keep Tkinter with a modern ttk theme ([`sv-ttk`](https://github.com/rdbende/Sun-Valley-ttk-theme), MIT, Windows 11 look); (b) [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) (MIT, rounded modern widgets, its own widget set); (c) [PySide6 / Qt](https://doc.qt.io/qtforpython-6/) (LGPL, most capable, a full rewrite of `src/ui`, larger executable) | **Chosen:** (a) Tkinter + sv-ttk: no rewrite, small executable, the existing UI tests keep working, and the result looks like a Windows 11 application. |
| Target systems | Windows only, or Windows plus Linux and macOS | Windows first; keep Linux working because CI runs there. |
| Default theme | System, light, or dark | Follow the system. |
| Navigation | Tabs (today) or a left sidebar | Left sidebar (see the layout below). |
| Branding | Application icon, accent colour, logo on the start screen | A neutral icon and one accent colour unless a brand is provided. |
| Distribution | Run from Python, or a Windows `.exe` | `.exe` built with PyInstaller (roadmap 0.4.0), so the theme files are bundled. |
| Help format | Tooltips only, help pages inside the app, or both | Both: a "?" tooltip per field and a help panel per screen, written in the locale files. |

## Target layout

```text
┌──────────────────────────────────────────────────────────────────────┐
│ Plant_1 · CA: Plant 1 OPC UA CA ✓ valid until 2036-12-08     ☀/☾  ? │
├───────────────┬──────────────────────────────────────────────────────┤
│ ▸ Overview    │  New server certificate                         [?]  │
│   CA          │                                                      │
│   Servers (4) │  Identity                                            │
│   Clients (7) │   Common Name  [kepware-server.local        ] ? ✓   │
│   Batch       │   App URI      [urn:kepware-server.local:Kepware] ? ✓│
│   Log         │   Host names   [kepware-server.local] [+]          ? │
│               │   IP addresses [192.168.1.100] [+]                 ? │
│               │                                                      │
│               │  ▸ Subject (from project defaults)    [Edit]         │
│               │  ▸ Key and validity: RSA 2048 · 365 days   [Edit]    │
│               │  ▸ Output: PEM .pem → certs/server · no PFX [Edit]   │
│               │                                                      │
│               │                       [ Create certificate ]         │
├───────────────┴──────────────────────────────────────────────────────┤
│ ✓ Created kepware-server.local.pem   [Open folder] [Copy path]  [Log▴]│
└──────────────────────────────────────────────────────────────────────┘
```

- **Header bar** with the project name, the CA status (valid, expiring, missing), the theme switch, and the help button, on every screen.
- **Left sidebar** instead of tabs, with counts per certificate type. An **Overview** page shows certificates expiring soon and the last actions.
- **Forms in sections**: Identity (open), Subject, Key and validity, and Output (collapsed, showing a one-line summary). Subject values come from the project defaults, so most certificates need only the Identity section.
- **Status bar** with the last result and its actions, and a collapsible activity log, instead of message boxes for success.

## In-app help

- **Field help.** A "?" icon next to every field shows a tooltip on hover or focus: what the field is, an example, and the rule (for example "ApplicationUri: must match the URI configured in the product. Example: `urn:kepware-server.local:Kepware.KEPServerEX.V6`").
- **Screen help.** The "?" in the header opens a side panel with the help page of the current screen: what it is for, the steps, and common errors. The pages are short versions of the [User Guide](USER_GUIDE.md) and the [Batch CSV reference](BATCH_CSV.md).
- **Where the text lives.** Help texts are keys in `src/locales/en.json` and `es.json` (`help.<screen>.<field>`), so they are translated with the rest of the interface and a test checks that every field has a help key in every language.
- **Batch.** A **Save sample CSV...** button writes `batch_certificates_example.csv` so users always start from a valid file.

## Phases

Each phase is a separate pull request into `Develop`, keeps the application working, and adds UI smoke tests and new screenshots in `docs/images/`.

| Phase | Content | Fixes | Size |
|---|---|---|---|
| 1. Theme | `src/ui/theme.py` with the chosen theme, light/dark/system, applied to ttk and classic Tk widgets (`Text`, `Menu`, `Listbox`); platform fonts; window icon and title `OPC UA Certificate Manager — <project>`. | 1, 8 | Small |
| 2. Translation | Every visible string in `src/locales/*.json`; language and theme switch without restart (the window is rebuilt). A test fails when a label is not translated. | 2, 10 (part) | Medium |
| 3. In-app help | Field tooltips, help side panel, Save sample CSV. | 11 | Medium |
| 4. Forms | Sections with project defaults, separate host name and IP lists, inline validation, Create disabled until the form is valid, Enter to create. | 4, 5, 6 | Medium |
| 5. Feedback | Certificate creation in a worker thread with a progress indicator; status bar with Open folder and Copy path. | 7 | Small |
| 6. Navigation | Header bar, left sidebar, Overview page. | 10 | Medium |
| 7. Inventory and batch | Certificate table with status colours and row actions (details, open folder, revoke, renew, export PFX); batch preview with a status column per row, drag and drop, and Cancel. | | Large, with roadmap 1.0.0 |

## Accessibility and keyboard

- Logical tab order and a visible focus outline in both themes.
- Shortcuts: Enter to create, Ctrl+Shift+O to open the output folder, F1 for help.
- Text contrast of at least 4.5:1 in both palettes.
- Status is never shown by colour alone: an icon or text goes with it.

## Testing

- `tests/test_ui_smoke.py` builds every screen in both themes and both languages.
- A test checks that every locale has the same keys and that every form field has a help text.
- Screenshots for this document and the README are regenerated at the end of each phase.

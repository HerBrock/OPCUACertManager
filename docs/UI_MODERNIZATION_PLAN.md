# User interface modernization plan

Plan for milestone 0.5.0 of the [roadmap](ROADMAP.md): a modern, consistent, fully translated interface with in-app help, without changing the certificate logic in `opcuacertmanager/core`. The screenshots show version 0.3.0 on Linux; on Windows the fonts differ but the layout issues are the same.

| Light theme | Dark theme |
|---|---|
| ![Server tab, light theme](images/current-server-tab-light.png) | ![Server tab, dark theme](images/current-server-tab-dark.png) |

## Goals

1. **Looks current** on Windows 10 and 11: native-looking controls, readable fonts, its own logo and graphite and green brand, a complete light and dark theme, and a theme that follows Windows by default.
2. **Fewer steps for common work**: the project and CA status always visible, subject fields filled from project defaults, and one click to open or copy what was created.
3. **Errors before clicking Create**: fields are checked as you type.
4. **Fully translated** into English and Spanish, with no restart needed.
5. **Self-explanatory**: a "?" next to every field and a searchable documentation browser inside the application.
6. **Never freezes**: key generation runs in the background with progress.

## Problems in the current interface

| # | Problem | Where | Status |
|---|---|---|---|
| 1 | The dark theme is incomplete: the SAN box and the Activity Log stay white, so the white log text is invisible; read-only combo boxes show grey text on grey; the tab strip, menus, and some buttons keep light colours. | `main_window.py`, `start_screen.py` | Fixed in 0.4.0 (one theme module styles every widget; to be checked on Windows) |
| 2 | About 35 labels in the main window and almost every label in the start screen are hard-coded in English, so the Spanish setting only translates menus and a few messages. | `opcuacertmanager/ui/` | Open |
| 3 | The extension selector sat far from the format selector it belongs to. | Server and Client tabs | Fixed in 0.3.0 |
| 4 | Subject fields (Country, State, Locality, Organization) are repeated on every tab although they rarely change within a project. | Server, Client, CA tabs | Open |
| 5 | Errors appear only in message boxes after clicking Create. | All forms | Open |
| 6 | The SAN syntax was not explained and the ApplicationUri was not visibly required. | Server and Client tabs | Partly fixed in 0.3.0 (ApplicationUri field with suggestion) |
| 7 | 4096-bit key generation freezes the window for a few seconds with no feedback. | Server and Client tabs | Open |
| 8 | Headings used a font (`Segoe UI`) that does not exist outside Windows. | All tabs | Fixed in 0.4.0 (platform fonts from the theme module) |
| 9 | No quick way to open the folder of what was created. | Server, Client, Batch tabs | Fixed in 0.3.0 (Open Folder buttons) |
| 10 | Theme and language changes need a restart, and the main window has no project or CA summary. | Main window | Partly fixed in 0.4.0 (theme applies live) |
| 11 | There was no help inside the application; **Help → Documentation** opened the README. | All screens | Partly fixed in 0.3.0 (documentation browser with contents, search, and F1 per tab; field tooltips still open) |

## Decisions

Confirmed by the project owner on 2026-12-08.

| Decision | Choice | Notes |
|---|---|---|
| Toolkit | Tkinter with the [`sv-ttk`](https://github.com/rdbende/Sun-Valley-ttk-theme) theme (MIT) | No rewrite of `opcuacertmanager/ui`, a small executable, the UI tests keep working, and a Windows 11 look. CustomTkinter and PySide6 were considered and rejected because they need a full rewrite. |
| Target system | Windows 10 and 11 | Linux keeps working because CI runs there, but it is not designed or checked by hand. |
| Default theme | Follow the Windows theme | Light and dark can be forced in Settings. |
| Navigation | Left sidebar | Replaces the tabs (see the layout below). |
| Branding | The "Interlock" logo and the graphite and green palette (chosen 2026-12-09; replaces the earlier violet and cyan blue idea) | See [Brand](#brand). |
| Distribution | Windows `.exe`, later | First the application is polished, verified, and documented; the `.exe` comes with 1.0.0. |
| Help | Both field help and a documentation browser | See [In-app help](#in-app-help). |

## Brand

The logo and palette were chosen by the project owner from several rounds of proposals. The files and usage rules are in [`assets/brand/`](../assets/brand/README.md); the colour constants are `BRAND_*` in `opcuacertmanager/ui/theme.py`.

**Logo, "Interlock":** two rounded brackets that only fit into each other, a graphite one and a green one: a client and a server that trust each other. It contains no padlock, shield or check mark on purpose. The application icon is the same mark on a graphite tile, so it stays readable at 16 × 16 pixels on light and dark taskbars. It is already the window icon.

**Palette "graphite and green":** neutral, Windows-like backgrounds with one accent. Graphite is the main accent (primary button, selected sidebar item, focus); green is used only in the logo and for positive states such as "valid" or "created", never as a button colour.

| Role | Light theme | Dark theme | Contrast |
|---|---|---|---|
| Background | `#F4F5F6` | `#1E2125` | |
| Surface (cards, fields) | `#FFFFFF` | `#2A2E33` | |
| Text | `#1E2329` | `#EEF0F2` | 14.5:1 and 14.1:1 on the background |
| Secondary text | `#5C636B` | `#A8AEB5` | 6.1:1 and 6.1:1 on the surface |
| Border | `#C9CDD2` | `#444A51` | |
| Accent (primary button, selection, focus) | `#334155` with white text | `#CBD5E1` with `#1E2329` text | 10.4:1 and 10.7:1 |
| Selected item background | `#E2E8F0` | `#3A424C` | |
| Brand green (logo, details) | `#22C55E` | `#22C55E` | Decoration only, never text on a light background |
| Success text | `#15803D` | `#4ADE80` | 4.6:1 and 9.3:1 |

Warning and error keep the standard colours of `opcuacertmanager/ui/theme.py`. Every text and background pair must reach a contrast of at least 4.5:1; the theme module will have a test that checks it when the palette is applied in phase 1.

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

Help has two levels, both translated and both available without internet access.

- **Field help.** A "?" icon next to every field shows a tooltip on hover or keyboard focus: what the field is, an example, and the rule. For example: "ApplicationUri: must match the URI configured in the product. Example: `urn:kepware-server.local:Kepware.KEPServerEX.V6`". F1 on a focused field opens the matching help topic.
- **Documentation browser.** The "?" button in the header (and **Help → Documentation**) opens a help window instead of the README:
  - a contents tree on the left (Getting started, Concepts, each screen, Batch CSV, Installing in products, Troubleshooting, Security);
  - a search box that finds topics by title and text as you type;
  - the topic on the right, with headings, tables, examples, and links to other topics;
  - it opens on the topic of the current screen, and **Back** and **Forward** buttons;
  - a "Copy example" button on code samples such as the CSV header.
- **One source for the documentation.** The topics are Markdown files in the application (`opcuacertmanager/help/en/*.md`, `opcuacertmanager/help/es/*.md`), generated from or shared with `docs/USER_GUIDE.md` and `docs/BATCH_CSV.md`, so the repository documentation and the in-app help never disagree. A small renderer shows the Markdown subset used (headings, lists, tables, code, links) in a Tk `Text` widget, so no browser or extra package is needed.
- **Tooltip texts** are keys in `opcuacertmanager/locales/en.json` and `es.json` (`help.<screen>.<field>`). A test checks that every field has a tooltip and every topic exists in both languages.
- **Batch.** A **Save sample CSV...** button writes `batch_certificates_example.csv`, so users always start from a valid file.

The documentation browser shipped in 0.3.0, before the new theme:

![Help window showing the Batch CSV reference](images/help-window.png)

## Phases

Each phase is a separate pull request into `Develop`, keeps the application working, and adds UI smoke tests and new screenshots in `docs/images/`.

| Phase | Content | Fixes | Size |
|---|---|---|---|
| 0. Foundation | Done in 0.4.0: `theme.py` (palettes, fonts, named styles, light/dark/system), `widgets.py` (form builder, activity log, tables), `context.py` (shared state and events), one view per screen in `opcuacertmanager/ui/views/`, a navigator that hides `ttk.Notebook` from the views, and one Settings dialog. The themes stay a plain, standard light and dark until phase 1 brings the brand colours. | 1, 8, 10 (part) | Done |
| 1. Brand and theme | Logo, icon, and palette ([Brand](#brand)): the logo, the palette constants, and the window icon were added in 0.4.0; `opcuacertmanager/ui/theme.py` with sv-ttk and the brand accent, light/dark/system, applied to ttk and classic Tk widgets (`Text`, `Menu`, `Listbox`); platform fonts; window icon and title `OPC UA Certificate Manager — <project>`. | 1, 8 | Small |
| 2. Translation | Every visible string in `opcuacertmanager/locales/*.json`; language and theme switch without restart (the window is rebuilt). A test fails when a label is not translated. | 2, 10 (part) | Medium |
| 3. In-app help | The documentation browser with search and F1 per tab is done (0.3.0). Spanish help is done too. Remaining: field tooltips, F1 per field, Save sample CSV, and screenshots in the manual (added just before the 1.0.0 release, so they are taken once). | 11 | Medium |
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

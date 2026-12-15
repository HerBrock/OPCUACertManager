# User interface modernization plan

Plan for milestone 0.5.0 of the [roadmap](ROADMAP.md): a modern, consistent, fully translated interface with in-app help, without changing the certificate logic in `opcuacertmanager/core`. Phases 1 to 6 are done in 0.5.0; phase 7 moves to 1.0.0. The screenshots show version 0.3.0 on Linux, before the redesign; new screenshots are taken just before 1.0.0.

| Light theme | Dark theme |
|---|---|
| ![Server tab, light theme](images/current-server-tab-light.png) | ![Server tab, dark theme](images/current-server-tab-dark.png) |

## Goals

1. **Looks current** on Windows 10 and 11: native-looking controls, readable fonts, its own logo and graphite and green brand, a complete light and dark theme, and a theme that follows Windows by default.
2. **Fewer steps for common work**: the project and CA status always visible, subject fields filled from project defaults, and one click to open or copy what was created.
3. **Errors before clicking Create**: fields are checked as you type.
4. **Fully translated** into English and Spanish, with no restart needed.
5. **Self-explanatory**: F1 on any field opens its part of the manual, and a searchable documentation browser is built in.
6. **Never freezes**: key generation runs in the background with progress.

## Problems in the current interface

| # | Problem | Where | Status |
|---|---|---|---|
| 1 | The dark theme is incomplete: the SAN box and the Activity Log stay white, so the white log text is invisible; read-only combo boxes show grey text on grey; the tab strip, menus, and some buttons keep light colours. | `main_window.py`, `start_screen.py` | Fixed in 0.4.0 (one theme module styles every widget; to be checked on Windows) |
| 2 | About 35 labels in the main window and almost every label in the start screen are hard-coded in English, so the Spanish setting only translates menus and a few messages. | `opcuacertmanager/ui/` | Fixed in 0.5.0 (every text in the locale files, checked by tests) |
| 3 | The extension selector sat far from the format selector it belongs to. | Server and Client tabs | Fixed in 0.3.0 |
| 4 | Subject fields (Country, State, Locality, Organization) are repeated on every tab although they rarely change within a project. | Server, Client, CA tabs | Fixed in 0.5.0 (folded Subject section from the project defaults) |
| 5 | Errors appear only in message boxes after clicking Create. | All forms | Fixed in 0.5.0 (checked while typing) |
| 6 | The SAN syntax was not explained and the ApplicationUri was not visibly required. | Server and Client tabs | Fixed in 0.5.0 (separate host name and IP fields; the ApplicationUri follows the CN) |
| 7 | 4096-bit key generation freezes the window for a few seconds with no feedback. | Server and Client tabs | Fixed in 0.5.0 (background work with a progress bar) |
| 8 | Headings used a font (`Segoe UI`) that does not exist outside Windows. | All tabs | Fixed in 0.4.0 (platform fonts from the theme module) |
| 9 | No quick way to open the folder of what was created. | Server, Client, Batch tabs | Fixed in 0.3.0 (Open Folder buttons) |
| 10 | Theme and language changes need a restart, and the main window has no project or CA summary. | Main window | Fixed in 0.5.0 (language rebuilds the window; header and Overview) |
| 11 | There was no help inside the application; **Help → Documentation** opened the README. | All screens | Fixed (documentation browser in 0.3.0; F1 per field in 0.5.0) |

## Decisions

Confirmed by the project owner on 2026-12-08.

| Decision | Choice | Notes |
|---|---|---|
| Toolkit | Tkinter with the [`sv-ttk`](https://github.com/rdbende/Sun-Valley-ttk-theme) theme (MIT) | No rewrite of `opcuacertmanager/ui`, a small executable, the UI tests keep working, and a Windows 11 look. CustomTkinter and PySide6 were considered and rejected because they need a full rewrite. |
| Target system | Windows 10 and 11 | Linux keeps working because CI runs there, but it is not designed or checked by hand. |
| Default theme | Follow the Windows theme | Light and dark can be forced in Settings. |
| Navigation | Left sidebar | Replaces the tabs (see the layout below). **Preferences** (theme and language) sits at the bottom of the sidebar (2026-12-10). |
| Branding | The "Interlock" logo and the graphite and green palette (chosen 2026-12-09; replaces the earlier violet and cyan blue idea) | See [Brand](#brand). |
| Distribution | Windows `.exe`, later | First the application is polished, verified, and documented; the `.exe` comes with 1.0.0. |
| Help | Documentation browser and F1 per field; no "?" icons next to the fields (decided 2026-12-10 after the preview) | See [In-app help](#in-app-help). |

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

Warning and error keep the standard colours of `opcuacertmanager/ui/theme.py`. Every text and background pair reaches a contrast of at least 4.5:1; `tests/test_theme.py` checks it. The header, sidebar, and status bar use a slightly darker neutral (`#EBEDEF` light, `#25292E` dark).

## Layout (built in 0.5.0)

```text
┌──────────────────────────────────────────────────────────────────────┐
│ [logo] Plant_1   CA: Plant 1 OPC UA CA ● valid until 2036-12-08 [Help]│
├───────────────┬──────────────────────────────────────────────────────┤
│   Overview    │  New server certificate                              │
│   CA          │                                                      │
│ ▌ Servers (4) │  − Identity                                          │
│   Clients (7) │   Common Name    [kepware-server.local          ] ✓ │
│   Batch       │   ApplicationUri [urn:kepware-server.local:opcua] ✓ │
│   Log         │   Host names     [kepware-server.local          ] ✓ │
│               │   IP addresses   [192.168.1.100, 10.0.0.3OO     ] ✗ │
│               │                  "10.0.0.3OO" is not an IP address.  │
│               │  + Subject           ES · Madrid · MyCompany         │
│               │  + Key and validity  RSA 2048 · 365 days · ...       │
│               │  + Output            PEM .pem → certs/server · no .pfx│
│               │                                                      │
│ Preferences   │        Fix 1 field(s) to continue. [Create certificate]│
├───────────────┴──────────────────────────────────────────────────────┤
│ ● Created kepware-server.local.pem [Open Folder] [Copy Path] [Activity Log]│
└──────────────────────────────────────────────────────────────────────┘
```

- **Header bar** with the logo, the project name, the CA status (valid, expires soon, expired, missing), and the Help button, on every screen.
- **Left sidebar** instead of tabs, with counts per certificate type and **Preferences** (theme, language, default format) at the bottom. An **Overview** page shows the CA, the counts, certificates expiring soon, and the last actions.
- **Forms in sections**: Identity (open), Subject, Key and validity, and Output (folded, showing a one-line summary). Subject values come from the project defaults, so most certificates need only the Identity section. Fields are checked as you type; Create stays disabled until the form is valid; Enter creates.
- **Status bar** with the last result and its actions (Open Folder, Copy Path), a progress bar while keys are generated in the background, and a collapsible activity log that opens by itself on errors.

## In-app help

Help is translated and available without internet access.

- **F1 per field.** F1 in a field opens the part of the manual about it (the section of the form: Identity, Subject, Key and validity, Output). The first preview had a "?" with a tooltip next to every field; the project owner preferred a cleaner form, so they were removed (2026-12-10).
- **Documentation browser.** The Help button of the header (and **Help → User Manual**, F1) opens the help window at the topic of the current screen: contents tree, search with highlighting, links, Back and Forward. It shows the Markdown of `docs/USER_GUIDE.md` and `docs/BATCH_CSV.md` (or `docs/es/`), so the repository documentation and the in-app help never disagree.
- **Batch.** **Save Sample CSV...** writes `batch_certificates_example.csv`, so users start from a valid file.
- **Tests** check that every screen and field has a topic in both manuals, and that every button label is explained in the manual of its language.

The documentation browser shipped in 0.3.0, before the new theme:

![Help window showing the Batch CSV reference](images/help-window.png)

## Phases

Phases 1 to 6 shipped together in 0.5.0. Screenshots of the new interface are taken just before 1.0.0.

| Phase | Content | Fixes | Status |
|---|---|---|---|
| 0. Foundation | Done in 0.4.0: `theme.py` (palettes, fonts, named styles, light/dark/system), `widgets.py` (form builder, activity log, tables), `context.py` (shared state and events), one view per screen in `opcuacertmanager/ui/views/`, a navigator that hides `ttk.Notebook` from the views, and one Settings dialog. The themes stay a plain, standard light and dark until phase 1 brings the brand colours. | 1, 8, 10 (part) | Done |
| 1. Brand and theme | Logo, icon, and palette ([Brand](#brand)): the logo, the palette constants, and the window icon were added in 0.4.0; `opcuacertmanager/ui/theme.py` with sv-ttk and the brand accent, light/dark/system, applied to ttk and classic Tk widgets (`Text`, `Menu`, `Listbox`); platform fonts; window icon and title `OPC UA Certificate Manager — <project>`. | 1, 8 | Done (0.5.0) |
| 2. Translation | Every visible string in `opcuacertmanager/locales/*.json`; language and theme switch without restart (the window is rebuilt). A test fails when a label is not translated. | 2, 10 (part) | Done (0.5.0) |
| 3. In-app help | The documentation browser with search and F1 per tab is done (0.3.0). Spanish help is done too. 0.5.0 adds F1 per field and Save Sample CSV; screenshots in the manual are added just before the 1.0.0 release, so they are taken once. | 11 | Done (0.5.0); screenshots before 1.0.0 |
| 4. Forms | Sections with project defaults, separate host name and IP lists, inline validation, Create disabled until the form is valid, Enter to create. | 4, 5, 6 | Done (0.5.0) |
| 5. Feedback | Certificate creation in a worker thread with a progress indicator; status bar with Open folder and Copy path. | 7 | Done (0.5.0) |
| 6. Navigation | Header bar, left sidebar, Overview page. | 10 | Done (0.5.0) |
| 7. Inventory and batch | Certificate table with status colours and row actions (details, open folder, revoke, renew, export PFX); batch preview with a status column per row, drag and drop, and Cancel. | | Planned with roadmap 1.0.0 (0.5.0 already has the per-row batch status and Stop) |

## Accessibility and keyboard

- Logical tab order and a visible focus outline in both themes.
- Shortcuts: Enter to create, Ctrl+Shift+O to open the output folder, F1 for help.
- Text contrast of at least 4.5:1 in both palettes.
- Status is never shown by colour alone: an icon or text goes with it.

## Testing

- `tests/test_ui_smoke.py` builds every screen, switches theme and language, and creates certificates in the background.
- `tests/test_i18n.py` checks that the English and Spanish locales have the same keys and placeholders.
- `tests/test_help.py` checks that every button is explained in both manuals and that every F1 field anchor exists.
- `tests/test_theme.py` checks text contrast (at least 4.5:1) in both palettes and that the brand sprite sheets match sv-ttk.
- Screenshots for the manual and the README are taken only before the 1.0.0 release.

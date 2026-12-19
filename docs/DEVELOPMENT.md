# Development Guide

How to set up a development environment, run the tests, and contribute changes.

## Setup

```bash
git clone https://github.com/HerBrock/OPCUACertManager.git
cd OPCUACertManager
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1    Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
```

`requirements.txt` lists what the application needs; `requirements-dev.txt` adds pytest, coverage, ruff, and the `asyncua` OPC UA stack used by the interoperability tests.

Run the application from the repository root with `python -m opcuacertmanager`, or install it in editable mode (`pip install -e .`) and run the `opcuacertmanager` command. Visual Studio users can open `OPCUACertManager.slnx`; the startup file is `opcuacertmanager/__main__.py` with the repository root as the working directory. When you add or remove a file, update the item lists in `OPCUACertManager.pyproj`.

Settings and the recent-projects list live in the per-user data folder, not in the repository. Set `OPCUACERTMANAGER_HOME` to a temporary folder to start with clean settings.

## Repository layout

```text
opcuacertmanager/   application code (see docs/ARCHITECTURE.md)
  core/             certificate and project logic, no Tkinter
  ui/               Tkinter windows and dialogs; theme, widgets, context
    views/          one module per main-window screen
  utils/            configuration, user data folder, translations, export helpers
  locales/          en.json, es.json
tests/              pytest suite
docs/               user guide, batch CSV reference and sample, architecture, development, testing, roadmap, UI plan
.github/            GitHub Actions workflow (ruff + pytest on Linux and Windows)
```

## Testing

```bash
python -m pytest                     # all tests
python -m pytest tests/test_ca.py    # one file
python -m pytest -k batch            # tests whose name contains "batch"
python -m pytest --cov              # with coverage; fails below the minimum
```

The minimum total coverage is `fail_under` in `pyproject.toml` (75 %). CI checks it on Linux. Raise it when coverage grows; never lower it to make a change pass.

| File | Covers |
|---|---|
| `tests/test_ca.py` | CA profile, immutability, passwords, CRL, revocation, key permissions |
| `tests/test_certificates.py` | OPC UA profile (KeyUsage, EKU, SKI/AKI, URI), SAN validation, PEM/DER, encrypted keys, PFX, overwrite |
| `tests/test_batch_generator.py` | CSV validation, Excel BOM, duplicates, `Type` column routing, the documented sample file, file naming, logging, cancel, encrypted CA |
| `tests/test_project_manager.py` | Project structure, configuration, log, recent projects |
| `tests/test_utils.py` | Settings, user data folder and migration, translations, export helpers |
| `tests/test_ui_smoke.py` | Builds the windows, creates the CA, certificates, and a batch in the background, checks inline validation, the language rebuild, and theme switching, and revokes certificates with dialogs stubbed; skipped without a display |
| `tests/test_help.py` | Manual parsing and search, every internal link resolves, every screen and field has an F1 topic, every button label (English and Spanish) is explained in the manual of that language, and the help window |
| `tests/test_i18n.py` | Both locales have the same keys and placeholders, Spanish is translated, every `tr()` key exists, and no label is hard-coded in the UI |
| `tests/test_validation.py` | The form checks (names, URIs, host names, IP addresses, days) |
| `tests/test_inventory.py` | CA status, certificate counts, and expiring certificates |
| `tests/test_interop.py` | Opens a real OPC UA `SignAndEncrypt` session with `asyncua` using generated certificates, and checks that a revoked client is rejected; skipped if `asyncua` is not installed |

Rules for tests:

- Write files only under pytest's `tmp_path`. The autouse fixture in `tests/conftest.py` redirects `config.json` and `recent_projects.json` to a temporary folder so tests never touch your real settings.
- Run only the fast tests with `python -m pytest -m "not interop"`.
- Use the `project`, `ca_folder`, `ca_cert`, and `write_csv` fixtures instead of building projects by hand.
- On Linux without a desktop, run the UI tests with `xvfb-run -a python -m pytest`.
- Every bug fix needs a test that fails before the fix.

## Linting, formatting, and types

```bash
ruff check opcuacertmanager tests tools         # lint
ruff check --fix opcuacertmanager tests tools   # apply safe fixes
ruff format opcuacertmanager tests tools        # format the code
mypy                                            # type check opcuacertmanager and tools
mypy --platform win32                           # also check the Windows-only code paths
```

CI runs all four (the formatter with `--check`) and fails on any finding. The settings are in `pyproject.toml`:

- **Ruff lint rules:** pycodestyle (`E`, `W`), pyflakes (`F`), import order (`I`), bugbear (`B`), pyupgrade (`UP`), simplify (`SIM`), blind `except` (`BLE`), naming (`N`), comprehensions (`C4`), `PIE`, and Ruff's own rules (`RUF`). Line length (120) is left to the formatter.
- **mypy:** every function has type hints (`disallow_untyped_defs`), bodies are checked, and unused `# type: ignore` comments are errors. When an ignore is unavoidable, name the error code and say why on the same line.

## Coding conventions

- Python 3.14 syntax; type hints on every public function; English docstrings (Google style: `Args`, `Returns`, `Raises`).
- Use `pathlib.Path` for file paths and open text files with an explicit `encoding`.
- Keep Tkinter out of `opcuacertmanager/core` and `opcuacertmanager/utils`.
- Core functions that the UI calls return a result dictionary instead of raising (see [Architecture](ARCHITECTURE.md#design-rules)). Lower-level helpers raise `ValueError` or `FileExistsError` with a clear message.
- Validate user input in the core layer, not only in the UI.
- The user manual is `docs/USER_GUIDE.md` (and `docs/BATCH_CSV.md`) with a Spanish translation in `docs/es/`; the help window shows the one that matches the language setting. Change both languages in the same pull request. Every `##` and `###` heading of a translation is preceded by `<a id="<english-anchor>"></a>` so links and F1 topics work in both; `test_spanish_manual_has_the_same_topics_and_anchors` checks it. The sample CSV block in both batch references must match `docs/batch_certificates_example.csv`. When you add or rename a button, explain it there: `test_user_guide_documents_every_button` fails otherwise. Keep to the Markdown the help window renders: headings, paragraphs, lists, tables, code blocks, images, `code`, **bold**, and links.
- In `opcuacertmanager/ui`, take colours, fonts, and spacing from `theme.py` and use its named styles; never hard-code a colour or a font. Build forms with `widgets.Form`. To add a screen, subclass `views.base.View`, set `key`, `title_key`, `requires_ca`, and `help_anchor`, implement `build()`, and add it to the list of views in `CertApp.__init__()`; views talk to each other only through `AppContext` events.
- New user-visible text goes in both `opcuacertmanager/locales/en.json` and `opcuacertmanager/locales/es.json` under the same key.
- Never overwrite a file without the caller asking for it.
- When the batch CSV format changes, update `docs/batch_certificates_example.csv` and `docs/BATCH_CSV.md` together; `test_documented_example_mixes_servers_and_clients` imports the sample file.

## Git workflow

1. Branch from `Develop`: `feature/<topic>` or `fix/<topic>`.
2. Commit with [Conventional Commits](https://www.conventionalcommits.org/): `feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`.
3. Add your change to `## [Unreleased]` in `CHANGELOG.md`, then open a pull request into `Develop`. The GitHub Actions workflow must pass.
4. `Develop` is merged into `master` only for a release (see [Versioning and releases](#versioning-and-releases)).

Never commit private keys, generated certificates, project folders, or personal files such as `recent_projects.json`.

## Versioning and releases

The project uses [Semantic Versioning](https://semver.org/) (`MAJOR.MINOR.PATCH`) and a [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) `CHANGELOG.md`.

| Rule | Details |
|---|---|
| One source of truth | The version lives only in `opcuacertmanager/__version__.py`. `pyproject.toml` reads it at build time and the About dialog imports it. Never write it anywhere else. |
| Commits do not change the version | Between releases the version stays at the last released number. Each pull request adds its user-visible changes under `## [Unreleased]` in `CHANGELOG.md` (Added, Changed, Fixed, Removed, Security). |
| The version changes only at a release | A release is a merge of `Develop` into `master`, a version bump, and a Git tag `vX.Y.Z`. |
| Which number to raise | PATCH for bug fixes only; MINOR for new features or changes in behaviour; MAJOR for incompatible changes once 1.0.0 is out. While the major version is 0, a MINOR release may also contain breaking changes, listed in the changelog. |
| Milestones | Roadmap milestones are the planned MINOR versions (0.4.0, 0.5.0, ...). A milestone can ship in several releases if needed. |

Release steps:

1. On `Develop`, run `python tools/bump_version.py 0.3.0`. It writes the version to `opcuacertmanager/__version__.py`, renames `## [Unreleased]` to `## [0.3.0] - <today>`, and opens a new empty Unreleased section. It refuses a version that is not greater than the current one, or an empty Unreleased section.
2. Review the diff, commit it as `chore(release): 0.3.0`, and open a pull request from `Develop` into `master`.
3. After it is merged, tag the merge commit on `master` and push the tag:

```bash
git checkout master && git pull
git tag -a v0.3.0 -m "Version 0.3.0"
git push origin v0.3.0
```

4. Create a GitHub release from the tag with the changelog section as its notes. Publishing it starts the **Windows executable** workflow (`.github/workflows/release.yml`), which builds `OPCUACertManager-X.Y.Z-windows-x64.exe`, runs its self-test, and attaches it and its `.sha256` file to the release after a few minutes, together with a copy named `OPCUACertManager-windows-x64.exe` (and its `.sha256`) that the README's download link (`releases/latest/download/...`) points to. The workflow stops if the tag does not match the version in `opcuacertmanager/__version__.py`.

### Building the Windows executable

The executable is built with [PyInstaller](https://pyinstaller.org/) from `packaging/opcuacertmanager.spec`: one file, no console window, the brand icon, Windows version information, and the files read at run time (translations, theme images, the brand folder, both manuals, and the sample CSV) at the same relative paths as in the repository.

```powershell
pip install -r requirements-build.txt
pyinstaller --noconfirm --clean packaging/opcuacertmanager.spec
dist\OPCUACertManager.exe --self-test self-test.txt
Get-Content self-test.txt
```

`--self-test <file>` loads the translations, both manuals, the icon, and the theme, creates a project with a CA and a certificate in a temporary folder, opens the main window, and closes it; it writes the result to the file and exits with 0 when everything works. `tests/test_packaging.py` runs the same check without building. A folder given as the first argument (`OPCUACertManager.exe C:\Projects\PlantA`) opens that project directly.

To check a build before a release, run the **Windows executable** workflow by hand (**Actions → Windows executable → Run workflow**) and download the artifact. Pull requests that change `packaging/`, the requirements, or the workflow build it too.

### Refreshing the manual screenshots

The pictures in `docs/images/manual/en` and `docs/images/manual/es` come from `tools/take_screenshots.py`. It builds a demo project (two-level CA, a few server, client, and user certificates, one revoked, one about to expire) in a temporary folder, with the per-user data folder redirected there too, opens every screen in English and in Spanish, and saves one PNG per screen. Run it before a release whenever the UI changed, preferably on Windows so the pictures show the real fonts:

```powershell
python tools/take_screenshots.py                          # both languages, light theme
python tools/take_screenshots.py --only server batch      # only some pictures
python tools/take_screenshots.py --workdir C:\OPCUA-Demo   # nicer paths in the pictures (empty folder)
```

On Linux run it under `xvfb-run -a`. The manuals refer to the pictures by name, so keep the names when adding screens.

## Debugging

- Start the application under the debugger in Visual Studio or VS Code (module `opcuacertmanager`).
- To check a generated certificate: `openssl x509 -in cert.pem -text -noout` (add `-inform DER` for DER files).
- To check the chain and the CRL: `openssl verify -CAfile ca_cert.pem -crl_check -CRLfile ca_crl.pem cert.pem`.

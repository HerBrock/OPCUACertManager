# Development Guide

How to set up a development environment, run the tests, and contribute changes.

## Setup

```bash
git clone https://github.com/HerBrock/OPCUACertManager.git
cd OPCUACertManager
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1    Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
pip install pytest pytest-cov ruff
```

Run the application from the repository root with `python -m src`. Visual Studio users can open `OPCUACertManager.slnx`; the Python project's startup file is `src/ui/main_window.py` with the repository root as the working directory.

## Repository layout

```text
src/            application code (see docs/ARCHITECTURE.md)
  core/         certificate and project logic, no Tkinter
  ui/           Tkinter windows and dialogs
  utils/        configuration, translations, export helpers, logging
  locales/      en.json, es.json
tests/          pytest suite
docs/           user, architecture, development, roadmap, and UI documents
.github/        GitHub Actions workflow (ruff + pytest on Linux and Windows)
```

## Testing

```bash
python -m pytest                     # all tests
python -m pytest tests/test_ca.py    # one file
python -m pytest -k batch            # tests whose name contains "batch"
python -m pytest --cov=src --cov-report=term-missing
```

| File | Covers |
|---|---|
| `tests/test_ca.py` | CA creation, extensions, immutability, key permissions |
| `tests/test_certificates.py` | Server and client certificates: signature chain, EKU, SAN, PEM/DER, names, overwrite |
| `tests/test_batch_generator.py` | CSV validation, Excel BOM, duplicates, file naming, logging, cancel |
| `tests/test_project_manager.py` | Project structure, configuration, log, recent projects |
| `tests/test_utils.py` | Global config, translations (same keys in every locale), export helpers |
| `tests/test_ui_smoke.py` | Builds the Tkinter windows; skipped when no display is available |

Rules for tests:

- Write files only under pytest's `tmp_path`. The autouse fixture in `tests/conftest.py` redirects `config.json` and `proyectos_recientes.json` to a temporary folder so tests never touch your real settings.
- Use the `project`, `ca_folder`, `ca_cert`, and `write_csv` fixtures instead of building projects by hand.
- On Linux without a desktop, run the UI tests with `xvfb-run -a python -m pytest`.
- Every bug fix needs a test that fails before the fix.

## Linting

```bash
ruff check src tests          # rules: pyflakes (F), syntax errors (E9), import order (I)
ruff check --fix src tests    # apply safe fixes
```

The rule set is defined in `pyproject.toml` and is intentionally small; the [roadmap](ROADMAP.md) plans to widen it step by step.

## Coding conventions

- Python 3.14 syntax; type hints on every public function; English docstrings (Google style: `Args`, `Returns`, `Raises`).
- Use `pathlib.Path` for file paths and open text files with an explicit `encoding`.
- Keep Tkinter out of `src/core` and `src/utils`.
- Core functions that the UI calls return a result dictionary instead of raising (see [Architecture](ARCHITECTURE.md#design-rules)). Lower-level helpers raise `ValueError` or `FileExistsError` with a clear message.
- Validate user input in the core layer, not only in the UI.
- New user-visible text goes in both `src/locales/en.json` and `src/locales/es.json` under the same key.
- Never overwrite a file without the caller asking for it.

## Git workflow

1. Branch from `Develop`: `feature/<topic>` or `fix/<topic>`.
2. Commit with [Conventional Commits](https://www.conventionalcommits.org/): `feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`.
3. Open a pull request into `Develop`. The GitHub Actions workflow must pass.
4. `Develop` is merged into `master` for each release.

Never commit private keys, generated certificates, project folders, or personal files such as `proyectos_recientes.json`.

## Releasing

1. Update the version in `src/__version__.py`, `pyproject.toml` (`[project] version` and `[tool.commitizen] version`).
2. Move the `Unreleased` entries in `CHANGELOG.md` under the new version and date.
3. Merge `Develop` into `master`, then tag and push:

```bash
git tag -a v0.3.0 -m "Version 0.3.0"
git push origin v0.3.0
```

Versions follow [Semantic Versioning](https://semver.org/). While the major version is 0, minor versions may include breaking changes.

## Debugging

- Start the application under the debugger in Visual Studio or VS Code (module `src`).
- `src/utils/logger.py` provides `setup_logger(name, log_level, log_file)` for console and file logging.
- To check a generated certificate: `openssl x509 -in cert.pem -text -noout` (add `-inform DER` for DER files).

"""Tests for the version source of truth and the release helper."""

import datetime as dt
import re
from pathlib import Path

import pytest

from opcuacertmanager import __version__, __version_info__
from tools.bump_version import bump, parse_version, read_version

ROOT = Path(__file__).resolve().parent.parent


def test_version_is_semver_and_consistent():
    assert parse_version(__version__) == __version_info__
    assert read_version() == __version__


def test_changelog_has_unreleased_and_current_version():
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "## [Unreleased]" in changelog
    assert re.search(rf"^## \[{re.escape(__version__)}\] - \d{{4}}-\d{{2}}-\d{{2}}$", changelog, re.MULTILINE)


def test_pyproject_reads_version_from_source():
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert 'dynamic = ["version"]' in pyproject
    assert not re.search(r"^version = \"", pyproject, re.MULTILINE)
    assert 'version = {attr = "opcuacertmanager.__version__.__version__"}' in pyproject


@pytest.fixture
def release_files(tmp_path):
    version_file = tmp_path / "__version__.py"
    version_file.write_text('"""Doc."""\n\n__version__ = "0.2.0"\n', encoding="utf-8")
    changelog = tmp_path / "CHANGELOG.md"
    changelog.write_text(
        "# Changelog\n\n## [Unreleased]\n\n### Added\n\n- Thing.\n\n## [0.2.0] - 2026-09-10\n\n- Old.\n",
        encoding="utf-8",
    )
    return version_file, changelog


def test_bump_sets_version_and_dates_changelog(release_files):
    version_file, changelog = release_files
    bump("0.3.0", version_file, changelog, today=dt.date(2026, 12, 9))

    assert read_version(version_file) == "0.3.0"
    text = changelog.read_text(encoding="utf-8")
    assert "## [Unreleased]\n\n## [0.3.0] - 2026-12-09\n\n### Added\n\n- Thing." in text
    assert "## [0.2.0] - 2026-09-10" in text


@pytest.mark.parametrize("version", ["0.2.0", "0.1.9", "1.0", "v0.3.0", "0.3.0-rc1"])
def test_bump_rejects_bad_or_older_versions(release_files, version):
    version_file, changelog = release_files
    with pytest.raises(ValueError):
        bump(version, version_file, changelog)
    assert read_version(version_file) == "0.2.0"


def test_bump_rejects_empty_unreleased(release_files):
    version_file, changelog = release_files
    changelog.write_text("# Changelog\n\n## [Unreleased]\n\n## [0.2.0] - 2026-09-10\n", encoding="utf-8")
    with pytest.raises(ValueError, match="empty"):
        bump("0.3.0", version_file, changelog)

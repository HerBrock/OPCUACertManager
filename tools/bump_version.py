"""Prepare a release: set the version and close the changelog's Unreleased section.

Usage::

    python tools/bump_version.py 0.3.0

The script writes the new version to ``opcuacertmanager/__version__.py`` (the single
source of truth), renames ``## [Unreleased]`` in ``CHANGELOG.md`` to
``## [0.3.0] - <today>``, and adds a new empty ``## [Unreleased]`` section.
It does not commit or tag; see docs/DEVELOPMENT.md for the release steps.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION_FILE = ROOT / "opcuacertmanager" / "__version__.py"
CHANGELOG_FILE = ROOT / "CHANGELOG.md"

SEMVER = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
VERSION_LINE = re.compile(r'^__version__ = "([^"]+)"$', re.MULTILINE)
UNRELEASED = "## [Unreleased]"


def parse_version(text: str) -> tuple[int, int, int]:
    """Parse ``X.Y.Z`` into a tuple, raising ValueError for anything else."""
    match = SEMVER.match(text)
    if not match:
        raise ValueError(f"'{text}' is not a version of the form MAJOR.MINOR.PATCH")
    return tuple(int(part) for part in match.groups())  # type: ignore[return-value]


def read_version(version_file: Path = VERSION_FILE) -> str:
    """Return the version written in ``opcuacertmanager/__version__.py``."""
    match = VERSION_LINE.search(version_file.read_text(encoding="utf-8"))
    if not match:
        raise ValueError(f"No __version__ line found in {version_file}")
    return match.group(1)


def bump(
    new_version: str,
    version_file: Path = VERSION_FILE,
    changelog_file: Path = CHANGELOG_FILE,
    today: dt.date | None = None,
) -> None:
    """Set ``new_version`` and move the Unreleased changelog entries under it."""
    current = read_version(version_file)
    if parse_version(new_version) <= parse_version(current):
        raise ValueError(f"New version {new_version} must be greater than {current}")

    changelog = changelog_file.read_text(encoding="utf-8")
    if UNRELEASED not in changelog:
        raise ValueError(f"{changelog_file.name} has no '{UNRELEASED}' section")
    start = changelog.index(UNRELEASED) + len(UNRELEASED)
    next_section = changelog.find("\n## [", start)
    body = changelog[start:next_section if next_section != -1 else None]
    if not body.strip():
        raise ValueError("The Unreleased section is empty: nothing to release")

    date = (today or dt.date.today()).isoformat()
    changelog = changelog.replace(UNRELEASED, f"{UNRELEASED}\n\n## [{new_version}] - {date}", 1)
    changelog_file.write_text(changelog, encoding="utf-8")

    source = version_file.read_text(encoding="utf-8")
    version_file.write_text(
        VERSION_LINE.sub(f'__version__ = "{new_version}"', source, count=1), encoding="utf-8"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("version", help="new version, for example 0.3.0")
    args = parser.parse_args(argv)
    try:
        bump(args.version)
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(f"Version set to {args.version}. Review the diff, then follow the release steps.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

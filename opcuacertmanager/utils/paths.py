"""Locations of per-user application files.

Global settings (``config.json``) and the recent-projects list
(``recent_projects.json``) belong to the user, not to the installation,
so they live in the per-user configuration folder:

- Windows: ``%APPDATA%\\OPCUACertManager``
- macOS: ``~/Library/Application Support/OPCUACertManager``
- Linux and others: ``$XDG_CONFIG_HOME/opcuacertmanager`` (default ``~/.config``)

The environment variable ``OPCUACERTMANAGER_HOME`` overrides the folder.
Files left in the old locations by versions up to 0.2.x are copied on first use,
and files with the old Spanish names (up to 0.3.x) are renamed.
"""

from __future__ import annotations

import contextlib
import os
import shutil
import sys
from pathlib import Path

APP_DIR_NAME = "OPCUACertManager"

# Folders where versions up to 0.2.x stored these files.
_REPO_ROOT = Path(__file__).resolve().parents[2]
_LEGACY_LOCATIONS = {
    "config.json": [_REPO_ROOT / "config.json"],
    "recent_projects.json": [
        _REPO_ROOT / "src" / "proyectos_recientes.json",
        _REPO_ROOT / "proyectos_recientes.json",
    ],
}

# Files in the user data folder that versions up to 0.3.x named in Spanish.
_LEGACY_NAMES = {
    "recent_projects.json": "proyectos_recientes.json",
}


def user_data_dir() -> Path:
    """Return the per-user folder for application files (not created)."""
    override = os.environ.get("OPCUACERTMANAGER_HOME")
    if override:
        return Path(override)
    if sys.platform == "win32":
        base = os.environ.get("APPDATA")
        return (Path(base) if base else Path.home() / "AppData" / "Roaming") / APP_DIR_NAME
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_DIR_NAME
    base = os.environ.get("XDG_CONFIG_HOME")
    return (Path(base) if base else Path.home() / ".config") / APP_DIR_NAME.lower()


def user_file(name: str) -> Path:
    """Return the path of a per-user file, migrating a legacy copy if needed."""
    target = user_data_dir() / name
    old_name = _LEGACY_NAMES.get(name)
    if old_name and not target.exists() and (user_data_dir() / old_name).is_file():
        with contextlib.suppress(OSError):
            (user_data_dir() / old_name).rename(target)
    if not target.exists():
        for legacy in _LEGACY_LOCATIONS.get(name, []):
            if legacy.is_file():
                try:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(legacy, target)
                except OSError:
                    pass
                break
    return target

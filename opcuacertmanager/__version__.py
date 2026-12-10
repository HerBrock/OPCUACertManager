"""Version information for OPCUACertManager.

This file is the single source of truth for the version. ``pyproject.toml``
reads it at build time. Change it only when making a release, with
``python tools/bump_version.py X.Y.Z`` (see docs/DEVELOPMENT.md).
"""

__version__ = "0.4.0"
__version_info__ = tuple(int(part) for part in __version__.split("."))

"""
Global application settings.

Settings are stored in ``config.json`` in the per-user data folder
(see :mod:`opcuacertmanager.utils.paths`).
"""

import json
from pathlib import Path
from typing import Any

from opcuacertmanager.utils.paths import user_file

DEFAULT_CONFIG = {
    # Certificate defaults
    "country": "ES",
    "state": "Madrid",
    "locality": "Madrid",
    "organization": "MiEmpresa",
    "common_name_ca": "MiCA OPC UA",
    "common_name_server": "servidor-opcua.local",
    "common_name_client": "client1",
    "validity_days_ca": 3650,
    "validity_days_server": 365,
    "validity_days_client": 365,
    "key_size_ca": 2048,
    "key_size_server": 2048,
    "key_size_client": 2048,
    # v0.2.0: Global settings
    "theme": "system",  # "system", "light" or "dark"
    "language": "en",  # "en" or "es"
    "default_export_format": "PEM",  # "PEM" or "DER"
}


def detect_system_language(default: str = "en") -> str:
    """Return the operating-system language if a translation exists for it."""
    import locale

    locales_dir = Path(__file__).resolve().parent.parent / "locales"
    try:
        name = locale.getlocale()[0] or ""
    except ValueError:
        name = ""
    # Windows returns names such as "Spanish_Argentina"; POSIX returns "es_AR".
    aliases = {"spanish": "es", "english": "en"}
    code = aliases.get(name.split("_")[0].lower(), name.split("_")[0].lower()[:2])
    return code if code and (locales_dir / f"{code}.json").is_file() else default


def get_config_path() -> Path:
    """
    Get the path to the global config.json file.

    Returns:
        Path to config.json in the per-user data folder.
    """
    return user_file("config.json")


def load_config() -> dict[str, Any]:
    """
    Load global configuration from config.json.

    If the file doesn't exist or has errors, return default configuration.

    Returns:
        Dictionary with global configuration.
    """
    config_path = get_config_path()

    if not config_path.exists():
        config = DEFAULT_CONFIG.copy()
        config["language"] = detect_system_language()
        return config

    try:
        with open(config_path, encoding="utf-8") as f:
            data = json.load(f)

        if not isinstance(data, dict):
            return DEFAULT_CONFIG.copy()

        # Merge with defaults
        config = DEFAULT_CONFIG.copy()
        config.update(data)
        return config

    except (OSError, ValueError):
        return DEFAULT_CONFIG.copy()


def save_config(config: dict[str, Any]) -> None:
    """
    Save global configuration to config.json.

    Parameters:
        config: Dictionary with configuration to save.
    """
    config_path = get_config_path()
    config_path.parent.mkdir(parents=True, exist_ok=True)

    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)


def get_theme() -> str:
    """
    Get current theme setting.

    Returns:
        "light" or "dark"
    """
    config = load_config()
    return str(config.get("theme", "light"))


def get_language() -> str:
    """
    Get current language setting.

    Returns:
        Language code (e.g., "en", "es")
    """
    config = load_config()
    return str(config.get("language", "en"))


def get_export_format() -> str:
    """
    Get default export format setting.

    Returns:
        "PEM" or "DER"
    """
    config = load_config()
    return str(config.get("default_export_format", "PEM"))

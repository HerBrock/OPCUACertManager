"""
Module to manage OPC UA Certificate Projects.

A project is a folder with a specific structure:
- project_config.json: Project-specific configuration (paths, defaults).
- certificate_log.csv: Log of all certificates generated in this project.
- certs/ca/, certs/server/, certs/client/: Certificate folders.

This module provides functions to:
- Create a new project structure.
- Load/save project configuration.
- Log certificate generation to CSV (with full details).
- Validate if a folder is a valid project.
- Manage recent projects list (recent_projects.json).
- Upgrade projects made by versions up to 0.3.x, whose files had Spanish names.
- Check if a valid CA exists for the project.
"""

import csv
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from opcuacertmanager.utils.paths import user_file

# ============================================================
# Constants and Defaults
# ============================================================

# Default configuration for a new project
DEFAULT_PROJECT_CONFIG = {
    "project_name": "",
    "created_at": "",
    "ca_folder": "certs/ca",
    "server_folder": "certs/server",
    "client_folder": "certs/client",
    "user_folder": "certs/user",
    # Default certificate parameters (can be overridden per project)
    "country": "ES",
    "state": "Madrid",
    "locality": "Madrid",
    "organization": "MiEmpresa",
    "common_name_ca": "MiCA OPC UA",
    "common_name_server": "servidor-opcua.local",
    "common_name_client": "client1",
    "common_name_user": "operator",
    "validity_days_ca": 3650,
    "validity_days_server": 365,
    "validity_days_client": 365,
    "validity_days_user": 365,
}

# CSV header for certificate log (Phase 3.1: Full details)
CERT_LOG_HEADER = [
    "timestamp",
    "certificate_name",
    "certificate_type",  # "ca", "server", "client", "user"
    "file_path",
    "expires_at",  # ISO format
    "subject",  # Full subject string
    "issuer",  # Full issuer string
    "status",  # "created", "revoked", "deleted"
]

# File names inside a project folder.
PROJECT_CONFIG_FILE = "project_config.json"
CERT_LOG_FILE = "certificate_log.csv"

# Names used by versions up to 0.3.x, upgraded automatically on first use.
LEGACY_PROJECT_CONFIG_FILE = "config_proyecto.json"
LEGACY_CERT_LOG_FILE = "registro_certificados.csv"
LEGACY_CERT_LOG_HEADER = [
    "timestamp",
    "nombre_certificado",
    "tipo",
    "ruta_completa",
    "fecha_expiracion",
    "sujeto",
    "emisor",
    "estado",
]

# Maximum number of recent projects to keep
MAX_RECENT_PROJECTS = 10


# ============================================================
# Helper Functions - Paths
# ============================================================


def get_recent_projects_path() -> Path:
    """
    Return the path to recent_projects.json in the per-user data folder.
    """
    return user_file("recent_projects.json")


def get_project_config_path(project_folder: str | Path) -> Path:
    """
    Return the path to project_config.json within a project folder.
    """
    upgrade_project_files(project_folder)
    return Path(project_folder) / PROJECT_CONFIG_FILE


def get_project_log_path(project_folder: str | Path) -> Path:
    """
    Return the path to certificate_log.csv within a project folder.
    """
    upgrade_project_files(project_folder)
    return Path(project_folder) / CERT_LOG_FILE


def upgrade_project_files(project_folder: str | Path) -> bool:
    """
    Rename the files of a project made by version 0.3.x or earlier.

    ``config_proyecto.json`` becomes ``project_config.json`` and
    ``registro_certificados.csv`` becomes ``certificate_log.csv`` with an
    English header; the log rows are kept unchanged. A file is only renamed
    when the new name does not exist yet, so the upgrade runs once and never
    overwrites data. Errors (for example a read-only folder) leave the old
    files in place.

    Returns:
        True if any file was upgraded.
    """
    project_path = Path(project_folder)
    upgraded = False
    try:
        old_config = project_path / LEGACY_PROJECT_CONFIG_FILE
        new_config = project_path / PROJECT_CONFIG_FILE
        if old_config.is_file() and not new_config.exists():
            old_config.rename(new_config)
            upgraded = True

        old_log = project_path / LEGACY_CERT_LOG_FILE
        new_log = project_path / CERT_LOG_FILE
        if old_log.is_file() and not new_log.exists():
            lines = old_log.read_text(encoding="utf-8").splitlines(keepends=True)
            if lines and next(csv.reader([lines[0]]), []) == LEGACY_CERT_LOG_HEADER:
                lines[0] = ",".join(CERT_LOG_HEADER) + "\r\n"
            new_log.write_text("".join(lines), encoding="utf-8", newline="")
            old_log.unlink()
            upgraded = True
    except OSError:
        pass
    return upgraded


# ============================================================
# Project Structure Functions
# ============================================================


def create_project_structure(
    project_folder: str | Path,
    project_name: str,
) -> Path:
    """
    Create a new project folder with the required structure.

    Creates:
    - Project folder
    - project_config.json with default values
    - certificate_log.csv with header
    - certs/ca/, certs/server/, certs/client/ subfolders

    Parameters:
        project_folder: Path where the project will be created.
        project_name: Name of the project (stored in config).

    Returns:
        Path to the created project folder.

    Raises:
        FileExistsError: If the project folder already exists.
    """
    project_path = Path(project_folder).resolve()

    # Check if project already exists
    if project_path.exists():
        raise FileExistsError(f"Project folder already exists: {project_path}")

    # Create project folder
    project_path.mkdir(parents=True, exist_ok=False)

    # Create certificate subfolders
    (project_path / "certs" / "ca").mkdir(parents=True, exist_ok=True)
    (project_path / "certs" / "server").mkdir(parents=True, exist_ok=True)
    (project_path / "certs" / "client").mkdir(parents=True, exist_ok=True)
    (project_path / "certs" / "user").mkdir(parents=True, exist_ok=True)

    # Create project_config.json
    config = DEFAULT_PROJECT_CONFIG.copy()
    config["project_name"] = project_name
    config["created_at"] = datetime.now(UTC).isoformat()

    config_path = get_project_config_path(project_path)
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)

    # Create certificate_log.csv with header
    log_path = get_project_log_path(project_path)
    with open(log_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(CERT_LOG_HEADER)

    return project_path


def is_valid_project(project_folder: str | Path) -> bool:
    """
    Check if a folder is a valid OPC UA Certificate project.

    A valid project must have:
    - project_config.json
    - certificate_log.csv
    - certs/ca/, certs/server/, certs/client/ folders

    Parameters:
        project_folder: Path to the folder to check.

    Returns:
        True if the folder is a valid project, False otherwise.
    """
    project_path = Path(project_folder)

    if not project_path.exists() or not project_path.is_dir():
        return False

    # Check required files
    if not get_project_config_path(project_path).exists():
        return False
    if not get_project_log_path(project_path).exists():
        return False

    # Check required folders
    if not (project_path / "certs" / "ca").is_dir():
        return False
    if not (project_path / "certs" / "server").is_dir():
        return False
    return (project_path / "certs" / "client").is_dir()


def get_ca_folder(project_folder: str | Path) -> Path:
    """
    Return the CA folder of a project.

    Uses ``ca_folder`` from ``project_config.json``. Relative paths are
    resolved against the project folder; absolute paths are used as-is.
    """
    project_path = Path(project_folder)
    ca_folder = Path(load_project_config(project_path).get("ca_folder") or "certs/ca")
    return ca_folder if ca_folder.is_absolute() else project_path / ca_folder


def has_valid_ca(project_folder: str | Path) -> bool:
    """
    Check if a project has a CA (both ca_key.pem and ca_cert.pem exist).

    The CA folder is read from the project configuration (``ca_folder``).

    Parameters:
        project_folder: Path to the project folder.

    Returns:
        True if CA files exist, False otherwise.
    """
    ca_folder = get_ca_folder(project_folder)
    return (ca_folder / "ca_key.pem").is_file() and (ca_folder / "ca_cert.pem").is_file()


# ============================================================
# Project Configuration Functions
# ============================================================


def load_project_config(project_folder: str | Path) -> dict[str, Any]:
    """
    Load project configuration from project_config.json.

    If the file does not exist or has errors, return default configuration.

    Parameters:
        project_folder: Path to the project folder.

    Returns:
        Dictionary with project configuration.
    """
    config_path = get_project_config_path(project_folder)

    if not config_path.exists():
        return DEFAULT_PROJECT_CONFIG.copy()

    try:
        with open(config_path, encoding="utf-8") as f:
            data = json.load(f)

        if not isinstance(data, dict):
            return DEFAULT_PROJECT_CONFIG.copy()

        # Merge with defaults in case some keys are missing
        config = DEFAULT_PROJECT_CONFIG.copy()
        config.update(data)
        return config

    except (OSError, ValueError):
        return DEFAULT_PROJECT_CONFIG.copy()


def save_project_config(
    project_folder: str | Path,
    config: dict[str, Any],
) -> None:
    """
    Save project configuration to project_config.json.

    Parameters:
        project_folder: Path to the project folder.
        config: Dictionary with configuration to save.
    """
    config_path = get_project_config_path(project_folder)

    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)


# ============================================================
# Certificate Logging Functions (Phase 3.1: Enhanced)
# ============================================================


def log_certificate(
    project_folder: str | Path,
    certificate_name: str,
    certificate_type: str,
    file_path: str,
    expires_at: str,
    subject: str,
    issuer: str,
    status: str = "created",
) -> None:
    """
    Log a certificate generation event to certificate_log.csv.

    Phase 3.1 enhancement: Now includes full details (expiration, subject, issuer, status).

    Parameters:
        project_folder: Path to the project folder.
        certificate_name: Name of the certificate (e.g., "ca_cert", "server_cert_001").
        certificate_type: Type of certificate ("ca", "server", "client", "user").
        file_path: Full path where the certificate was saved.
        expires_at: Expiration date of the certificate (ISO format).
        subject: Full subject string.
        issuer: Full issuer string.
        status: Status of the operation ("created", "updated", "skipped", "error", "deleted").
    """
    log_path = get_project_log_path(project_folder)

    timestamp = datetime.now(UTC).isoformat()

    with open(log_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                timestamp,
                certificate_name,
                certificate_type,
                file_path,
                expires_at,
                subject,
                issuer,
                status,
            ]
        )


def get_certificate_log(
    project_folder: str | Path,
) -> list[dict[str, str]]:
    """
    Read the certificate log from certificate_log.csv.

    Parameters:
        project_folder: Path to the project folder.

    Returns:
        List of dictionaries, one per row in the CSV.
    """
    log_path = get_project_log_path(project_folder)

    if not log_path.exists():
        return []

    with open(log_path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return list(reader)


def export_log_to_csv(
    project_folder: str | Path,
    output_path: str | Path,
) -> None:
    """
    Export the certificate log to a CSV file at the specified location.

    Parameters:
        project_folder: Path to the project folder.
        output_path: Path where the exported CSV will be saved.
    """
    log_data = get_certificate_log(project_folder)

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CERT_LOG_HEADER)
        writer.writeheader()
        writer.writerows(log_data)


def mark_certificate_as_deleted(
    project_folder: str | Path,
    cert_name: str,
) -> None:
    """
    Mark a certificate as deleted in the log (without removing the historical record).

    Parameters:
        project_folder: Path to the project folder.
        cert_name: Name of the certificate to mark as deleted.
    """
    log_path = get_project_log_path(project_folder)

    if not log_path.exists():
        return

    # Read all log entries
    entries = get_certificate_log(project_folder)

    # Find the most recent entry for this certificate and mark it as deleted
    for entry in reversed(entries):
        if entry["certificate_name"] == cert_name:
            # Add a new entry marking it as deleted
            log_certificate(
                project_folder=project_folder,
                certificate_name=cert_name,
                certificate_type=entry["certificate_type"],
                file_path=entry["file_path"],
                expires_at=entry["expires_at"],
                subject=entry["subject"],
                issuer=entry["issuer"],
                status="deleted",
            )
            break


# ============================================================
# File Existence Validation (Phase 3.2)
# ============================================================


def check_certificate_exists(certificate_path: str | Path) -> bool:
    """
    Check if a certificate file already exists.

    Phase 3.2: Used to validate before creating certificates.

    Parameters:
        certificate_path: Path to the certificate file.

    Returns:
        True if the file exists, False otherwise.
    """
    return Path(certificate_path).exists()


# ============================================================
# Recent Projects Management Functions
# ============================================================


def load_recent_projects() -> list[dict[str, str]]:
    """
    Load the list of recent projects from recent_projects.json.

    Returns:
        List of dictionaries with keys:
        - "path": Absolute path to the project folder.
        - "name": Project name (from project_config.json).
        - "last_opened": ISO timestamp of when it was last opened.

        If the file does not exist or has errors, returns an empty list.
    """
    recent_path = get_recent_projects_path()

    if not recent_path.exists():
        return []

    try:
        with open(recent_path, encoding="utf-8") as f:
            data = json.load(f)

        if not isinstance(data, list):
            return []

        # Validate each entry has required fields
        valid_entries = []
        for entry in data:
            if isinstance(entry, dict) and "path" in entry and "name" in entry:
                valid_entries.append(entry)

        return valid_entries

    except (OSError, ValueError):
        return []


def save_recent_projects(projects: list[dict[str, str]]) -> None:
    """
    Save the list of recent projects to recent_projects.json.

    Parameters:
        projects: List of project dictionaries to save.
    """
    recent_path = get_recent_projects_path()
    recent_path.parent.mkdir(parents=True, exist_ok=True)

    with open(recent_path, "w", encoding="utf-8") as f:
        json.dump(projects, f, indent=2, ensure_ascii=False)


def add_recent_project(project_folder: str | Path) -> dict[str, str]:
    """
    Add or update a project in the recent projects list.

    - If the project already exists in the list, update its timestamp and move it to the top.
    - If it's new, add it to the top of the list.
    - Limit the list to MAX_RECENT_PROJECTS entries.

    Parameters:
        project_folder: Path to the project folder.

    Returns:
        The project entry dictionary that was added/updated.
    """
    project_path = Path(project_folder).resolve()

    # Load project name from config
    config = load_project_config(project_path)
    project_name = config.get("project_name", project_path.name)

    # Load current list
    recent = load_recent_projects()

    # Remove existing entry with same path (if any)
    recent = [entry for entry in recent if entry.get("path") != str(project_path)]

    # Create new entry
    new_entry = {
        "path": str(project_path),
        "name": project_name,
        "last_opened": datetime.now(UTC).isoformat(),
    }

    # Insert at the top
    recent.insert(0, new_entry)

    # Limit to MAX_RECENT_PROJECTS
    recent = recent[:MAX_RECENT_PROJECTS]

    # Save updated list
    save_recent_projects(recent)

    return new_entry


def remove_recent_project(project_folder: str | Path) -> None:
    """
    Remove a project from the recent projects list.

    Parameters:
        project_folder: Path to the project folder.
    """
    project_path = str(Path(project_folder).resolve())

    recent = load_recent_projects()
    recent = [entry for entry in recent if entry.get("path") != project_path]

    save_recent_projects(recent)


def clean_invalid_recent_projects() -> list[str]:
    """
    Remove projects from the recent list that no longer exist or are invalid.

    Returns:
        List of paths that were removed.
    """
    recent = load_recent_projects()

    valid_entries = []
    removed_paths = []

    for entry in recent:
        project_path = entry.get("path", "")
        if project_path and is_valid_project(project_path):
            valid_entries.append(entry)
        else:
            removed_paths.append(project_path)

    # Save only valid entries
    save_recent_projects(valid_entries)

    return removed_paths


def get_recent_project_paths() -> list[str]:
    """
    Get a simple list of recent project paths (for quick access).

    Returns:
        List of absolute paths to recent projects.
    """
    recent = load_recent_projects()
    return [entry.get("path", "") for entry in recent if entry.get("path")]

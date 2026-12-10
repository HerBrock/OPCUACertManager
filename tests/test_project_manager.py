"""Tests for opcuacertmanager.core.project_manager."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from opcuacertmanager.core import project_manager as pm
from opcuacertmanager.core.ca import create_ca


def test_create_project_structure(project: Path) -> None:
    assert pm.is_valid_project(project)
    for sub in ("ca", "server", "client"):
        assert (project / "certs" / sub).is_dir()
    config = pm.load_project_config(project)
    assert config["project_name"] == "Test Project"
    assert config["created_at"]
    assert pm.get_certificate_log(project) == []


def test_create_project_refuses_existing_folder(project: Path) -> None:
    with pytest.raises(FileExistsError):
        pm.create_project_structure(project, "again")


@pytest.mark.parametrize(
    "missing",
    ["project_config.json", "certificate_log.csv", "certs/ca", "certs/server", "certs/client"],
)
def test_is_valid_project_detects_missing_parts(project: Path, missing: str) -> None:
    target = project / missing
    shutil.rmtree(target) if target.is_dir() else target.unlink()
    assert not pm.is_valid_project(project)


def test_is_valid_project_rejects_missing_folder(tmp_path: Path) -> None:
    assert not pm.is_valid_project(tmp_path / "nope")


def test_has_valid_ca(project: Path, ca_folder: Path) -> None:
    assert pm.has_valid_ca(project)
    (ca_folder / "ca_key.pem").unlink()
    assert not pm.has_valid_ca(project)


def test_has_valid_ca_uses_configured_folder(project: Path, tmp_path: Path) -> None:
    custom = tmp_path / "external_ca"
    config = pm.load_project_config(project)
    config["ca_folder"] = str(custom)
    pm.save_project_config(project, config)
    assert not pm.has_valid_ca(project)

    create_ca(custom)
    assert pm.has_valid_ca(project)
    assert pm.get_ca_folder(project) == custom


def test_corrupt_project_config_falls_back_to_defaults(project: Path) -> None:
    pm.get_project_config_path(project).write_text("{not json", encoding="utf-8")
    assert pm.load_project_config(project)["ca_folder"] == "certs/ca"


def test_log_round_trip_and_export(project: Path, tmp_path: Path) -> None:
    pm.log_certificate(project, "srv", "server", "/x/srv.pem", "2030-01-01T00:00:00+00:00", "CN=srv", "CN=CA")
    pm.mark_certificate_as_deleted(project, "srv")
    entries = pm.get_certificate_log(project)
    assert [entry["status"] for entry in entries] == ["created", "deleted"]
    assert entries[0]["subject"] == "CN=srv"

    export = tmp_path / "out" / "log.csv"
    pm.export_log_to_csv(project, export)
    assert export.read_text(encoding="utf-8").splitlines()[0].split(",") == pm.CERT_LOG_HEADER


def test_recent_projects(tmp_path: Path) -> None:
    projects = [pm.create_project_structure(tmp_path / f"p{index}", f"P{index}") for index in range(12)]
    for path in projects:
        pm.add_recent_project(path)

    recent = pm.load_recent_projects()
    assert len(recent) == pm.MAX_RECENT_PROJECTS
    assert recent[0]["name"] == "P11"

    pm.add_recent_project(projects[5])
    assert pm.load_recent_projects()[0]["name"] == "P5"

    shutil.rmtree(projects[5])
    assert pm.clean_invalid_recent_projects() == [str(projects[5])]
    assert str(projects[5]) not in pm.get_recent_project_paths()

    pm.remove_recent_project(projects[11])
    assert str(projects[11]) not in pm.get_recent_project_paths()


def test_corrupt_recent_projects_file(isolated_app_files: Path) -> None:
    pm.get_recent_projects_path().write_text(json.dumps({"not": "a list"}), encoding="utf-8")
    assert pm.load_recent_projects() == []


def _make_legacy_project(folder: Path) -> None:
    """Write a project as version 0.3.x left it, with Spanish file names."""
    for sub in ("ca", "server", "client"):
        (folder / "certs" / sub).mkdir(parents=True)
    (folder / pm.LEGACY_PROJECT_CONFIG_FILE).write_text(
        json.dumps({"project_name": "Old Plant", "organization": "Planta"}), encoding="utf-8"
    )
    (folder / pm.LEGACY_CERT_LOG_FILE).write_text(
        ",".join(pm.LEGACY_CERT_LOG_HEADER)
        + "\r\n"
        + '2026-01-01T00:00:00+00:00,srv,server,C:\\certs\\srv.pem,2027-01-01,"CN=srv, O=Planta",CN=CA,created\r\n',
        encoding="utf-8",
    )


def test_legacy_project_is_upgraded(tmp_path: Path) -> None:
    folder = tmp_path / "old"
    _make_legacy_project(folder)

    assert pm.is_valid_project(folder)
    assert not (folder / pm.LEGACY_PROJECT_CONFIG_FILE).exists()
    assert not (folder / pm.LEGACY_CERT_LOG_FILE).exists()
    assert pm.load_project_config(folder)["project_name"] == "Old Plant"
    entries = pm.get_certificate_log(folder)
    assert entries == [
        {
            "timestamp": "2026-01-01T00:00:00+00:00",
            "certificate_name": "srv",
            "certificate_type": "server",
            "file_path": "C:\\certs\\srv.pem",
            "expires_at": "2027-01-01",
            "subject": "CN=srv, O=Planta",
            "issuer": "CN=CA",
            "status": "created",
        }
    ]

    pm.log_certificate(folder, "cli", "client", "cli.pem", "2027-01-01", "CN=cli", "CN=CA")
    assert [entry["certificate_name"] for entry in pm.get_certificate_log(folder)] == ["srv", "cli"]


def test_upgrade_never_overwrites_new_files(tmp_path: Path) -> None:
    folder = tmp_path / "both"
    _make_legacy_project(folder)
    (folder / pm.PROJECT_CONFIG_FILE).write_text(json.dumps({"project_name": "New"}), encoding="utf-8")

    pm.upgrade_project_files(folder)

    assert pm.load_project_config(folder)["project_name"] == "New"
    assert (folder / pm.LEGACY_PROJECT_CONFIG_FILE).exists()
    assert (folder / pm.CERT_LOG_FILE).exists()
    assert not pm.upgrade_project_files(folder)

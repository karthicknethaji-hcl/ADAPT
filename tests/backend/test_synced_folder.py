"""The synced-folder warning. Requirement: FND-15 (atomic writes) in story S-F6.

Nethaji confirmed the repository is not synced. These tests check the heuristic and that the
warning fires once and names the matched folder, never the full path.
"""

import logging
from pathlib import Path

import pytest

from app.main import create_app
from app.synced_folder import synced_folder_hint, warn_if_synced
from tests.backend.helpers import make_settings


@pytest.mark.parametrize(
    ("folder", "expected"),
    [
        ("OneDrive", "OneDrive"),
        ("OneDrive - Contoso", "OneDrive"),
        ("onedrive", "OneDrive"),
        ("Dropbox", "Dropbox"),
        ("Dropbox (Personal)", "Dropbox"),
        ("Google Drive", "Google Drive"),
        ("GoogleDrive", "Google Drive"),
        ("iCloudDrive", "iCloud Drive"),
        ("iCloud Drive", "iCloud Drive"),
        ("Box", "Box"),
        ("Box Sync", "Box"),
    ],
)
def test_FND15_a_folder_named_for_a_sync_client_is_recognised(
    tmp_path: Path, folder: str, expected: str
) -> None:
    assert synced_folder_hint(tmp_path / folder / "project" / "data", {}) == expected


@pytest.mark.parametrize("folder", ["data", "Boxes", "mybox", "Documents", "drive", "cloud"])
def test_FND15_an_ordinary_folder_is_not_flagged(tmp_path: Path, folder: str) -> None:
    assert synced_folder_hint(tmp_path / folder / "data", {}) is None


def test_FND15_a_folder_under_a_onedrive_root_variable_is_recognised(tmp_path: Path) -> None:
    root = tmp_path / "corporate-files"
    environ = {"OneDriveCommercial": str(root)}
    assert synced_folder_hint(root / "deep" / "data", environ) == "OneDriveCommercial"
    assert synced_folder_hint(root, environ) == "OneDriveCommercial"
    assert synced_folder_hint(tmp_path / "elsewhere" / "data", environ) is None


def test_FND15_an_empty_root_variable_is_ignored(tmp_path: Path) -> None:
    assert synced_folder_hint(tmp_path / "data", {"OneDrive": "", "OneDriveConsumer": ""}) is None


def test_FND15_the_warning_names_the_client_and_never_the_path(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / "OneDrive - Contoso" / "data"
    with caplog.at_level(logging.WARNING, logger="app.synced_folder"):
        warn_if_synced(path, {})
    assert len(caplog.records) == 1
    message = caplog.records[0].getMessage()
    assert "synced folder" in message
    assert "OneDrive" in message
    assert str(tmp_path) not in message


def test_FND15_no_warning_for_an_ordinary_folder(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="app.synced_folder"):
        warn_if_synced(tmp_path / "data", {})
    assert caplog.records == []


def test_FND15_create_app_warns_when_data_dir_is_in_a_synced_folder(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    settings = make_settings(data_dir=tmp_path / "Dropbox" / "data")
    with caplog.at_level(logging.WARNING, logger="app.synced_folder"):
        create_app(settings)
    assert [record.getMessage() for record in caplog.records if "Dropbox" in record.getMessage()]


def test_FND15_create_app_is_quiet_for_an_ordinary_data_dir(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="app.synced_folder"):
        create_app(make_settings(data_dir=tmp_path / "data"))
    assert caplog.records == []

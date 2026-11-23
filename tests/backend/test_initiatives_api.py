"""Tests for the initiatives API behind Home (spec 03 HOM-02 to HOM-12; spec 10 section 5.5; stories
H1 to H6 and R1; M2 change request gap 13). Test data is synthetic."""

import time
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import create_app
from loaders.reference_loader import ReferenceLoader
from loaders.reference_manifest import INITIATIVE_ID, Manifest
from repository.json_store import JsonFileRepository
from tests.backend.helpers import loopback_client, make_settings, sequential_ids, ticking_clock
from tests.backend.reference_fixture import write_demo_folder

ORIGIN = {"Origin": "http://localhost:5173"}  # what the app's own page sends on PATCH and DELETE


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    return tmp_path / "data"


@pytest.fixture
def repository(data_dir: Path) -> JsonFileRepository:
    return JsonFileRepository(data_dir, clock=ticking_clock(), new_id=sequential_ids())


def _app(data_dir: Path, demo: Path | None = None, **options: Any) -> FastAPI:
    settings = make_settings(data_dir=data_dir, demo_data_dir=demo or data_dir.parent / "no-demo")
    return create_app(settings, **options)


def _client(data_dir: Path) -> TestClient:
    return loopback_client(_app(data_dir, load_reference=False))


def _load_reference(data_dir: Path, tmp_path: Path) -> Manifest:
    folder, manifest = write_demo_folder(tmp_path / "demo")
    ReferenceLoader(data_dir, folder, manifest=manifest, clock=ticking_clock()).ensure()
    return manifest


def _wait_for_the_load(client: TestClient, seconds: float = 30.0) -> dict[str, Any]:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        body: dict[str, Any] = client.get("/api/initiatives").json()
        if body["reference"]["state"] not in ("idle", "loading"):
            return body
        time.sleep(0.05)
    raise AssertionError("the reference load did not finish")


# --- GET: the list ------------------------------------------------------------------------------


def test_H1_with_no_initiative_the_list_is_empty_and_the_reference_load_is_idle(
    data_dir: Path,
) -> None:
    body = _client(data_dir).get("/api/initiatives").json()
    assert body["initiatives"] == [] and body["unreadable"] == []
    assert body["reference"] == {
        "state": "idle",
        "step": None,
        "steps_done": 0,
        "steps_total": 0,
        "message": None,
        "problems": [],
    }


def test_H2_blanks_are_null_never_zero_in_the_payload(
    data_dir: Path, repository: JsonFileRepository
) -> None:
    repository.create_initiative("Synthetic new")
    entry = _client(data_dir).get("/api/initiatives").json()["initiatives"][0]
    assert entry["open_items"] is None and entry["deliverables"] == 0
    assert entry["industry"] is None and entry["badge"] is None and entry["load"] is None
    assert entry["has_map"] is False
    assert entry["phases"] == ["current", "todo", "todo", "todo", "todo"]
    assert entry["next"] == "Generate the capability map" and entry["attention"] is None


def test_H6_the_reference_initiative_is_in_the_list_flagged_and_protected(
    data_dir: Path, tmp_path: Path
) -> None:
    _load_reference(data_dir, tmp_path)
    client = _client(data_dir)
    entry = client.get("/api/initiatives").json()["initiatives"][0]
    assert entry["id"] == INITIATIVE_ID and entry["name"] == "SWIFT PTW"
    assert entry["badge"] == "reference" and entry["protected"] is True
    assert entry["has_map"] is True
    assert entry["phases"] == ["supplied", "current", "todo", "todo", "todo"]
    assert entry["next"] == entry["attention"] == "Confirm the baseline"
    assert entry["industry"] == "Manufacturing"
    # M9: one count. The 3 stored open items and the computed ones (Role Gap, Not Evidenced and the
    # like) are all listed on the Gaps and Questions tab, and Home gives that number.
    listed = client.get(f"/api/initiatives/{INITIATIVE_ID}/discover/gaps").json()["items"]
    assert entry["open_items"] == len(listed) >= 3
    assert entry["load"] == {"state": "loaded", "problems": []}


def test_spec03_an_initiative_that_cannot_be_read_is_listed_apart_with_its_folder_and_reason(
    data_dir: Path, repository: JsonFileRepository
) -> None:
    good = repository.create_initiative("Synthetic good")
    bad = data_dir / "initiatives" / "ini-0000ffff"
    bad.mkdir(parents=True)
    (bad / "initiative.json").write_text("{ not json", encoding="utf-8")
    body = _client(data_dir).get("/api/initiatives").json()
    assert [entry["id"] for entry in body["initiatives"]] == [good.id]
    assert body["unreadable"][0]["folder"] == "ini-0000ffff"
    assert "initiative.json" in body["unreadable"][0]["path"]
    assert "not valid JSON" in body["unreadable"][0]["reason"]


def test_spec03_a_data_folder_that_cannot_be_read_is_an_error_that_names_the_path_and_says_retry(
    data_dir: Path,
) -> None:
    data_dir.mkdir(parents=True)
    (data_dir / "initiatives").write_text("a file where a folder should be", encoding="utf-8")
    response = _client(data_dir).get("/api/initiatives")
    assert response.status_code == 503
    detail = response.json()["detail"]
    assert "could not read the data folder" in detail and "initiatives" in detail
    assert "Retry" in detail and "Nothing was changed" in detail


# --- Start-up: the reference load (R1, spec 10 section 5.5) -------------------------------------


def test_R1_start_up_loads_the_reference_initiative_in_the_background_and_reports_it(
    data_dir: Path, tmp_path: Path
) -> None:
    folder, manifest = write_demo_folder(tmp_path / "demo")
    app = _app(data_dir, folder, reference_manifest=manifest)
    with loopback_client(app) as client:
        body = _wait_for_the_load(client)
    assert body["reference"]["state"] == "loaded" and body["reference"]["problems"] == []
    assert [entry["id"] for entry in body["initiatives"]] == [INITIATIVE_ID]


def test_R1_start_up_with_the_file_missing_says_which_file_and_where_to_place_it(
    data_dir: Path, tmp_path: Path
) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    with loopback_client(_app(data_dir, empty)) as client:
        body = _wait_for_the_load(client)
    assert body["reference"]["state"] == "file_missing"
    message = body["reference"]["message"]
    assert "WS1_AsIsProcessMap_RoleMatrix.html" in message and "Place" in message
    assert body["initiatives"] == []  # Home shows the empty state plus this message


def test_R1_start_up_with_a_changed_file_says_so_and_creates_nothing(
    data_dir: Path, tmp_path: Path
) -> None:
    folder, manifest = write_demo_folder(tmp_path / "demo")
    path = folder / manifest.file_name
    path.write_bytes(path.read_bytes() + b" ")
    with loopback_client(_app(data_dir, folder, reference_manifest=manifest)) as client:
        body = _wait_for_the_load(client)
    assert body["reference"]["state"] == "failed"
    assert manifest.file_sha256 in body["reference"]["message"]
    assert body["initiatives"] == []


def test_R1_start_up_with_an_incomplete_load_lists_the_difference(
    data_dir: Path, tmp_path: Path
) -> None:
    folder, manifest = write_demo_folder(tmp_path / "demo", with_source_files=False)
    with loopback_client(_app(data_dir, folder, reference_manifest=manifest)) as client:
        body = _wait_for_the_load(client)
    assert body["reference"]["state"] == "incomplete"
    assert any("not found" in problem for problem in body["reference"]["problems"])
    assert body["initiatives"][0]["load"]["state"] == "incomplete"


def test_R1_start_up_does_nothing_when_the_app_is_told_not_to_load(
    data_dir: Path, tmp_path: Path
) -> None:
    folder, manifest = write_demo_folder(tmp_path / "demo")
    app = _app(data_dir, folder, reference_manifest=manifest, load_reference=False)
    with loopback_client(app) as client:
        body = client.get("/api/initiatives").json()
    assert body["reference"]["state"] == "idle" and body["initiatives"] == []


# --- PATCH: rename ------------------------------------------------------------------------------


def test_H5_rename_returns_the_entry_with_the_new_name_and_saves_it(
    data_dir: Path, repository: JsonFileRepository
) -> None:
    record = repository.create_initiative("Synthetic old")
    response = _client(data_dir).patch(
        f"/api/initiatives/{record.id}", json={"name": "Synthetic new"}, headers=ORIGIN
    )
    assert response.status_code == 200 and response.json()["name"] == "Synthetic new"
    assert repository.get_initiative(record.id).name == "Synthetic new"


def test_H5_an_empty_name_is_refused_with_a_message_and_the_name_is_unchanged(
    data_dir: Path, repository: JsonFileRepository
) -> None:
    record = repository.create_initiative("Synthetic keep")
    response = _client(data_dir).patch(
        f"/api/initiatives/{record.id}", json={"name": "   "}, headers=ORIGIN
    )
    assert response.status_code == 422
    assert "Enter a name" in response.json()["detail"]
    assert repository.get_initiative(record.id).name == "Synthetic keep"


def test_H6_the_reference_initiative_cannot_be_renamed_and_the_answer_says_why(
    data_dir: Path, tmp_path: Path
) -> None:
    _load_reference(data_dir, tmp_path)
    response = _client(data_dir).patch(
        f"/api/initiatives/{INITIATIVE_ID}", json={"name": "Renamed"}, headers=ORIGIN
    )
    assert response.status_code == 409
    assert "reference initiative" in response.json()["detail"]
    assert "cannot be renamed or deleted" in response.json()["detail"]
    assert JsonFileRepository(data_dir).get_initiative(INITIATIVE_ID).name == "SWIFT PTW"


# (A ".." never reaches the app: the HTTP client folds it into the path first.)
@pytest.mark.parametrize("initiative_id", ["ini-0000ffff", "not-an-id", "ini-ZZZZZZZZ", "ini-1234"])
def test_H5_renaming_or_deleting_an_unknown_or_malformed_id_is_not_found(
    data_dir: Path, initiative_id: str
) -> None:
    client = _client(data_dir)
    renamed = client.patch(f"/api/initiatives/{initiative_id}", json={"name": "X"}, headers=ORIGIN)
    deleted = client.delete(f"/api/initiatives/{initiative_id}", headers=ORIGIN)
    assert renamed.status_code == 404 == deleted.status_code
    assert "Nothing was changed" in renamed.json()["detail"]


def test_H5_a_rename_with_other_fields_in_the_body_is_refused(
    data_dir: Path, repository: JsonFileRepository
) -> None:
    record = repository.create_initiative("Synthetic strict")
    response = _client(data_dir).patch(
        f"/api/initiatives/{record.id}", json={"name": "A", "owner": "someone"}, headers=ORIGIN
    )
    assert response.status_code == 422
    assert repository.get_initiative(record.id).owner == "local"


# --- DELETE -------------------------------------------------------------------------------------


def test_H5_delete_removes_the_initiative_and_its_uploads_and_says_nothing_was_left(
    data_dir: Path, repository: JsonFileRepository
) -> None:
    record = repository.create_initiative("Synthetic doomed")
    repository.write_upload(record.id, "1A_guide.pdf", b"bytes")
    client = _client(data_dir)
    response = client.delete(f"/api/initiatives/{record.id}", headers=ORIGIN)
    assert response.status_code == 200
    assert response.json() == {"deleted": True, "leftover": None}
    assert client.get("/api/initiatives").json()["initiatives"] == []
    assert not (data_dir / "initiatives" / record.id).exists()


def test_H6_the_reference_initiative_cannot_be_deleted_and_stays_whole(
    data_dir: Path, tmp_path: Path
) -> None:
    _load_reference(data_dir, tmp_path)
    response = _client(data_dir).delete(f"/api/initiatives/{INITIATIVE_ID}", headers=ORIGIN)
    assert response.status_code == 409
    assert len(JsonFileRepository(data_dir).list_uploads(INITIATIVE_ID)) == 8


# --- The guard on these routes ------------------------------------------------------------------


def test_USR05_a_rename_or_delete_with_no_origin_is_refused_and_changes_nothing(
    data_dir: Path, repository: JsonFileRepository
) -> None:
    record = repository.create_initiative("Synthetic untouched")
    client = _client(data_dir)
    assert client.patch(f"/api/initiatives/{record.id}", json={"name": "X"}).status_code == 403
    assert client.delete(f"/api/initiatives/{record.id}").status_code == 403
    assert repository.get_initiative(record.id) == record


def test_USR05_a_rename_or_delete_from_another_origin_is_refused_and_changes_nothing(
    data_dir: Path, repository: JsonFileRepository
) -> None:
    record = repository.create_initiative("Synthetic untouched")
    client = _client(data_dir)
    foreign = {"Origin": "https://evil.example"}
    assert (
        client.patch(
            f"/api/initiatives/{record.id}", json={"name": "X"}, headers=foreign
        ).status_code
        == 403
    )
    assert client.delete(f"/api/initiatives/{record.id}", headers=foreign).status_code == 403
    assert repository.get_initiative(record.id) == record

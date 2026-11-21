"""The Frame API (spec 04, stories F1 to F5, R1, R4, S-F7; M4 plan section 5). The gateway is a
fake and the loopback guard is in front of every route, as in the running app. Data is synthetic."""

import asyncio
import time
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from frame.service import FrameService
from frame.workbook import MAX_IMPORT_BYTES, build_template
from tests.backend.frame_support import PROMPT_DIR, raw_reference_nodes, reply
from tests.backend.helpers import loopback_client, make_settings
from tests.backend.runs_support import FakeGateway, result
from tests.backend.test_frame_review_fixes import THREE_LEVELS

ORIGIN = {"Origin": "http://localhost:5173"}
FORM: dict[str, Any] = {
    "mode": "generate",
    "name": "Equipment loans",
    "industry": "Manufacturing",
    "exercise_about": "Understand how loans are requested.",
    "who_for": ["Borrower"],
    "kpis": ["Turnaround"],
    "extra_context": "",
}


class Api:
    def __init__(self, tmp_path: Path, gateway: FakeGateway | None = None) -> None:
        self.gateway = gateway or FakeGateway(result(reply()))
        self.data_dir = tmp_path / "data"
        settings = make_settings(
            data_dir=self.data_dir,
            demo_data_dir=tmp_path / "no-demo",
            prompt_dir=PROMPT_DIR,
            live_ai_enabled=True,
            live_ai_on_reference_data=True,
        )
        self.app = create_app(settings, load_reference=False, gateway=self.gateway)
        self.client: TestClient = loopback_client(self.app)

    def create(self, **overrides: Any) -> str:
        response = self.client.post("/api/initiatives", json={**FORM, **overrides}, headers=ORIGIN)
        assert response.status_code == 201, response.text
        return str(response.json()["id"])

    def generate(self, initiative_id: str) -> dict[str, Any]:
        response = self.client.post(
            f"/api/initiatives/{initiative_id}/frame/generate", json=FORM, headers=ORIGIN
        )
        assert response.status_code == 200, response.text
        run_id = response.json()["run_id"]
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            run = self.client.get(f"/api/initiatives/{initiative_id}/runs/{run_id}").json()
            if run["status"] not in ("running", "cancelling"):
                return dict(run)
            time.sleep(0.02)
        raise AssertionError("the run did not end")

    def frame(self, initiative_id: str) -> dict[str, Any]:
        return dict(self.client.get(f"/api/initiatives/{initiative_id}/frame").json())

    def confirmed(self, tmp_name: str = "x") -> str:
        initiative_id = self.create()
        assert self.generate(initiative_id)["status"] == "completed"
        done = self.client.post(f"/api/initiatives/{initiative_id}/frame/baseline", headers=ORIGIN)
        assert done.status_code == 200, done.text
        return initiative_id


@pytest.fixture
def api(tmp_path: Path) -> Api:
    return Api(tmp_path)


# --- F1: the form -----------------------------------------------------------------------------


def test_F1_creating_an_initiative_keeps_the_form_and_returns_its_home_entry(api: Api) -> None:
    response = api.client.post("/api/initiatives", json=FORM, headers=ORIGIN)
    assert response.status_code == 201
    entry = response.json()
    assert entry["name"] == "Equipment loans" and entry["has_map"] is False
    assert entry["next"] == "Generate the capability map" and entry["badge"] is None
    state = api.frame(entry["id"])
    assert state["stage"] == "describe" and state["inputs"]["who_for"] == ["Borrower"]
    listed = api.client.get("/api/initiatives").json()["initiatives"]
    assert [i["id"] for i in listed] == [entry["id"]]


def test_F1_a_refused_form_is_422_names_the_field_and_creates_nothing(api: Api) -> None:
    response = api.client.post("/api/initiatives", json={**FORM, "name": " "}, headers=ORIGIN)
    assert response.status_code == 422
    assert response.json()["field"] == "name" and "Nothing was saved" in response.json()["detail"]
    kpi = api.client.post(
        "/api/initiatives", json={**FORM, "kpis": ["Cost down 12%"]}, headers=ORIGIN
    )
    assert kpi.status_code == 422 and kpi.json()["field"] == "kpis"
    assert api.client.get("/api/initiatives").json()["initiatives"] == []


def test_F1_who_it_is_for_is_optional(api: Api) -> None:
    assert api.create(who_for=[], kpis=[])


def test_USR05_a_change_without_the_apps_own_origin_is_refused(api: Api) -> None:
    assert api.client.post("/api/initiatives", json=FORM).status_code == 403
    initiative_id = api.create()
    assert api.client.post(f"/api/initiatives/{initiative_id}/frame/baseline").status_code == 403


def test_F1_an_unknown_body_field_is_refused(api: Api) -> None:
    response = api.client.post("/api/initiatives", json={**FORM, "kpi_values": [1]}, headers=ORIGIN)
    assert response.status_code == 422


# --- F2: generation ---------------------------------------------------------------------------


def test_F2_generation_runs_and_the_state_moves_from_describe_to_review(api: Api) -> None:
    initiative_id = api.create()
    run = api.generate(initiative_id)
    assert run["status"] == "completed" and run["pipeline"] == "P-04"
    state = api.frame(initiative_id)
    assert state["stage"] == "review" and state["badge"] == "live"
    assert state["map"]["counts"] == {"1": 1, "2": 2, "3": 4, "4": 8}
    entry = next(
        i
        for i in api.client.get("/api/initiatives").json()["initiatives"]
        if i["id"] == initiative_id
    )
    assert (
        entry["has_map"] and entry["capabilities"] == 15 and entry["next"] == "Confirm the baseline"
    )


def test_S_F7_a_failed_generation_names_what_failed_and_offers_a_retry_that_works(
    tmp_path: Path,
) -> None:
    api = Api(tmp_path, FakeGateway(*[result("not json")] * 3, result(reply())))
    initiative_id = api.create()
    run = api.generate(initiative_id)
    assert run["status"] == "failed" and run["error"]["retryable"] is True
    state = api.frame(initiative_id)
    assert state["stage"] == "failed" and state["run"]["run_id"] == run["run_id"]
    assert state["map"] is None and state["inputs"]["exercise_about"]
    assert api.generate(initiative_id)["status"] == "completed"


def test_A4_with_live_ai_switched_off_the_route_says_so_and_409(tmp_path: Path) -> None:
    settings = make_settings(
        data_dir=tmp_path / "data",
        demo_data_dir=tmp_path / "no-demo",
        prompt_dir=PROMPT_DIR,
        live_ai_enabled=False,
    )
    client = loopback_client(create_app(settings, load_reference=False))
    created = client.post("/api/initiatives", json=FORM, headers=ORIGIN).json()["id"]
    response = client.post(f"/api/initiatives/{created}/frame/generate", json=FORM, headers=ORIGIN)
    assert response.status_code == 409 and "Live AI is switched off" in response.json()["detail"]


def test_F2_the_form_is_closed_once_a_map_exists(api: Api) -> None:
    initiative_id = api.create()
    api.generate(initiative_id)
    again = api.client.post(
        f"/api/initiatives/{initiative_id}/frame/generate", json=FORM, headers=ORIGIN
    )
    assert again.status_code == 409 and "form is closed" in again.json()["detail"]


def test_F1_an_unknown_initiative_is_404(api: Api) -> None:
    assert api.client.get("/api/initiatives/ini-deadbeef/frame").status_code == 404


# --- F3: import -------------------------------------------------------------------------------


def test_F3_the_template_downloads_and_checks_clean_without_keeping_anything(api: Api) -> None:
    template = api.client.get("/api/frame/import-template.xlsx")
    assert template.status_code == 200 and template.content == build_template()
    assert "attachment" in template.headers["content-disposition"]
    check = api.client.post("/api/frame/import/check", content=template.content, headers=ORIGIN)
    assert check.status_code == 200
    body = check.json()
    assert (
        body["ok"] is True and body["problems"] == [] and body["summary"].startswith("1 top level")
    )
    assert body["counts"] == body["declared"]
    assert api.client.get("/api/initiatives").json()["initiatives"] == []


def test_F3_a_bad_file_is_named_and_a_check_reports_it_as_not_ok(api: Api) -> None:
    check = api.client.post("/api/frame/import/check", content=b"not a workbook", headers=ORIGIN)
    assert check.status_code == 200 and check.json()["ok"] is False and check.json()["problems"]


def test_F3_importing_creates_the_initiative_with_the_supplied_map(api: Api) -> None:
    response = api.client.post(
        "/api/initiatives/import",
        params={"name": "Imported", "industry": "Insurance", "filename": "my model.xlsx"},
        content=build_template(),
        headers=ORIGIN,
    )
    assert response.status_code == 201, response.text
    entry = response.json()
    assert entry["has_map"] and entry["phases"][0] == "supplied" and entry["badge"] is None
    state = api.frame(entry["id"])
    assert state["stage"] == "review" and state["map"]["mode"] == "imported"
    assert state["import_file"] == "my model.xlsx" and state["badge"] is None


def test_F3_the_workbook_check_runs_off_the_event_loop(
    api: Api, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[str] = []
    real = FrameService.check_import

    def spy(cls: type[FrameService], data: bytes, read: Any = None) -> Any:
        try:
            asyncio.get_running_loop()
            seen.append("event loop")
        except RuntimeError:
            seen.append("worker thread")
        return real(data, read)

    monkeypatch.setattr(FrameService, "check_import", classmethod(spy))
    response = api.client.post("/api/frame/import/check", content=build_template(), headers=ORIGIN)
    assert response.status_code == 200 and response.json()["ok"] is True
    assert seen == ["worker thread"]


def test_F3_a_file_name_with_a_percent_sign_is_stored_as_written(api: Api) -> None:
    response = api.client.post(
        "/api/initiatives/import",
        params={"name": "Imported", "industry": "Insurance", "filename": "a%20b.xlsx"},
        content=build_template(),
        headers=ORIGIN,
    )
    assert response.status_code == 201, response.text
    assert api.frame(response.json()["id"])["import_file"] == "a%20b.xlsx"


def test_F3_a_three_level_model_is_refused_by_the_check_and_by_the_import(api: Api) -> None:
    data = THREE_LEVELS
    check = api.client.post("/api/frame/import/check", content=data, headers=ORIGIN)
    assert check.status_code == 200 and check.json()["ok"] is False
    assert "four-level map" in check.json()["problems"][0]
    response = api.client.post(
        "/api/initiatives/import",
        params={"name": "Imported", "industry": "Insurance"},
        content=data,
        headers=ORIGIN,
    )
    assert response.status_code == 422 and "four-level map" in response.json()["detail"]
    assert api.client.get("/api/initiatives").json()["initiatives"] == []


def test_F3_a_refused_import_leaves_no_initiative_behind(api: Api) -> None:
    response = api.client.post(
        "/api/initiatives/import",
        params={"name": "Imported", "industry": "Insurance"},
        content=b"not a workbook",
        headers=ORIGIN,
    )
    assert response.status_code == 422 and "Nothing was kept" in response.json()["detail"]
    assert api.client.get("/api/initiatives").json()["initiatives"] == []
    assert not (api.data_dir / "initiatives").exists() or not list(
        (api.data_dir / "initiatives").iterdir()
    )


def test_F3_a_form_problem_with_a_good_file_creates_nothing(api: Api) -> None:
    response = api.client.post(
        "/api/initiatives/import",
        params={"name": " ", "industry": "Insurance"},
        content=build_template(),
        headers=ORIGIN,
    )
    assert response.status_code == 422 and response.json()["field"] == "name"
    assert api.client.get("/api/initiatives").json()["initiatives"] == []


def test_F3_an_empty_or_oversized_upload_is_refused_as_it_arrives(api: Api) -> None:
    assert (
        api.client.post("/api/frame/import/check", content=b"", headers=ORIGIN).status_code == 422
    )
    big = api.client.post(
        "/api/frame/import/check", content=b"x" * (MAX_IMPORT_BYTES + 1), headers=ORIGIN
    )
    assert big.status_code == 413 and "Nothing was kept" in big.json()["detail"]


# --- F4, F5: changing, confirming, versions, download -----------------------------------------


def test_F4_changes_are_422_when_refused_and_409_when_frozen(api: Api) -> None:
    initiative_id = api.create()
    api.generate(initiative_id)
    base = f"/api/initiatives/{initiative_id}/frame"
    edit = api.client.patch(
        f"{base}/nodes/1.1.1", json={"name": "Better", "reason": "Clearer"}, headers=ORIGIN
    )
    assert edit.status_code == 200
    assert {n["id"]: n for n in edit.json()["nodes"]}["1.1.1"]["status"] == "edited"
    no_reason = api.client.patch(
        f"{base}/nodes/1.1.1", json={"name": "Again", "reason": " "}, headers=ORIGIN
    )
    assert no_reason.status_code == 422 and "reason" in no_reason.json()["detail"]
    unknown = api.client.patch(
        f"{base}/nodes/9.9", json={"name": "X", "reason": "r"}, headers=ORIGIN
    )
    assert unknown.status_code == 422 and "not on the map" in unknown.json()["detail"]
    added = api.client.post(
        f"{base}/nodes", json={"parent_id": "1.1", "name": "New", "why": "Because."}, headers=ORIGIN
    )
    assert added.status_code == 200
    moved = api.client.post(
        f"{base}/nodes/1.1.2/move", json={"parent_id": "1.2", "reason": "Fits"}, headers=ORIGIN
    )
    assert moved.status_code == 200
    removed = api.client.post(
        f"{base}/nodes/1.2.2/remove", json={"reason": "Not needed"}, headers=ORIGIN
    )
    assert removed.status_code == 200
    assert api.client.post(f"{base}/baseline", headers=ORIGIN).status_code == 200
    frozen = api.client.patch(
        f"{base}/nodes/1.1.1", json={"name": "Late", "reason": "r"}, headers=ORIGIN
    )
    assert frozen.status_code == 409 and "frozen" in frozen.json()["detail"]
    assert api.client.post(f"{base}/baseline", headers=ORIGIN).status_code == 409


def test_F5_a_new_version_opens_the_map_for_change_and_the_state_reports_it(api: Api) -> None:
    initiative_id = api.confirmed()
    base = f"/api/initiatives/{initiative_id}/frame"
    state = api.frame(initiative_id)
    assert state["stage"] == "confirmed" and [v["version"] for v in state["versions"]] == ["0.1"]
    opened = api.client.post(f"{base}/versions", headers=ORIGIN)
    assert opened.status_code == 200 and opened.json()["version"] == "0.2"
    assert opened.json()["from_baseline"] is True
    assert api.client.post(f"{base}/versions", headers=ORIGIN).status_code == 409  # not frozen now


def test_F5_the_excel_download_is_an_attachment_that_reads_back_as_the_map(api: Api) -> None:
    initiative_id = api.confirmed()
    response = api.client.get(f"/api/initiatives/{initiative_id}/frame/export.xlsx")
    assert response.status_code == 200
    assert "spreadsheetml" in response.headers["content-type"]
    assert (
        'filename="capability-map-equipment-loans-v0.1.xlsx"'
        in response.headers["content-disposition"]
    )
    check = api.client.post("/api/frame/import/check", content=response.content, headers=ORIGIN)
    assert check.json()["ok"] is True and check.json()["counts"] == {"1": 1, "2": 2, "3": 4, "4": 8}


def test_F5_a_download_before_there_is_a_map_is_404(api: Api) -> None:
    initiative_id = api.create()
    assert api.client.get(f"/api/initiatives/{initiative_id}/frame/export.xlsx").status_code == 404


# --- R1, R4, S-F3: the reference initiative ---------------------------------------------------


def test_R4_editing_the_reference_map_stores_an_edit_on_top_of_the_loaded_data(api: Api) -> None:
    initiative_id = api.create(name="SWIFT PTW")
    service = api.app.state.initiatives  # the same repository the routes use
    repository = service._repository  # noqa: SLF001
    repository.update_initiative(initiative_id, lambda r: r.model_copy(update={"reference": True}))
    repository.write_records(initiative_id, "capability_nodes", raw_reference_nodes())
    state = api.frame(initiative_id)
    assert state["badge"] == "reference" and state["map"]["mode"] == "reference"
    assert state["map"]["version"] is None
    response = api.client.patch(
        f"/api/initiatives/{initiative_id}/frame/nodes/C1.1",
        json={"name": "Request work", "reason": "Our wording"},
        headers=ORIGIN,
    )
    assert response.status_code == 200
    assert repository.read_records(initiative_id, "capability_nodes") == raw_reference_nodes()

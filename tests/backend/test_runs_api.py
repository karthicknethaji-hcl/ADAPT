"""The runs API and the delete refusal (spec 02 AIS-11, AIS-12; spec 03 HOM-11; M3 plan delta 6).

Stories: A3 (progress and cancel), A4 (failure is visible), H5 (delete). The gateway is a fake and
the loopback guard is in front of every route, as in the running app. Test data is synthetic."""

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from tests.backend.helpers import loopback_client, make_settings
from tests.backend.runs_support import (
    GOOD_QUOTE,
    FakeGateway,
    Rig,
    demo_pipeline,
    reply_text,
    result,
)

ORIGIN = {"Origin": "http://localhost:5173"}


class Api:
    """The real app, with the rig's repository and service behind its routes."""

    def __init__(self, tmp_path: Path, gateway: FakeGateway) -> None:
        self.rig = Rig(tmp_path, gateway)
        settings = make_settings(
            data_dir=self.rig.data_dir,
            demo_data_dir=tmp_path / "no-demo",
            prompt_dir=tmp_path / "prompts",
            live_ai_enabled=True,
        )
        self.app = create_app(settings, load_reference=False, gateway=gateway)
        # The app builds its own service on the same data folder. The rig's service is the one
        # tests start runs with, so it is the one the routes must read.
        self.app.state.runs = self.rig.service
        self.client: TestClient = loopback_client(self.app)

    @property
    def id(self) -> str:
        return self.rig.id


@pytest.fixture
def held(tmp_path: Path) -> tuple[Api, FakeGateway]:
    gateway = FakeGateway(result(reply_text([GOOD_QUOTE])), hold=True)
    return Api(tmp_path, gateway), gateway


# --- GET: progress -------------------------------------------------------------------------------


def test_A3_the_run_is_readable_while_it_runs_with_its_stages_and_no_made_up_counts(
    held: tuple[Api, FakeGateway],
) -> None:
    api, gateway = held
    started = api.rig.service.start(api.id, demo_pipeline())
    assert gateway.arrived.wait(10)
    body: dict[str, Any] = api.client.get(f"/api/initiatives/{api.id}/runs/{started.run_id}").json()
    assert body["status"] == "running" and body["mode"] == "live"
    assert [(s["name"], s["status"]) for s in body["stages"]] == [
        ("Reading the request", "done"),
        ("Asking the model", "in_progress"),
        ("Checking the reply", "waiting"),
    ]
    assert body["counts"] == {"proposed": None, "verified": None, "rejected": None}
    gateway.release.set()
    api.rig.finish(started.run_id)


def test_A3_the_list_holds_every_run_and_names_the_unreadable_ones(
    held: tuple[Api, FakeGateway],
) -> None:
    api, gateway = held
    gateway.release.set()
    api.rig.finish(api.rig.service.start(api.id, demo_pipeline()).run_id)
    broken = api.rig.repository.create_run(api.id)
    api.rig.repository.write_run_file(api.id, broken, "run", {"nope": 1})
    body = api.client.get(f"/api/initiatives/{api.id}/runs").json()
    assert [run["run_id"] for run in body["runs"]] == ["run-0001"]
    assert [item["run_id"] for item in body["unreadable"]] == [broken]


def test_A3_an_initiative_with_no_runs_lists_none(held: tuple[Api, FakeGateway]) -> None:
    api, _ = held
    assert api.client.get(f"/api/initiatives/{api.id}/runs").json() == {
        "runs": [],
        "unreadable": [],
    }


@pytest.mark.parametrize(
    "path",
    [
        "/api/initiatives/ini-0000ffff/runs",
        "/api/initiatives/ini-0000ffff/runs/run-0001",
        "/api/initiatives/{id}/runs/run-0099",
        "/api/initiatives/{id}/runs/run-1",
        "/api/initiatives/{id}/runs/..%2f..",
        "/api/initiatives/not-an-id/runs",
    ],
)
def test_A3_a_run_or_initiative_that_does_not_exist_is_a_plain_404_that_repeats_nothing(
    held: tuple[Api, FakeGateway], path: str
) -> None:
    api, _ = held
    response = api.client.get(path.format(id=api.id))
    assert response.status_code == 404
    detail = response.json()["detail"]
    # A path that never reaches a route gets the framework's own 404 text; any other gets ours.
    assert detail in {"No such run exists. Nothing was changed.", "Not Found"}
    assert "ini-0000ffff" not in detail and "run-0099" not in detail


# --- POST: cancel --------------------------------------------------------------------------------


def test_A3_cancel_over_http_marks_the_run_cancelling_and_it_then_ends(
    held: tuple[Api, FakeGateway],
) -> None:
    api, gateway = held
    started = api.rig.service.start(api.id, demo_pipeline())
    assert gateway.arrived.wait(10)
    url = f"/api/initiatives/{api.id}/runs/{started.run_id}/cancel"
    response = api.client.post(url, headers=ORIGIN)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "cancelling" and body["cancel_requested_at"] is not None
    gateway.release.set()
    assert api.rig.finish(started.run_id).status == "cancelled"
    assert api.client.get(f"/api/initiatives/{api.id}/runs/{started.run_id}").json()["status"] == (
        "cancelled"
    )


def test_A3_cancel_needs_the_apps_own_origin(held: tuple[Api, FakeGateway]) -> None:
    api, gateway = held
    started = api.rig.service.start(api.id, demo_pipeline())
    assert gateway.arrived.wait(10)
    url = f"/api/initiatives/{api.id}/runs/{started.run_id}/cancel"
    assert api.client.post(url).status_code == 403  # no Origin
    foreign = api.client.post(url, headers={"Origin": "http://evil.example"})
    assert foreign.status_code == 403
    assert api.rig.service.get(api.id, started.run_id).status == "running"  # nothing was asked
    gateway.release.set()
    api.rig.finish(started.run_id)


def test_A3_cancelling_a_run_that_has_ended_is_a_409_that_says_how_it_ended(
    held: tuple[Api, FakeGateway],
) -> None:
    api, gateway = held
    gateway.release.set()
    started = api.rig.service.start(api.id, demo_pipeline())
    api.rig.finish(started.run_id)
    response = api.client.post(
        f"/api/initiatives/{api.id}/runs/{started.run_id}/cancel", headers=ORIGIN
    )
    assert response.status_code == 409
    assert "already ended (completed)" in response.json()["detail"]


def test_A3_cancelling_a_run_that_does_not_exist_is_a_404(held: tuple[Api, FakeGateway]) -> None:
    api, _ = held
    response = api.client.post(f"/api/initiatives/{api.id}/runs/run-0042/cancel", headers=ORIGIN)
    assert response.status_code == 404


def test_A3_no_route_starts_a_run(held: tuple[Api, FakeGateway]) -> None:
    """Each module adds its own start route with its own pipeline (M4 onward)."""
    api, _ = held
    for method in ("post", "put", "patch"):
        response = getattr(api.client, method)(f"/api/initiatives/{api.id}/runs", headers=ORIGIN)
        assert response.status_code in (404, 405)
    assert api.rig.repository.list_runs(api.id) == []


# --- H5: an initiative with a run in progress is not deleted ------------------------------------


def test_H5_deleting_an_initiative_with_a_run_in_progress_is_refused_and_removes_nothing(
    held: tuple[Api, FakeGateway],
) -> None:
    api, gateway = held
    started = api.rig.service.start(api.id, demo_pipeline())
    assert gateway.arrived.wait(10)
    api.app.state.initiatives = _initiatives_with_busy(api)
    response = api.client.delete(f"/api/initiatives/{api.id}", headers=ORIGIN)
    assert response.status_code == 409
    assert "has a run in progress" in response.json()["detail"]
    assert "Nothing was deleted" in response.json()["detail"]
    assert (api.rig.data_dir / "initiatives" / api.id / "initiative.json").is_file()
    gateway.release.set()
    api.rig.finish(started.run_id)
    again = api.client.delete(f"/api/initiatives/{api.id}", headers=ORIGIN)
    assert again.status_code == 200 and again.json()["deleted"] is True


def _initiatives_with_busy(api: Api) -> Any:
    from app.services.initiatives import InitiativeService

    return InitiativeService(api.rig.repository, is_busy=api.rig.service.has_active_run)


def test_H5_the_app_wires_the_busy_check_to_its_own_run_service(tmp_path: Path) -> None:
    gateway = FakeGateway(result(reply_text([GOOD_QUOTE])), hold=True)
    rig = Rig(tmp_path, gateway)
    settings = make_settings(
        data_dir=rig.data_dir,
        demo_data_dir=tmp_path / "no-demo",
        prompt_dir=tmp_path / "prompts",
        live_ai_enabled=True,
    )
    app = create_app(settings, load_reference=False, gateway=gateway)
    started = app.state.runs.start(rig.id, demo_pipeline())
    assert gateway.arrived.wait(10)
    response = loopback_client(app).delete(f"/api/initiatives/{rig.id}", headers=ORIGIN)
    assert response.status_code == 409
    gateway.release.set()
    app.state.runs.wait(rig.id, started.run_id)


def test_A3_the_app_marks_a_run_a_stopped_app_left_running_when_it_starts(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path, FakeGateway(result(reply_text([GOOD_QUOTE]))))
    run_id = rig.repository.create_run(rig.id)
    rig.repository.write_run_file(
        rig.id,
        run_id,
        "run",
        {
            "run_id": run_id,
            "initiative": rig.id,
            "pipeline": "P-DEMO",
            "mode": "live",
            "prompts": [],
            "models": [],
            "status": "running",
            "stages": [{"name": "Asking the model", "status": "in_progress"}],
            "counts": {"proposed": None, "verified": None, "rejected": None},
            "rejections": [],
            "reviews": [],
            "parse_failures": [],
            "flags": [],
            "warnings": [],
            "error": None,
            "attempts": 1,
            "started_at": "2026-11-21T10:00:00.000Z",
            "ended_at": None,
            "cancel_requested_at": None,
            "request_ref": f"runs/{run_id}/request.json",
            "response_ref": f"runs/{run_id}/response.json",
            "result_ref": None,
        },
    )
    settings = make_settings(
        data_dir=rig.data_dir, demo_data_dir=tmp_path / "no-demo", prompt_dir=tmp_path / "prompts"
    )
    app = create_app(settings, load_reference=False, gateway=FakeGateway(result("{}")))
    with loopback_client(app) as client:  # entering the client runs the start-up
        body = client.get(f"/api/initiatives/{rig.id}/runs/{run_id}").json()
    assert body["status"] == "failed" and body["error"]["kind"] == "interrupted"
    assert body["error"]["retryable"] is True

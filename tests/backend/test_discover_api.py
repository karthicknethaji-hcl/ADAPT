"""The Discover API (spec 05; stories D1 to D3, S-F3, S-F6, A4, FND-14, AIS-17; M5 plan section 5).
The gateway is a fake and the loopback guard is in front of every route, as in the running app.
Everything is synthetic; no test here reaches the network."""

import json
import threading
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.routes import discover as discover_routes
from discover import pdf_pages
from discover.pipeline import (
    REFUSED_COMPLETED,
    REFUSED_NO_AS_IS,
    REFUSED_NO_BASELINE,
    REFUSED_REFERENCE,
)
from discover.service import NOTHING_TO_RETRY
from frame.models import CapabilityMap, VersionRecord
from frame.store import MapStore
from repository.json_store import JsonFileRepository
from tests.backend.discover_support import ScriptedGateway, baseline_nodes, steps_reply
from tests.backend.frame_support import PROMPT_DIR
from tests.backend.helpers import loopback_client, make_settings
from tests.backend.runs_support import FakeGateway, result
from tests.backend.test_discover_guard import FIXTURES
from tests.backend.test_discover_pages import make_pdf
from tests.backend.test_discover_pipeline_full import good_items, good_link
from tests.backend.test_discover_pipeline_steps import S1_UNITS, STAGES, good_steps
from tests.backend.test_discover_pipeline_units import S2_REPLY, S3_REPLY
from tests.backend.test_discover_service import make_reference

ORIGIN = {"Origin": "http://localhost:5173"}
FOREIGN = {"Origin": "https://example.org"}
S1_PDF = "synthetic_s1_equipment_loan_procedure.pdf"
S2_PDF = "synthetic_s2_equipment_loan_quick_guide.pdf"


def fixture(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


class Api:
    def __init__(self, tmp_path: Path, *, switch_on: bool = False, gateway: Any = None) -> None:
        self.data_dir = tmp_path / "data"
        settings = make_settings(
            data_dir=self.data_dir,
            demo_data_dir=tmp_path / "no-demo",
            prompt_dir=PROMPT_DIR,
            live_ai_enabled=True,
            live_ai_on_reference_data=True,
            live_ai_on_non_synthetic_data=switch_on,
        )
        self.app = create_app(
            settings, load_reference=False, gateway=gateway or FakeGateway(result("{}"))
        )
        self.client: TestClient = loopback_client(self.app)
        self.repository = JsonFileRepository(self.data_dir)

    def create(self) -> str:
        record = self.repository.create_initiative("Synthetic loans")
        return record.id

    def url(self, initiative_id: str, tail: str = "") -> str:
        return f"/api/initiatives/{initiative_id}/discover{tail}"

    def upload(
        self, initiative_id: str, data: bytes, name: str = "a file.pdf", headers: Any = ORIGIN
    ) -> Any:
        return self.client.post(
            self.url(initiative_id, "/sources"),
            params={"name": name},
            content=data,
            headers=headers,
        )

    def state(self, initiative_id: str) -> dict[str, Any]:
        response = self.client.get(self.url(initiative_id))
        assert response.status_code == 200, response.text
        return dict(response.json())


@pytest.fixture
def api(tmp_path: Path) -> Api:
    return Api(tmp_path)


# --- the state (D1) -------------------------------------------------------------------------------


def test_D1_the_state_of_a_new_initiative_is_one_json_read(api: Api) -> None:
    state = api.state(api.create())
    assert state["screen"] == "collect" and state["sources"] == [] and state["findings"] is None
    assert state["badge"] is None and state["reference"] is False
    assert state["can_start"] is False and state["mentioned_not_supplied"] is None
    assert state["phase"]["chip"] == "In Progress"


def test_D1_an_initiative_that_does_not_exist_is_a_404_with_a_plain_reason(api: Api) -> None:
    response = api.client.get(api.url("ini-0000ffff"))
    assert response.status_code == 404
    assert response.json()["detail"] == discover_routes.NO_SUCH_INITIATIVE
    assert api.client.get(api.url("..")).status_code == 404


# --- adding a file (D1, S-F6, FND-14) -------------------------------------------------------------


def test_D1_a_pdf_sent_as_raw_bytes_becomes_a_source_and_the_state_comes_back(api: Api) -> None:
    initiative_id = api.create()
    response = api.upload(initiative_id, fixture(S1_PDF), name="Equipment loan procedure.pdf")
    assert response.status_code == 201, response.text
    state = response.json()
    (source,) = state["sources"]
    assert source["id"] == "S1" and source["file_name"] == "Equipment loan procedure.pdf"
    assert source["role"] == "As-Is" and source["synthetic"] is True
    assert source["coverage"]["read_as_text"] == source["pages"]  # a text-only synthetic file
    assert state["screen"] == "assess"
    assert api.state(initiative_id)["sources"][0]["id"] == "S1"


def test_D1_a_non_pdf_is_refused_by_its_content_with_the_reason_and_nothing_is_kept(
    api: Api,
) -> None:
    initiative_id = api.create()
    response = api.upload(initiative_id, b"just text", name="plan.pdf")
    assert response.status_code == 422
    assert response.json()["detail"] == pdf_pages.NOT_A_PDF
    assert api.state(initiative_id)["sources"] == []
    assert api.repository.list_uploads(initiative_id) == []


def test_D1_the_same_file_twice_is_refused_and_the_first_stays(api: Api) -> None:
    initiative_id = api.create()
    assert api.upload(initiative_id, fixture(S1_PDF)).status_code == 201
    again = api.upload(initiative_id, fixture(S1_PDF), name="copy.pdf")
    assert again.status_code == 422 and "already added as S1" in again.json()["detail"]
    assert [s["id"] for s in api.state(initiative_id)["sources"]] == ["S1"]


def test_D1_an_empty_body_and_a_file_over_the_limit_are_refused(
    api: Api, monkeypatch: pytest.MonkeyPatch
) -> None:
    initiative_id = api.create()
    empty = api.upload(initiative_id, b"")
    assert empty.status_code == 422 and empty.json()["detail"] == discover_routes.NO_FILE
    monkeypatch.setattr(discover_routes, "MAX_UPLOAD_BYTES", 1000)
    big = api.upload(initiative_id, fixture(S1_PDF))
    assert big.status_code == 413 and "It was not added." in big.json()["detail"]
    assert api.state(initiative_id)["sources"] == []


def test_FND14_a_file_name_with_a_path_is_kept_as_its_last_part_only(api: Api) -> None:
    initiative_id = api.create()
    response = api.upload(initiative_id, fixture(S1_PDF), name="..\\..\\secret\\evil.pdf")
    assert response.status_code == 201
    assert response.json()["sources"][0]["file_name"] == "evil.pdf"
    assert all(".." not in name for name in api.repository.list_uploads(initiative_id))


def test_D1_a_source_cannot_be_added_while_a_run_is_active(
    api: Api, monkeypatch: pytest.MonkeyPatch
) -> None:
    initiative_id = api.create()
    monkeypatch.setattr(api.app.state.runs, "has_active_run", lambda _id: True)
    response = api.upload(initiative_id, fixture(S1_PDF))
    assert response.status_code == 409 and "analysis is running" in response.json()["detail"]
    monkeypatch.undo()
    assert api.state(initiative_id)["sources"] == []


# --- the role (D1) --------------------------------------------------------------------------------


def test_D1_a_role_can_be_changed_and_the_state_comes_back(api: Api) -> None:
    initiative_id = api.create()
    api.upload(initiative_id, fixture(S1_PDF))
    response = api.client.patch(
        api.url(initiative_id, "/sources/S1"), json={"role": "Reference"}, headers=ORIGIN
    )
    assert response.status_code == 200, response.text
    assert response.json()["sources"][0]["role"] == "Reference"
    assert api.state(initiative_id)["sources"][0]["role"] == "Reference"


def test_D1_a_bad_role_a_bad_body_or_an_unknown_source_changes_nothing(api: Api) -> None:
    initiative_id = api.create()
    api.upload(initiative_id, fixture(S1_PDF))
    path = api.url(initiative_id, "/sources/S1")
    assert api.client.patch(path, json={"role": "Boss"}, headers=ORIGIN).status_code == 422
    assert api.client.patch(path, json={"role": 4}, headers=ORIGIN).status_code == 422
    assert (
        api.client.patch(path, json={"role": "Target", "x": 1}, headers=ORIGIN).status_code == 422
    )
    missing = api.client.patch(
        api.url(initiative_id, "/sources/S9"), json={"role": "Target"}, headers=ORIGIN
    )
    assert missing.status_code == 404
    assert api.state(initiative_id)["sources"][0]["role"] == "As-Is"


# --- acknowledging unread pages (D2) --------------------------------------------------------------


def test_D2_acknowledging_is_a_409_when_nothing_is_unreadable(api: Api) -> None:
    initiative_id = api.create()
    api.upload(initiative_id, fixture(S1_PDF))
    response = api.client.post(api.url(initiative_id, "/acknowledge"), headers=ORIGIN)
    assert response.status_code == 409
    assert response.json()["detail"] == "No page needs to be acknowledged. Nothing was changed."


def test_D2_an_acknowledgement_is_stored_with_who_and_when(
    api: Api, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = pdf_pages._load_page

    def load(doc: object, index: int) -> object:
        if index == 1:
            raise RuntimeError("damaged page")
        return real(doc, index)

    monkeypatch.setattr(pdf_pages, "_load_page", load)
    initiative_id = api.create()
    api.upload(initiative_id, fixture(S1_PDF))
    assert api.state(initiative_id)["unread"]["acknowledged"] is False
    response = api.client.post(api.url(initiative_id, "/acknowledge"), headers=ORIGIN)
    assert response.status_code == 200, response.text
    unread = response.json()["unread"]
    assert unread["acknowledged"] is True and unread["acknowledged_by"] == "local"
    assert unread["acknowledged_at"].endswith("Z")


# --- the guard's texts in the state (A4) ----------------------------------------------------------


def test_A4_a_real_file_is_allowed_whatever_the_switch_and_the_state_says_nothing_about_it(
    tmp_path: Path,
) -> None:
    for switch_on in (False, True):
        api = Api(tmp_path / str(switch_on), switch_on=switch_on)
        initiative_id = api.create()
        api.upload(initiative_id, make_pdf("Some words that are not on the synthetic list."))
        text = api.client.get(api.url(initiative_id)).text
        state = json.loads(text)
        assert state["live_ai"] == {"allowed": True, "reason": None, "notice": None}
        assert state["sources"][0]["synthetic"] is False
        assert "LIVE_AI" not in text and "cleared" not in text.lower()


# --- the page image (AIS-17) ----------------------------------------------------------------------


def test_AIS17_a_page_is_a_png_with_the_safe_headers(api: Api) -> None:
    initiative_id = api.create()
    api.upload(initiative_id, fixture(S1_PDF))
    response = api.client.get(api.url(initiative_id, "/pages/S1/1.png"))
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cache-control"] == "no-store"
    assert response.content.startswith(b"\x89PNG\r\n\x1a\n")


@pytest.mark.parametrize(
    "tail",
    [
        "/pages/S1/0.png",
        "/pages/S1/999.png",
        "/pages/S1/abc.png",
        "/pages/S1/-1.png",
        "/pages/S1/1.5.png",
        "/pages/S1/0001234567.png",
        "/pages/S9/1.png",
        "/pages/../1.png",
        "/pages/..%2F..%2Fx/1.png",
        "/pages/S1%2F..%2F..%2Fx/1.png",
        "/pages/S1\\..\\x/1.png",
        "/pages/%2e%2e/1.png",
        "/pages/S1/1.png/extra",
    ],
)
def test_AIS17_a_page_that_does_not_exist_or_a_path_trick_is_a_404_and_reads_no_other_file(
    api: Api, tail: str
) -> None:
    initiative_id = api.create()
    api.upload(initiative_id, fixture(S1_PDF))
    response = api.client.get(api.url(initiative_id, tail))
    assert response.status_code == 404, tail
    assert not response.content.startswith(b"\x89PNG")


def test_AIS17_a_page_of_an_initiative_that_does_not_exist_is_a_404(api: Api) -> None:
    assert api.client.get(api.url("ini-0000ffff", "/pages/S1/1.png")).status_code == 404


# --- the loopback guard on the new routes (FND-14, USR-05) ----------------------------------------


def test_USR05_every_new_post_and_patch_is_refused_without_the_apps_own_origin(api: Api) -> None:
    initiative_id = api.create()
    api.upload(initiative_id, fixture(S1_PDF))
    before = api.repository.change_marker(initiative_id)
    calls: list[tuple[str, str, dict[str, Any]]] = [
        ("POST", api.url(initiative_id, "/sources") + "?name=x.pdf", {"content": fixture(S2_PDF)}),
        ("PATCH", api.url(initiative_id, "/sources/S1"), {"json": {"role": "Target"}}),
        ("POST", api.url(initiative_id, "/acknowledge"), {}),
    ]
    for headers in ({}, FOREIGN, {"Origin": "http://127.0.0.1:5173"}):
        for method, path, body in calls:
            response = api.client.request(method, path, headers=headers, **body)
            assert response.status_code == 403, (method, path, headers)
    assert api.repository.change_marker(initiative_id) == before
    assert api.state(initiative_id)["sources"][0]["role"] == "As-Is"


def test_USR05_a_cross_site_get_of_a_page_or_the_state_is_refused(api: Api) -> None:
    initiative_id = api.create()
    api.upload(initiative_id, fixture(S1_PDF))
    for tail in ("", "/pages/S1/1.png"):
        response = api.client.get(
            api.url(initiative_id, tail), headers={"Sec-Fetch-Site": "cross-site"}
        )
        assert response.status_code == 403


# --- the reference initiative (D3, REF-09) --------------------------------------------------------


@pytest.fixture
def reference(tmp_path: Path) -> tuple[Api, str]:
    api = Api(tmp_path)
    return api, make_reference(api.repository)


def test_D3_the_reference_state_has_the_findings_and_the_reference_badge(
    reference: tuple[Api, str],
) -> None:
    api, ref = reference
    state = api.state(ref)
    assert state["badge"] == "reference" and state["reference"] is True
    assert state["screen"] == "process_map" and state["live_ai"] is None
    assert [h["id"] for h in state["findings"]["handovers"]] == ["H1"]
    assert state["findings"]["steps"][0]["unit_ids"] is None  # Not recorded, never []
    assert state["sources"][0]["coverage"] is None


def test_D3_the_reference_initiative_refuses_uploads_roles_and_acknowledgement(
    reference: tuple[Api, str],
) -> None:
    api, ref = reference
    before = api.repository.change_marker(ref)
    assert api.upload(ref, fixture(S1_PDF)).status_code == 409
    patch = api.client.patch(api.url(ref, "/sources/1A"), json={"role": "Target"}, headers=ORIGIN)
    assert patch.status_code == 409
    assert api.client.post(api.url(ref, "/acknowledge"), headers=ORIGIN).status_code == 409
    assert api.repository.change_marker(ref) == before


def test_AIS17_the_reference_slide_is_served_with_its_own_type(reference: tuple[Api, str]) -> None:
    api, ref = reference
    response = api.client.get(api.url(ref, "/pages/1A/1.png"))
    assert response.status_code == 200 and response.headers["content-type"] == "image/jpeg"
    assert api.client.get(api.url(ref, "/pages/1A/2.png")).status_code == 404


# --- starting the analysis (D2, R1, R9, AIS-12, AIS-13) -------------------------------------------


def confirm_baseline(api: Api, initiative_id: str) -> None:
    """Frame confirmed a baseline: a version record, as the Frame service writes it."""
    nodes = baseline_nodes()
    maps = MapStore(api.repository)
    maps.write_map(
        initiative_id,
        CapabilityMap(version="0.1", state="confirmed", mode="generated", nodes=nodes),
    )
    maps.append_version(
        initiative_id,
        VersionRecord(
            version="0.1",
            date="2026-11-21",
            counts={"1": 1},
            sources_used=[],
            mode="generated",
            rules_applied=[],
            checks_run=[],
            changes_since_generation=0,
            confirmed_by="local",
            confirmed_at="2026-11-21T12:00:00.000Z",
            input_change_impact=[],
            nodes=nodes,
        ),
    )


def script(gateway: ScriptedGateway, *, link: list[str] | None = None) -> ScriptedGateway:
    gateway.script("p03.extract_evidence_units", S1_UNITS, S2_REPLY, S3_REPLY)
    gateway.script("p03.propose_stages_and_lanes", STAGES)
    gateway.script("p03.extract_steps", steps_reply(good_steps()))
    gateway.script("p06.map_units_to_capabilities", *(link or [good_link()]))
    gateway.script("p07.derive_open_items", good_items())
    return gateway


def scripted_api(
    tmp_path: Path, *, link: list[str] | None = None
) -> tuple[Api, ScriptedGateway, str]:
    """An app on a scripted gateway with three synthetic sources and a confirmed baseline."""
    gateway = script(ScriptedGateway(strict=False), link=link)
    api = Api(tmp_path, gateway=gateway)
    initiative_id = api.create()
    for name in (S1_PDF, S2_PDF, "synthetic_s3_loan_tool_manual.pdf"):
        assert api.upload(initiative_id, fixture(name), name=name).status_code == 201
    patch = api.client.patch(
        api.url(initiative_id, "/sources/S3"), json={"role": "Target"}, headers=ORIGIN
    )
    assert patch.status_code == 200
    confirm_baseline(api, initiative_id)
    return api, gateway, initiative_id


def finish(api: Api, initiative_id: str, run_id: str) -> dict[str, Any]:
    assert api.app.state.runs.wait(initiative_id, run_id, 30), "the run did not end"
    return dict(api.client.get(f"/api/initiatives/{initiative_id}/runs/{run_id}").json())


def test_D2_a_start_with_nothing_to_analyse_is_a_409_with_the_reason_and_starts_nothing(
    api: Api,
) -> None:
    initiative_id = api.create()
    refused = api.client.post(api.url(initiative_id, "/analyse"), headers=ORIGIN)
    assert refused.status_code == 409 and refused.json()["detail"] == REFUSED_NO_AS_IS
    api.upload(initiative_id, fixture(S1_PDF))
    refused = api.client.post(api.url(initiative_id, "/analyse"), headers=ORIGIN)
    assert refused.status_code == 409 and refused.json()["detail"] == REFUSED_NO_BASELINE
    assert api.client.get(f"/api/initiatives/{initiative_id}/runs").json()["runs"] == []
    assert api.state(initiative_id)["cannot_start_reason"] == REFUSED_NO_BASELINE


def test_R1_a_real_file_is_not_refused_for_being_real_the_analysis_starts(
    tmp_path: Path,
) -> None:
    gateway = ScriptedGateway(strict=False)
    api = Api(tmp_path, gateway=gateway)
    initiative_id = api.create()
    api.upload(initiative_id, make_pdf("Some words that are not on the synthetic list."))
    confirm_baseline(api, initiative_id)
    assert api.state(initiative_id)["can_start"] is True
    started = api.client.post(api.url(initiative_id, "/analyse"), headers=ORIGIN)
    assert started.status_code == 200, started.text
    assert len(api.client.get(f"/api/initiatives/{initiative_id}/runs").json()["runs"]) == 1


def test_D3_the_reference_initiative_refuses_the_analysis_with_its_reason(
    reference: tuple[Api, str],
) -> None:
    api, ref = reference
    refused = api.client.post(api.url(ref, "/analyse"), headers=ORIGIN)
    assert refused.status_code == 409 and refused.json()["detail"] == REFUSED_REFERENCE
    assert api.client.post(api.url(ref, "/analyse/retry"), headers=ORIGIN).status_code == 409


def test_D2_the_analysis_runs_to_the_end_and_the_state_then_carries_the_process_map(
    tmp_path: Path,
) -> None:
    api, gateway, initiative_id = scripted_api(tmp_path)
    before = api.state(initiative_id)
    assert before["can_start"] is True and before["screen"] == "assess"
    started = api.client.post(api.url(initiative_id, "/analyse"), headers=ORIGIN)
    assert started.status_code == 200, started.text
    assert started.json()["pipeline"] == "P-03" and started.json()["mode"] == "live"
    run = finish(api, initiative_id, started.json()["run_id"])
    assert run["status"] == "completed", run["error"]
    state = api.state(initiative_id)
    assert state["screen"] == "process_map" and state["run"]["status"] == "completed"
    assert state["badge"] is None  # no Live chip anywhere
    assert [s["state"] for s in state["phase"]["steps"]] == ["done", "done", "current", "todo"]
    findings = state["findings"]
    assert len(findings["steps"]) == 4 and findings["handovers"]
    assert findings["open_counts"]["total"] is not None
    assert all(item["id"].startswith(("NR-", "OM-")) for item in findings["open_items"])
    assert state["mentioned_not_supplied"] is not None
    assert state["can_start"] is False and state["cannot_start_reason"] == REFUSED_COMPLETED
    again = api.client.post(api.url(initiative_id, "/analyse"), headers=ORIGIN)
    assert again.status_code == 409 and again.json()["detail"] == REFUSED_COMPLETED
    assert len(gateway.calls("p03.extract_steps")) == 1  # nothing was asked a second time


def test_D2_a_failed_analysis_offers_retry_and_retry_runs_only_what_did_not_finish(
    tmp_path: Path,
) -> None:
    api, gateway, initiative_id = scripted_api(tmp_path, link=["bad", "bad", "bad", good_link()])
    first = api.client.post(api.url(initiative_id, "/analyse"), headers=ORIGIN).json()
    assert finish(api, initiative_id, first["run_id"])["status"] == "failed"
    failed = api.state(initiative_id)
    assert failed["screen"] == "process_map"  # the process map built before the failure is kept
    assert failed["can_retry"] is True and failed["can_start"] is True
    retried = api.client.post(api.url(initiative_id, "/analyse/retry"), headers=ORIGIN)
    assert retried.status_code == 200, retried.text
    assert finish(api, initiative_id, retried.json()["run_id"])["status"] == "completed"
    assert len(gateway.calls("p03.extract_steps")) == 1  # steps were not asked again
    assert len(gateway.calls("p06.map_units_to_capabilities")) == 4
    done = api.state(initiative_id)
    assert done["can_retry"] is False and done["mentioned_not_supplied"] is not None


def test_D2_retry_with_no_run_to_retry_is_a_409_and_starts_nothing(tmp_path: Path) -> None:
    api, gateway, initiative_id = scripted_api(tmp_path)
    refused = api.client.post(api.url(initiative_id, "/analyse/retry"), headers=ORIGIN)
    assert refused.status_code == 409 and refused.json()["detail"] == NOTHING_TO_RETRY
    assert gateway.requests == []


def test_D2_while_a_run_is_going_a_second_start_a_new_source_and_a_role_change_are_refused(
    tmp_path: Path,
) -> None:
    api, gateway, initiative_id = scripted_api(tmp_path)
    release = threading.Event()
    reached = threading.Event()

    def hold(request: Any) -> None:
        reached.set()
        assert release.wait(10)

    gateway.after_call = hold
    started = api.client.post(api.url(initiative_id, "/analyse"), headers=ORIGIN).json()
    assert reached.wait(10)
    try:
        assert api.state(initiative_id)["screen"] == "running"
        second = api.client.post(api.url(initiative_id, "/analyse"), headers=ORIGIN)
        assert second.status_code == 409
        late = api.upload(initiative_id, make_pdf("A page that arrives too late."))
        assert late.status_code == 409 and "analysis is running" in late.json()["detail"]
        role = api.client.patch(
            api.url(initiative_id, "/sources/S1"), json={"role": "Target"}, headers=ORIGIN
        )
        assert role.status_code == 409
    finally:
        release.set()
    assert finish(api, initiative_id, started["run_id"])["status"] == "completed"


def test_USR05_the_two_run_routes_are_refused_without_the_apps_own_origin(tmp_path: Path) -> None:
    api, gateway, initiative_id = scripted_api(tmp_path)
    for tail in ("/analyse", "/analyse/retry"):
        for headers in ({}, FOREIGN):
            response = api.client.post(api.url(initiative_id, tail), headers=headers)
            assert response.status_code == 403, (tail, headers)
    assert gateway.requests == [] and api.state(initiative_id)["run"] is None


def test_H6_home_overview_and_the_gaps_tab_show_one_open_item_count_after_the_run(
    tmp_path: Path,
) -> None:
    """M9: one count function. The Home entry, the Overview and the Gaps and Questions tab all
    give the number of items the tab lists, computed items included (spec 05 D4)."""
    api, _, initiative_id = scripted_api(tmp_path)

    def entry() -> dict[str, Any]:
        entries = api.client.get("/api/initiatives").json()["initiatives"]
        return next(e for e in entries if e["id"] == initiative_id)

    assert entry()["open_items"] is None  # nothing analysed: Not recorded, not 0
    assert entry()["computed_open_items"] is None
    started = api.client.post(api.url(initiative_id, "/analyse"), headers=ORIGIN).json()
    assert finish(api, initiative_id, started["run_id"])["status"] == "completed"
    listed = len(api.client.get(api.url(initiative_id, "/gaps")).json()["items"])
    assert entry()["open_items"] == listed
    assert entry()["computed_open_items"] is None  # never a second count beside it
    overview = api.client.get(f"/api/initiatives/{initiative_id}/overview").json()
    text = next(c["value"] for c in overview["counts"] if c["label"] == "Open Items")
    assert text == ("No open items" if listed == 0 else f"{listed} open item{'s' * (listed != 1)}")

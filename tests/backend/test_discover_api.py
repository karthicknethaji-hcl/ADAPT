"""The Discover API (spec 05; stories D1 to D3, S-F3, S-F6, A4, FND-14, AIS-17; M5 plan section 5).
The gateway is a fake and the loopback guard is in front of every route, as in the running app.
Everything is synthetic; no test here reaches the network."""

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.routes import discover as discover_routes
from discover import pdf_pages
from discover.guard import OFF_REASON
from repository.json_store import JsonFileRepository
from tests.backend.frame_support import PROMPT_DIR
from tests.backend.helpers import loopback_client, make_settings
from tests.backend.runs_support import FakeGateway, result
from tests.backend.test_discover_guard import FIXTURES
from tests.backend.test_discover_pages import make_pdf
from tests.backend.test_discover_service import make_reference

ORIGIN = {"Origin": "http://localhost:5173"}
FOREIGN = {"Origin": "https://example.org"}
S1_PDF = "synthetic_s1_equipment_loan_procedure.pdf"
S2_PDF = "synthetic_s2_equipment_loan_quick_guide.pdf"


def fixture(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


class Api:
    def __init__(self, tmp_path: Path, *, switch_on: bool = False) -> None:
        self.data_dir = tmp_path / "data"
        settings = make_settings(
            data_dir=self.data_dir,
            demo_data_dir=tmp_path / "no-demo",
            prompt_dir=PROMPT_DIR,
            live_ai_enabled=True,
            live_ai_on_reference_data=True,
            live_ai_on_non_synthetic_data=switch_on,
        )
        self.app = create_app(settings, load_reference=False, gateway=FakeGateway(result("{}")))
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


def test_A4_a_real_file_with_the_switch_off_shows_the_exact_text_and_never_the_switch(
    api: Api,
) -> None:
    initiative_id = api.create()
    api.upload(initiative_id, make_pdf("Some words that are not on the synthetic list."))
    text = api.client.get(api.url(initiative_id)).text
    state = json.loads(text)
    assert state["live_ai"] == {"allowed": False, "reason": OFF_REASON, "notice": None}
    assert state["sources"][0]["synthetic"] is False
    assert "LIVE_AI" not in text and "cleared" not in text.lower()


def test_A4_with_the_switch_on_the_state_carries_the_notice(tmp_path: Path) -> None:
    api = Api(tmp_path, switch_on=True)
    initiative_id = api.create()
    api.upload(initiative_id, make_pdf("Some words that are not on the synthetic list."))
    live_ai = api.state(initiative_id)["live_ai"]
    assert live_ai["allowed"] is True and live_ai["reason"] is None
    assert (
        live_ai["notice"] == "Live AI is on. Source pages and text are sent to the Anthropic API."
    )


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

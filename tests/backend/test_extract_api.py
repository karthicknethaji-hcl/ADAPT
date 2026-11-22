"""The extraction routes (M6b; spec 05 DIS-20 to DIS-30; stories D4, A4, USR-05, R1): what the
Roles and RACI tab reads before, during and after the run, the refusals with their reasons, and the
Retry. The gateway is a script and the loopback guard is in front of every route. Synthetic only."""

from pathlib import Path

from discover.extract_pipeline import REFUSED_DONE, REFUSED_NOT_ANALYSED, REFUSED_REFERENCE
from discover.service import NOTHING_TO_RETRY_EXTRACT
from tests.backend.extract_support import good_raci, good_roles, good_rules
from tests.backend.test_discover_api import (
    FOREIGN,
    ORIGIN,
    Api,
    finish,
    scripted_api,
)
from tests.backend.test_discover_service import make_reference


def scripted_extract_api(tmp_path: Path, *, raci: list[str] | None = None) -> tuple[Api, str]:
    api, gateway, initiative_id = scripted_api(tmp_path)
    gateway.script("p08.extract_roles", good_roles())
    gateway.script("p08.extract_rules", good_rules())
    gateway.script("p08.assign_raci", *(raci or [good_raci()]))
    return api, initiative_id


def analyse(api: Api, initiative_id: str) -> None:
    started = api.client.post(api.url(initiative_id, "/analyse"), headers=ORIGIN)
    assert started.status_code == 200, started.text
    assert finish(api, initiative_id, started.json()["run_id"])["status"] == "completed"


def test_D4_before_the_analysis_extract_is_not_offered_and_says_why(tmp_path: Path) -> None:
    api, initiative_id = scripted_extract_api(tmp_path)
    state = api.client.get(api.url(initiative_id, "/extract")).json()
    assert state["can_extract"] is False and state["cannot_extract_reason"] == REFUSED_NOT_ANALYSED
    assert state["run"] is None and state["extracted"] is False and state["completed"] == []
    refused = api.client.post(api.url(initiative_id, "/extract"), headers=ORIGIN)
    assert refused.status_code == 409 and refused.json()["detail"] == REFUSED_NOT_ANALYSED


def test_D4_the_extraction_runs_and_the_roles_tab_then_carries_roles_rules_and_raci(
    tmp_path: Path,
) -> None:
    api, initiative_id = scripted_extract_api(tmp_path)
    analyse(api, initiative_id)
    before = api.client.get(api.url(initiative_id, "/extract")).json()
    assert before["can_extract"] is True and before["cannot_extract_reason"] is None
    roles_before = api.client.get(api.url(initiative_id, "/roles")).json()
    assert roles_before["extracted"] is False
    started = api.client.post(api.url(initiative_id, "/extract"), headers=ORIGIN)
    assert started.status_code == 200, started.text
    assert started.json()["pipeline"] == "P-08" and started.json()["mode"] == "live"
    run = finish(api, initiative_id, started.json()["run_id"])
    assert run["status"] == "completed", run["error"]
    after = api.client.get(api.url(initiative_id, "/extract")).json()
    assert after["extracted"] is True and after["can_extract"] is False
    assert after["cannot_extract_reason"] == REFUSED_DONE
    assert after["completed"] == ["roles", "rules", "raci"]
    assert after["run"]["status"] == "completed" and after["run"]["pipeline"] == "P-08"
    roles = api.client.get(api.url(initiative_id, "/roles")).json()
    assert roles["extracted"] is True and roles["reference"] is False
    assert [r["name"] for r in roles["roles"]] == ["borrower", "department head", "store keeper"]
    assert len(roles["rows"]) == 4 and len(roles["rules"]) == 2
    assert roles["coverage"]["total"] == 4
    again = api.client.post(api.url(initiative_id, "/extract"), headers=ORIGIN)
    assert again.status_code == 409 and again.json()["detail"] == REFUSED_DONE


def test_A4_a_failed_extraction_offers_retry_and_retry_runs_only_what_did_not_finish(
    tmp_path: Path,
) -> None:
    from tests.backend.extract_support import raci_reply, raci_row

    short = raci_reply([raci_row("ST-01", [])])
    api, initiative_id = scripted_extract_api(tmp_path, raci=[short, short, short, good_raci()])
    analyse(api, initiative_id)
    started = api.client.post(api.url(initiative_id, "/extract"), headers=ORIGIN)
    run = finish(api, initiative_id, started.json()["run_id"])
    assert run["status"] == "failed"
    state = api.client.get(api.url(initiative_id, "/extract")).json()
    assert state["can_retry"] is True and state["completed"] == ["roles", "rules"]
    retried = api.client.post(api.url(initiative_id, "/extract/retry"), headers=ORIGIN)
    assert retried.status_code == 200, retried.text
    assert finish(api, initiative_id, retried.json()["run_id"])["status"] == "completed"
    assert api.client.get(api.url(initiative_id, "/extract")).json()["extracted"] is True


def test_A4_retry_with_no_extraction_to_retry_is_a_409_and_starts_nothing(tmp_path: Path) -> None:
    api, initiative_id = scripted_extract_api(tmp_path)
    analyse(api, initiative_id)
    refused = api.client.post(api.url(initiative_id, "/extract/retry"), headers=ORIGIN)
    assert refused.status_code == 409 and refused.json()["detail"] == NOTHING_TO_RETRY_EXTRACT
    assert api.client.get(api.url(initiative_id, "/extract")).json()["run"] is None


def test_D4_the_reference_initiative_is_not_extracted_again_and_says_so(tmp_path: Path) -> None:
    api = Api(tmp_path)
    initiative_id = make_reference(api.repository)
    state = api.client.get(api.url(initiative_id, "/extract")).json()
    assert state["reference"] is True and state["can_extract"] is False
    assert state["cannot_extract_reason"] == REFUSED_REFERENCE and state["run"] is None
    refused = api.client.post(api.url(initiative_id, "/extract"), headers=ORIGIN)
    assert refused.status_code == 409 and refused.json()["detail"] == REFUSED_REFERENCE


def test_USR05_the_two_extract_routes_are_refused_without_the_apps_own_origin(
    tmp_path: Path,
) -> None:
    api, initiative_id = scripted_extract_api(tmp_path)
    for tail in ("/extract", "/extract/retry"):
        assert api.client.post(api.url(initiative_id, tail), headers=FOREIGN).status_code == 403
        assert api.client.post(api.url(initiative_id, tail)).status_code == 403


def test_D4_a_frozen_baseline_has_its_next_version_opened_first_and_a_refused_start_opens_none(
    tmp_path: Path,
) -> None:
    api, initiative_id = scripted_extract_api(tmp_path)
    analyse(api, initiative_id)
    approved = api.client.post(api.url(initiative_id, "/approve"), headers=ORIGIN)
    assert approved.status_code == 200, approved.text
    versions = api.repository.read_records(initiative_id, "discover_versions")
    assert isinstance(versions, dict) and versions["draft"] is None
    state = api.client.get(api.url(initiative_id, "/extract")).json()
    assert state["can_extract"] is True and state["cannot_extract_reason"] is None
    started = api.client.post(api.url(initiative_id, "/extract"), headers=ORIGIN)
    assert started.status_code == 200, started.text
    assert finish(api, initiative_id, started.json()["run_id"])["status"] == "completed"
    after = api.repository.read_records(initiative_id, "discover_versions")
    assert isinstance(after, dict) and after["draft"] == "0.2"
    # A start that is refused (already extracted) opens nothing more.
    again = api.client.post(api.url(initiative_id, "/extract"), headers=ORIGIN)
    assert again.status_code == 409 and again.json()["detail"] == REFUSED_DONE

"""The Refine routes of the Roles and RACI tab and the workshop questions (M6c; DIS-45, USR-05):
what is read, what is refused and in whose words. The model run itself is tested through the service
(test_findings_refine.py). Synthetic only."""

from pathlib import Path

from discover.findings_refine_service import NOTHING_TO_ASK
from tests.backend.test_discover_api import FOREIGN, ORIGIN, Api
from tests.backend.test_discover_service import make_reference


def base(initiative_id: str, kind: str = "roles") -> str:
    return f"/api/initiatives/{initiative_id}/discover/refine/{kind}"


def test_D8_a_conversation_that_has_not_started_is_empty_and_offers_the_pills_of_the_active_prompt(
    tmp_path: Path,
) -> None:
    api = Api(tmp_path)
    initiative_id = api.create()
    for kind, first in (("roles", "Find rows with no Accountable role"), ("questions", "Merge")):
        state = api.client.get(base(initiative_id, kind)).json()
        assert state["kind"] == kind and state["messages"] == []
        assert state["pending"] is None and state["failed"] is None
        assert state["prompt_version"] == 1 and state["pills"][0].startswith(first)


def test_D8_asking_about_nothing_is_a_422_with_the_reason_and_stores_nothing(
    tmp_path: Path,
) -> None:
    api = Api(tmp_path)
    initiative_id = api.create()
    blank = api.client.post(
        base(initiative_id), json={"message": "  ", "ids": "all"}, headers=ORIGIN
    )
    assert blank.status_code == 422 and blank.json()["detail"] == "Write what you want changed."
    nothing = api.client.post(
        base(initiative_id), json={"message": "Look.", "ids": "all"}, headers=ORIGIN
    )
    assert nothing.status_code == 422 and nothing.json()["detail"] == NOTHING_TO_ASK
    assert api.client.get(base(initiative_id)).json()["messages"] == []


def test_D8_an_unknown_kind_a_missing_initiative_and_a_missing_proposal_are_refused(
    tmp_path: Path,
) -> None:
    api = Api(tmp_path)
    initiative_id = api.create()
    assert api.client.get(base(initiative_id, "steps")).status_code == 422
    assert api.client.get(base("ini-99999999")).status_code == 404
    gone = api.client.post(base(initiative_id) + "/proposals/p-9/apply", headers=ORIGIN)
    assert gone.status_code == 404


def test_USR05_every_refine_post_is_refused_without_the_apps_own_origin(tmp_path: Path) -> None:
    api = Api(tmp_path)
    initiative_id = make_reference(api.repository)
    for kind in ("roles", "questions"):
        for tail in ("", "/proposals/p-1/apply", "/proposals/p-1/discard", "/proposals/p-1/undo"):
            url = base(initiative_id, kind) + tail
            body = {"message": "x", "ids": "all"} if tail == "" else None
            assert api.client.post(url, json=body, headers=FOREIGN).status_code == 403
            assert api.client.post(url, json=body).status_code == 403

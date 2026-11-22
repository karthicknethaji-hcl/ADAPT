"""Stories USR-05 (every write refused without the app's own Origin), D4, D5 and D6 over HTTP, and
S-F6 (a refusal changes nothing): the routes of the findings tabs on the synthetic reference file.
The
gateway is a fake and no test here reaches the network."""

from pathlib import Path
from typing import Any

import pytest

from loaders.reference_loader import ReferenceLoader
from loaders.reference_manifest import INITIATIVE_ID
from tests.backend.helpers import ticking_clock
from tests.backend.reference_fixture import write_demo_folder
from tests.backend.test_discover_api import FOREIGN, ORIGIN, Api


@pytest.fixture
def api(tmp_path: Path) -> Api:
    rig = Api(tmp_path)
    folder, manifest = write_demo_folder(tmp_path / "demo")
    ReferenceLoader(rig.data_dir, folder, manifest=manifest, clock=ticking_clock()).ensure()
    return rig


def url(tail: str, initiative_id: str = INITIATIVE_ID) -> str:
    return f"/api/initiatives/{initiative_id}/discover{tail}"


def send(api: Api, method: str, tail: str, body: Any = None, headers: Any = ORIGIN) -> Any:
    return api.client.request(method, url(tail), json=body, headers=headers)


def test_D4_the_roles_tab_reads_in_one_call(api: Api) -> None:
    response = api.client.get(url("/roles"))
    assert response.status_code == 200
    body = response.json()
    assert body["extracted"] is True and body["reference"] is True
    assert [row["id"] for row in body["rows"]] == ["RC-CW-01", "RC-CP-01", "RC-HW-01", "RC-CS-01"]
    assert body["coverage"]["no_role"] == 1 and body["conflicts"][0]["id"] == "A-01"


def test_D6_the_other_two_tabs_and_the_details_read(api: Api) -> None:
    assert api.client.get(url("/coverage")).json()["groups"][0]["rows"][0]["status"] == (
        "Partly Evidenced"
    )
    assert api.client.get(url("/coverage/C1.1.1")).status_code == 200
    assert [i["id"] for i in api.client.get(url("/gaps")).json()["items"]][:2] == ["DF-01", "DF-02"]
    assert api.client.get(url("/gaps/items/DF-01")).status_code == 200
    assert api.client.get(url("/roles/R-01")).status_code == 200


def test_USR05_every_write_is_refused_without_the_apps_own_origin(api: Api) -> None:
    writes = [
        ("POST", "/raci/RC-CW-01/R-01/review", {"action": "accept"}),
        ("PATCH", "/raci/RC-HW-01/R-03", {"letters": ["R", "A"], "reason": "why"}),
        ("POST", "/raci/RC-CW-01/R-01/comments", {"text": "x"}),
        ("POST", "/raci/RC-HW-01/reviewed", {"reviewed": True}),
        ("POST", "/rules/SD-01/requirement", None),
        ("POST", "/gaps/items/DF-01/question", {"included": True}),
        ("POST", "/gaps/high-priority", None),
        ("POST", "/gaps/questions", {"text": "x"}),
        ("PATCH", "/gaps/questions/Q-01", {"priority": "Low"}),
        ("POST", "/gaps/questions/Q-02/move", {"direction": "up"}),
        ("DELETE", "/gaps/questions/Q-01", None),
    ]
    for method, tail, body in writes:
        assert send(api, method, tail, body, FOREIGN).status_code == 403, (method, tail)
    assert api.client.get(url("/gaps")).json()["questions"][0]["priority"] == "Blocking"


def test_D4_refusals_are_plain_text_with_the_right_status(api: Api) -> None:
    assert send(api, "GET", "/roles/R-99").status_code == 404
    assert send(api, "POST", "/raci/NOPE/R-01/review", {"action": "accept"}).status_code == 404
    refused = send(api, "PATCH", "/raci/RC-HW-01/R-03", {"letters": ["R", "A"], "reason": " "})
    assert refused.status_code == 422 and "reason" in refused.json()["detail"].lower()
    assert (
        send(api, "PATCH", "/raci/RC-HW-01/R-03", {"letters": ["Z"], "reason": "x"}).status_code
        == 422
    )
    send(api, "POST", "/raci/RC-CW-01/R-01/review", {"action": "accept"})
    again = send(api, "POST", "/raci/RC-CW-01/R-01/review", {"action": "accept"})
    assert again.status_code == 409 and "Nothing in this cell" in again.json()["detail"]


def test_D4_an_edit_over_http_returns_the_cell_with_the_ringed_letter(api: Api) -> None:
    response = send(
        api, "PATCH", "/raci/RC-HW-01/R-03", {"letters": ["R", "A"], "reason": "The slip says so"}
    )
    assert response.status_code == 200
    kinds = {item["letter"]: item["kind"] for item in response.json()["letters"]}
    assert kinds == {"R": "stated", "A": "added"}


def test_D5_a_rule_is_sent_once_over_http(api: Api) -> None:
    first = send(api, "POST", "/rules/SD-01/requirement")
    assert first.status_code == 201 and first.json()["disposition"] == "Not recorded"
    second = send(api, "POST", "/rules/SD-01/requirement")
    assert second.status_code == 409 and first.json()["id"] in second.json()["detail"]
    assert send(api, "POST", "/rules/XX/requirement").status_code == 404


def test_DIS28_many_rules_are_sent_over_http(api: Api) -> None:
    done = send(api, "POST", "/rules/send-to-requirements", {"rule_ids": ["SD-01", "LG-01"]})
    assert done.status_code == 200
    assert [made["rule_id"] for made in done.json()["sent"]] == ["SD-01", "LG-01"]
    again = send(api, "POST", "/rules/send-to-requirements", {"rule_ids": ["SD-01"]})
    assert again.json() == {"sent": [], "already": ["SD-01"]}
    assert send(api, "POST", "/rules/send-to-requirements", {"rule_ids": []}).status_code == 422
    too_many = [f"X-{n}" for n in range(5001)]  # the cap only stops a runaway request
    assert (
        send(api, "POST", "/rules/send-to-requirements", {"rule_ids": too_many}).status_code == 422
    )
    assert send(api, "POST", "/rules/send-to-requirements", {"rule_ids": ["XX"]}).status_code == 404
    assert (
        send(
            api, "POST", "/rules/send-to-requirements", {"rule_ids": ["SD-01"]}, FOREIGN
        ).status_code
        == 403
    )


def test_D6_questions_can_be_made_and_changed_over_http(api: Api) -> None:
    ticked = send(api, "POST", "/gaps/items/DF-02/question", {"included": True}).json()
    assert [q["item_id"] for q in ticked["questions"] if q["item_id"]] == ["DF-02"]
    made = send(api, "POST", "/gaps/questions", {"text": "Who signs?", "priority": "High"})
    assert made.status_code == 201
    new_id = made.json()["questions"][-1]["id"]
    assert (
        send(api, "PATCH", f"/gaps/questions/{new_id}", {"text": "Who signs it?"}).json()["text"]
        == "Who signs it?"
    )
    assert (
        send(api, "POST", f"/gaps/questions/{new_id}/move", {"direction": "up"}).status_code == 200
    )
    gone = send(api, "DELETE", f"/gaps/questions/{new_id}").json()
    assert new_id not in [q["id"] for q in gone["questions"]]
    assert send(api, "POST", "/gaps/high-priority").json() == {"added": 1, "already": 0}

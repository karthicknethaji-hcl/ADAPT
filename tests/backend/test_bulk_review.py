"""Stories D4 and D5 (spec 05 DIS-25 for letters; BRV-01 to BRV-18 of the bulk review change request
of 23 Nov 2026 for roles and rules), FND-10 (a failed unit is never accepted), FND-11 (a frozen
baseline refuses every change), USR-05 (every write needs the app's own Origin) and S-F6 (a refusal
changes nothing). Synthetic data only; recorded replies, no network."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from discover import bulk_review
from discover.edit_errors import EditConflict
from discover.findings_schemas import BulkReviewResult, ShownReviewBody
from discover.findings_service import NoSuchFinding
from repository.models import Unit
from tests.backend.findings_support import FROZEN, Rig
from tests.backend.helpers import ticking_clock
from tests.backend.test_discover_api import FOREIGN, ORIGIN, Api
from tests.backend.test_findings_api import api as api  # noqa: F401  (the fixture)

ALL_ROWS = ["RC-CW-01", "RC-CP-01", "RC-HW-01", "RC-CS-01"]
PENDING = "vision_spot_check_pending"


def _cells(rig: Rig) -> list[Unit]:
    return rig.repository.list_units(rig.id, "raci_cell")


def _put(rig: Rig, unit: Unit, **changes: Any) -> Unit:
    changed = Unit.from_json({**unit.to_json(), **changes})
    rig.repository.put_unit(rig.id, changed)
    return changed


def _accept(rig: Rig, rows: list[str] | None = None, *, dry_run: bool = False) -> BulkReviewResult:
    return rig.service.review_shown(
        rig.id, action="accept", row_ids=rows or ALL_ROWS, unit_ids=[], dry_run=dry_run
    )


# --- letters: Accept All Shown ---------------------------------------------------------------


def test_D4_a_dry_run_counts_what_a_real_accept_does_and_writes_nothing(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    before = [(u.id, u.review) for u in _cells(rig)]
    preview = _accept(rig, dry_run=True)
    assert [(u.id, u.review) for u in _cells(rig)] == before
    real = _accept(rig)
    assert preview.dry_run is True and real.dry_run is False
    assert preview.model_copy(update={"dry_run": False}) == real  # every count, not only some
    assert real.changed > 0 and all(
        u.review == "accepted" for u in _cells(rig) if u.id in real.unit_ids
    )


def test_D4_a_low_confidence_inferred_letter_is_skipped_and_left_for_review_next(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path)
    result = _accept(rig)
    assert result.skipped_low == 1  # RC-CW-01 holds one Low inferred C
    skipped = [u for u in _cells(rig) if u.basis == "Inferred" and u.confidence == "Low"]
    assert skipped and all(u.review == "not_reviewed" for u in skipped)
    assert next(
        r for r in rig.service.roles(rig.id).rows if r.id == "RC-CW-01"
    ).needs_review  # still asks for Review Next


def test_D4_with_stated_only_on_the_inferred_letters_are_not_shown_so_not_accepted(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path)
    everything = _accept(rig, dry_run=True)
    stated = rig.service.review_shown(
        rig.id, action="accept", row_ids=ALL_ROWS, unit_ids=[], stated_only=True, dry_run=False
    )
    inferred = {u.id for u in _cells(rig) if u.basis == "Inferred"}
    assert inferred and not inferred & set(stated.unit_ids)
    assert stated.skipped_low == 0  # a Low inferred letter is not shown, so it is not counted
    assert stated.changed < everything.changed + 1 and stated.changed > 0
    assert all(u.review == "not_reviewed" for u in _cells(rig) if u.id in inferred)


def test_D4_accept_all_shown_never_marks_a_row_reviewed_or_lifts_its_flag(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    result = _accept(rig)
    after = {r.id: r for r in rig.service.roles(rig.id).rows}
    assert result.rows_left_flagged == 3
    for row_id in ("RC-CP-01", "RC-HW-01", "RC-CS-01"):
        assert after[row_id].flags and after[row_id].needs_review
        assert after[row_id].reviewed_by_you is False


def test_D4_accepting_again_changes_nothing(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    first = _accept(rig)
    second = _accept(rig)
    assert second.changed == 0 and second.already == first.changed
    assert second.unit_ids == []


def test_D4_every_letter_accepted_gets_one_history_entry(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    result = _accept(rig)
    by_id = {u.id: u for u in _cells(rig)}
    for unit_id in result.unit_ids:
        entries = [e for e in by_id[unit_id].history if e.action == "accept"]
        assert len(entries) == 1 and entries[0].review_after == "accepted"


def test_FND10_a_letter_a_verifier_rejected_is_skipped_not_accepted(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    unit = rig.repository.get_unit(rig.id, "raci_cell", "RC-HW-01.R-03.R")
    _put(rig, unit, verification="rejected")
    result = _accept(rig)
    assert result.skipped_other == 1
    assert rig.repository.get_unit(rig.id, "raci_cell", unit.id).review == "not_reviewed"


def test_D4_a_letter_waiting_for_a_page_check_is_skipped(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    unit = rig.repository.get_unit(rig.id, "raci_cell", "RC-HW-01.R-03.R")
    _put(rig, unit, verification=PENDING)
    result = _accept(rig)
    assert result.skipped_pending == 1
    assert rig.repository.get_unit(rig.id, "raci_cell", unit.id).review == "not_reviewed"


def test_D4_undo_puts_back_exactly_the_letters_the_accept_made(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    kept = rig.repository.get_unit(rig.id, "raci_cell", "RC-HW-01.R-03.R")
    rig.service.review_cell(rig.id, "RC-HW-01", "R-03", "accept", None)  # accepted on its own
    result = _accept(rig)
    assert kept.id not in result.unit_ids
    undone = rig.service.review_shown(
        rig.id, action="reset", row_ids=[], unit_ids=result.unit_ids, dry_run=False
    )
    assert undone.changed == len(result.unit_ids)
    by_id = {u.id: u for u in _cells(rig)}
    assert all(by_id[i].review == "not_reviewed" for i in result.unit_ids)
    assert by_id[kept.id].review == "accepted"


def test_S_F6_a_row_or_letter_that_is_not_there_is_refused_and_nothing_changes(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path)
    before = [(u.id, u.review) for u in _cells(rig)]
    with pytest.raises(NoSuchFinding):
        _accept(rig, ["RC-CW-01", "RC-NONE"])
    with pytest.raises(NoSuchFinding):
        rig.service.review_shown(
            rig.id, action="reset", row_ids=[], unit_ids=["NOPE.R-01.R"], dry_run=False
        )
    assert [(u.id, u.review) for u in _cells(rig)] == before


def test_FND11_a_frozen_baseline_refuses_every_bulk_review(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    rig.frozen = True
    attempts: list[Callable[[], object]] = [
        lambda: _accept(rig),
        lambda: _accept(rig, dry_run=True),
        lambda: rig.service.review_many(
            rig.id, kind="role", action="accept", ids=["R-01"], dry_run=False
        ),
        lambda: rig.service.review_many(
            rig.id, kind="rule", action="accept", ids=["SD-01"], dry_run=False
        ),
    ]
    for attempt in attempts:
        with pytest.raises(EditConflict) as raised:
            attempt()
        assert str(raised.value) == FROZEN


# --- the pure rules --------------------------------------------------------------------------


def _unit(rig: Rig, **changes: Any) -> Unit:
    base = rig.repository.get_unit(rig.id, "raci_cell", "RC-HW-01.R-03.R")
    return Unit.from_json({**base.to_json(), **changes})


def test_D4_a_page_check_lifts_the_wait_of_what_rests_on_the_page(tmp_path: Path) -> None:
    """Roles, rules and letters keep the state given at extraction (R1 of the change request); the
    page check changes the evidence unit, so the wait is read from it."""
    rig = Rig(tmp_path)
    waiting = _unit(rig, verification=PENDING, trigger_unit_id="EV-1")
    ev_waiting = _unit(rig, id="EV-1", kind="evidence_unit", verification=PENDING)
    ev_checked = _unit(rig, id="EV-1", kind="evidence_unit", verification="verified_by_human")
    assert bulk_review.still_waits_for_a_page_check(waiting, {"EV-1": ev_waiting}) is True
    assert bulk_review.still_waits_for_a_page_check(waiting, {"EV-1": ev_checked}) is False
    assert bulk_review.still_waits_for_a_page_check(waiting, {}) is True  # no evidence: as stored
    verified = _unit(rig, verification="verified", trigger_unit_id="EV-1")
    assert bulk_review.still_waits_for_a_page_check(verified, {"EV-1": ev_waiting}) is False


def test_D4_a_checked_page_lets_a_waiting_letter_be_accepted(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    unit = _unit(rig, verification=PENDING, trigger_unit_id="EV-1")
    ev = _unit(rig, id="EV-1", kind="evidence_unit", verification="verified_by_human")
    outcome = bulk_review.accept_shown(
        [unit], {"EV-1": ev}, ticking_clock(), skip_low_inferred=True
    )
    assert [u.review for u in outcome.changed] == ["accepted"] and outcome.skipped_pending == 0


def test_D4_the_body_names_what_to_act_on() -> None:
    with pytest.raises(ValueError, match="rows"):
        ShownReviewBody(action="accept")
    with pytest.raises(ValueError, match="letters"):
        ShownReviewBody(action="reset")
    assert ShownReviewBody(action="reset", unit_ids=["x"]).dry_run is False


# --- roles and rules --------------------------------------------------------------------------


def test_BRV10_a_role_is_marked_reviewed_and_the_mark_taken_back(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    state = rig.service.roles(rig.id)
    first = state.roles[0]
    assert first.review == "not_reviewed" and first.can_review and not first.can_reset_review
    ids = [role.id for role in state.roles]
    done = rig.service.review_many(rig.id, kind="role", action="accept", ids=ids, dry_run=False)
    assert done.changed == len(ids)
    after = rig.service.roles(rig.id).roles
    assert {r.review_label for r in after} == {"Reviewed"} and all(
        r.can_reset_review for r in after
    )
    again = rig.service.review_many(rig.id, kind="role", action="accept", ids=ids, dry_run=False)
    assert again.changed == 0 and again.already == len(ids)
    back = rig.service.review_many(rig.id, kind="role", action="reset", ids=ids, dry_run=False)
    assert back.changed == len(ids)
    assert {r.review_label for r in rig.service.roles(rig.id).roles} == {"Not Reviewed"}


def test_BRV13_marking_a_role_changes_that_role_and_nothing_it_rests_on(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    before = {u.id: u.review for u in _cells(rig)}
    rules_before = {u.id: u.review for u in rig.repository.list_units(rig.id, "rule")}
    rig.service.review_many(rig.id, kind="role", action="accept", ids=["R-01"], dry_run=False)
    assert {u.id: u.review for u in _cells(rig)} == before
    assert {u.id: u.review for u in rig.repository.list_units(rig.id, "rule")} == rules_before
    assert {r.id: r.review for r in rig.service.roles(rig.id).roles}["R-01"] == "accepted"


def test_BRV15_a_rule_is_marked_reviewed_apart_from_sending_it(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    rules = rig.service.roles(rig.id).rules
    ids = [rule.id for rule in rules]
    preview = rig.service.review_many(rig.id, kind="rule", action="accept", ids=ids, dry_run=True)
    assert all(r.review == "not_reviewed" for r in rig.service.roles(rig.id).rules)
    real = rig.service.review_many(rig.id, kind="rule", action="accept", ids=ids, dry_run=False)
    assert preview.changed == real.changed == len(ids)
    rig.service.send_to_requirements(rig.id, ids[0])
    sent = next(r for r in rig.service.roles(rig.id).rules if r.id == ids[0])
    assert sent.requirement_id is not None and sent.review == "accepted"


def test_BRV10_a_rule_waiting_for_a_page_check_cannot_be_marked(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    rule = rig.repository.list_units(rig.id, "rule")[0]
    _put(rig, rule, verification=PENDING)
    shown = next(r for r in rig.service.roles(rig.id).rules if r.id == rule.id)
    assert shown.can_review is False and shown.review_label == "Waiting for Page Check"
    result = rig.service.review_many(
        rig.id, kind="rule", action="accept", ids=[rule.id], dry_run=False
    )
    assert (result.changed, result.skipped_pending) == (0, 1)


def test_S_F6_a_role_or_rule_that_is_not_there_is_refused(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    with pytest.raises(NoSuchFinding):
        rig.service.review_many(rig.id, kind="role", action="accept", ids=["R-99"], dry_run=False)
    with pytest.raises(NoSuchFinding):
        rig.service.review_many(rig.id, kind="rule", action="accept", ids=["XX-99"], dry_run=False)


# --- over HTTP -----------------------------------------------------------------------------------


def _send(api: Api, tail: str, body: Any, headers: Any = ORIGIN) -> Any:
    url = f"/api/initiatives/{_initiative(api)}/discover{tail}"
    return api.client.request("POST", url, json=body, headers=headers)


def _initiative(api: Api) -> str:
    from loaders.reference_manifest import INITIATIVE_ID

    return INITIATIVE_ID


def test_USR05_the_three_bulk_writes_are_refused_without_the_apps_own_origin(api: Api) -> None:  # noqa: F811
    for tail, body in (
        ("/raci/review-shown", {"action": "accept", "row_ids": ["RC-CW-01"]}),
        ("/roles/review", {"action": "accept", "ids": ["R-01"]}),
        ("/rules/review", {"action": "accept", "ids": ["SD-01"]}),
    ):
        assert _send(api, tail, body, FOREIGN).status_code == 403, tail


def test_D4_the_bulk_routes_answer_with_counts_and_plain_refusals(api: Api) -> None:  # noqa: F811
    preview = _send(
        api, "/raci/review-shown", {"action": "accept", "row_ids": ALL_ROWS, "dry_run": True}
    )
    assert preview.status_code == 200
    body = preview.json()
    assert body["dry_run"] is True and body["changed"] > 0 and body["rows_left_flagged"] == 3
    real = _send(api, "/raci/review-shown", {"action": "accept", "row_ids": ALL_ROWS})
    assert real.json()["unit_ids"] == body["unit_ids"]
    undo = _send(
        api, "/raci/review-shown", {"action": "reset", "unit_ids": real.json()["unit_ids"]}
    )
    assert undo.status_code == 200 and undo.json()["changed"] == real.json()["changed"]
    assert (
        _send(api, "/raci/review-shown", {"action": "accept", "row_ids": ["NOPE"]}).status_code
        == 404
    )
    assert _send(api, "/raci/review-shown", {"action": "accept"}).status_code == 422
    assert _send(api, "/roles/review", {"action": "accept", "ids": []}).status_code == 422
    roles = _send(api, "/roles/review", {"action": "accept", "ids": ["R-01", "R-02"]})
    assert roles.status_code == 200 and roles.json()["changed"] == 2
    state = api.client.get(f"/api/initiatives/{_initiative(api)}/discover/roles").json()
    assert {r["id"]: r["review"] for r in state["roles"]}["R-01"] == "accepted"


# --- the rules the reviewer asked to see tested -------------------------------------------------


def test_BRV02_a_unit_resting_on_a_missing_evidence_unit_stays_waiting(tmp_path: Path) -> None:
    """Two evidence units are cited; one is checked and one cannot be found. The unit is not
    lifted: a unit that cannot be read cannot count as checked."""
    rig = Rig(tmp_path)
    base = rig.repository.get_unit(rig.id, "raci_cell", "RC-HW-01.R-03.R")
    waiting = Unit.from_json(
        {**base.to_json(), "verification": PENDING, "unit_ids": ["EV-1", "EV-GONE"]}
    )
    checked = Unit.from_json(
        {
            **base.to_json(),
            "id": "EV-1",
            "kind": "evidence_unit",
            "verification": "verified_by_human",
        }
    )
    assert bulk_review.still_waits_for_a_page_check(waiting, {"EV-1": checked}) is True
    both = {"EV-1": checked, "EV-GONE": Unit.from_json({**checked.to_json(), "id": "EV-GONE"})}
    assert bulk_review.still_waits_for_a_page_check(waiting, both) is False


def test_D4_accept_skips_what_a_person_already_decided_and_counts_it(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    cells = {u.id: u for u in _cells(rig)}
    rejected = rig.service.review_cell(rig.id, "RC-HW-01", "R-03", "reject", "not so")
    assert rejected.review == "rejected"
    rig.service.review_cell(rig.id, "RC-CW-01", "R-01", "accept", None)
    result = _accept(rig)
    assert result.skipped_other >= 1  # the letter a person rejected
    assert result.already >= 1  # the letter a person accepted
    assert not set(result.unit_ids) & {u for u, v in cells.items() if v.review != "not_reviewed"}


def test_D4_reset_leaves_edited_and_rejected_units_alone(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    rig.service.review_cell(rig.id, "RC-HW-01", "R-03", "reject", "not so")
    rig.service.review_cell(rig.id, "RC-CW-01", "R-01", "accept", None)
    ids = [u.id for u in _cells(rig) if u.review in ("rejected", "accepted")]
    out = bulk_review.reset_accepted([u for u in _cells(rig) if u.id in ids], ticking_clock())
    assert {u.review for u in out.changed} == {"not_reviewed"} and out.skipped_other >= 1
    kept = [u for u in _cells(rig) if u.review == "rejected"]
    assert kept and all(u.id not in {c.id for c in out.changed} for u in kept)


def test_FND10_a_role_or_rule_a_verifier_rejected_is_skipped(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    role = rig.repository.list_units(rig.id, "role")[0]
    rule = rig.repository.list_units(rig.id, "rule")[0]
    _put(rig, role, verification="rejected")
    _put(rig, rule, verification="rejected")
    one = rig.service.review_many(
        rig.id, kind="role", action="accept", ids=[role.id], dry_run=False
    )
    two = rig.service.review_many(
        rig.id, kind="rule", action="accept", ids=[rule.id], dry_run=False
    )
    assert (one.changed, one.skipped_other) == (0, 1) and (two.changed, two.skipped_other) == (0, 1)

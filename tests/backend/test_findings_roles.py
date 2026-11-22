"""Stories D4 and D5 (spec 05 DIS-20 to DIS-30, DIS-43; FND-11): Roles and RACI on the synthetic
reference file. Synthetic data only; the real file is read by the golden test."""

from pathlib import Path

import pytest

from discover.edit_errors import EditConflict, EditRefused
from discover.findings_schemas import CellOut, RolesState, RowOut
from discover.findings_service import NoSuchFinding
from repository.models import Unit
from tests.backend.findings_support import FROZEN, Rig

# The synthetic rows: RC-CW-01 has one Accountable role (R-01), RC-CP-01 names no role,
# RC-HW-01 has no Accountable role, RC-CS-01 has two (R-01 and R-03).


def _rig(tmp_path: Path) -> Rig:
    return Rig(tmp_path)


def _as_live(unit: Unit) -> Unit:
    """The same unit as a live run would store it: a real value for every field."""
    data = unit.to_json()
    data.update(origin="live", basis="Stated", confidence="High", provenance="Automated")
    if not str(data["source_id"]).strip():
        data["source_id"] = "S1"
    return Unit.from_json(data)


def _row(state: RolesState, row_id: str) -> RowOut:
    return next(row for row in state.rows if row.id == row_id)


def _cell(rig: Rig, row_id: str, role_id: str) -> CellOut | None:
    return next(
        (c for c in _row(rig.service.roles(rig.id), row_id).cells if c.role_id == role_id), None
    )


def test_D4_rows_are_flagged_and_the_coverage_sentence_counts_rows(tmp_path: Path) -> None:
    rig = _rig(tmp_path)
    state = rig.service.roles(rig.id)
    assert state.extracted is True and state.reference is True
    flags = {row.id: row.flags for row in state.rows}
    assert flags == {
        "RC-CW-01": [],
        "RC-CP-01": ["No Role"],
        "RC-HW-01": ["No A"],
        "RC-CS-01": ["Joint A"],
    }
    coverage = state.coverage
    assert coverage is not None
    assert (coverage.total, coverage.one, coverage.joint, coverage.no_a, coverage.no_role) == (
        4,
        1,
        1,
        1,
        1,
    )
    assert coverage.sentence == (
        "1 of 4 rows have one Accountable role, 1 has two, 1 has none, and 1 names no role."
    )
    assert "%" not in coverage.sentence


def test_D4_a_row_carries_its_permit_type_as_a_plain_value_not_a_switcher(tmp_path: Path) -> None:
    rig = _rig(tmp_path)
    state = rig.service.roles(rig.id)
    assert {row.id: row.variant for row in state.rows} == {
        "RC-CW-01": "CW",
        "RC-CP-01": "CW",
        "RC-HW-01": "HW",
        "RC-CS-01": "CS",
    }
    assert state.variants == ["CS", "CW", "HW"]


def test_D4_stated_and_inferred_letters_say_so_in_words(tmp_path: Path) -> None:
    rig = _rig(tmp_path)
    cell = _cell(rig, "RC-CW-01", "R-02")
    assert cell is not None
    (letter,) = cell.letters
    assert (letter.letter, letter.kind, letter.basis) == ("C", "inferred", "Inferred")
    stated = _cell(rig, "RC-CW-01", "R-01")
    assert stated is not None and [x.kind for x in stated.letters] == ["stated", "stated"]
    assert [x.letter for x in stated.letters] == ["R", "A"]


def test_D4_a_joint_a_row_makes_no_conflict_item_and_no_role_conflict_is_invented(
    tmp_path: Path,
) -> None:
    rig = _rig(tmp_path)
    gaps = rig.service.gaps(rig.id)
    conflict_ids = [item.id for item in gaps.items if item.type == "Role Conflict"]
    assert conflict_ids == ["A-01"]  # only the recorded conflict; nothing came from RC-CS-01


def test_D4_a_live_initiative_says_conflicts_are_not_evaluated(tmp_path: Path) -> None:
    rig = _rig(tmp_path)
    live = rig.repository.create_initiative("Synthetic live")
    for kind in ("role", "raci_cell", "rule", "responsibility", "authority"):
        rig.repository.replace_units(
            live.id, kind, [_as_live(unit) for unit in rig.repository.list_units(rig.id, kind)]
        )
    rig.repository.write_records(
        live.id, "raci_rows", rig.repository.read_records(rig.id, "raci_rows")
    )
    state = rig.service.roles(live.id)
    assert state.extracted is True and state.reference is False
    assert state.conflicts == []
    assert state.conflicts_note == (
        "Not evaluated in live runs. Joint accountability is flagged in the matrix."
    )
    assert [r.id for r in state.rows if "Joint A" in r.flags] == ["RC-CS-01"]
    assert [i for i in rig.service.gaps(live.id).items if i.type == "Role Conflict"] == []


def test_D4_a_live_initiative_that_was_not_extracted_has_the_one_empty_state(
    tmp_path: Path,
) -> None:
    rig = _rig(tmp_path)
    live = rig.repository.create_initiative("Synthetic live")
    state = rig.service.roles(live.id)
    assert state.extracted is False and state.rows == [] and state.roles == []
    assert state.cannot_extract_reason == "The analysis has not built the process map yet."


def test_D4_the_roles_view_counts_letters_and_computes_a_status(tmp_path: Path) -> None:
    rig = _rig(tmp_path)
    roles = {role.id: role for role in rig.service.roles(rig.id).roles}
    first = roles["R-01"]
    assert (first.counts.r, first.counts.a, first.counts.c, first.counts.i) == (1, 2, 0, 0)
    assert first.status == "Found in Documents" and first.status_kind == "documents"
    assert first.responsibilities == 1 and first.rules == 1


def test_D4_a_role_named_in_frame_reads_named_in_frame_confirmed(tmp_path: Path) -> None:
    rig = _rig(tmp_path)
    rig.repository.update_initiative(
        rig.id,
        lambda record: record.model_copy(
            update={"frame": {"mode": "generate", "inputs": {"who_for": ["synthetic requester"]}}}
        ),
    )
    roles = {role.id: role for role in rig.service.roles(rig.id).roles}
    assert roles["R-01"].status == "Named in Frame, Confirmed"
    assert roles["R-01"].status_kind == "framed_found"


def test_D4_role_details_list_involvement_and_responsibilities(tmp_path: Path) -> None:
    rig = _rig(tmp_path)
    details = rig.service.role_details(rig.id, "R-01")
    assert [(r.row_id, r.letters) for r in details.involvement] == [
        ("RC-CW-01", "R, A"),
        ("RC-CS-01", "A"),
    ]
    assert [line.text for line in details.responsibilities] == ["Synthetic responsibility one"]
    assert details.rules == ["SD-01"]
    with pytest.raises(NoSuchFinding):
        rig.service.role_details(rig.id, "R-99")


def test_D4_rules_carry_must_have_as_proposed_and_verify_externally(tmp_path: Path) -> None:
    rig = _rig(tmp_path)
    rules = {rule.id: rule for rule in rig.service.roles(rig.id).rules}
    assert rules["SD-01"].must_have == "Yes" and rules["SD-01"].must_have_status == "proposed"
    assert rules["SD-01"].verify_externally is False
    assert rules["LG-01"].verify_externally is True
    assert rules["LG-01"].requirement_id is None
    assert rules["SD-01"].foot == "1A, s6"


# --- review and edit ------------------------------------------------------------------------------


def test_D4_rejecting_a_cell_keeps_it_visible_and_stops_it_counting(tmp_path: Path) -> None:
    rig = _rig(tmp_path)
    cell = rig.service.review_cell(rig.id, "RC-HW-01", "R-03", "reject", "not right")
    assert cell.review == "rejected" and all(item.rejected for item in cell.letters)
    row = _row(rig.service.roles(rig.id), "RC-HW-01")
    assert row.flags == ["No Role"]  # the rejected letter no longer counts
    assert cell.letters  # still on file


def test_S_F5_accept_and_reset_a_cell_work_on_every_letter(tmp_path: Path) -> None:
    rig = _rig(tmp_path)
    accepted = rig.service.review_cell(rig.id, "RC-CW-01", "R-01", "accept", None)
    assert accepted.review == "accepted" and {x.review for x in accepted.letters} == {"accepted"}
    with pytest.raises(EditConflict):
        rig.service.review_cell(rig.id, "RC-CW-01", "R-01", "accept", None)
    reset = rig.service.review_cell(rig.id, "RC-CW-01", "R-01", "reset", None)
    assert reset.review == "not_reviewed"


def test_D4_editing_a_cell_with_a_reason_shows_the_ringed_letter_and_keeps_the_original(
    tmp_path: Path,
) -> None:
    rig = _rig(tmp_path)
    cell = rig.service.edit_cell(
        rig.id, "RC-HW-01", "R-03", ["R", "A"], "The slip names the issuer"
    )
    by_letter = {item.letter: item for item in cell.letters}
    assert by_letter["A"].kind == "added" and by_letter["A"].basis == "Added by You"
    assert by_letter["R"].kind == "stated"
    assert cell.review == "edited" and cell.original == "R"
    assert cell.edit_reason == "The slip names the issuer"
    assert (
        _row(rig.service.roles(rig.id), "RC-HW-01").flags == []
    )  # it now has one Accountable role


def test_D4_taking_a_letter_away_rejects_it_and_the_original_stays_in_history(
    tmp_path: Path,
) -> None:
    rig = _rig(tmp_path)
    cell = rig.service.edit_cell(rig.id, "RC-CW-01", "R-01", ["R"], "A is the issuer's")
    assert [(x.letter, x.rejected) for x in cell.letters] == [("R", False), ("A", True)]
    stored = rig.repository.get_unit(rig.id, "raci_cell", "RC-CW-01.R-01.A")
    assert stored.review == "rejected" and stored.history[-1].note == "A is the issuer's"
    assert stored.excerpt  # the recorded quote is untouched
    assert cell.original == "R, A"


def test_D4_an_edit_needs_a_reason_and_must_change_something(tmp_path: Path) -> None:
    rig = _rig(tmp_path)
    with pytest.raises(EditRefused, match="A reason is required"):
        rig.service.edit_cell(rig.id, "RC-HW-01", "R-03", ["R", "A"], "  ")
    with pytest.raises(EditRefused, match="already stored"):
        rig.service.edit_cell(rig.id, "RC-HW-01", "R-03", ["R"], "no change")


def test_D4_a_cell_with_no_letter_can_be_given_one(tmp_path: Path) -> None:
    rig = _rig(tmp_path)
    cell = rig.service.edit_cell(rig.id, "RC-CP-01", "R-01", ["C"], "The control path names it")
    (letter,) = cell.letters
    assert (letter.letter, letter.kind) == ("C", "added")
    assert _row(rig.service.roles(rig.id), "RC-CP-01").flags == ["No A"]


def test_D4_a_comment_is_kept_with_the_cell(tmp_path: Path) -> None:
    rig = _rig(tmp_path)
    cell = rig.service.comment_cell(rig.id, "RC-CW-01", "R-01", "Check with the issuer")
    assert cell.comments == ["Check with the issuer"]
    with pytest.raises(EditRefused):
        rig.service.comment_cell(rig.id, "RC-CW-01", "R-01", " ")


def test_D4_a_flagged_row_stops_needing_review_when_marked_reviewed(tmp_path: Path) -> None:
    rig = _rig(tmp_path)
    before = rig.service.roles(rig.id)
    assert _row(before, "RC-HW-01").needs_review is True
    assert before.needs_review == 4  # the three flagged rows, and RC-CW-01 with its Low inferred C
    rig.service.set_row_reviewed(rig.id, "RC-HW-01", True)
    after = rig.service.roles(rig.id)
    assert _row(after, "RC-HW-01").needs_review is False and after.needs_review == 3
    rig.service.set_row_reviewed(rig.id, "RC-HW-01", False)
    assert rig.service.roles(rig.id).needs_review == 4
    with pytest.raises(NoSuchFinding):
        rig.service.set_row_reviewed(rig.id, "RC-NONE", True)


def test_D4_an_inferred_low_confidence_letter_flags_its_row_until_reviewed(tmp_path: Path) -> None:
    rig = _rig(tmp_path)
    row = _row(rig.service.roles(rig.id), "RC-CW-01")
    assert row.flags == [] and row.needs_review is True  # C inferred with Low confidence
    rig.service.review_cell(rig.id, "RC-CW-01", "R-02", "accept", None)
    assert _row(rig.service.roles(rig.id), "RC-CW-01").needs_review is False


def test_FND11_every_change_is_refused_while_the_baseline_is_frozen(tmp_path: Path) -> None:
    rig = _rig(tmp_path)
    rig.frozen = True
    for attempt in (
        lambda: rig.service.review_cell(rig.id, "RC-CW-01", "R-01", "accept", None),
        lambda: rig.service.edit_cell(rig.id, "RC-HW-01", "R-03", ["R", "A"], "why"),
        lambda: rig.service.set_row_reviewed(rig.id, "RC-HW-01", True),
        lambda: rig.service.send_to_requirements(rig.id, "SD-01"),
        lambda: rig.service.add_question(rig.id, "A question", "High"),
    ):
        with pytest.raises(EditConflict) as raised:
            attempt()
        assert str(raised.value) == FROZEN


def test_FND10_a_letter_a_verifier_rejected_cannot_be_accepted_or_edited(tmp_path: Path) -> None:
    rig = _rig(tmp_path)
    unit: Unit = rig.repository.get_unit(rig.id, "raci_cell", "RC-HW-01.R-03.R")
    failed = Unit.from_json({**unit.to_json(), "verification": "rejected"})
    rig.repository.put_unit(rig.id, failed)
    with pytest.raises(EditConflict):
        rig.service.review_cell(rig.id, "RC-HW-01", "R-03", "accept", None)


# --- D5: send to requirements ------------------------------------------------------------------


def test_D5_a_rule_becomes_a_requirement_stub_with_the_rule_as_its_source(tmp_path: Path) -> None:
    rig = _rig(tmp_path)
    stub = rig.service.send_to_requirements(rig.id, "SD-01")
    assert stub.rule_id == "SD-01" and stub.disposition == "Not recorded"
    assert stub.must_have == "Yes (proposed)" and stub.statement == "Synthetic rule one"
    assert (stub.source_id, stub.location) == ("1A", "s6")
    saved = rig.repository.get_unit(rig.id, "requirement", stub.id)
    assert saved.model_extra is not None
    assert saved.model_extra["sources"] == [{"kind": "rule", "id": "SD-01"}]
    assert saved.model_extra["must_have"] == "proposed_yes"
    assert saved.model_extra["must_have_detail"]["status"] == "proposed"
    assert saved.model_extra["fit_gap"] == {"disposition": None}
    rules = {rule.id: rule for rule in rig.service.roles(rig.id).rules}
    assert rules["SD-01"].requirement_id == stub.id and rules["LG-01"].requirement_id is None


def test_D5_a_rule_is_sent_once_and_the_second_try_names_the_requirement(tmp_path: Path) -> None:
    rig = _rig(tmp_path)
    first = rig.service.send_to_requirements(rig.id, "SD-01")
    with pytest.raises(EditConflict) as raised:
        rig.service.send_to_requirements(rig.id, "SD-01")
    assert first.id in str(raised.value)
    second = rig.service.send_to_requirements(rig.id, "LG-01")
    assert second.id != first.id
    with pytest.raises(NoSuchFinding):
        rig.service.send_to_requirements(rig.id, "XX-99")


def test_DIS28_many_rules_are_sent_together_and_a_sent_rule_is_listed_not_repeated(
    tmp_path: Path,
) -> None:
    rig = _rig(tmp_path)
    first = rig.service.send_to_requirements(rig.id, "SD-01")
    result = rig.service.send_many_to_requirements(rig.id, ["LG-01", "SD-01", "LG-01"])
    assert [made.rule_id for made in result.sent] == ["LG-01"]  # named twice, made once
    assert result.already == ["SD-01"]
    assert result.sent[0].id != first.id
    rules = {rule.id: rule for rule in rig.service.roles(rig.id).rules}
    assert rules["LG-01"].requirement_id == result.sent[0].id
    assert rules["SD-01"].requirement_id == first.id  # left as it was
    again = rig.service.send_many_to_requirements(rig.id, ["LG-01", "SD-01"])
    assert again.sent == [] and again.already == ["LG-01", "SD-01"]


def test_DIS28_an_unknown_rule_in_a_bulk_send_sends_nothing(tmp_path: Path) -> None:
    rig = _rig(tmp_path)
    with pytest.raises(NoSuchFinding):
        rig.service.send_many_to_requirements(rig.id, ["SD-01", "XX-99"])
    rules = {rule.id: rule for rule in rig.service.roles(rig.id).rules}
    assert rules["SD-01"].requirement_id is None

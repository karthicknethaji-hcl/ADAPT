"""Stories D8 (Refine with AI on the Roles and RACI tab and on the workshop questions: the model
proposes, the scripts verify, a person applies; DIS-45), A2 and A4 (a proposal that fails a verifier
is not offered and never repaired; one press acts once; Undo only while nothing else changed), and
FND-11 (a change keeps the original in history). Recorded replies only. Everything is synthetic."""

from pathlib import Path
from typing import Any

import pytest

from discover.findings_refine_ops import MOVED_ON, NOT_AS_LEFT
from discover.refine_errors import NoSuchProposal, RefineConflict, RefineRefused
from frame.refine_pipeline import STAGE_ASKING, STAGE_CHECKING, STAGE_COLLECTING
from tests.backend.extract_support import BORROWER, HEAD, KEEPER
from tests.backend.refine_findings_support import (
    FROZEN,
    RefineRig,
    new_question,
    questions_proposal,
    refine_reply,
    roles_proposal,
)
from tests.backend.test_discover_pipeline_steps import U_APPROVAL, U_REQUEST

ROW1, ROW2, ROW3 = "RC-ST-01", "RC-ST-02", "RC-ST-03"
STAGES = [STAGE_COLLECTING, STAGE_ASKING, STAGE_CHECKING]


def letters_of(rig: RefineRig, row: str, role: str) -> list[tuple[str, str, bool]]:
    found = [
        (str(u.model_extra["letter"]), u.basis, u.review == "rejected")
        for u in rig.units("raci_cell")
        if (u.model_extra or {}).get("row_id") == row
        and (u.model_extra or {}).get("role_id") == role
    ]
    return sorted(found)


def roles_rig(tmp_path: Path, *replies: str) -> RefineRig:
    return RefineRig(tmp_path, roles=list(replies))


def questions_rig(tmp_path: Path, *replies: str) -> RefineRig:
    rig = RefineRig(tmp_path, questions=list(replies))
    rig.findings.add_question(rig.id, "Who signs the loan form?", "High")
    rig.findings.add_question(rig.id, "Who signs the loan form at the desk?", None)
    rig.findings.add_question(rig.id, "How long may an item stay out?", "Low")
    return rig


# --- roles ----------------------------------------------------------------------------------------


def test_D8_a_request_is_answered_in_three_named_stages_and_a_verified_proposal_is_offered(
    tmp_path: Path,
) -> None:
    reply = refine_reply([roles_proposal("set_letter", row_id=ROW1, role=BORROWER, letter="A")])
    rig = roles_rig(tmp_path, reply)
    started = rig.service.start("roles", rig.id, _body("Who is accountable for the request?"))
    assert [s.name for s in started.stages] == STAGES and started.pipeline == "P-12-roles"
    rig.extract.rig.finish(started.run_id)
    state = rig.service.state("roles", rig.id)
    (proposal,) = rig.last_proposals(state)
    assert proposal.status == "pending" and proposal.op == "set_letter"
    assert proposal.title.startswith(f"Give “{BORROWER}” the letter A on {ROW1}")
    assert state.can_apply and state.prompt_version == 1
    assert "Find rows with no Accountable role" in state.pills
    assert letters_of(rig, ROW1, "RL-01") == [("R", "Stated", False)]  # nothing changed yet


def _body(text: str, ids: Any = "all") -> Any:
    from discover.findings_refine_store import RefineBody

    return RefineBody(message=text, ids=ids)


def test_D8_apply_writes_the_letter_as_the_consultants_own_and_undo_puts_it_back(
    tmp_path: Path,
) -> None:
    reply = refine_reply([roles_proposal("set_letter", row_id=ROW1, role=BORROWER, letter="A")])
    rig = roles_rig(tmp_path, reply)
    before = rig.units("raci_cell")
    (proposal,) = rig.last_proposals(rig.ask("roles"))
    applied = rig.service.apply("roles", rig.id, proposal.id)
    (done,) = rig.last_proposals(applied)
    assert done.status == "applied" and done.can_undo
    assert letters_of(rig, ROW1, "RL-01") == [("A", "Added by you", False), ("R", "Stated", False)]
    added = next(u for u in rig.units("raci_cell") if u.id not in {b.id for b in before})
    assert added.provenance == "Manual" and added.origin == "manual"
    undone = rig.service.undo("roles", rig.id, proposal.id)
    assert rig.last_proposals(undone)[0].status == "undone"
    assert [u.to_json() for u in rig.units("raci_cell")] == [u.to_json() for u in before]


def test_D8_clear_letter_rejects_the_letter_and_keeps_it_on_file(tmp_path: Path) -> None:
    reply = refine_reply([roles_proposal("clear_letter", row_id=ROW2, role=HEAD, letter="A")])
    rig = roles_rig(tmp_path, reply)
    (proposal,) = rig.last_proposals(rig.ask("roles"))
    rig.service.apply("roles", rig.id, proposal.id)
    assert ("A", "Stated", True) in letters_of(rig, ROW2, "RL-02")


def test_D8_a_rule_can_be_given_another_type_must_have_actors_or_be_rejected(
    tmp_path: Path,
) -> None:
    replies = [
        refine_reply(
            [roles_proposal("change_rule_type", rule_id="BR-0001-02", new_type="control or check")]
        ),
        refine_reply(
            [
                roles_proposal(
                    "set_must_have",
                    rule_id="BR-0001-01",
                    must_have={
                        "value": "Yes",
                        "criteria": ["check_or_approval"],
                        "trigger_words": ["approves"],
                    },
                )
            ]
        ),
        refine_reply(
            [roles_proposal("set_rule_actors", rule_id="BR-0001-02", actors=[KEEPER, HEAD])]
        ),
        refine_reply([roles_proposal("reject_rule", rule_id="BR-0001-02")]),
    ]
    rig = roles_rig(tmp_path, *replies)
    # The first rule's type is already that one, so a change to it is refused by the edit rules.
    refused = rig.ask("roles")
    assert "I could not offer that change" in rig.last_text(refused)
    assert rig.last_proposals(refused) == []
    state = rig.ask("roles")  # set_must_have: offered, and kept as proposed with the reason
    (proposal,) = rig.last_proposals(state)
    rig.service.apply("roles", rig.id, proposal.id)
    must = (next(u for u in rig.units("rule") if u.id == "BR-0001-01").model_extra or {})[
        "must_have"
    ]
    assert must["status"] == "proposed" and must["reason"] == "The documents support it."
    state = rig.ask("roles")
    (proposal,) = rig.last_proposals(state)
    rig.service.apply("roles", rig.id, proposal.id)
    rule = next(u for u in rig.units("rule") if u.id == "BR-0001-02")
    assert (rule.model_extra or {})["actors"] == ["RL-03", "RL-02"] and rule.provenance == "Edited"
    state = rig.ask("roles")
    (proposal,) = rig.last_proposals(state)
    rig.service.apply("roles", rig.id, proposal.id)
    assert next(u for u in rig.units("rule") if u.id == "BR-0001-02").review == "rejected"


def test_D8_a_role_the_sources_do_not_name_is_added_as_the_consultants_own(tmp_path: Path) -> None:
    reply = refine_reply(
        [roles_proposal("add_role", new_role_name="Facilities", reason="The clerk said so.")]
    )
    rig = roles_rig(tmp_path, reply)
    (proposal,) = rig.last_proposals(rig.ask("roles"))
    rig.service.apply("roles", rig.id, proposal.id)
    added = rig.units("role")[-1]
    assert added.label == "Facilities" and added.basis == "Added by you"
    assert added.source_id == "Not stated in source"


def test_D8_a_comment_goes_on_a_letter_a_rule_or_a_role(tmp_path: Path) -> None:
    reply = refine_reply(
        [
            roles_proposal("add_comment", row_id=ROW2, role=HEAD, comment="Check with the clerk."),
            roles_proposal("add_comment", rule_id="BR-0001-01", comment="Confirm the limit."),
            roles_proposal("add_comment", role=KEEPER, comment="Is this one person?"),
        ]
    )
    rig = roles_rig(tmp_path, reply)
    proposals = rig.last_proposals(rig.ask("roles"))
    assert [p.op for p in proposals] == ["add_comment"] * 3
    for proposal in proposals:
        rig.service.apply("roles", rig.id, proposal.id)
    history = [h.note for u in rig.units("rule") for h in u.history if h.action == "comment"]
    assert history == ["Confirm the limit."]


@pytest.mark.parametrize(
    ("label", "proposal", "reason"),
    [
        (
            "role not in the list",
            roles_proposal("set_letter", row_id=ROW1, role="the board", letter="A"),
            "the cell names a role that is not in the roles list",
        ),
        (
            "a row that is not there",
            roles_proposal("set_letter", row_id="RC-ST-99", role=BORROWER, letter="A"),
            "which does not exist",
        ),
        (
            "C with no verb",
            roles_proposal(
                "set_letter", row_id=ROW1, role=HEAD, letter="C", evidence_unit_id=U_REQUEST
            ),
            "an Inferred letter has no verb",
        ),
        (
            "a verb not in the unit",
            roles_proposal(
                "set_letter",
                row_id=ROW1,
                role=HEAD,
                letter="I",
                evidence_unit_id=U_REQUEST,
                verb="escalates",
            ),
            "the verb is not in the unit the letter cites",
        ),
        (
            "a unit that is not there",
            roles_proposal(
                "set_letter", row_id=ROW1, role=HEAD, letter="R", evidence_unit_id="EU-NOPE-001-01"
            ),
            "which does not exist",
        ),
        (
            "a type nobody listed",
            roles_proposal(
                "change_rule_type", rule_id="BR-0001-02", new_type="a type nobody listed"
            ),
            "the type is not one the profile lists",
        ),
        (
            "must-have yes with no criterion",
            roles_proposal(
                "set_must_have",
                rule_id="BR-0001-02",
                must_have={"value": "Yes", "criteria": [], "trigger_words": []},
            ),
            "Must-Have Yes names no criterion",
        ),
        (
            "trigger word not in the rule",
            roles_proposal(
                "set_must_have",
                rule_id="BR-0001-02",
                must_have={
                    "value": "Yes",
                    "criteria": ["check_or_approval"],
                    "trigger_words": ["authorises"],
                },
            ),
            "a trigger word is not words of a unit the rule cites",
        ),
        (
            "a field the operation does not use",
            roles_proposal("reject_rule", rule_id="BR-0001-02", comment="and a comment"),
            "comment must be null for this operation",
        ),
        (
            "no reason",
            roles_proposal("reject_rule", rule_id="BR-0001-02", reason=" "),
            "a reason is required",
        ),
        (
            "a letter already there",
            roles_proposal("set_letter", row_id=ROW1, role=BORROWER, letter="R"),
            "That is the assignment already stored.",
        ),
    ],
)
def test_A2_a_roles_proposal_that_breaks_a_check_is_not_offered_and_the_rule_is_named(
    tmp_path: Path, label: str, proposal: dict[str, Any], reason: str
) -> None:
    rig = roles_rig(tmp_path, refine_reply([proposal]))
    state = rig.ask("roles")
    assert rig.last_proposals(state) == [], label
    text = rig.last_text(state)
    assert "I could not offer that change" in text, label
    assert reason in text or reason in _run_reasons(rig), (label, text)


def _run_reasons(rig: RefineRig) -> str:
    runs = [r for r in rig.extract.rig.runs.list_runs(rig.id).runs if r.pipeline == "P-12-roles"]
    return " ".join(r.reason for r in runs[-1].rejections)


def test_A2_a_clarifying_question_makes_no_proposal_and_a_reply_with_none_is_fine(
    tmp_path: Path,
) -> None:
    rig = roles_rig(tmp_path, refine_reply([], message="", question="Which row do you mean?"))
    state = rig.ask("roles")
    assert rig.last_proposals(state) == [] and rig.last_text(state) == "Which row do you mean?"
    assert state.messages[-1].clarification == "Which row do you mean?"


def test_A2_a_proposal_for_a_row_outside_the_chosen_ones_is_not_offered(tmp_path: Path) -> None:
    reply = refine_reply(
        [
            roles_proposal(
                "set_letter",
                row_id=ROW2,
                role=HEAD,
                letter="C",
                verb="approves",
                evidence_unit_id=U_APPROVAL,
            )
        ]
    )
    rig = roles_rig(tmp_path, reply)
    state = rig.ask("roles", ids=[ROW1])
    assert rig.last_proposals(state) == []
    assert "outside the scope" in _run_reasons(rig)


def test_A4_one_press_acts_once_and_a_moved_on_proposal_is_refused(tmp_path: Path) -> None:
    reply = refine_reply([roles_proposal("set_letter", row_id=ROW1, role=BORROWER, letter="A")])
    rig = roles_rig(tmp_path, reply)
    (proposal,) = rig.last_proposals(rig.ask("roles"))
    rig.findings.review_cell(rig.id, ROW1, "RL-01", "accept", None)  # the cell changed since
    with pytest.raises(RefineConflict, match=MOVED_ON.strip()):
        rig.service.apply("roles", rig.id, proposal.id)
    rig.service.discard("roles", rig.id, proposal.id)
    with pytest.raises(RefineConflict, match="already been discarded"):
        rig.service.apply("roles", rig.id, proposal.id)
    with pytest.raises(RefineConflict, match="already been discarded"):
        rig.service.discard("roles", rig.id, proposal.id)
    with pytest.raises(NoSuchProposal):
        rig.service.apply("roles", rig.id, "p-99")


def test_A4_a_frozen_baseline_allows_asking_and_discarding_but_not_applying_or_undoing(
    tmp_path: Path,
) -> None:
    reply = refine_reply([roles_proposal("set_letter", row_id=ROW1, role=BORROWER, letter="A")])
    rig = roles_rig(tmp_path, reply)
    rig.frozen = True
    state = rig.ask("roles")
    (proposal,) = rig.last_proposals(state)
    assert state.can_apply is False and state.cannot_apply_reason == FROZEN
    with pytest.raises(Exception, match="frozen"):
        rig.service.apply("roles", rig.id, proposal.id)
    assert rig.service.discard("roles", rig.id, proposal.id).messages


def test_A4_undo_is_refused_once_another_change_touched_the_same_units(tmp_path: Path) -> None:
    replies = [
        refine_reply([roles_proposal("set_letter", row_id=ROW1, role=BORROWER, letter="A")]),
        refine_reply([roles_proposal("add_role", new_role_name="Facilities")]),
    ]
    rig = roles_rig(tmp_path, *replies)
    (first,) = rig.last_proposals(rig.ask("roles"))
    rig.service.apply("roles", rig.id, first.id)
    rig.findings.review_cell(rig.id, ROW1, "RL-01", "accept", None)
    state = rig.service.state("roles", rig.id)
    assert rig.last_proposals(state)[0].can_undo is False
    with pytest.raises(RefineConflict, match=NOT_AS_LEFT.strip()):
        rig.service.undo("roles", rig.id, first.id)


def test_D8_a_request_that_is_blank_or_about_nothing_here_is_refused_and_stores_nothing(
    tmp_path: Path,
) -> None:
    rig = roles_rig(tmp_path)
    with pytest.raises(RefineRefused, match="Write what you want changed"):
        rig.service.start("roles", rig.id, _body("   "))
    with pytest.raises(RefineRefused, match="not here any more"):
        rig.service.start("roles", rig.id, _body("Look.", ids=["RC-ST-99"]))
    assert rig.service.state("roles", rig.id).messages == []


def test_A2_an_instruction_in_the_reply_flags_changes_nothing_and_a_wording_failure_is_not_shown(
    tmp_path: Path,
) -> None:
    reply = refine_reply(
        [],
        message="The maturity of this process is high.",
        flags=[{"kind": "embedded_instruction", "text": "x"}],
    )
    rig = roles_rig(tmp_path, reply)
    state = rig.ask("roles")
    assert "maturity" not in rig.last_text(state)
    assert "wording check" in rig.last_text(state)


# --- questions ------------------------------------------------------------------------------------


def question_ids(rig: RefineRig) -> list[str]:
    return [q.id for q in rig.findings.gaps(rig.id).questions]


def question_texts(rig: RefineRig) -> list[str]:
    return [q.text for q in rig.findings.gaps(rig.id).questions]


def test_D8_questions_can_be_reworded_re_prioritised_and_moved_and_undo_restores_the_list(
    tmp_path: Path,
) -> None:
    replies = [
        refine_reply(
            [
                questions_proposal(
                    "reword",
                    question_ids=["WQ-003"],
                    new_text="How many days may an item stay out?",
                )
            ]
        ),
        refine_reply(
            [questions_proposal("change_priority", question_ids=["WQ-003"], new_priority="High")]
        ),
        refine_reply([questions_proposal("reorder", question_ids=["WQ-003"], new_position=1)]),
    ]
    rig = questions_rig(tmp_path, *replies)
    assert question_ids(rig) == ["WQ-001", "WQ-002", "WQ-003"]
    (reword,) = rig.last_proposals(rig.ask("questions"))
    rig.service.apply("questions", rig.id, reword.id)
    assert question_texts(rig)[2] == "How many days may an item stay out?"
    (priority,) = rig.last_proposals(rig.ask("questions"))
    rig.service.apply("questions", rig.id, priority.id)
    (move,) = rig.last_proposals(rig.ask("questions"))
    rig.service.apply("questions", rig.id, move.id)
    assert question_ids(rig) == ["WQ-003", "WQ-001", "WQ-002"]
    rig.service.undo("questions", rig.id, move.id)
    assert question_ids(rig) == ["WQ-001", "WQ-002", "WQ-003"]
    reworded = next(q for q in rig.findings.gaps(rig.id).questions if q.id == "WQ-003")
    assert reworded.priority == "High" and reworded.edited


def test_D8_questions_can_be_merged_split_removed_and_made_from_an_open_item(
    tmp_path: Path,
) -> None:
    replies = [
        refine_reply(
            [
                questions_proposal(
                    "merge", question_ids=["WQ-001", "WQ-002"], new_text="Who signs the loan form?"
                )
            ]
        ),
        refine_reply(
            [
                questions_proposal(
                    "split",
                    question_ids=["WQ-003"],
                    new_questions=[
                        new_question("new-1", "How many days may an item stay out?"),
                        new_question("new-2", "Who may extend the loan?"),
                    ],
                )
            ]
        ),
        refine_reply([questions_proposal("remove", question_ids=["WQ-004"])]),
        refine_reply([questions_proposal("add_from_item", open_item_id="OI-NS-01")]),
    ]
    rig = questions_rig(tmp_path, *replies)
    (merge,) = rig.last_proposals(rig.ask("questions"))
    rig.service.apply("questions", rig.id, merge.id)
    assert question_ids(rig) == ["WQ-001", "WQ-003"]
    (split,) = rig.last_proposals(rig.ask("questions"))
    rig.service.apply("questions", rig.id, split.id)
    assert question_ids(rig) == ["WQ-001", "WQ-004", "WQ-005"]
    (remove,) = rig.last_proposals(rig.ask("questions"))
    rig.service.apply("questions", rig.id, remove.id)
    assert question_ids(rig) == ["WQ-001", "WQ-005"]
    (make,) = rig.last_proposals(rig.ask("questions"))
    rig.service.apply("questions", rig.id, make.id)
    assert len(question_ids(rig)) == 3
    assert rig.service.state("questions", rig.id).pills[0].startswith("Merge")


@pytest.mark.parametrize(
    ("label", "proposal", "reason"),
    [
        (
            "a question that is not there",
            questions_proposal("reword", question_ids=["WQ-099"], new_text="Who signs?"),
            "which does not exist",
        ),
        (
            "a duplicate of another question",
            questions_proposal(
                "reword", question_ids=["WQ-003"], new_text="Who signs the loan form?"
            ),
            "the question repeats one already in the list",
        ),
        (
            "a unit that is not there",
            questions_proposal(
                "split",
                question_ids=["WQ-003"],
                new_questions=[
                    new_question("new-1", "A?", ["EU-NOPE-001-01"]),
                    new_question("new-2", "B?"),
                ],
            ),
            "a cited unit does not exist",
        ),
        (
            "a batch group",
            questions_proposal(
                "reorder", question_ids=["WQ-003"], new_position=1, new_batch_group="Set A"
            ),
            "batch groups are not kept in this version",
        ),
        (
            "a merge with one question",
            questions_proposal("merge", question_ids=["WQ-001"], new_text="Who signs?"),
            "this operation needs two or more questions and the merged text",
        ),
        (
            "an open item that is not listed",
            questions_proposal("add_from_item", open_item_id="OI-NOPE"),
            "which does not exist",
        ),
        (
            "excluded wording",
            questions_proposal(
                "reword",
                question_ids=["WQ-003"],
                new_text="What is the ROI of the loan?",
            ),
            "ROI",
        ),
    ],
)
def test_A2_a_questions_proposal_that_breaks_a_check_is_not_offered(
    tmp_path: Path, label: str, proposal: dict[str, Any], reason: str
) -> None:
    rig = questions_rig(tmp_path, refine_reply([proposal]))
    state = rig.ask("questions")
    assert rig.last_proposals(state) == [], label
    assert "I could not offer that change" in rig.last_text(state), label
    assert reason in rig.last_text(state) or reason in _questions_reasons(rig), label


def _questions_reasons(rig: RefineRig) -> str:
    runs = [
        r for r in rig.extract.rig.runs.list_runs(rig.id).runs if r.pipeline == "P-12-questions"
    ]
    return " ".join(r.reason for r in runs[-1].rejections)


def test_A4_the_chat_of_each_scope_is_its_own(tmp_path: Path) -> None:
    rig = questions_rig(
        tmp_path,
        refine_reply([], message="Nothing to change."),
    )
    rig.ask("questions")
    assert rig.service.state("roles", rig.id).messages == []
    assert len(rig.service.state("questions", rig.id).messages) == 2


def test_A2_a_rule_given_to_a_role_that_is_not_in_the_list_is_not_offered_and_never_repaired(
    tmp_path: Path,
) -> None:
    reply = refine_reply(
        [roles_proposal("set_rule_actors", rule_id="BR-0001-02", actors=["Ghost"])]
    )
    rig = roles_rig(tmp_path, reply)
    state = rig.ask("roles")
    assert rig.last_proposals(state) == []
    assert "an actor is not in the roles list" in rig.last_text(state) or "actor" in _run_reasons(
        rig
    )

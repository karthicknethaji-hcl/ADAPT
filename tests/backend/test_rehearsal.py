"""Story D4 and M6b's rehearsal gate (the M6 amendments of 22 Nov 2026): the comparison of an
extraction with the recorded registers is made in counts and ids, a criterion is met or not met and
never "validated", and no document text reaches the report. Everything here is synthetic."""

from ai.verifiers.discover_roles import units_accounted
from discover.rehearsal import (
    MET,
    NOT_MET,
    NOT_RUN,
    LiveRun,
    Register,
    RegisterRow,
    compare_raci,
    compare_roles,
    compare_rules,
    key_of,
    rehearse,
    report,
)
from discover.stage_rules import profile_rule_types

REGISTER = Register(
    roles={key_of("Requester"): "R-01", key_of("Issuer"): "R-02", key_of("Approver"): "R-03"},
    rules=23,
    rows=[
        RegisterRow("RW-1", "ST-1", frozenset({("R-01", "R"), ("R-03", "A")})),
        RegisterRow("RW-2", "ST-2", frozenset({("R-02", "R")})),
        RegisterRow("RW-3", "ST-3", frozenset({("R-02", "A"), ("R-03", "A")})),
        RegisterRow("CP-1", None, frozenset({("R-03", "A")})),
    ],
)


def live(**changes: object) -> LiveRun:
    base = LiveRun(
        roles={
            "RL-01": key_of("requester"),
            "RL-02": key_of("Issuer"),
            "RL-03": key_of("approver"),
        },
        rules=30,
        units_not_accounted=0,
        step_ids=["ST-1", "ST-2", "ST-3"],
        letters={
            "ST-1": frozenset({("RL-01", "R"), ("RL-03", "A")}),
            "ST-2": frozenset({("RL-02", "R")}),
            "ST-3": frozenset({("RL-02", "A"), ("RL-03", "A")}),
        },
        stages_finished=("roles", "rules", "raci"),
    )
    values = {**base.__dict__, **changes}
    return LiveRun(**values)


def test_D4_roles_are_matched_by_name_and_only_counts_and_ids_are_reported() -> None:
    result = compare_roles(REGISTER, live())
    assert result.result == MET
    assert result.facts["found_in_register"] == 3 and result.facts["missed_register_roles"] == 0
    missed = compare_roles(REGISTER, live(roles={"RL-01": key_of("requester")}))
    assert missed.result == NOT_MET
    assert missed.ids["missed_register_role_ids"] == ["R-02", "R-03"]
    assert missed.facts["live_roles_not_in_register"] == 0


def test_D4_a_stage_that_did_not_finish_is_not_run_and_never_met() -> None:
    assert compare_roles(REGISTER, live(stages_finished=())).result == NOT_RUN
    assert compare_rules(REGISTER, live(stages_finished=("roles",))).result == NOT_RUN
    assert compare_raci(REGISTER, live(stages_finished=("roles", "rules"))).result == NOT_RUN


def test_D4_rules_are_judged_by_the_units_accounted_for_and_the_register_count_is_only_shown() -> (
    None
):
    assert compare_rules(REGISTER, live()).result == MET
    result = compare_rules(REGISTER, live(units_not_accounted=2))
    assert result.result == NOT_MET and result.facts["units_not_accounted"] == 2
    assert result.facts["register_role_rules_for_information"] == 23


def test_D4_raci_compares_the_accountable_roles_of_the_rows_both_have() -> None:
    result = compare_raci(REGISTER, live())
    assert result.result == MET
    assert result.facts["rows_in_both"] == 3 and result.facts["accountable_agree"] == 3
    assert result.facts["register_control_path_rows_not_compared"] == 1
    assert result.facts["letters_agree_exactly"] == 3
    worse = live(
        letters={
            "ST-1": frozenset({("RL-01", "R")}),
            "ST-2": frozenset({("RL-02", "A")}),
            "ST-3": frozenset({("RL-02", "A"), ("RL-03", "A")}),
        }
    )
    differ = compare_raci(REGISTER, worse)
    assert differ.result == NOT_MET
    assert differ.ids["accountable_differ_step_ids"] == ["ST-1", "ST-2"]
    assert differ.facts["accountable_agree"] == 1


def test_D4_the_report_names_no_text_and_never_says_validated() -> None:
    text = report(rehearse(REGISTER, live()))
    assert "validated" not in text.lower().replace("not a validation", "")
    assert "criterion met" in text and "not a validation" in text
    for name in ("Requester", "requester", "Issuer", "Approver"):
        assert name not in text


def test_A2_a_unit_no_rule_covers_is_listed_for_a_person_and_never_rejected() -> None:
    found = units_accounted(["u-1", "u-2", "u-3"], [["u-1"]], ["u-2", "u-9"])
    assert [(f.unit_ref, f.action) for f in found] == [("u-3", "review"), ("u-9", "review")]
    assert units_accounted(["u-1"], [["u-1"]], []) == []


def test_D4_the_rule_types_are_read_from_the_profile_and_other_is_always_allowed() -> None:
    profile = (
        "Engagement profile: default (v1)\n\n"
        "- Rule types (use one per rule): mandatory field; signature or approval; other. "
        'If none fits, use "other" and say why. An engagement profile may add types.\n'
    )
    assert profile_rule_types(profile) == ["mandatory field", "signature or approval", "other"]
    assert profile_rule_types("- Naming: short.") == []

"""Verifiers for roles, RACI and rules (M6b). Stories: A2 (fabricated or invalid output is
rejected), D4 (roles and RACI), D5 (rules). Each verifier has a clean case and a planted fault.
Synthetic data."""

from ai.verifiers.discover_roles import (
    CellClaim,
    RoleClaim,
    RuleClaim,
    SignatureClaim,
    a_trigger_allowed,
    actor_in_list,
    c_and_i_are_inferred,
    condition_in_unit,
    duplicate_check,
    every_step_has_a_row,
    inferred_has_verb,
    must_have_has_criteria,
    no_silent_merge,
    role_in_list,
    role_named_in_unit,
    signature_unit_is_field,
    statement_is_complete_rule,
    statement_is_substring_of_cited_unit,
    trigger_words_in_unit,
    type_in_profile_list,
    unit_ids_exist,
    verb_is_substring_of_cited_unit,
    verify_externally_follows_unit,
)

QUOTES = {
    "U1": "The Issuer must sign the permit before work starts.",
    "U2": "The Requester describes the job and informs the Control Room.",
    "U3": "Records are kept as the regulation requires.",
}


def _cell(**changes: object) -> CellClaim:
    base: dict[str, object] = {
        "ref": "c1",
        "role": "Issuer",
        "letter": "A",
        "tag": "Stated",
        "trigger_kind": "signature_line",
        "trigger_unit_id": "U1",
        "verb": None,
        "confidence": None,
    }
    return CellClaim(**{**base, **changes})  # type: ignore[arg-type]


def _rule(**changes: object) -> RuleClaim:
    base: dict[str, object] = {
        "ref": "br-1",
        "statement": "must sign the permit before work starts",
        "unit_ids": ["U1"],
        "rule_type": "signature or approval",
        "actors": ["Issuer"],
        "condition": None,
        "legal_reference": False,
        "verify_externally": False,
        "must_have": "Yes",
        "criteria": ["check_or_approval"],
        "trigger_words": ["sign"],
        "reason": None,
    }
    return RuleClaim(**{**base, **changes})  # type: ignore[arg-type]


def _names(found: list) -> list[tuple[str, str, str | None]]:  # type: ignore[type-arg]
    return [(f.verifier, f.action, f.unit_ref) for f in found]


# --- roles ----------------------------------------------------------------------------------------


def test_D4_a_role_named_in_a_cited_unit_passes() -> None:
    role = RoleClaim("r-1", "Issuer", [], ["U1"])
    assert role_named_in_unit([role], QUOTES) == []


def test_A2_planted_fault_a_role_named_in_no_cited_unit_is_rejected() -> None:
    role = RoleClaim("r-1", "Inspector", [], ["U1", "U2"])
    assert _names(role_named_in_unit([role], QUOTES)) == [("role_named_in_unit", "reject", "r-1")]


def test_D4_an_alias_in_a_cited_unit_names_the_role() -> None:
    assert (
        role_named_in_unit(
            [RoleClaim("r-1", "Control Room Operator", ["Control Room"], ["U2"])], QUOTES
        )
        == []
    )


def test_D4_a_signature_line_on_a_field_unit_passes() -> None:
    assert signature_unit_is_field([SignatureClaim("s-1", "U1")], {"U1": "field"}) == []


def test_A2_planted_fault_a_signature_line_on_a_unit_that_is_not_a_field_is_rejected() -> None:
    found = signature_unit_is_field([SignatureClaim("s-1", "U1")], {"U1": "obligation"})
    assert _names(found) == [("signature_unit_is_field", "reject", "s-1")]


def test_D4_a_unit_with_no_kind_is_asked_about_not_rejected() -> None:
    found = signature_unit_is_field([SignatureClaim("s-1", "U1")], {"U1": None})
    assert _names(found) == [("signature_unit_is_field", "review", "s-1")]


def test_D4_two_roles_that_are_not_merged_pass() -> None:
    roles = [RoleClaim("r-1", "Issuer", ["PI"], []), RoleClaim("r-2", "Deputy Issuer", [], [])]
    assert no_silent_merge(roles, [("Issuer", "Deputy Issuer")]) == []


def test_A2_planted_fault_an_alias_that_is_another_roles_name_is_a_silent_merge() -> None:
    roles = [
        RoleClaim("r-1", "Issuer", ["Deputy Issuer"], []),
        RoleClaim("r-2", "Deputy Issuer", [], []),
    ]
    assert _names(no_silent_merge(roles, [])) == [("no_silent_merge", "reject", "r-1")]


def test_A2_a_possible_duplicate_naming_an_unknown_role_is_listed_and_does_not_fail_the_roles() -> (
    None
):
    roles = [RoleClaim("r-1", "Issuer", [], [])]
    found = no_silent_merge(roles, [("Issuer", "Nobody")])
    assert _names(found) == [("no_silent_merge", "review", "possible duplicate 1")]


# --- RACI -----------------------------------------------------------------------------------------


def test_D4_a_role_in_the_list_passes_and_one_outside_it_is_rejected() -> None:
    assert role_in_list([_cell()], ["Issuer"]) == []
    assert _names(role_in_list([_cell(role="Ghost")], ["Issuer"])) == [
        ("role_in_list", "reject", "c1")
    ]


def test_D4_an_a_on_a_signature_line_or_accountability_wording_passes() -> None:
    cells = [_cell(), _cell(ref="c2", trigger_kind="accountability_wording")]
    assert a_trigger_allowed(cells) == []


def test_A2_planted_fault_an_a_earned_by_the_lane_alone_is_rejected() -> None:
    found = a_trigger_allowed([_cell(trigger_kind="lane")])
    assert _names(found) == [("a_trigger_allowed", "reject", "c1")]


def test_D4_an_r_on_the_lane_passes_and_an_r_on_a_verb_is_rejected() -> None:
    assert a_trigger_allowed([_cell(letter="R", trigger_kind="lane")]) == []
    assert a_trigger_allowed([_cell(letter="R", trigger_kind="verb")])


def test_D4_c_and_i_inferred_on_a_verb_pass() -> None:
    cell = _cell(letter="C", tag="Inferred", trigger_kind="verb", verb="informs", confidence="Low")
    assert c_and_i_are_inferred([cell]) == []


def test_A2_planted_fault_a_stated_c_is_rejected() -> None:
    found = c_and_i_are_inferred([_cell(letter="C", tag="Stated", trigger_kind="verb")])
    assert _names(found) == [("c_and_i_are_inferred", "reject", "c1")]


def test_A2_an_inferred_i_that_rests_on_a_lane_is_rejected() -> None:
    found = c_and_i_are_inferred([_cell(letter="I", tag="Inferred", trigger_kind="lane")])
    assert _names(found) == [("c_and_i_are_inferred", "reject", "c1")]


def test_D4_an_inferred_r_or_a_is_asked_about_not_rejected() -> None:
    found = c_and_i_are_inferred([_cell(letter="R", tag="Inferred", trigger_kind="lane")])
    assert _names(found) == [("c_and_i_are_inferred", "review", "c1")]


def test_D4_an_inferred_letter_with_a_verb_and_a_confidence_passes() -> None:
    cell = _cell(letter="C", tag="Inferred", trigger_kind="verb", verb="informs", confidence="High")
    assert inferred_has_verb([cell]) == []


def test_A2_planted_fault_an_inferred_letter_with_no_verb_is_rejected() -> None:
    cell = _cell(letter="C", tag="Inferred", trigger_kind="verb", verb=" ", confidence="High")
    assert _names(inferred_has_verb([cell])) == [("inferred_has_verb", "reject", "c1")]


def test_A2_an_inferred_letter_with_no_confidence_is_rejected() -> None:
    cell = _cell(letter="I", tag="Inferred", trigger_kind="verb", verb="informs", confidence=None)
    assert _names(inferred_has_verb([cell])) == [("inferred_has_verb", "reject", "c1")]


def test_D4_a_verb_in_the_cited_unit_passes() -> None:
    cell = _cell(
        letter="I", tag="Inferred", trigger_kind="verb", trigger_unit_id="U2", verb="informs"
    )
    assert verb_is_substring_of_cited_unit([cell], QUOTES) == []


def test_A2_planted_fault_a_verb_not_in_the_cited_unit_is_rejected() -> None:
    cell = _cell(
        letter="I", tag="Inferred", trigger_kind="verb", trigger_unit_id="U1", verb="informs"
    )
    found = verb_is_substring_of_cited_unit([cell], QUOTES)
    assert _names(found) == [("verb_is_substring_of_cited_unit", "reject", "c1")]


def test_D4_one_row_per_step_passes() -> None:
    assert every_step_has_a_row(["ST-1", "ST-2"], ["ST-1", "ST-2"]) == []


def test_A2_planted_fault_a_missing_row_an_extra_row_and_a_double_row_are_rejected() -> None:
    found = every_step_has_a_row(["ST-1", "ST-2", "ST-3"], ["ST-1", "ST-1", "ST-9"])
    assert sorted((f.unit_ref, f.reason) for f in found if f.unit_ref) == [
        ("ST-1", "a step has more than one row"),
        ("ST-2", "a step has no row"),
        ("ST-3", "a step has no row"),
        ("ST-9", "a row is for a step that is not there"),
    ]


# --- rules ----------------------------------------------------------------------------------------


def test_D5_a_statement_in_a_cited_unit_passes_and_a_cut_with_an_ellipsis_too() -> None:
    assert statement_is_substring_of_cited_unit([_rule()], QUOTES) == []
    cut = _rule(statement="The Issuer must … before work starts")
    assert statement_is_substring_of_cited_unit([cut], QUOTES) == []


def test_A2_planted_fault_a_reworded_statement_is_rejected() -> None:
    found = statement_is_substring_of_cited_unit([_rule(statement="Issuers shall sign")], QUOTES)
    assert _names(found) == [("statement_is_substring_of_cited_unit", "reject", "br-1")]


def test_D5_a_statement_made_of_whole_cited_units_joined_in_order_passes() -> None:
    quotes = {
        "UA": "If the item is damaged,",
        "UB": "a damage report shall be filed before the item is returned.",
        "UC": "Records are kept.",
    }
    joined = _rule(
        statement=(
            "If the item is damaged, a damage report shall be filed before the item is returned."
        ),
        unit_ids=["UA", "UB"],
    )
    assert statement_is_substring_of_cited_unit([joined], quotes) == []
    # Planted faults: the wrong order, a unit that was not cited, a half unit joined to a whole.
    wrong_order = _rule(
        statement=(
            "a damage report shall be filed before the item is returned. If the item is damaged,"
        ),
        unit_ids=["UA", "UB"],
    )
    uncited = _rule(statement="If the item is damaged, Records are kept.", unit_ids=["UA", "UB"])
    half = _rule(
        statement="If the item is damaged, a damage report shall be filed",
        unit_ids=["UA", "UB"],
    )
    for fault in (wrong_order, uncited, half):
        assert _names(statement_is_substring_of_cited_unit([fault], quotes)) == [
            ("statement_is_substring_of_cited_unit", "reject", "br-1")
        ]


def test_DIS27_units_are_joined_only_when_they_are_neighbours_in_one_source() -> None:
    quotes = {
        "UA": "If the item is damaged,",
        "UB": "a damage report shall be filed.",
        "UX": "Unrelated line between them.",
    }
    joined = _rule(
        statement="If the item is damaged, a damage report shall be filed.",
        unit_ids=["UA", "UB"],
    )
    neighbours = {"UA": ("S1", 4), "UB": ("S1", 5), "UX": ("S1", 6)}
    assert statement_is_substring_of_cited_unit([joined], quotes, neighbours) == []
    assert (
        condition_in_unit(
            [_rule(unit_ids=["UA", "UB"], condition="damaged a damage report")], quotes, neighbours
        )
        == []
    )
    # Planted faults: a unit between them, two sources, and a unit that has no place at all.
    far = {"UA": ("S1", 4), "UB": ("S1", 6), "UX": ("S1", 5)}
    other_source = {"UA": ("S1", 4), "UB": ("S2", 5)}
    unplaced = {"UA": ("S1", 4)}
    for positions in (far, other_source, unplaced):
        assert _names(statement_is_substring_of_cited_unit([joined], quotes, positions)) == [
            ("statement_is_substring_of_cited_unit", "reject", "br-1")
        ]
        runs_on = _rule(unit_ids=["UA", "UB"], condition="damaged a damage report")
        assert _names(condition_in_unit([runs_on], quotes, positions)) == [
            ("condition_in_unit", "reject", "br-1")
        ]


def test_DIS27_a_statement_is_not_joined_from_more_units_than_the_prompt_allows() -> None:
    quotes = {f"U{n}": f"Part {n} of it." for n in range(1, 7)}
    text = " ".join(quotes.values())
    positions = {f"U{n}": ("S1", n) for n in range(1, 7)}
    many = _rule(statement=text, unit_ids=list(quotes))
    assert _names(statement_is_substring_of_cited_unit([many], quotes, positions)) == [
        ("statement_is_substring_of_cited_unit", "reject", "br-1")
    ]


def test_DIS27_the_completeness_check_catches_a_comma_and_spares_a_capital_letter_ending() -> None:
    assert [
        f.reason for f in statement_is_complete_rule([_rule(statement="If the item is damaged,")])
    ][0].startswith("the statement ends with a comma")
    # A form, zone or annex letter is not the word "a"; "OR" in capitals is a name, not a connector.
    for fine in (
        "The borrower fills in Form A",
        "The item is kept in Zone A",
        "Return it to the OR",
    ):
        assert statement_is_complete_rule([_rule(statement=fine)]) == [], fine
    # A line that opens with a number is not a sentence that lost its start.
    assert (
        statement_is_complete_rule(
            [_rule(statement="24 hours after return, the item is inspected.")]
        )
        == []
    )
    # An ellipsis in brackets is still an ellipsis at the edge.
    for bracketed in (
        "[…] the item is inspected on return.",
        "The item is inspected on return (...)",
    ):
        assert _names(statement_is_complete_rule([_rule(statement=bracketed)]))[0][:2] == (
            "statement_is_complete_rule",
            "reject",
        ), bracketed


def test_D5_a_condition_that_runs_across_joined_units_is_in_the_unit_text() -> None:
    quotes = {
        "UA": "Return the item to the counter whenever-",
        "UB": "the clerk asks for it back;",
        "UC": "Records are kept.",
    }
    joined = _rule(
        statement="Return the item to the counter whenever- the clerk asks for it back;",
        unit_ids=["UA", "UB"],
        condition="whenever the clerk asks for it back",
    )
    assert condition_in_unit([joined], quotes) == []
    # Planted fault: words that are in no cited unit, and in a unit that was not cited.
    for words in ("whenever the clerk is away", "Records are kept"):
        fault = _rule(unit_ids=["UA", "UB"], condition=words)
        assert _names(condition_in_unit([fault], quotes)) == [
            ("condition_in_unit", "reject", "br-1")
        ]


def test_D5_a_complete_statement_passes_the_completeness_check() -> None:
    assert statement_is_complete_rule([_rule(statement="The Issuer must sign the permit.")]) == []
    assert (
        statement_is_complete_rule(
            [_rule(statement="If the item is damaged, … a damage report shall be filed.")]
        )
        == []
    )


def test_A2_planted_faults_a_fragment_is_rejected_by_the_completeness_check() -> None:
    faults = {
        "leading ellipsis": "…the borrower is told of every loan condition.",
        "trailing ellipsis": "Items are checked on return…",
        "trailing three dots": "Items are checked on return...",
        "colon": "The following conditions apply:",
        "a label of two words": "Usually applies",
        "a topic": "Return counter",
        "a list lead-in": "Return the item to the counter as soon as possible whenever-",
        "a lead-in with a bad character": "Tell the clerk about any damage whenever �",
        "ends on a connector": "The borrower returns the item to",
    }
    for name, text in faults.items():
        found = statement_is_complete_rule([_rule(statement=text)])
        assert [(f.verifier, f.action, f.unit_ref) for f in found][0] == (
            "statement_is_complete_rule",
            "reject",
            "br-1",
        ), name


def test_D5_a_statement_that_begins_in_lower_case_is_asked_about_not_rejected() -> None:
    found = statement_is_complete_rule(
        [_rule(statement="the store keeper shall log the loan with a signature")]
    )
    assert _names(found) == [("statement_is_complete_rule", "review", "br-1")]
    # A numbered line that starts in capitals is fine.
    assert (
        statement_is_complete_rule([_rule(statement="1. Name / Date / Signature of Issuer")]) == []
    )


def test_D5_a_yes_with_a_criterion_passes() -> None:
    assert must_have_has_criteria([_rule()]) == []


def test_A2_planted_fault_a_yes_with_no_criterion_is_rejected() -> None:
    found = must_have_has_criteria([_rule(criteria=[])])
    assert _names(found) == [("must_have_has_criteria", "reject", "br-1")]


def test_A2_a_no_that_names_a_criterion_and_an_unsure_with_no_reason_are_rejected() -> None:
    assert must_have_has_criteria([_rule(must_have="No", reason="plain")])
    assert must_have_has_criteria([_rule(must_have="Unsure", criteria=[], reason=None)])
    assert must_have_has_criteria([_rule(criteria=["made_up"])])


def test_D5_unsure_with_a_reason_and_no_with_a_reason_pass() -> None:
    assert must_have_has_criteria([_rule(must_have="Unsure", criteria=[], reason="unclear")]) == []
    assert must_have_has_criteria([_rule(must_have="No", criteria=[], reason="descriptive")]) == []


def test_D5_trigger_words_of_a_cited_unit_pass() -> None:
    assert trigger_words_in_unit([_rule()], QUOTES) == []


def test_A2_planted_fault_a_trigger_word_not_in_the_unit_is_rejected() -> None:
    found = trigger_words_in_unit([_rule(trigger_words=["approve"])], QUOTES)
    assert _names(found) == [("trigger_words_in_unit", "reject", "br-1")]


def test_A2_criteria_that_fired_with_no_trigger_words_are_rejected() -> None:
    assert trigger_words_in_unit([_rule(trigger_words=[])], QUOTES)


def test_D5_a_condition_of_the_unit_or_null_passes() -> None:
    assert condition_in_unit([_rule(condition="before work starts")], QUOTES) == []
    assert condition_in_unit([_rule(condition=None)], QUOTES) == []


def test_A2_planted_fault_a_condition_with_a_value_the_unit_does_not_hold_is_rejected() -> None:
    found = condition_in_unit([_rule(condition="within 24 hours")], QUOTES)
    assert _names(found) == [("condition_in_unit", "reject", "br-1")]


def test_D5_an_actor_in_the_list_or_not_stated_passes() -> None:
    assert actor_in_list([_rule(), _rule(actors=["Not stated in source"])], ["Issuer"]) == []


def test_A2_planted_fault_an_actor_outside_the_list_is_rejected() -> None:
    found = actor_in_list([_rule(actors=["Ghost"])], ["Issuer"])
    assert _names(found) == [("actor_in_list", "reject", "br-1")]


def test_D5_a_type_of_the_profile_or_other_passes() -> None:
    types = ["signature or approval", "precondition"]
    assert type_in_profile_list([_rule(), _rule(rule_type="other")], types) == []


def test_A2_planted_fault_a_type_the_profile_does_not_list_is_rejected() -> None:
    found = type_in_profile_list([_rule(rule_type="vibes")], ["precondition"])
    assert _names(found) == [("type_in_profile_list", "reject", "br-1")]


def test_D5_verify_externally_follows_the_legal_reference_of_the_units() -> None:
    legal = {"U3": True}
    assert (
        verify_externally_follows_unit([_rule(unit_ids=["U3"], verify_externally=True)], legal)
        == []
    )
    assert verify_externally_follows_unit([_rule()], legal) == []


def test_A2_planted_fault_verify_externally_set_without_a_legal_unit_or_missing_is_rejected() -> (
    None
):
    assert verify_externally_follows_unit([_rule(verify_externally=True)], {"U3": True})
    assert verify_externally_follows_unit([_rule(unit_ids=["U3"])], {"U3": True})


# --- questions (M6c) ------------------------------------------------------------------------------


def test_A5_cited_units_that_exist_pass_and_one_that_does_not_is_rejected() -> None:
    assert unit_ids_exist(["U1"], ["U1", "U2"], ref="p-1") == []
    found = unit_ids_exist(["U1", "U9"], ["U1"], ref="p-1")
    assert _names(found) == [("unit_ids_exist", "reject", "p-1")]


def test_A5_a_new_question_is_not_a_repeat_of_one_in_the_list() -> None:
    existing = {"Q-01": "Who signs the closure?"}
    assert duplicate_check([("n-1", "Who closes the permit?")], existing) == []
    found = duplicate_check([("n-1", "who signs the closure")], existing)
    assert _names(found) == [("duplicate_check", "reject", "n-1")]


def test_A5_planted_fault_two_new_questions_with_the_same_words_are_caught() -> None:
    found = duplicate_check([("n-1", "Who signs?"), ("n-2", "who signs")], {})
    assert [f.unit_ref for f in found] == ["n-2"]

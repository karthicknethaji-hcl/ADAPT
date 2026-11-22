"""Planted-fault tests of the fit-gap verifiers (spec 06 DSV-09, DSV-10, DSV-20, DSV-22; spec 02
AIS-10; M7 amendment F). Each verifier must catch the fault planted for it and pass a clean line.
The negation list is English only: the tests say what happens on text in another language."""

from ai.verifiers.design_fitgap import (
    FitGapClaim,
    every_requirement_has_an_item,
    gap_type_matches_disposition,
    has_negation,
    not_evidenced_cites_nothing,
    not_evidenced_has_question,
    one_item_per_requirement,
    search_partial_follows_coverage,
    trigger_words_in_unit,
    units_are_target_only,
    unsupported_has_explicit_quote,
    unsupported_trigger_is_negative,
)

QUOTES = {
    "T-1": "The target does not support closing a permit remotely.",
    "T-2": "Permit types are configurable through the settings page.",
}


def claim(**changes: object) -> FitGapClaim:
    data: dict[str, object] = {
        "ref": "REQ-001",
        "req_id": "REQ-001",
        "disposition": "Configurable",
        "gap_type": "None",
        "target_unit_ids": ["T-2"],
        "trigger_words": ["configurable through the settings"],
        "question_to_ask": None,
        "search_partial": False,
    }
    data.update(changes)
    return FitGapClaim(**data)  # type: ignore[arg-type]


def test_a_clean_line_passes_every_check() -> None:
    line = claim()
    assert units_are_target_only([line], set(QUOTES)) == []
    assert trigger_words_in_unit([line], QUOTES) == []
    assert gap_type_matches_disposition([line]) == []
    assert not_evidenced_cites_nothing([line]) == []
    assert search_partial_follows_coverage([line], "complete") == []


def test_every_requirement_must_have_a_line_and_only_one() -> None:
    assert [f.unit_ref for f in every_requirement_has_an_item({"A", "B"}, ["A"])] == ["B"]
    assert [f.unit_ref for f in one_item_per_requirement(["A", "B", "A"])] == ["A"]
    assert every_requirement_has_an_item({"A"}, ["A"]) == []


def test_a_line_that_cites_a_unit_of_the_as_is_side_is_caught() -> None:
    found = units_are_target_only([claim(target_unit_ids=["T-2", "S-9"])], set(QUOTES))
    assert [f.verifier for f in found] == ["units_are_target_only"]


def test_words_that_are_not_in_the_cited_unit_are_caught() -> None:
    assert trigger_words_in_unit([claim(trigger_words=["fully automatic"])], QUOTES)
    assert trigger_words_in_unit([claim(trigger_words=[])], QUOTES)
    assert trigger_words_in_unit([claim(target_unit_ids=["T-1"])], QUOTES)
    assert (
        trigger_words_in_unit(
            [claim(target_unit_ids=["T-2"], trigger_words=["Configurable  through the\nsettings"])],
            QUOTES,
        )
        == []
    )


def test_unsupported_needs_a_unit_words_and_a_negation() -> None:
    bare = claim(
        disposition="Unsupported", gap_type="Feature", target_unit_ids=[], trigger_words=[]
    )
    assert unsupported_has_explicit_quote([bare])
    positive = claim(
        disposition="Unsupported",
        gap_type="Feature",
        target_unit_ids=["T-2"],
        trigger_words=["configurable through"],
    )
    assert unsupported_trigger_is_negative([positive], QUOTES)
    negative = claim(
        disposition="Unsupported",
        gap_type="Feature",
        target_unit_ids=["T-1"],
        trigger_words=["does not support closing"],
    )
    assert unsupported_has_explicit_quote([negative]) == []
    assert unsupported_trigger_is_negative([negative], QUOTES) == []


def test_not_evidenced_cites_nothing_and_carries_a_question() -> None:
    silent = claim(disposition="Not Evidenced", target_unit_ids=[], trigger_words=[])
    assert not_evidenced_cites_nothing([silent]) == []
    assert not_evidenced_has_question([silent])
    assert (
        not_evidenced_has_question([claim(disposition="Not Evidenced", question_to_ask="Does it?")])
        == []
    )
    cites = claim(disposition="Not Evidenced")
    assert not_evidenced_cites_nothing([cites])


def test_the_gap_type_must_go_with_the_disposition() -> None:
    assert gap_type_matches_disposition([claim(disposition="Unsupported", gap_type="None")])
    assert gap_type_matches_disposition([claim(disposition="Configurable", gap_type="Feature")])
    assert gap_type_matches_disposition([claim(disposition="Not Evidenced", gap_type="Process")])
    assert (
        gap_type_matches_disposition([claim(disposition="Unsupported", gap_type="Process")]) == []
    )
    assert (
        gap_type_matches_disposition(
            [claim(disposition="Local Process Change", gap_type="Migration Blocker")]
        )
        == []
    )


def test_a_partial_search_is_marked_on_not_evidenced_lines_and_on_no_other() -> None:
    silent = claim(disposition="Not Evidenced", target_unit_ids=[], search_partial=False)
    assert search_partial_follows_coverage([silent], "partial")
    assert search_partial_follows_coverage([silent], "complete") == []
    marked_fit = claim(search_partial=True)
    assert search_partial_follows_coverage([marked_fit], "complete")
    marked = claim(disposition="Not Evidenced", target_unit_ids=[], search_partial=True)
    assert search_partial_follows_coverage([marked], "partial") == []


def test_the_negation_check_is_english_only_and_fails_safe_on_other_languages() -> None:
    assert has_negation("The product can’t do this.") and has_negation("it is NOT possible")
    assert not has_negation("The cannotation field is shown")
    # German and French negations are not found, so an Unsupported line in those languages cannot
    # pass: the line becomes Not Evidenced with a question (DSV-10), never a crash or a drop.
    assert not has_negation("Das Produkt unterstützt das nicht.")
    assert not has_negation("Le produit ne prend pas cela en charge.")
    german = {"T-1": "Das Produkt unterstützt das nicht."}
    line = claim(
        disposition="Unsupported",
        gap_type="Feature",
        target_unit_ids=["T-1"],
        trigger_words=["unterstützt das nicht"],
    )
    assert unsupported_trigger_is_negative([line], german)

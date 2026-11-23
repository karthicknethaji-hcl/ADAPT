"""Stories: D2 (analysis: DIS-08, DIS-09, DIS-10, DIS-40), A2 (a claim that is not on the page is
rejected: AIS-08). The checks of p03.propose_stages_and_lanes version 3: a lane may be found in the
subject of a unit, a lane alias is another name for the same role, and a variant is a kind of the
work written in the units. Every unit here is synthetic, and each check has planted faults."""

from ai.verifiers.discover_stages import LaneDraft, lane_name_is_substring_of_a_cited_unit
from ai.verifiers.discover_variants import (
    VariantDraft,
    lane_aliases_are_in_cited_units,
    proven_aliases,
    variant_key,
    variant_names_are_unit_variants,
    words_inside,
)
from ai.verifiers.findings import REVIEW

QUOTES = {
    "u-1": "Check stock level",
    "u-2": "The store keeper keeps the loan register",
    "u-3": "Approve loan",
}
SUBJECTS: dict[str, str | None] = {
    "u-1": "Store keeper / Issuer",
    "u-2": "Store keeper",
    "u-3": "Department head",
}


def lane(temp: str, name: str, units: list[str], aliases: list[str] | None = None) -> LaneDraft:
    return LaneDraft(temp, name, tuple(units), tuple(aliases or ()))


# --- a lane name is found in a quote or in a subject ----------------------------------------------


def test_D2_a_lane_name_in_the_subject_of_a_cited_unit_is_found_though_the_quote_names_nobody() -> (
    None
):
    drafts = [lane("l-1", "Department head", ["u-3"])]
    assert lane_name_is_substring_of_a_cited_unit(drafts, QUOTES) != []  # the quote alone: no
    assert lane_name_is_substring_of_a_cited_unit(drafts, QUOTES, SUBJECTS) == []


def test_A2_a_lane_name_that_is_in_no_quote_and_no_subject_is_still_rejected() -> None:
    drafts = [lane("l-9", "Fire Watcher", ["u-1", "u-3"])]
    found = lane_name_is_substring_of_a_cited_unit(drafts, QUOTES, SUBJECTS)
    assert [f.unit_ref for f in found] == ["l-9"] and found[0].action == "reject"


# --- lane aliases ---------------------------------------------------------------------------------


def test_D2_an_alias_that_is_words_of_the_subject_a_lane_cites_is_kept() -> None:
    drafts = [lane("l-1", "Store keeper", ["u-1", "u-2"], ["Issuer"])]
    assert lane_aliases_are_in_cited_units(drafts, QUOTES, SUBJECTS) == []
    assert proven_aliases(drafts, QUOTES, SUBJECTS) == {"l-1": ("Issuer",)}


def test_A2_an_alias_no_cited_unit_writes_is_dropped_and_listed_for_review_not_rejected() -> None:
    drafts = [lane("l-1", "Store keeper", ["u-1", "u-2"], ["Issuer", "Clerk"])]
    found = lane_aliases_are_in_cited_units(drafts, QUOTES, SUBJECTS)
    assert [(f.unit_ref, f.action) for f in found] == [("l-1", REVIEW)]
    assert proven_aliases(drafts, QUOTES, SUBJECTS) == {"l-1": ("Issuer",)}


def test_A2_an_alias_that_is_the_name_of_another_lane_is_dropped_because_one_name_is_one_lane() -> (
    None
):
    drafts = [
        lane("l-1", "Store keeper", ["u-1", "u-2"], ["Department head"]),
        lane("l-2", "Department head", ["u-3"]),
    ]
    found = lane_aliases_are_in_cited_units(drafts, QUOTES, SUBJECTS)
    assert [f.unit_ref for f in found] == ["l-1"]
    assert proven_aliases(drafts, QUOTES, SUBJECTS)["l-1"] == ()


def test_A2_a_blank_alias_and_a_repeat_of_the_lanes_own_name_are_not_kept() -> None:
    drafts = [lane("l-1", "Store keeper", ["u-2"], ["", "Store keeper", "store keeper"])]
    assert [f.unit_ref for f in lane_aliases_are_in_cited_units(drafts, QUOTES, SUBJECTS)] == [
        "l-1"
    ]
    assert proven_aliases(drafts, QUOTES, SUBJECTS) == {"l-1": ()}


def test_D2_the_same_alias_written_twice_is_kept_once() -> None:
    drafts = [lane("l-1", "Store keeper", ["u-1"], ["Issuer", "Issuer"])]
    assert proven_aliases(drafts, QUOTES, SUBJECTS) == {"l-1": ("Issuer",)}


# --- variants -------------------------------------------------------------------------------------

VARIANTS: dict[str, str | None] = {
    "u-1": "SHORT LOAN",
    "u-2": "Short Loan Form",
    "u-3": "LONG LOAN",
    "u-4": "Long Loan Form",
    "u-5": None,
    "u-6": "Return slip",
}


def variant(temp: str, name: str, aliases: list[str], units: list[str]) -> VariantDraft:
    return VariantDraft(temp, name, tuple(aliases), tuple(units))


def test_D2_a_kind_of_work_written_two_ways_in_the_units_is_one_variant_with_an_alias() -> None:
    drafts = [
        variant("VAR-01", "SHORT LOAN", ["Short Loan Form"], ["u-1", "u-2"]),
        variant("VAR-02", "LONG LOAN", ["Long Loan Form"], ["u-3", "u-4"]),
    ]
    assert variant_names_are_unit_variants(drafts, VARIANTS) == []


def test_A2_a_variant_no_cited_unit_writes_is_rejected() -> None:
    drafts = [variant("VAR-01", "Overnight loan", [], ["u-1", "u-3"])]
    found = variant_names_are_unit_variants(drafts, VARIANTS)
    assert [(f.unit_ref, f.action) for f in found] == [("VAR-01", "reject")]


def test_A2_an_alias_that_no_cited_unit_writes_rejects_the_variant() -> None:
    drafts = [variant("VAR-01", "SHORT LOAN", ["Express loan"], ["u-1", "u-2"])]
    assert [f.unit_ref for f in variant_names_are_unit_variants(drafts, VARIANTS)] == ["VAR-01"]


def test_A2_a_variant_citing_only_units_with_no_variant_is_rejected() -> None:
    drafts = [variant("VAR-01", "SHORT LOAN", [], ["u-5"])]
    assert [f.unit_ref for f in variant_names_are_unit_variants(drafts, VARIANTS)] == ["VAR-01"]


def test_A2_one_wording_belongs_to_one_variant_the_later_one_is_rejected() -> None:
    drafts = [
        variant("VAR-01", "SHORT LOAN", ["Short Loan Form"], ["u-1", "u-2"]),
        variant("VAR-02", "Short Loan Form", [], ["u-2"]),
    ]
    found = variant_names_are_unit_variants(drafts, VARIANTS)
    assert [f.unit_ref for f in found] == ["VAR-02"]


def test_A2_a_blank_variant_name_is_rejected() -> None:
    assert [
        f.unit_ref
        for f in variant_names_are_unit_variants([variant("VAR-01", " ", [], ["u-1"])], VARIANTS)
    ] == ["VAR-01"]


def test_D2_a_variant_is_a_run_of_whole_words_ignoring_case_and_punctuation() -> None:
    assert words_inside("cold work", "COLD WORK PERMIT")
    assert words_inside("Loan", "Short-loan form")
    assert not words_inside("work", "framework")
    assert not words_inside("", "COLD WORK")
    assert variant_key("  Short   LOAN, form ") == "short loan form"

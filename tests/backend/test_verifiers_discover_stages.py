"""Stage and lane verifiers for p03.propose_stages_and_lanes. Stories: A2 (fabricated output is
rejected), D2 (analysis). Synthetic data throughout."""

from ai.verifiers.discover_stages import (
    LaneDraft,
    StageDraft,
    lane_name_is_substring_of_a_cited_unit,
    stage_source_wording_is_substring_of_a_cited_unit,
    stated_matches_source_wording,
)

TEXTS = {
    "EU-S1-001-01": "1. Request\nThe borrower fills in the request form",
    "EU-S1-002-01": "The store keeper issues the key to the borrower",
    "EU-S1-003-01": "Return: the key is handed back",
}


def test_D2_a_lane_named_as_the_source_writes_it_passes() -> None:
    lanes = [
        LaneDraft("l-1", "borrower", ("EU-S1-001-01",)),
        LaneDraft("l-2", "store keeper", ("EU-S1-002-01", "EU-S1-003-01")),
    ]
    assert lane_name_is_substring_of_a_cited_unit(lanes, TEXTS) == []


def test_A2_planted_fault_a_lane_name_that_is_in_no_cited_unit_is_rejected() -> None:
    found = lane_name_is_substring_of_a_cited_unit(
        [LaneDraft("l-1", "finance partner", ("EU-S1-001-01",))], TEXTS
    )
    assert [(f.verifier, f.action, f.unit_ref) for f in found] == [
        ("lane_name_is_substring_of_a_cited_unit", "reject", "l-1")
    ]


def test_A2_a_lane_name_in_a_unit_the_lane_does_not_cite_is_still_rejected() -> None:
    found = lane_name_is_substring_of_a_cited_unit(
        [LaneDraft("l-1", "store keeper", ("EU-S1-001-01",))], TEXTS
    )
    assert len(found) == 1


def test_A2_a_lane_name_keeps_case_and_is_whole_words_so_tidying_it_is_rejected() -> None:
    lanes = [
        LaneDraft("l-1", "Borrower", ("EU-S1-001-01",)),
        LaneDraft("l-2", "store", ("EU-S1-002-01",)),
        LaneDraft("l-3", "borrow", ("EU-S1-001-01",)),
    ]
    found = lane_name_is_substring_of_a_cited_unit(lanes, TEXTS)
    assert [f.unit_ref for f in found] == ["l-1", "l-3"]


def test_A2_a_blank_lane_name_and_a_lane_citing_an_unknown_unit_are_rejected() -> None:
    found = lane_name_is_substring_of_a_cited_unit(
        [LaneDraft("l-1", "  ", ("EU-S1-001-01",)), LaneDraft("l-2", "borrower", ("EU-404",))],
        TEXTS,
    )
    assert [f.unit_ref for f in found] == ["l-1", "l-2"]


def test_D2_a_stage_in_the_sources_wording_passes_and_an_hcltech_label_is_not_checked() -> None:
    stages = [
        StageDraft("s-1", "Request", "source wording", "Stated", ("EU-S1-001-01",)),
        StageDraft("s-2", "Hand-over", "HCLTech label", "Inferred", ("EU-S1-002-01",)),
    ]
    assert stage_source_wording_is_substring_of_a_cited_unit(stages, TEXTS) == []


def test_A2_planted_fault_a_stage_claiming_source_wording_that_is_not_in_the_units() -> None:
    stages = [StageDraft("s-1", "Approval", "source wording", "Stated", ("EU-S1-001-01",))]
    found = stage_source_wording_is_substring_of_a_cited_unit(stages, TEXTS)
    assert [(f.verifier, f.unit_ref) for f in found] == [
        ("stage_source_wording_is_substring_of_a_cited_unit", "s-1")
    ]
    assert "Approval" not in found[0].reason


def test_A2_a_blank_stage_name_that_claims_source_wording_is_rejected() -> None:
    stages = [StageDraft("s-1", " ", "source wording", "Stated", ("EU-S1-001-01",))]
    assert len(stage_source_wording_is_substring_of_a_cited_unit(stages, TEXTS)) == 1


def test_D2_basis_stated_goes_with_source_wording_and_inferred_with_an_hcltech_label() -> None:
    stages = [
        StageDraft("s-1", "Request", "source wording", "Stated", ("EU-S1-001-01",)),
        StageDraft("s-2", "Hand-over", "HCLTech label", "Inferred", ("EU-S1-002-01",)),
    ]
    assert stated_matches_source_wording(stages) == []


def test_A2_planted_fault_stated_with_an_hcltech_label_and_inferred_with_source_wording() -> None:
    stages = [
        StageDraft("s-1", "Hand-over", "HCLTech label", "Stated", ("EU-S1-002-01",)),
        StageDraft("s-2", "Request", "source wording", "Inferred", ("EU-S1-001-01",)),
    ]
    found = stated_matches_source_wording(stages)
    assert [f.unit_ref for f in found] == ["s-1", "s-2"]
    assert all(f.verifier == "stated_matches_source_wording" for f in found)


def test_A2_a_name_origin_that_is_neither_wording_is_rejected() -> None:
    stages = [StageDraft("s-1", "Request", "model wording", "Stated", ("EU-S1-001-01",))]
    assert len(stated_matches_source_wording(stages)) == 1

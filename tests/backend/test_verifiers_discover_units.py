"""Evidence-unit verifiers for p02 and p03.extract_evidence_units. Stories: A2 (fabricated or
invalid output is rejected), A4 (ids), D1 (pages). Synthetic data throughout."""

from ai.verifiers.discover_units import (
    SCOPE_SCAN_NOT_RUN,
    UnitClaim,
    UnitLocation,
    UnitMode,
    UnitStatus,
    force_vision_spot_check_pending,
    mode_matches_page,
    scope_scan_if_profile_sets_terms,
    scope_scan_note,
    status_forced_to_vision_spot_check_pending_by_code,
    subject_appears_in_page_text,
    temp_ids_unique,
    unit_id_page_matches_location,
    variant_appears_in_page_heading,
)

KINDS = {("S1", "p. 1"): "text", ("S1", "p. 2"): "no_text", ("S1", "p. 3"): "vision"}


def test_D1_a_unit_whose_mode_matches_its_page_kind_passes() -> None:
    units = [
        UnitMode("u-1", "S1", "p. 1", "text"),
        UnitMode("u-2", "S1", "p. 2", "vision"),
        UnitMode("u-3", "S1", "p. 3", "vision"),
    ]
    assert mode_matches_page(units, KINDS) == []


def test_D1_planted_fault_mode_text_on_a_vision_page_is_rejected() -> None:
    found = mode_matches_page([UnitMode("u-1", "S1", "p. 3", "text")], KINDS)
    assert [(f.verifier, f.action, f.unit_ref) for f in found] == [
        ("mode_matches_page", "reject", "u-1")
    ]


def test_D1_planted_fault_mode_text_on_a_no_text_page_and_vision_on_a_text_page() -> None:
    found = mode_matches_page(
        [UnitMode("u-1", "S1", "p. 2", "text"), UnitMode("u-2", "S1", "p. 1", "vision")], KINDS
    )
    assert [f.unit_ref for f in found] == ["u-1", "u-2"]


def test_D1_a_page_not_in_the_inventory_and_a_mode_that_is_neither_word_are_rejected() -> None:
    found = mode_matches_page(
        [UnitMode("u-1", "S1", "p. 9", "text"), UnitMode("u-2", "S1", "p. 1", "image")], KINDS
    )
    assert [f.unit_ref for f in found] == ["u-1", "u-2"]
    assert "not in the inventory" in found[0].reason
    assert "neither text nor vision" in found[1].reason


def test_A4_a_repeated_temporary_id_in_one_reply_fails_the_reply() -> None:
    found = temp_ids_unique(["u-1", "u-2", "u-1", "u-3", "u-2", "u-1"])
    assert [f.unit_ref for f in found] == ["u-1", "u-2", "u-1"]
    assert all(f.action == "reject" for f in found)


def test_A4_distinct_temporary_ids_pass_and_an_empty_reply_passes() -> None:
    assert temp_ids_unique(["u-1", "u-2", "u-3"]) == []
    assert temp_ids_unique([]) == []


def test_A4_a_long_temporary_id_is_cut_in_the_reason() -> None:
    long_id = "u-" + "9" * 100
    found = temp_ids_unique([long_id, long_id])
    assert long_id not in found[0].reason and "…" in found[0].reason


def test_A4_a_unit_id_whose_page_is_the_stored_location_passes() -> None:
    units = [
        UnitLocation("EU-S1-006-01", "S1", "p. 6"),
        UnitLocation("EU-1A-104-12", "1A", "p. 104"),
        UnitLocation("EU-S1-006-02", "S1", "p.6"),
    ]
    assert unit_id_page_matches_location(units) == []


def test_A4_planted_fault_the_page_in_the_id_is_not_the_stored_location() -> None:
    found = unit_id_page_matches_location([UnitLocation("EU-S1-006-01", "S1", "p. 7")])
    assert [(f.verifier, f.unit_ref) for f in found] == [
        ("unit_id_page_matches_location", "EU-S1-006-01")
    ]
    assert "page 6" in found[0].reason and "page 7" in found[0].reason


def test_A4_an_id_of_another_form_a_wrong_source_and_a_bad_location_are_rejected() -> None:
    found = unit_id_page_matches_location(
        [
            UnitLocation("EU-S1-6-1", "S1", "p. 6"),
            UnitLocation("EU-S2-006-01", "S1", "p. 6"),
            UnitLocation("EU-S1-006-02", "S1", "page six"),
        ]
    )
    assert [f.unit_ref for f in found] == ["EU-S1-6-1", "EU-S2-006-01", "EU-S1-006-02"]


def test_D1_the_status_is_forced_to_pending_for_a_vision_unit_whatever_the_model_said() -> None:
    for said in ("verified", "proposed", "vision_spot_check_pending"):
        assert force_vision_spot_check_pending("vision", said) == "vision_spot_check_pending"
    assert force_vision_spot_check_pending("text", "verified") == "verified"


def test_D1_forcing_never_undoes_a_rejection_or_a_persons_check() -> None:
    assert force_vision_spot_check_pending("vision", "rejected") == "rejected"
    assert force_vision_spot_check_pending("vision", "verified_by_human") == "verified_by_human"


def test_D1_planted_fault_a_stored_vision_unit_that_is_verified_is_rejected() -> None:
    units = [
        UnitStatus("EU-1", "vision", "vision_spot_check_pending"),
        UnitStatus("EU-2", "vision", "rejected"),
        UnitStatus("EU-3", "vision", "verified_by_human"),
        UnitStatus("EU-4", "text", "verified"),
        UnitStatus("EU-5", "vision", "verified"),
        UnitStatus("EU-6", "text", "vision_spot_check_pending"),
    ]
    found = status_forced_to_vision_spot_check_pending_by_code(units)
    assert [f.unit_ref for f in found] == ["EU-5", "EU-6"]


def test_A2_the_scope_scan_does_nothing_when_the_profile_sets_no_terms_and_says_so() -> None:
    texts = {"u-1": "the maturity of the process"}
    for terms in (None, [], ["  "]):
        assert scope_scan_if_profile_sets_terms(texts, terms) == []
        assert scope_scan_note(terms) == SCOPE_SCAN_NOT_RUN
    assert scope_scan_note(["cost"]) is None


def test_A2_planted_fault_the_scope_scan_finds_a_term_the_profile_sets() -> None:
    found = scope_scan_if_profile_sets_terms(
        {"u-1": "the cost of the loan", "u-2": "the loan"}, ["cost"]
    )
    assert [(f.verifier, f.unit_ref) for f in found] == [
        ("scope_scan_if_profile_sets_terms", "u-1")
    ]


PAGES = {("S1", "p. 1"): "Section 2: Heavy Equipment Loans\nThe store keeper issues the key."}


def test_A2_a_variant_and_a_subject_on_the_page_pass_and_null_needs_nothing() -> None:
    claims = [
        UnitClaim("u-1", "S1", "p. 1", "heavy equipment loans"),
        UnitClaim("u-2", "S1", "p. 1", None),
    ]
    assert variant_appears_in_page_heading(claims, PAGES) == []
    assert (
        subject_appears_in_page_text([UnitClaim("u-1", "S1", "p. 1", "store keeper")], PAGES) == []
    )


def test_A2_planted_fault_a_variant_that_is_not_on_the_page_is_rejected() -> None:
    found = variant_appears_in_page_heading([UnitClaim("u-1", "S1", "p. 1", "Light Loans")], PAGES)
    assert [(f.verifier, f.action) for f in found] == [
        ("variant_appears_in_page_heading", "reject")
    ]
    assert "Light" not in found[0].reason


def test_A2_planted_fault_a_subject_that_is_not_on_the_page_is_rejected() -> None:
    found = subject_appears_in_page_text([UnitClaim("u-1", "S1", "p. 1", "borrower")], PAGES)
    assert [f.verifier for f in found] == ["subject_appears_in_page_text"]


def test_A2_half_a_word_is_not_a_match_and_the_words_must_be_next_to_each_other() -> None:
    claims = [
        UnitClaim("u-1", "S1", "p. 1", "keep"),
        UnitClaim("u-2", "S1", "p. 1", "store issues"),
    ]
    assert [f.unit_ref for f in subject_appears_in_page_text(claims, PAGES)] == ["u-1", "u-2"]


def test_A2_a_value_with_no_letters_and_an_unavailable_page_are_rejected() -> None:
    found = variant_appears_in_page_heading(
        [UnitClaim("u-1", "S1", "p. 1", "--"), UnitClaim("u-2", "S1", "p. 9", "Heavy")], PAGES
    )
    assert [f.unit_ref for f in found] == ["u-1", "u-2"]

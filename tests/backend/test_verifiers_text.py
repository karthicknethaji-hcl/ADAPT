"""Quote verifiers. Story: A2 (AIS-08 to AIS-10): fabricated quotes are rejected, and planted faults
are caught. All text below is synthetic."""

import pytest

from ai.verifiers import location_ok, norm, quote_ok, words_ok
from ai.verifiers.text import MIN_PART_CHARS

PAGE = (
    "Equipment loans. The borrower must sign the loan form before collecting any equipment. "
    "The storekeeper checks the serial number and records it in the register."
)


def test_A2_norm_keeps_lowercase_letters_and_digits_only() -> None:
    assert norm("Sign it “NOW”, Mr O’Neil: 12 a.m.!") == "signitnowmroneil12am"


def test_A2_norm_makes_curly_quotes_straight_before_dropping_them() -> None:
    assert norm("‘A’") == norm("'A'") == "a"


def test_A2_a_quote_found_on_the_page_passes_whatever_its_case_spaces_and_line_breaks() -> None:
    quote = "The borrower MUST sign the\nloan   form before collecting"
    assert quote_ok(quote, PAGE) == []


def test_A2_planted_fault_an_invented_quote_is_rejected_with_a_reason_and_the_unit() -> None:
    found = quote_ok("The borrower must pay a deposit of fifty dollars", PAGE, unit_ref="EU-1")
    assert [(f.verifier, f.unit_ref, f.action) for f in found] == [("quote_ok", "EU-1", "reject")]
    assert "not found" in found[0].reason


def test_A2_a_reason_never_repeats_the_quote() -> None:
    secret = "The borrower must pay a deposit of fifty dollars"
    assert secret not in quote_ok(secret, PAGE)[0].reason


@pytest.mark.parametrize("cut", ["…", "..."])
def test_A2_every_part_of_a_cut_quote_must_be_found_in_order(cut: str) -> None:
    ok = f"The borrower must sign the loan form {cut} the storekeeper checks the serial number"
    assert quote_ok(ok, PAGE) == []
    swapped = f"the storekeeper checks the serial number {cut} The borrower must sign the loan form"
    assert quote_ok(swapped, PAGE)[0].reason.startswith("part 2")


def test_A2_a_part_shorter_than_ten_normalised_characters_fails() -> None:
    assert MIN_PART_CHARS == 10
    # "Equipment" is nine letters: found on the page, and still too short to prove anything.
    assert "shorter than 10" in quote_ok("Equipment", PAGE)[0].reason
    assert quote_ok("Equipments", "Equipments are listed here.") == []  # exactly ten passes
    short_second_part = "The borrower must sign the loan form … the"
    assert quote_ok(short_second_part, PAGE)[0].reason.startswith("part 2")


def test_A2_a_leading_or_trailing_cut_leaves_the_real_part_to_check() -> None:
    assert quote_ok("… records it in the register", PAGE) == []
    assert quote_ok("The borrower must sign the loan form …", PAGE) == []


def test_A2_an_empty_quote_or_one_with_no_letters_is_rejected() -> None:
    assert "no letters or digits" in quote_ok("", PAGE)[0].reason
    assert "no letters or digits" in quote_ok("… !! …", PAGE)[0].reason


def test_A2_words_ok_accepts_interleaved_columns_if_every_word_is_there_often_enough() -> None:
    interleaved = "Item Quantity Pens 4 Paper 2 Staples 10 Pens"
    assert words_ok("Pens 4 Pens Paper 2", interleaved) == []


def test_A2_planted_fault_words_ok_catches_a_word_that_is_missing_or_too_rare() -> None:
    interleaved = "Item Quantity Pens 4 Paper 2"
    assert words_ok("Pens Pens", interleaved)[0].verifier == "words_ok"  # needs two, page has one
    assert words_ok("Pens Markers", interleaved)[0].reason.startswith("1 word(s)")
    assert "no words" in words_ok("…", interleaved)[0].reason


def test_A2_location_ok_needs_the_quote_on_the_exact_cited_page() -> None:
    pages = {"1": "Cover page, nothing else.", "2": PAGE}
    assert location_ok("The borrower must sign the loan form", "2", pages) == []


def test_A2_planted_fault_a_quote_on_the_wrong_page_is_rejected_and_says_where_it_is() -> None:
    pages = {"1": "Cover page, nothing else.", "2": PAGE}
    found = location_ok("The borrower must sign the loan form", "1", pages, unit_ref="EU-9")
    assert found[0].verifier == "location_ok" and found[0].unit_ref == "EU-9"
    assert "page 2" in found[0].reason and "cited page 1" in found[0].reason


def test_A2_a_cited_page_that_is_not_in_the_source_and_a_quote_found_nowhere_are_rejected() -> None:
    pages = {"1": PAGE}
    assert "not a page of the source" in location_ok("anything long enough", "7", pages)[0].reason
    assert "not found" in location_ok("a quote that is invented", "1", pages)[0].reason


def test_A2_words_ok_refuses_a_quote_too_short_to_prove_anything() -> None:
    found = words_ok("the", "the quick brown fox jumps over the lazy dog")
    assert "proves nothing" in found[0].reason


def test_A2_known_limit_words_ok_cannot_tell_a_reordered_quote_from_the_real_one() -> None:
    """Shown, not hidden (spec 02 section 4.3, known limits): words_ok counts words and does not
    read order, so a quote with the same words in another order passes it. That is why quote_ok is
    the check and words_ok only stands in for the two-column cells where extraction interleaves."""
    page = "The borrower must sign the loan form before collecting any equipment"
    scrambled = "equipment any collecting before form loan the sign must borrower The"
    assert words_ok(scrambled, page) == []
    assert quote_ok(scrambled, page) != []

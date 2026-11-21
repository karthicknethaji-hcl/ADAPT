"""Step, coverage, terms and schema verifiers. Story: A2 (AIS-07 to AIS-10). Synthetic data."""

import json

from ai.verifiers import (
    DEFAULT_FORBIDDEN_TERMS,
    OrderEdge,
    coverage_pages_accounted,
    forbidden_terms_absent,
    label_is_substring_of_cited_unit,
    order_source_present,
    parse_reply,
    schema_valid,
)

QUOTE = "The storekeeper does not release equipment unless the form is signed twice"
NEUTRAL = "The storekeeper hands over the equipment at the counter"


def test_A2_a_label_that_is_exact_words_from_the_quote_passes() -> None:
    assert label_is_substring_of_cited_unit("hands over the equipment", [NEUTRAL]) == []
    assert label_is_substring_of_cited_unit(NEUTRAL, [NEUTRAL]) == []


def test_A2_a_label_that_leaves_out_a_condition_at_the_end_is_flagged_for_review() -> None:
    found = label_is_substring_of_cited_unit("The storekeeper does not release equipment", [QUOTE])
    assert [f.action for f in found] == ["review"]
    assert "the text after the label drops a condition" in found[0].reason


def test_A2_a_label_that_leaves_out_a_negation_at_the_start_is_flagged_for_review() -> None:
    """A label that reads the opposite of its quote: "open the valve" from "Never open it"."""
    found = label_is_substring_of_cited_unit(
        "open the valve before isolation", ["Never open the valve before isolation"]
    )
    assert [f.action for f in found] == ["review"]
    assert "the text before the label drops a negation" in found[0].reason


def test_A2_a_label_that_is_half_a_word_is_rejected_not_found_inside_a_longer_word() -> None:
    found = label_is_substring_of_cited_unit("pen the val", ["Open the valve before isolation"])
    assert [f.action for f in found] == ["reject"]
    assert "not exact words" in found[0].reason


def test_A2_a_label_too_short_to_prove_anything_is_rejected() -> None:
    found = label_is_substring_of_cited_unit("a", [NEUTRAL])
    assert [f.action for f in found] == ["reject"] and "proves nothing" in found[0].reason


def test_A2_planted_fault_a_reworded_label_is_rejected() -> None:
    found = label_is_substring_of_cited_unit(
        "The storekeeper hands out equipment", [QUOTE], unit_ref="t-1"
    )
    assert [(f.verifier, f.action, f.unit_ref) for f in found] == [
        ("label_is_substring_of_cited_unit", "reject", "t-1")
    ]


def test_A2_spelling_and_case_are_kept_so_a_tidied_label_is_rejected() -> None:
    assert label_is_substring_of_cited_unit("the storekeeper does not release", [QUOTE]) != []


def test_A2_line_breaks_and_repeated_spaces_in_the_quote_are_ignored() -> None:
    assert (
        label_is_substring_of_cited_unit(
            "does not release equipment", ["does not\n release   equipment"]
        )
        == []
    )


def test_A2_the_label_may_use_any_of_the_cited_units() -> None:
    form = "The form is signed twice at the counter"
    assert label_is_substring_of_cited_unit("signed twice", ["something else entirely", form]) == []
    assert label_is_substring_of_cited_unit("signed twice", []) != []


def test_A2_an_empty_label_is_rejected() -> None:
    assert "no words" in label_is_substring_of_cited_unit(" … ", [QUOTE])[0].reason


def test_A2_a_cut_that_drops_a_negation_a_condition_or_a_number_is_flagged_not_rejected() -> None:
    found = label_is_substring_of_cited_unit("The storekeeper … release equipment", [QUOTE])
    assert {f.action for f in found} == {"review"}
    assert "negation" in found[0].reason
    cond = label_is_substring_of_cited_unit(
        "does not release equipment … the form is signed twice", [QUOTE]
    )
    assert any("condition" in f.reason for f in cond)
    number = label_is_substring_of_cited_unit(
        "Sign … on page 3", ["Sign the form 12 times on page 3"]
    )
    assert any("number" in f.reason for f in number)


def test_A2_a_harmless_cut_passes() -> None:
    assert (
        label_is_substring_of_cited_unit(
            "The storekeeper … equipment", ["The storekeeper hands over the equipment"]
        )
        == []
    )


def test_A2_parts_of_a_cut_label_must_come_in_the_order_of_the_quote() -> None:
    assert label_is_substring_of_cited_unit("signed twice … The storekeeper", [QUOTE]) != []


def test_A2_an_order_that_cites_a_unit_stating_a_sequence_passes() -> None:
    texts = {"EU-1": "After the form is signed, the storekeeper releases the item."}
    assert order_source_present([OrderEdge("t-2", "t-1", "EU-1")], texts, ["t-1", "t-2"]) == []


def test_A2_planted_fault_an_order_citing_an_unrelated_unit_is_flagged_for_review() -> None:
    texts = {"EU-9": "The storeroom is on the ground floor of the main building."}
    found = order_source_present([OrderEdge("t-2", "t-1", "EU-9")], texts, ["t-1", "t-2"])
    assert [f.action for f in found] == ["review"]
    texts = {"EU-9": "The store is cold and dry."}
    found = order_source_present([OrderEdge("t-2", "t-1", "EU-9")], texts, ["t-1", "t-2"])
    assert [f.action for f in found] == ["review"]


def test_A2_numbering_and_arrows_count_as_a_stated_order() -> None:
    texts = {"EU-1": "1. Sign the form", "EU-2": "Sign → Release", "EU-3": "Sign -> Release"}
    edges = [OrderEdge("t-2", "t-1", unit) for unit in texts]
    assert order_source_present(edges, texts, ["t-1", "t-2"]) == []


def test_A2_an_order_that_cites_a_missing_unit_or_step_is_rejected() -> None:
    texts = {"EU-1": "Then release"}
    found = order_source_present(
        [OrderEdge("t-2", "t-1", "EU-404"), OrderEdge("t-3", "t-99", "EU-1")],
        texts,
        ["t-1", "t-2", "t-3"],
    )
    assert [f.action for f in found] == ["reject", "reject"]
    assert "t-99" in found[1].reason


def test_A2_every_page_must_give_a_unit_or_be_listed_with_a_reason() -> None:
    inventory = {"1A": ["1", "2", "3"], "CW": ["1"]}
    units = {("1A", "1"), ("CW", "1")}
    found = coverage_pages_accounted(
        inventory, units, {("1A", "2"): "title slide, no process content"}
    )
    assert [(f.unit_ref, f.verifier) for f in found] == [("1A/3", "coverage_pages_accounted")]
    blank = coverage_pages_accounted(
        inventory, units, {("1A", "2"): " ", ("1A", "3"): "image only"}
    )
    assert [f.unit_ref for f in blank] == ["1A/2"]


def test_A2_excluded_terms_are_caught_as_whole_words_in_any_case() -> None:
    texts = {
        "n1": "Reach a higher MATURITY level",
        "n2": "Plan the work",
        "n3": "The roi of a plan",
        "n4": "Prioritise",
    }
    found = forbidden_terms_absent(texts)
    assert sorted(f.unit_ref or "" for f in found) == ["n1", "n3"]
    assert {"maturity", "ROI"} <= set(DEFAULT_FORBIDDEN_TERMS)


def test_A2_a_multi_word_term_matches_across_any_spacing_and_the_terms_can_be_replaced() -> None:
    assert len(forbidden_terms_absent({"n": "Name the Big   Rock first"})) == 1
    assert forbidden_terms_absent({"n": "ROI"}, terms=["payback"]) == []
    assert len(forbidden_terms_absent({"n": "a quick payback"}, terms=["payback"])) == 1


SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["steps"],
    "properties": {
        "steps": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["label", "basis"],
                "properties": {
                    "label": {"type": "string", "minLength": 1},
                    "basis": {"type": "string", "enum": ["Stated", "Inferred"]},
                },
            },
        }
    },
}


def test_A2_a_reply_that_fits_the_schema_has_no_findings() -> None:
    assert schema_valid({"steps": [{"label": "Sign", "basis": "Stated"}]}, SCHEMA) == []


def test_A2_planted_faults_each_schema_break_is_caught_at_its_position_without_the_value() -> None:
    cases = {
        "$.steps[0].basis": {"steps": [{"label": "x", "basis": "Guessed-value"}]},
        "$.steps[0]": {"steps": [{"label": "x"}]},
        "$": {"steps": [], "extra": "SECRET-TEXT"},
        "$.steps[0].label": {"steps": [{"label": "", "basis": "Stated"}]},
    }
    for path, reply in cases.items():
        found = schema_valid(reply, SCHEMA)
        assert [f.unit_ref for f in found] == [path], path
        assert all("SECRET" not in f.reason and "Guessed" not in f.reason for f in found)


def test_A2_a_reply_that_is_not_json_is_a_failed_set_and_is_never_repaired() -> None:
    fenced = "```json\n" + json.dumps({"steps": []}) + "\n```"
    for text in ("not json at all", fenced, '{"steps": [}', 'Here you go: {"steps": []}'):
        value, finding = parse_reply(text)
        assert value is None and finding is not None and finding.verifier == "schema_valid"
    assert parse_reply('{"steps": []}') == ({"steps": []}, None)


def test_A2_many_schema_problems_are_capped_and_counted() -> None:
    reply = {"steps": [{"label": "", "basis": "x"} for _ in range(30)]}
    found = schema_valid(reply, SCHEMA)
    assert len(found) == 21 and "more schema problems" in found[-1].reason


def test_A2_an_order_whose_own_step_does_not_exist_or_that_follows_itself_is_rejected() -> None:
    texts = {"EU-1": "Then release"}
    edges = [OrderEdge("t-9", "t-1", "EU-1"), OrderEdge("t-1", "t-1", "EU-1")]
    found = order_source_present(edges, texts, ["t-1", "t-2"])
    assert [f.action for f in found] == ["reject", "reject"]
    assert "does not exist" in found[0].reason and "cannot follow itself" in found[1].reason


def test_A2_excluded_terms_are_caught_in_the_plural_and_with_a_hyphen() -> None:
    texts = {"a": "Four archetypes", "b": "Name the big-rock first", "c": "Two investment buckets"}
    assert sorted(f.unit_ref or "" for f in forbidden_terms_absent(texts)) == ["a", "b", "c"]

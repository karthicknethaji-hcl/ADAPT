"""The verifier registry and the independence of the library. Story: A2 (AIS-09); spec 02 4.3."""

import ast
import json
from pathlib import Path

import pytest

from ai import verifier_registry
from ai.verifier_registry import BUILT, named_by_prompts, not_built
from tests.backend.test_structure import BACKEND, NETWORK_MODULES, _imported_modules

PROMPTS = Path(__file__).resolve().parents[2] / "prompts"

# The verifiers spec 02 section 4.3 defines, plus the schema check of AIS-07. A change to the
# spec's list is a decision, so this list is written out here and not derived.
SPEC_4_3 = {
    "quote_ok",
    "words_ok",
    "location_ok",
    "id_resolves",
    "count_equals",
    "one_parent",
    "structure_four_levels",
    "label_is_substring_of_cited_unit",
    "order_source_present",
    "coverage_pages_accounted",
    "units_are_as_is_sources_only",
    "not_supplied_is_not_a_source",
    "name_appears_in_cited_unit",
    "forbidden_terms_absent",
    "schema_valid",
}


# The map checks the Frame prompts (p04, p12.refine_map) name one by one, built in M4 in
# ai/verifiers/mapchecks.py. The spec does not define them; the prompts do.
FRAME_MAP_CHECKS = {
    "single_root",
    "parent_exists_one_level_up",
    "unique_ids",
    "no_duplicate_names_under_one_parent",
    "why_present",
    "framework_null_or_named_with_why",
    "parents_exist_one_level_up",
    "levels_preserved",
    "targets_within_scope",
    "removes_node_count_matches",
    "evidence_quotes_verified_if_present",
}


# The Discover checks (M5 slice 2, ai/verifiers/discover_*.py): the ones the Discover prompts name,
# and the ones the M5 plan adds (section 6). Written out here, not derived.
DISCOVER_CHECKS = {
    "mode_matches_page",
    "temp_ids_unique",
    "unit_id_page_matches_location",
    "status_forced_to_vision_spot_check_pending_by_code",
    "scope_scan_if_profile_sets_terms",
    "variant_appears_in_page_heading",
    "subject_appears_in_page_text",
    "lane_name_is_substring_of_a_cited_unit",
    "lane_aliases_are_in_cited_units",
    "variant_names_are_unit_variants",
    "stage_source_wording_is_substring_of_a_cited_unit",
    "stated_matches_source_wording",
    "lane_in_list",
    "stage_in_list",
    "floated_has_no_order",
    "cut_keeps_negation",
    "control_unit_cites_control_word",
    "low_if_only_unchecked_vision",
    "order_has_no_cycle",
    "steps_account_for_units",
    "units_accounted",
    "l4_requires_l3",
    "two_distinct_units",
    "precedence_matches_table",
    "precedence_inputs_present",
    "label_unchanged",
    "evidence_unit_exists_if_present",
    "op_fields_consistent",
    "flow_runs_left_to_right",
    "refine_add_step_is_cited",
}

ROLES_CHECKS = {
    "role_named_in_unit",
    "signature_unit_is_field",
    "no_silent_merge",
    "role_in_list",
    "a_trigger_allowed",
    "c_and_i_are_inferred",
    "inferred_has_verb",
    "verb_is_substring_of_cited_unit",
    "every_step_has_a_row",
    "statement_is_substring_of_cited_unit",
    "statement_is_complete_rule",
    "must_have_has_criteria",
    "trigger_words_in_unit",
    "condition_in_unit",
    "actor_in_list",
    "type_in_profile_list",
    "verify_externally_follows_unit",
    "unit_ids_exist",
    "duplicate_check",
}


# The Design checks (M7, ai/verifiers/design_fitgap.py and design_requirements.py): the ones the
# Design prompts name. `trigger_words_in_unit` and `no_silent_merge` are in the sets above.
DESIGN_CHECKS = {
    "every_requirement_has_an_item",
    "one_item_per_requirement",
    "units_are_target_only",
    "unsupported_has_explicit_quote",
    "unsupported_trigger_is_negative",
    "not_evidenced_cites_nothing",
    "not_evidenced_has_question",
    "gap_type_matches_disposition",
    "search_partial_follows_coverage",
    "rules_accounted",
    "statement_words_trace_to_rules",
    "scope_scan",
    "driven_by_keys_exist",
    "unsure_products_are_category_only",
    "vendor_and_product_together",
    "product_order_is_alphabetical",
    "units_are_target_only_for_dispositions",
}


def test_A2_every_verifier_the_spec_defines_is_built_and_nothing_else_is_claimed() -> None:
    """Spec 4.3, the Frame map checks and the Discover checks; a name added to BUILT must be
    added here too."""
    assert BUILT == SPEC_4_3 | FRAME_MAP_CHECKS | DISCOVER_CHECKS | ROLES_CHECKS | DESIGN_CHECKS


def test_A2_the_not_built_list_is_what_the_prompts_name_minus_what_exists(tmp_path: Path) -> None:
    for prompt_id, names in {
        "p03.a": ["schema_valid", "quote_ok", "a_check_nobody_has_written"],
        "p03.b": ["quote_ok", "a_check_nobody_has_written", "another_unwritten_check"],
    }.items():
        folder = tmp_path / prompt_id / "v1"
        folder.mkdir(parents=True)
        (folder / "meta.json").write_text(
            json.dumps({"id": prompt_id, "verifiers": names}), encoding="utf-8"
        )
    assert named_by_prompts(tmp_path)["quote_ok"] == ["p03.a", "p03.b"]
    assert not_built(tmp_path) == {
        "a_check_nobody_has_written": ["p03.a", "p03.b"],
        "another_unwritten_check": ["p03.b"],
    }


def test_A2_the_real_prompts_name_verifiers_that_are_not_built_and_the_list_is_readable() -> None:
    gaps = not_built(PROMPTS)
    assert gaps, "the prompt drafts name verifiers beyond spec 4.3; the gap must be listed"
    assert not set(gaps) & BUILT
    assert all(ids for ids in gaps.values())
    assert list(gaps) == sorted(gaps)


def test_A2_a_malformed_meta_is_left_out_of_the_report_not_fatal(tmp_path: Path) -> None:
    """Three kinds of broken meta.json (not JSON, not an object, a verifiers field that is not a
    list) are left out; a good one beside them is still listed."""
    bad = {
        "p01.x": "[1, 2]",
        "p01.y": json.dumps({"id": "p01.y", "verifiers": "quote_ok"}),
        "p01.z": "{ this is not json",
    }
    for prompt_id, text in bad.items():
        folder = tmp_path / prompt_id / "v1"
        folder.mkdir(parents=True)
        (folder / "meta.json").write_text(text, encoding="utf-8")
    good = tmp_path / "p01.ok" / "v1"
    good.mkdir(parents=True)
    (good / "meta.json").write_text(
        json.dumps({"id": "p01.ok", "verifiers": ["quote_ok"]}), encoding="utf-8"
    )
    assert named_by_prompts(tmp_path) == {"quote_ok": ["p01.ok"]}


def test_A2_the_report_prints_the_gap_and_its_count(capsys: pytest.CaptureFixture[str]) -> None:
    assert verifier_registry.main() == 0
    printed = capsys.readouterr().out
    gaps = not_built(PROMPTS)
    assert f"{len(gaps)} verifier(s) named by the prompts are not built." in printed
    assert all(f"{name}: " in printed for name in gaps)


# --- AIS-09: the verifiers share no code with the model call -------------------------------------


def _verifier_files() -> list[Path]:
    return sorted((BACKEND / "ai" / "verifiers").glob("*.py"))


def test_A2_the_verifier_library_imports_nothing_from_the_model_call_or_the_network() -> None:
    for path in _verifier_files():
        for module in _imported_modules(path):
            top = module.split(".")[0]
            assert top != "anthropic", path.name
            assert module not in {"ai.gateway", "ai.prompt_loader", "ai.call_log"}, path.name
            assert not module.startswith(("ai.runs", "app", "repository", "loaders")), path.name
            assert not any(
                module == net or module.startswith(net + ".") for net in NETWORK_MODULES
            ), f"{path.name} imports {module}"


def test_A2_the_verifier_library_reads_no_file_and_writes_none() -> None:
    forbidden_calls = {"open", "read_text", "read_bytes", "write_text", "write_bytes", "mkdir"}
    for path in _verifier_files():
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call):
                func = node.func
                name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")
                assert name not in forbidden_calls, f"{path.name} calls {name}"

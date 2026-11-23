"""Which verifiers exist, and which the prompts name that are not built yet (spec 02 section 4.3).

Each prompt's meta.json lists the verifiers it needs by name. Spec 02 section 4.3 defines 14 of
them (plus the schema check, AIS-07). The rest are named by the prompts and defined nowhere; each is
built in the milestone that first runs its prompt, with its planted faults (M3 plan, question 3).
This module reads the prompt folders so the gap is a list a person can read, not a guess.
"""

import json
from pathlib import Path
from typing import Final

from pydantic import JsonValue

BUILT: Final = frozenset(
    {
        "schema_valid",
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
        # Named by the Frame prompts, not defined in spec 4.3 (M4; ai/verifiers/mapchecks.py).
        "evidence_quotes_verified_if_present",
        "framework_null_or_named_with_why",
        "levels_preserved",
        "no_duplicate_names_under_one_parent",
        "parent_exists_one_level_up",
        "parents_exist_one_level_up",
        "removes_node_count_matches",
        "single_root",
        "targets_within_scope",
        "unique_ids",
        "why_present",
        # Named by the Discover prompts, or added by the M5 plan (ai/verifiers/discover_*.py).
        # Units (p02, p03.extract_evidence_units):
        "mode_matches_page",
        "temp_ids_unique",
        "unit_id_page_matches_location",
        "status_forced_to_vision_spot_check_pending_by_code",
        "scope_scan_if_profile_sets_terms",
        "variant_appears_in_page_heading",
        "subject_appears_in_page_text",
        # Stages and lanes (p03.propose_stages_and_lanes):
        "lane_name_is_substring_of_a_cited_unit",
        "lane_aliases_are_in_cited_units",
        "variant_names_are_unit_variants",
        "stage_source_wording_is_substring_of_a_cited_unit",
        "stated_matches_source_wording",
        # Steps (p03.extract_steps, p12.refine_process):
        "lane_in_list",
        "stage_in_list",
        "floated_has_no_order",
        "cut_keeps_negation",
        "control_unit_cites_control_word",
        "low_if_only_unchecked_vision",
        "order_has_no_cycle",
        "steps_account_for_units",
        # Linking (p06):
        "units_accounted",
        "l4_requires_l3",
        # Open items (p07):
        "two_distinct_units",
        "precedence_matches_table",
        "precedence_inputs_present",
        # Process refinement (p12.refine_process):
        "label_unchanged",
        "evidence_unit_exists_if_present",
        "op_fields_consistent",
        "flow_runs_left_to_right",
        "refine_add_step_is_cited",
        # Roles, rules and RACI (p08.*; ai/verifiers/discover_roles.py).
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
        # Refine of roles and questions (p12.refine_roles, p12.refine_questions).
        "unit_ids_exist",
        "duplicate_check",
        # Design and validate (M7; ai/verifiers/design_*.py): the fit-gap (p10.classify_fit_gap,
        # p12.refine_fitgap), the requirement text (p10.draft_requirements) and the target
        # suggestions (p09.suggest_targets). `trigger_words_in_unit` and `no_silent_merge` also
        # exist above under the same name, with the Design claim shapes in the Design module.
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
)


def named_by_prompts(prompt_dir: Path) -> dict[str, list[str]]:
    """Every verifier a prompt's meta.json names, with the prompts that name it (sorted). A
    meta.json that is not valid JSON, or not an object, is left out of this list: it is a report,
    and the prompt loader's `check_all` is what names a broken prompt."""
    named: dict[str, list[str]] = {}
    for meta_path in sorted(prompt_dir.glob("p*/v*/meta.json")):
        try:
            meta: JsonValue = json.loads(meta_path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if not isinstance(meta, dict):
            continue
        prompt_id = str(meta.get("id", meta_path.parent.parent.name))
        verifiers = meta.get("verifiers", [])
        if not isinstance(verifiers, list):
            continue
        for name in verifiers:
            if isinstance(name, str) and prompt_id not in named.setdefault(name, []):
                named[name].append(prompt_id)
    return dict(sorted(named.items()))


def not_built(prompt_dir: Path) -> dict[str, list[str]]:
    """The verifiers the prompts name that this build does not have, with the prompts that need
    each. A prompt that runs before its verifiers exist is a gap, not a pass."""
    return {name: ids for name, ids in named_by_prompts(prompt_dir).items() if name not in BUILT}


def main() -> int:
    """Print the verifiers the prompts name that are not built, with the prompts that need each.
    Run from backend/ with the project's Python: `python -m ai.verifier_registry`."""
    gaps = not_built(Path(__file__).resolve().parents[2] / "prompts")
    for name, prompt_ids in gaps.items():
        print(f"{name}: {', '.join(prompt_ids)}")
    print(f"{len(gaps)} verifier(s) named by the prompts are not built.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

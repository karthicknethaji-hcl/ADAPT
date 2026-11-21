"""The verifier library (spec 02 section 4.3, AIS-08 to AIS-10).

Pure functions that check what a model proposed. They import nothing from the model call, read no
file and make no network call, so a verifier cannot depend on a prompt (AIS-09). A test enforces it.
"""

from ai.verifiers.coverage import coverage_pages_accounted
from ai.verifiers.findings import Finding, rejections, reviews
from ai.verifiers.refs import (
    count_equals,
    id_resolves,
    name_appears_in_cited_unit,
    not_supplied_is_not_a_source,
    units_are_as_is_sources_only,
)
from ai.verifiers.schema import parse_reply, schema_valid
from ai.verifiers.steps import (
    OrderEdge,
    label_is_substring_of_cited_unit,
    order_source_present,
)
from ai.verifiers.structure import MapNode, Placement, one_parent, structure_four_levels
from ai.verifiers.terms import DEFAULT_FORBIDDEN_TERMS, forbidden_terms_absent
from ai.verifiers.text import location_ok, norm, quote_ok, words_ok

__all__ = [
    "DEFAULT_FORBIDDEN_TERMS",
    "Finding",
    "MapNode",
    "OrderEdge",
    "Placement",
    "count_equals",
    "coverage_pages_accounted",
    "forbidden_terms_absent",
    "id_resolves",
    "label_is_substring_of_cited_unit",
    "location_ok",
    "name_appears_in_cited_unit",
    "norm",
    "not_supplied_is_not_a_source",
    "one_parent",
    "order_source_present",
    "parse_reply",
    "quote_ok",
    "rejections",
    "reviews",
    "schema_valid",
    "structure_four_levels",
    "units_are_as_is_sources_only",
    "words_ok",
]

"""Planted faults, run through the verifiers (M5a, plan R5 and V4). A CODE check: no model call.

Each prompt's `tests/planted_faults.json` lists mutations of a valid output and the verifier that
must fail. For each one this module builds a small valid input out of the synthetic fixtures, checks
that the unmutated input passes (the control), applies the mutation, runs the verifiers, and reports
which verifiers flagged it. A fault is caught only when the verifier the file names flagged it, with
the action the file names (reject, or review where the file says "flag for review").

Two things are reported beside the result, because a reader needs them:
- the verifiers that flagged the fault when the named one did not;
- whether the stage code of the product refers to the named verifier at all (a TEXT SEARCH of the
  stage module: it shows a verifier that exists and is never called, it does not prove one that is
  named in the module is called on the right input).

[P] decisions here:
- The harness input is built here, from `prompts/_shared/tests/synthetic_sources.json`; it is not
  the output of the live run. A fault is therefore tested the same way every time.
- A name in `expect_fail` that is not a verifier ("schema_or_reason_required") is read as the set
  of verifiers that could be meant: schema_valid, one_parent, units_accounted. Said in the report.
- A fault the file lists and this module has no harness for is reported "not evaluable".
"""

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

from ai.verifiers import (
    Finding,
    coverage_pages_accounted,
    id_resolves,
    label_is_substring_of_cited_unit,
    location_ok,
    name_appears_in_cited_unit,
    not_supplied_is_not_a_source,
    one_parent,
    order_source_present,
    quote_ok,
    schema_valid,
    units_are_as_is_sources_only,
)
from ai.verifiers.discover_items import (
    DifferenceClaim,
    precedence_matches_table,
    two_distinct_units,
)
from ai.verifiers.discover_linking import l4_requires_l3, units_accounted
from ai.verifiers.discover_steps import (
    StepDraft,
    cut_keeps_negation,
    floated_has_no_order,
    lane_in_list,
)
from ai.verifiers.discover_units import UnitMode, mode_matches_page
from ai.verifiers.steps import OrderEdge
from ai.verifiers.structure import Placement

#: Names in a fault file that stand for a set of verifiers.
ALIASES: Final[dict[str, tuple[str, ...]]] = {
    "schema_or_reason_required": ("schema_valid", "one_parent", "units_accounted"),
}
#: The stage module that should call each verifier, for the text search.
STAGE_MODULE: Final[dict[str, str]] = {
    "p03.extract_evidence_units": "stage_units.py",
    "p03.propose_stages_and_lanes": "stage_stages.py",
    "p03.extract_steps": "stage_steps.py",
    "p06.map_units_to_capabilities": "stage_link.py",
    "p07.derive_open_items": "stage_items.py",
}


@dataclass(frozen=True)
class Trial:
    """What a harness measured: the findings on the unmutated input and on the mutated one."""

    control: tuple[Finding, ...]
    mutated: tuple[Finding, ...]


@dataclass(frozen=True)
class FaultResult:
    fault_id: str
    mutation: str
    expected: str
    #: The verifiers that count as "the named one", and the action the file asks for.
    accepted: tuple[str, ...]
    action: str
    status: str  # "caught", "not caught", "control failed" or "not evaluable"
    caught_by: tuple[str, ...]
    control_clean: bool
    called_by_stage: bool | None
    note: str


def synthetic_pages(root: Path) -> dict[str, dict[str, str]]:
    """The fixture pages by source, then by location in the form the pipeline uses ("p. 1")."""
    data = json.loads(
        (root / "prompts" / "_shared" / "tests" / "synthetic_sources.json").read_text("utf-8")
    )
    pages: dict[str, dict[str, str]] = {}
    for item in data["pages"]:
        number = str(item["location"]).removeprefix("p")
        pages.setdefault(item["source_id"], {})[f"p. {number}"] = str(item["text"])
    return pages


def _both(control: list[Finding], mutated: list[Finding]) -> Trial:
    return Trial(tuple(control), tuple(mutated))


# --- p03.extract_evidence_units ------------------------------------------------------------------


def _units_faults(pages: Mapping[str, Mapping[str, str]]) -> dict[str, Callable[[], Trial]]:
    s1 = dict(pages["S1"])
    good = "The department head approves the request."

    def f01() -> Trial:
        return _both(
            quote_ok(good, s1["p. 1"]), quote_ok(good.replace("approves", "rejects"), s1["p. 1"])
        )

    def f02() -> Trial:
        return _both(location_ok(good, "p. 1", s1), location_ok(good, "p. 3", s1))

    def f03() -> Trial:
        whole = "The store keeper must not approve a request that the store keeper has submitted."
        kept = "The store keeper must not approve a request"
        cut = "The store keeper must … approve a request that the store keeper has submitted."
        return _both(cut_keeps_negation(kept, [whole]), cut_keeps_negation(cut, [whole]))

    def f04() -> Trial:
        known = ["S1", "S2", "S3"]
        return _both(
            id_resolves([("EU-S1-001-01", "S1")], known, what="source"),
            id_resolves([("EU-S1-001-01", "S9")], known, what="source"),
        )

    def f05() -> Trial:
        kinds = {("S1", "p. 1"): "vision"}
        return _both(
            mode_matches_page([UnitMode("EU-S1-001-01", "S1", "p. 1", "vision")], kinds),
            mode_matches_page([UnitMode("EU-S1-001-01", "S1", "p. 1", "text")], kinds),
        )

    def f06() -> Trial:
        inventory = {"S1": ["p. 1", "p. 2", "p. 3", "p. 4"]}
        every = {("S1", "p. 1"), ("S1", "p. 2"), ("S1", "p. 3")}
        listed = {("S1", "p. 4"): "A title with no statements"}
        return _both(
            coverage_pages_accounted(inventory, every, listed),
            coverage_pages_accounted(inventory, {("S1", "p. 1"), ("S1", "p. 2")}, listed),
        )

    return {"f01": f01, "f02": f02, "f03": f03, "f04": f04, "f05": f05, "f06": f06}


# --- p03.extract_steps ---------------------------------------------------------------------------


def _valid_steps_reply() -> dict[str, Any]:
    step: dict[str, Any] = {
        "temp_id": "t-1",
        "label": "approves the request",
        "unit_ids": ["EU-S1-001-02"],
        "lane": "department head",
        "stage": "Approval",
        "variant": None,
        "basis": "Stated",
        "confidence": "High",
        "order_from": [],
        "position": "placed",
        "dispute_note": None,
        "is_control": False,
        "control_unit_id": None,
        "question_hint": None,
    }
    return {"steps": [step], "notes": [], "flags": []}


def _steps_faults(
    pages: Mapping[str, Mapping[str, str]], schema: Mapping[str, object]
) -> dict[str, Callable[[], Trial]]:
    quote = "2. Approval. The department head approves the request."
    good_quote = "The department head approves the request."
    sources = {"EU-S1-001-02": "S1", "EU-S3-001-01": "S3"}
    roles = {"S1": "As-Is", "S3": "Target"}
    texts = {"EU-S1-001-02": quote, "EU-S1-001-01": "1. Request. The borrower submits a request."}

    def f01() -> Trial:
        return _both(
            label_is_substring_of_cited_unit("approves the request", [good_quote]),
            label_is_substring_of_cited_unit("signs off the order", [good_quote]),
        )

    def f02() -> Trial:
        steps = ["t-1", "t-2"]
        good = [OrderEdge("t-2", "t-1", "EU-S1-001-02")]
        bad = [OrderEdge("t-2", "t-1", "EU-S1-004-01")]
        texts_bad = {**texts, "EU-S1-004-01": pages["S1"]["p. 4"]}
        return _both(
            order_source_present(good, texts, steps), order_source_present(bad, texts_bad, steps)
        )

    def f03() -> Trial:
        broken = _valid_steps_reply()
        broken["steps"][0]["unit_ids"] = []
        return _both(schema_valid(_valid_steps_reply(), schema), schema_valid(broken, schema))

    def f04() -> Trial:
        return _both(
            units_are_as_is_sources_only([("t-1", "EU-S1-001-02")], sources, roles),
            units_are_as_is_sources_only([("t-1", "EU-S3-001-01")], sources, roles),
        )

    def f05() -> Trial:
        lanes = ["borrower", "store keeper"]
        return _both(
            lane_in_list([("ST-01", "borrower")], lanes),
            lane_in_list([("ST-01", "warehouse manager")], lanes),
        )

    def f06() -> Trial:
        known = {"t-1", "t-2"}
        return _both(
            id_resolves([("t-2", "t-1")], known, what="step"),
            id_resolves([("t-2", "t-9")], known, what="step"),
        )

    def f07() -> Trial:
        placed = StepDraft("t-2", "approves", ("u",), "placed", ("t-1",))
        floated = StepDraft("t-2", "approves", ("u",), "floated", ("t-1",))
        return _both(floated_has_no_order([placed]), floated_has_no_order([floated]))

    return {"f01": f01, "f02": f02, "f03": f03, "f04": f04, "f05": f05, "f06": f06, "f07": f07}


# --- p06.map_units_to_capabilities ---------------------------------------------------------------

LEVELS: Final = {"1": 1, "1.1": 2, "1.1.1": 3, "1.1.1.1": 4, "1.1.2": 3, "1.1.2.1": 4}
PARENTS: Final = {"1.1.1.1": "1.1.1", "1.1.2.1": "1.1.2"}


def _link_findings(placements: list[Placement]) -> list[Finding]:
    """Every p06 verifier the product runs over a reply, for units u1 and u2 supplied."""
    found: list[Finding] = []
    found += one_parent(placements, LEVELS, PARENTS)
    found += l4_requires_l3(placements)
    found += units_accounted(["u1", "u2"], placements)
    refs = [(p.unit_id, c) for p in placements for c in (p.l3_id, *p.l4_ids) if c is not None]
    found += id_resolves(refs, set(LEVELS), what="capability")
    return found


def _link_faults() -> dict[str, Callable[[], Trial]]:
    good = [Placement("u1", "1.1.1", ("1.1.1.1",)), Placement("u2", "1.1.2")]

    def f01() -> Trial:
        twice = [Placement("u1", "1.1.1"), Placement("u1", "1.1.2"), Placement("u2", "1.1.2")]
        return _both(_link_findings(good), _link_findings(twice))

    def f02() -> Trial:
        wrong_child = [Placement("u1", "1.1.1", ("1.1.2.1",)), Placement("u2", "1.1.2")]
        return _both(_link_findings(good), _link_findings(wrong_child))

    def f03() -> Trial:
        outside = [Placement("u1", "9.9.9"), Placement("u2", "1.1.2")]
        return _both(_link_findings(good), _link_findings(outside))

    def f04() -> Trial:
        return _both(_link_findings(good), _link_findings(good[:1]))

    def f05() -> Trial:
        silent = [Placement("u1", None, (), None), Placement("u2", "1.1.2")]
        return _both(_link_findings(good), _link_findings(silent))

    return {"f01": f01, "f02": f02, "f03": f03, "f04": f04, "f05": f05}


# --- p07.derive_open_items -----------------------------------------------------------------------


def _items_faults() -> dict[str, Callable[[], Trial]]:
    texts = {
        "EU-S1-002-01": "3. Issue. The store keeper checks the item, records its condition on "
        "form LF-1",
        "EU-S1-003-01": "4. Return. The borrower returns the item within 7 days of the end date.",
        "EU-S2-001-02": "Return the item within 5 days of the end date.",
    }
    source_of = {"EU-S1-003-01": "S1", "EU-S2-001-02": "S2"}

    def f01() -> Trial:
        return _both(
            id_resolves([("DF-1", "EU-S1-003-01")], set(texts), what="unit"),
            id_resolves([("DF-1", "EU-S9-009-09")], set(texts), what="unit"),
        )

    def f02() -> Trial:
        good = DifferenceClaim("DF-1", "EU-S1-003-01", "EU-S2-001-02", "none")
        same = DifferenceClaim("DF-1", "EU-S1-003-01", "EU-S1-003-01", "none")
        return _both(two_distinct_units([good]), two_distinct_units([same]))

    def f03() -> Trial:
        supplied = ["Equipment Loan Procedure", "Equipment Loan Quick Guide"]
        return _both(
            not_supplied_is_not_a_source("Form LF-1", supplied, unit_ref="NS-1"),
            not_supplied_is_not_a_source("Equipment Loan Procedure", supplied, unit_ref="NS-1"),
        )

    def f04() -> Trial:
        cited = [texts["EU-S1-002-01"]]
        return _both(
            name_appears_in_cited_unit("LF-1", cited, unit_ref="NS-1"),
            name_appears_in_cited_unit("Form XY-9", cited, unit_ref="NS-1"),
        )

    def f05() -> Trial:
        none = DifferenceClaim("DF-1", "EU-S1-003-01", "EU-S2-001-02", "none")
        said_a = DifferenceClaim("DF-1", "EU-S1-003-01", "EU-S2-001-02", "a")
        return _both(
            precedence_matches_table([none], source_of, {}),
            precedence_matches_table([said_a], source_of, {}),
        )

    return {"f01": f01, "f02": f02, "f03": f03, "f04": f04, "f05": f05}


# --- running them --------------------------------------------------------------------------------


def harnesses(
    root: Path, prompt_id: str, schema: Mapping[str, object]
) -> dict[str, Callable[[], Trial]]:
    """The fault harnesses of one prompt, by fault id. Empty for a prompt that has none."""
    if prompt_id == "p03.extract_evidence_units":
        return _units_faults(synthetic_pages(root))
    if prompt_id == "p03.extract_steps":
        return _steps_faults(synthetic_pages(root), schema)
    if prompt_id == "p06.map_units_to_capabilities":
        return _link_faults()
    if prompt_id == "p07.derive_open_items":
        return _items_faults()
    return {}


def named_verifier(expected: str) -> tuple[tuple[str, ...], str]:
    """The verifier names a fault file means, and the action it asks for."""
    action = "review" if "review" in expected else "reject"
    head = expected.split("(")[0].strip()
    return ALIASES.get(head, (head,)), action


def stage_refers_to(root: Path, prompt_id: str, verifier: str) -> bool | None:
    """True if the stage module of the prompt mentions the verifier by name, None if no module or
    the verifier is the schema check, which the run context applies to every reply."""
    module = STAGE_MODULE.get(prompt_id)
    if module is None or verifier == "schema_valid":
        return None
    path = root / "backend" / "discover" / module
    return verifier in path.read_text(encoding="utf-8")


def evaluate_faults(root: Path, prompt_id: str, folder: Path) -> list[FaultResult] | None:
    """Every planted fault of the prompt through its verifier. None when the prompt has no
    `tests/planted_faults.json`."""
    path = folder / "tests" / "planted_faults.json"
    if not path.is_file():
        return None
    faults = json.loads(path.read_text(encoding="utf-8"))["faults"]
    schema = json.loads((folder / "schema.json").read_text(encoding="utf-8"))
    available = harnesses(root, prompt_id, schema)
    results: list[FaultResult] = []
    for fault in faults:
        accepted, action = named_verifier(str(fault["expect_fail"]))
        run = available.get(str(fault["id"]))
        if run is None:
            results.append(
                FaultResult(
                    str(fault["id"]),
                    str(fault["mutation"]),
                    str(fault["expect_fail"]),
                    accepted,
                    action,
                    "not evaluable",
                    (),
                    False,
                    None,
                    "No harness for this fault in the evaluation script.",
                )
            )
            continue
        trial = run()
        control_clean = not any(
            f.verifier in accepted and f.action == action for f in trial.control
        )
        caught_by = tuple(sorted({f.verifier for f in trial.mutated}))
        named = any(f.verifier in accepted and f.action == action for f in trial.mutated)
        status = (
            "caught"
            if named and control_clean
            else "control failed"
            if not control_clean
            else "not caught"
        )
        called = stage_refers_to(root, prompt_id, accepted[0]) if len(accepted) == 1 else None
        notes: list[str] = []
        if status == "not caught":
            notes.append("The named verifier did not flag it.")
        if len(accepted) > 1:
            notes.append(
                f"'{fault['expect_fail']}' is not a verifier; read as one of {', '.join(accepted)}."
            )
        results.append(
            FaultResult(
                str(fault["id"]),
                str(fault["mutation"]),
                str(fault["expect_fail"]),
                accepted,
                action,
                status,
                caught_by,
                control_clean,
                called,
                " ".join(notes),
            )
        )
    return results


__all__ = [
    "FaultResult",
    "Trial",
    "evaluate_faults",
    "harnesses",
    "named_verifier",
    "synthetic_pages",
]

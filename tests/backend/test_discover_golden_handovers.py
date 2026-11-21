"""Stories: D3 and the M5 plan's R3 report: the handovers the rule computes from the reference
initiative's flows, against the recorded handovers (14, 15, 14), and the control points against the
recorded control paths.

The golden test loads the real reference file from engagements/basf-ptw/, which is BASF-confidential
and gitignored, so it runs only where that file is. When it is absent it SKIPS and says why; set
GOLDEN_REQUIRED=1 and an absent file FAILS instead (the sign-off run uses it). It writes
`data/reports/m5-r3-handovers.json`: ids, counts and step pairs only, never BASF text. It asserts
only that the report exists and that the rule's parameters are unchanged. The rule is NEVER adjusted
to fit the recorded data: the differences are reported as they are.

The other tests here use synthetic data and need no BASF file.
"""

import json
import os
import re
from collections import Counter
from pathlib import Path

import pytest
from pydantic import JsonValue

from discover.derive import HANDOVER_RULE, compute_handovers, control_points
from discover.reference_adapter import link_control_path_steps, read_reference_view
from discover.views import (
    DiscoverView,
    FlowView,
    LaneView,
    RecordedControlPath,
    RecordedHandover,
    StageView,
    StepView,
)
from loaders.reference_loader import ReferenceLoader
from loaders.reference_manifest import FILE_NAME, INITIATIVE_ID, VARIANTS
from repository.json_store import JsonFileRepository
from repository.models import Unit
from tests.backend.helpers import ticking_clock

REPO_ROOT = Path(__file__).resolve().parents[2]
DEMO_DIR = REPO_ROOT / "engagements" / "basf-ptw"
REAL_FILE = DEMO_DIR / FILE_NAME
REPORT = REPO_ROOT / "data" / "reports" / "m5-r3-handovers.json"

RULE_AS_AGREED = {
    "edge": "a flow from step A to its successor B",
    "both_ends_not_rejected": True,
    "both_ends_have_a_named_lane": True,
    "lanes_must_differ": True,
    "flow_kinds_counted": ("stated", "added", "reference"),
    "removed_flows_counted": False,
    "repeated_edge_counts_once": True,
    "order": "from-step (stage, lane, stack position), then to-step",
    "numbered": "H1 onward, restarting per variant",
    "backward_edges_counted": True,
}


def _missing(reason: str) -> None:
    if os.environ.get("GOLDEN_REQUIRED"):
        pytest.fail(f"GOLDEN_REQUIRED is set and {reason}.")
    pytest.skip(f"golden: {reason}, so the R3 handover report was not made")


# --- the report --------------------------------------------------------------------------------


def _why_not_computed(
    pair: tuple[str, str], steps: dict[str, StepView], flows: set[tuple[str, str]]
) -> str:
    """Why a recorded edge is not among the computed handovers: a reading of the stored views, not
    a change to the rule."""
    a, b = steps.get(pair[0]), steps.get(pair[1])
    if a is None or b is None:
        return "an end is not a step of the variant"
    if pair not in flows:
        return "no recorded successor links the two steps"
    if a.review == "rejected" or b.review == "rejected":
        return "an end is rejected"
    if a.lane_id is None or b.lane_id is None:
        return "an end has no named lane"
    if a.lane_id == b.lane_id:
        return "the two steps are in the same lane"
    return "other"


def build_report(view: DiscoverView, step_units: list[Unit]) -> dict[str, JsonValue]:
    """The R3 report. Counts, ids and step pairs only."""
    result = compute_handovers(view.steps, view.flows, view.stages, view.lanes)
    steps = {step.id: step for step in view.steps}
    flows_of: dict[str | None, set[tuple[str, str]]] = {}
    for flow in view.flows:
        flows_of.setdefault(flow.variant, set()).add((flow.from_id, flow.to_id))
    links = link_control_path_steps(view.recorded_control_paths, step_units)

    per_variant: dict[str, JsonValue] = {}
    for variant in VARIANTS:
        computed = [h for h in result.handovers if h.variant == variant]
        computed_pairs = {(h.from_step, h.to_step) for h in computed}
        recorded = [h for h in view.recorded_handovers if h.variant == variant]
        recorded_edges = {h.edge for h in recorded if h.edge is not None}
        matched = sorted(computed_pairs & recorded_edges)
        missing = sorted(recorded_edges - computed_pairs)
        extra = sorted(computed_pairs - recorded_edges)
        by_pair = {h.edge: h for h in recorded if h.edge is not None}
        lanes_agree = sum(
            1
            for h in computed
            if (h.from_step, h.to_step) in by_pair
            and (
                by_pair[(h.from_step, h.to_step)].from_role,
                by_pair[(h.from_step, h.to_step)].to_role,
            )
            == (h.from_lane, h.to_lane)
        )
        single = [h for h in recorded if h.edge is None and len(h.step_ids) == 1]
        covered: list[JsonValue] = [
            h.id for h in single if any(h.step_ids[0] in pair for pair in computed_pairs)
        ]
        paths = [p for p in view.recorded_control_paths if p.variant == variant]
        linked = {pid: ids for pid, ids in links.items() if pid in {p.id for p in paths}}
        per_variant[variant] = {
            "recorded_total": len(recorded),
            "recorded_as_edge_pairs": len(recorded_edges),
            "recorded_naming_one_step": len(single),
            "recorded_naming_control_paths": sum(1 for h in recorded if h.control_paths),
            "recorded_not_read_as_any_of_these": [
                h.id for h in recorded if h.edge is None and not h.step_ids and not h.control_paths
            ],
            "computed_total": len(computed),
            "matched": [list(pair) for pair in matched],
            "missing": [
                {
                    "pair": list(pair),
                    "why": _why_not_computed(pair, steps, flows_of.get(variant, set())),
                }
                for pair in missing
            ],
            "extra": [list(pair) for pair in extra],
            "matched_pairs_whose_recorded_roles_equal_the_computed_lane_ids": lanes_agree,
            "single_step_records_where_a_computed_handover_starts_or_ends_at_that_step": covered,
            "computed_pairs": [[h.id, h.from_step, h.to_step, h.backward] for h in computed],
            "control_paths": _control_summary(paths, linked, view.steps, variant),
        }
    return {
        "rule": {key: _json(value) for key, value in HANDOVER_RULE.items()},
        "rule_adjusted_to_the_recorded_data": False,
        "contains_page_text": False,
        "per_variant": per_variant,
        "unknown_lane_edges": result.unknown_lane_count,
        "backward_flows": [[b.variant, b.from_step, b.to_step] for b in result.backward_flows],
        "unresolved_flows": result.unresolved_flow_count,
        "recorded_handover_totals": dict(Counter(h.variant for h in view.recorded_handovers)),
        "recorded_record_is": (
            "mixed: some records name an edge 'A > B', some one step, some control paths"
            if any(h.edge is None for h in view.recorded_handovers)
            else "one record per edge"
        ),
    }


def _control_summary(
    paths: list[RecordedControlPath],
    linked: dict[str, tuple[str, ...]],
    steps: tuple[StepView, ...],
    variant: str,
) -> dict[str, JsonValue]:
    in_variant = [s for s in steps if s.variant == variant]
    computed = control_points(in_variant, linked)
    return {
        "recorded_paths": len(paths),
        "recorded_paths_with_listed_steps": sum(1 for p in paths if p.step_texts),
        "recorded_step_lines": sum(len(p.step_texts) for p in paths),
        "step_lines_that_contain_a_step_id": sum(
            1
            for p in paths
            for text in p.step_texts
            if any(
                re.search(rf"(?<![A-Za-z0-9-]){re.escape(s.id)}(?![A-Za-z0-9-])", text)
                for s in in_variant
            )
        ),
        "step_lines_equal_to_a_step_label_or_quote": sum(len(ids) for ids in linked.values()),
        "computed_control_points_by_exact_text": len(computed),
        "steps_with_a_control_flag_recorded": sum(
            1 for s in in_variant if s.is_control is not None
        ),
    }


def _json(value: object) -> JsonValue:
    if isinstance(value, tuple):
        return [_json(item) for item in value]
    if isinstance(value, bool | str):
        return value
    raise TypeError(type(value).__name__)


# --- on synthetic data ----------------------------------------------------------------------------


def _step(step_id: str, lane: str | None, stage: str = "S1", variant: str = "CW") -> StepView:
    return StepView(
        id=step_id, label="l", lane_id=lane, stage_id=stage, variant=variant, basis="Stated",
        confidence="High", provenance="Automated", verification="proposed", review="not_reviewed",
        unit_ids=None, is_control=None, source_id="S", location="p", mode=None,
    )  # fmt: skip


def _recorded(
    handover_id: str, at: str, edge: tuple[str, str] | None, steps: tuple[str, ...]
) -> RecordedHandover:
    return RecordedHandover(handover_id, "CW", "RA", "PIS", at, edge, steps, ())


def test_D3_the_report_lists_matched_missing_and_extra_pairs_and_names_the_reasons() -> None:
    steps = (
        _step("CW-01", "RA"),
        _step("CW-02", "PIS"),
        _step("CW-03", "PIS"),
        _step("CW-04", "RA"),
    )
    flows = tuple(
        FlowView(a, b, "reference", variant="CW")
        for a, b in (("CW-01", "CW-02"), ("CW-02", "CW-03"), ("CW-03", "CW-04"))
    )
    view = DiscoverView(
        stages=(StageView("S1", "s"),),
        lanes=(LaneView("RA", "a", "CW"), LaneView("PIS", "b", "CW")),
        steps=steps,
        flows=flows,
        units=(),
        sources=(),
        recorded_handovers=(
            _recorded("H-01", "CW-01 > CW-02", ("CW-01", "CW-02"), ("CW-01", "CW-02")),  # matched
            _recorded("H-02", "CW-02 > CW-03", ("CW-02", "CW-03"), ("CW-02", "CW-03")),  # same lane
            _recorded("H-03", "CW-04", None, ("CW-04",)),  # one step; CW-03 > CW-04 ends there
            _recorded("H-04", "elsewhere", None, ()),
        ),
        recorded_control_paths=(),
        map_version=None,
    )
    report = build_report(view, [])
    cw = report["per_variant"]
    assert isinstance(cw, dict) and isinstance(cw["CW"], dict)
    entry = cw["CW"]
    assert entry["recorded_total"] == 4 and entry["computed_total"] == 2
    assert entry["matched"] == [["CW-01", "CW-02"]]
    assert entry["missing"] == [
        {"pair": ["CW-02", "CW-03"], "why": "the two steps are in the same lane"}
    ]
    assert entry["extra"] == [["CW-03", "CW-04"]]
    assert entry["single_step_records_where_a_computed_handover_starts_or_ends_at_that_step"] == [
        "H-03"
    ]
    assert entry["recorded_not_read_as_any_of_these"] == ["H-04"]
    assert report["recorded_record_is"] == (
        "mixed: some records name an edge 'A > B', some one step, some control paths"
    )
    assert report["rule_adjusted_to_the_recorded_data"] is False
    json.dumps(report)  # plain data only


def test_R3_the_rules_parameters_are_the_agreed_ones() -> None:
    assert HANDOVER_RULE == RULE_AS_AGREED


# --- the golden: the real file --------------------------------------------------------------------


@pytest.mark.golden
def test_D3_golden_the_r3_report_is_made_from_the_real_reference_file(
    tmp_path: Path,
) -> None:
    if not REAL_FILE.is_file():
        _missing(f"{REAL_FILE.relative_to(REPO_ROOT).as_posix()} is absent")
    data_dir = tmp_path / "data"
    outcome = ReferenceLoader(data_dir, DEMO_DIR, clock=ticking_clock()).ensure()
    assert outcome.state == "loaded" and outcome.problems == ()
    repository = JsonFileRepository(data_dir)
    view = read_reference_view(repository, INITIATIVE_ID)
    step_units = repository.list_units(INITIATIVE_ID, "process_step")
    assert len(view.steps) == 90 and len(view.recorded_handovers) == 43

    report = build_report(view, step_units)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    temporary = REPORT.with_name(REPORT.name + ".tmp")
    temporary.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    temporary.replace(REPORT)

    per_variant = report["per_variant"]
    assert isinstance(per_variant, dict)
    for variant in VARIANTS:
        entry = per_variant[variant]
        assert isinstance(entry, dict)
        matched, missing, extra = entry["matched"], entry["missing"], entry["extra"]
        assert isinstance(matched, list) and isinstance(missing, list) and isinstance(extra, list)
        print(
            f"R3 {variant}: recorded {entry['recorded_total']} "
            f"({entry['recorded_as_edge_pairs']} as edge pairs, "
            f"{entry['recorded_naming_one_step']} naming one step, "
            f"{entry['recorded_naming_control_paths']} naming control paths); "
            f"computed {entry['computed_total']}; matched {len(matched)}, "
            f"missing {len(missing)}, extra {len(extra)}"
        )
    print(
        f"R3: {report['unknown_lane_edges']} edges end in no named lane; "
        f"{len(report['backward_flows'])} backward flows; report at "  # type: ignore[arg-type]
        f"{REPORT.relative_to(REPO_ROOT).as_posix()}"
    )

    stored = json.loads(REPORT.read_text(encoding="utf-8"))
    assert stored["rule"] == {key: _json(value) for key, value in RULE_AS_AGREED.items()}
    assert stored["rule_adjusted_to_the_recorded_data"] is False
    assert stored["contains_page_text"] is False

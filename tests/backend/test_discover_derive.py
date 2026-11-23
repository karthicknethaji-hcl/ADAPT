"""Stories: D3 (the Process Map's derived views: handovers, control points, review flags, open
items) and A5/D1 where noted. Rules R3, R9, R11 and plan 2.5 of the M5 plan; spec 05 section 5.2.
Pure rules on synthetic views: no file, no model."""

from discover.derive import (
    compute_handovers,
    computed_open_items,
    control_points,
    is_outside_the_map,
    is_stale,
    needs_review,
    review_flags,
    step_capability_paths,
)
from discover.views import (
    CapabilityPath,
    FlowView,
    LaneView,
    PlacementView,
    ReviewState,
    StageView,
    StepView,
    UnitMode,
    UnitView,
)

STAGES = (StageView("S1", "One"), StageView("S2", "Two"), StageView("S3", "Three"))
LANES_A = (LaneView("RA", "Role A", "V1"), LaneView("PB", "Role B", "V1"))
LANES_B = (LaneView("RA", "Role A", "V2"), LaneView("PB", "Role B", "V2"))
LANES = LANES_A + LANES_B


def step(
    step_id: str,
    lane: str | None = "RA",
    stage: str | None = "S1",
    variant: str | None = "V1",
    review: ReviewState = "not_reviewed",
    *,
    basis: str = "Stated",
    confidence: str = "High",
    unit_ids: tuple[str, ...] | None = (),
    is_control: bool | None = None,
    mode: UnitMode | None = None,
) -> StepView:
    return StepView(
        id=step_id,
        label=f"Synthetic step {step_id}",
        lane_id=lane,
        stage_id=stage,
        variant=variant,
        basis=basis,
        confidence=confidence,
        provenance="Automated",
        verification="verified",
        review=review,
        unit_ids=unit_ids,
        is_control=is_control,
        source_id="S1",
        location="p. 1",
        mode=mode,
    )


def flow(a: str, b: str, kind: str = "stated", *, removed: bool = False) -> FlowView:
    assert kind in ("stated", "added", "reference")
    return FlowView(a, b, kind, removed)  # type: ignore[arg-type]


def unit(
    unit_id: str,
    *,
    mode: str = "text",
    verification: str = "verified",
    l3: str | None = None,
    l4: tuple[str, ...] = (),
    version: str | None = "v1",
) -> UnitView:
    placement = None if l3 is None and not l4 else PlacementView(l3, l4, version)
    assert mode in ("text", "vision")
    return UnitView(unit_id, "S1", "p. 1", mode, verification, placement)  # type: ignore[arg-type]


# --- R3 ----------------------------------------------------------------------------------------


def test_D3_a_handover_is_an_edge_between_two_steps_in_different_named_lanes() -> None:
    steps = [step("A", "RA"), step("B", "PB", "S2"), step("C", "PB", "S2")]
    flows = [flow("A", "B"), flow("B", "C")]
    result = compute_handovers(steps, flows, STAGES, LANES)
    assert [(h.id, h.from_step, h.to_step, h.from_lane, h.to_lane) for h in result.handovers] == [
        ("H1", "A", "B", "RA", "PB")
    ]  # B to C stays in one lane: no handover
    assert result.unknown_lane_count == 0 and result.unresolved_flow_count == 0


def test_D3_stated_added_and_reference_flows_all_count_and_a_removed_flow_does_not() -> None:
    steps = [step("A", "RA"), step("B", "PB"), step("C", "PB"), step("D", "RA")]
    flows = [
        flow("A", "B", "stated"),
        flow("B", "D", "added"),
        flow("A", "C", "reference"),
        flow("C", "D", "stated", removed=True),
    ]
    result = compute_handovers(steps, flows, STAGES, LANES)
    assert {(h.from_step, h.to_step) for h in result.handovers} == {
        ("A", "B"),
        ("B", "D"),
        ("A", "C"),
    }


def test_D3_an_edge_with_a_rejected_end_is_not_a_handover() -> None:
    steps = [step("A", "RA"), step("B", "PB", review="rejected"), step("C", "PB")]
    flows = [flow("A", "B"), flow("A", "C")]
    result = compute_handovers(steps, flows, STAGES, LANES)
    assert [(h.from_step, h.to_step) for h in result.handovers] == [("A", "C")]
    assert result.unknown_lane_count == 0


def test_D3_an_edge_with_an_unnamed_lane_is_counted_separately_and_never_a_handover() -> None:
    steps = [step("A", "RA"), step("B", None), step("C", "PB")]
    flows = [flow("A", "B"), flow("B", "C"), flow("A", "C")]
    result = compute_handovers(steps, flows, STAGES, LANES)
    assert [(h.from_step, h.to_step) for h in result.handovers] == [("A", "C")]
    assert result.unknown_lane_count == 2


def test_D3_a_repeated_edge_counts_once_and_a_self_edge_is_not_a_handover() -> None:
    steps = [step("A", "RA"), step("B", "PB")]
    flows = [flow("A", "B", "stated"), flow("A", "B", "added"), flow("A", "A")]
    result = compute_handovers(steps, flows, STAGES, LANES)
    assert [h.id for h in result.handovers] == ["H1"]


def test_D3_handovers_are_ordered_by_stage_then_lane_then_stack_position_then_target() -> None:
    steps = [
        step("P2", "PB", "S2"),  # input position 0, but a later stage than S1 steps
        step("R1", "RA", "S1"),
        step("R1b", "RA", "S1"),  # below R1 in the same lane and stage
        step("P1", "PB", "S1"),
        step("T", "RA", "S3"),
    ]
    flows = [
        flow("P2", "T"),
        flow("R1b", "P2"),
        flow("P1", "T"),
        flow("R1", "P2"),
        flow("R1", "P1"),
    ]
    result = compute_handovers(steps, flows, STAGES, LANES)
    assert [(h.id, h.from_step, h.to_step) for h in result.handovers] == [
        ("H1", "R1", "P1"),  # S1, lane RA, stack 1; to-step P1 (S1) before P2 (S2)
        ("H2", "R1", "P2"),
        ("H3", "R1b", "P2"),  # S1, lane RA, stack 2
        ("H4", "P1", "T"),  # S1, lane PB
        ("H5", "P2", "T"),  # S2
    ]


def test_D3_numbers_restart_per_variant_and_each_handover_names_its_variant() -> None:
    steps = [
        step("A1", "RA", variant="V1"),
        step("B1", "PB", variant="V1"),
        step("A2", "RA", variant="V2"),
        step("B2", "PB", variant="V2"),
    ]
    flows = [flow("A2", "B2"), flow("A1", "B1")]
    result = compute_handovers(steps, flows, STAGES, LANES)
    assert [(h.variant, h.id, h.from_step) for h in result.handovers] == [
        ("V1", "H1", "A1"),
        ("V2", "H1", "A2"),
    ]


def test_D3_a_live_initiative_with_no_variant_is_one_group_numbered_from_one() -> None:
    lanes = (LaneView("RA", "A", None), LaneView("PB", "B", None))
    steps = [step("A", "RA", variant=None), step("B", "PB", variant=None)]
    result = compute_handovers(steps, [flow("A", "B")], STAGES, lanes)
    assert [(h.variant, h.id) for h in result.handovers] == [(None, "H1")]


def test_D3_steps_of_two_kinds_of_work_share_lanes_that_name_no_variant_and_number_apart() -> None:
    """The live pipeline records one set of lanes (no variant) and gives each kind of work its own
    steps (23 Nov 2026): the handovers are numbered per kind, ordered by the shared lane list."""
    lanes = (LaneView("RA", "Role A", None), LaneView("PB", "Role B", None))
    steps = [
        step("A1", "RA", variant="V1"),
        step("B1", "PB", variant="V1"),
        step("B2", "PB", variant="V2"),
        step("A2", "RA", variant="V2"),
    ]
    flows = [flow("A1", "B1"), flow("B2", "A2")]
    result = compute_handovers(steps, flows, STAGES, lanes)
    assert [(h.variant, h.id, h.from_lane, h.to_lane) for h in result.handovers] == [
        ("V1", "H1", "RA", "PB"),
        ("V2", "H1", "PB", "RA"),
    ]
    assert result.unresolved_flow_count == 0


def test_D3_a_backward_edge_still_counts_and_is_listed_separately() -> None:
    steps = [step("A", "RA", "S2"), step("B", "PB", "S1"), step("C", "RA", "S1")]
    flows = [flow("A", "B"), flow("A", "C")]  # both go back to S1; only A to B changes lane
    result = compute_handovers(steps, flows, STAGES, LANES)
    assert [(h.from_step, h.to_step, h.backward) for h in result.handovers] == [("A", "B", True)]
    # Same order as handovers: by from-step, then to-step (stage, lane, stack position).
    assert [(b.from_step, b.to_step) for b in result.backward_flows] == [("A", "C"), ("A", "B")]


def test_D3_an_edge_with_no_stated_stage_is_never_called_backward() -> None:
    steps = [step("A", "RA", "S2"), step("B", "PB", None)]
    result = compute_handovers(steps, [flow("A", "B")], STAGES, LANES)
    assert len(result.handovers) == 1 and result.backward_flows == ()
    assert result.handovers[0].backward is False


def test_D3_an_edge_to_an_unknown_step_or_across_variants_is_unresolved_not_guessed() -> None:
    steps = [step("A", "RA"), step("B", "PB", variant="V2")]
    result = compute_handovers(steps, [flow("A", "GONE"), flow("A", "B")], STAGES, LANES)
    assert result.handovers == () and result.unresolved_flow_count == 2


def test_D3_the_same_input_gives_the_same_answer() -> None:
    steps = [step("A", "RA"), step("B", "PB", "S2"), step("C", "RA", "S3")]
    flows = [flow("B", "C"), flow("A", "B")]
    assert compute_handovers(steps, flows, STAGES, LANES) == compute_handovers(
        steps, flows, STAGES, LANES
    )


# --- R11 ---------------------------------------------------------------------------------------


def test_D3_a_live_control_point_is_a_step_the_model_marked() -> None:
    steps = [step("A", is_control=True), step("B", is_control=False), step("C", is_control=None)]
    points = control_points(steps)
    assert [(p.step_id, p.via) for p in points] == [("A", "model")]


def test_D3_a_step_in_a_recorded_path_is_listed_with_the_path_name() -> None:
    steps = [step("A"), step("B"), step("C")]
    points = control_points(steps, {"CP-1": ["B", "C"], "CP-2": ["C"]})
    assert [(p.step_id, p.via, p.path_names) for p in points] == [
        ("B", "recorded_path", ("CP-1",)),
        ("C", "recorded_path", ("CP-1", "CP-2")),
    ]


def test_D3_a_persons_no_removes_a_control_point_and_a_yes_adds_one() -> None:
    steps = [step("A", is_control=True), step("B"), step("C", is_control=None)]
    points = control_points(steps, {"CP-1": ["B"]}, {"A": False, "B": False, "C": True})
    assert [(p.step_id, p.via) for p in points] == [("C", "person")]


def test_D3_a_rejected_step_is_never_a_control_point_even_if_a_person_says_yes() -> None:
    steps = [step("A", review="rejected", is_control=True), step("B", review="rejected")]
    assert control_points(steps, {"CP-1": ["B"]}, {"A": True, "B": True}) == ()


def test_D3_a_step_with_the_control_flag_not_recorded_and_no_path_is_never_listed() -> None:
    assert control_points([step("A", is_control=None)], {"CP-1": ["Z"]}) == ()


# --- plan 2.5: capability paths and Outside the Map ---------------------------------------------


def test_D3_a_step_shows_every_distinct_path_of_its_units() -> None:
    units = {
        "U1": unit("U1", l3="C1.1", l4=("C1.1.1", "C1.1.2")),
        "U2": unit("U2", l3="C1.1", l4=("C1.1.1",)),  # a path already seen
        "U3": unit("U3", l3="C2.1"),
        "U4": unit("U4"),  # not placed
    }
    paths = step_capability_paths(("U1", "U2", "U3", "U4", "GONE"), units)
    assert paths == (
        CapabilityPath("C1.1", "C1.1.1"),
        CapabilityPath("C1.1", "C1.1.2"),
        CapabilityPath("C2.1", None),
    )
    assert step_capability_paths(None, units) == ()


def test_D3_outside_the_map_is_true_only_when_no_unit_is_placed_on_an_l3() -> None:
    units = {"U1": unit("U1", l3="C1.1"), "U2": unit("U2"), "U3": unit("U3", l3=None, l4=("X",))}
    assert is_outside_the_map(("U1", "U2"), units) is False  # one placed unit is enough
    assert is_outside_the_map(("U2",), units) is True
    assert is_outside_the_map(("U3",), units) is True  # an L4 with no L3 is not an L3 placement
    assert is_outside_the_map(("GONE",), units) is True
    assert is_outside_the_map((), units) is True
    assert is_outside_the_map(None, units) is None  # units not recorded: nothing can be said


# --- spec 05 section 5.2: review flags -----------------------------------------------------------


def test_D3_an_image_read_unchecked_step_is_flagged_and_a_checked_one_is_not() -> None:
    units = {
        "U1": unit("U1", mode="vision", verification="vision_spot_check_pending"),
        "U2": unit("U2", mode="vision", verification="verified_by_human"),
        "U3": unit("U3", mode="text"),
    }
    assert review_flags(step("A", unit_ids=("U1", "U3")), units, ()).image_read_unchecked is True
    assert review_flags(step("A", unit_ids=("U2", "U3")), units, ()).flagged is False


def test_D3_only_inferred_with_low_confidence_is_flagged_not_any_low_confidence() -> None:
    units: dict[str, UnitView] = {}
    assert review_flags(step("A", basis="Inferred", confidence="Low"), units, ()).inferred_low
    assert not review_flags(step("A", basis="Stated", confidence="Low"), units, ()).flagged
    assert not review_flags(step("A", basis="Inferred", confidence="Medium"), units, ()).flagged


def test_D3_a_step_with_an_open_item_is_flagged_and_outside_the_map_counts_as_one() -> None:
    assert review_flags(step("A"), {}, ["DF-01"]).has_open_item is True
    assert review_flags(step("A"), {}, ["OM-A"]).flagged is True
    assert review_flags(step("A"), {}, []).flagged is False


def test_D3_a_rejected_step_is_never_flagged() -> None:
    units = {"U1": unit("U1", mode="vision", verification="vision_spot_check_pending")}
    rejected = step("A", review="rejected", basis="Inferred", confidence="Low", unit_ids=("U1",))
    assert review_flags(rejected, units, ["DF-01"]).flagged is False
    assert needs_review(rejected, units, ["DF-01"]) is False


def test_D3_needs_review_leaves_out_a_step_already_accepted_or_edited() -> None:
    def low(review: ReviewState) -> StepView:
        return step("A", review=review, basis="Inferred", confidence="Low")

    assert needs_review(low("not_reviewed"), {}, ()) is True
    assert needs_review(low("accepted"), {}, ()) is False
    assert needs_review(low("edited"), {}, ()) is False


def test_D3_a_step_whose_units_are_not_recorded_is_not_image_read() -> None:
    assert review_flags(step("A", unit_ids=None), {}, ()).image_read_unchecked is False


# --- R9 ----------------------------------------------------------------------------------------


def test_D3_a_placement_made_against_another_map_version_is_stale() -> None:
    assert is_stale(["v1", "v2"], "v2") is True
    assert is_stale(["v2", "v2"], "v2") is False


def test_D3_no_stored_version_placement_or_current_version_is_not_stale_and_no_error() -> None:
    assert is_stale([], "v2") is False
    assert is_stale([None, None], "v2") is False
    assert is_stale(["v1"], None) is False


# --- computed open items -------------------------------------------------------------------------


def test_D3_not_read_lists_each_unreadable_or_failed_page_once_in_source_and_page_order() -> None:
    result = computed_open_items({"S2": [4], "S1": [9, 3]}, {"S1": [3, 7]}, None, None)
    assert [(i.id, i.reason) for i in result.items] == [
        ("NR-S1-003", "The page could not be read."),  # unreadable wins over failed
        ("NR-S1-007", "Extraction failed after retries."),
        ("NR-S1-009", "The page could not be read."),
        ("NR-S2-004", "The page could not be read."),
    ]
    assert result.not_read == 4 and result.outside_the_map is None and result.total == 4


def test_D3_a_computed_zero_is_a_real_zero_and_an_input_never_computed_is_none() -> None:
    computed = computed_open_items({}, {}, [], {})
    assert (computed.not_read, computed.outside_the_map, computed.total) == (0, 0, 0)
    never = computed_open_items(None, None, None, None)
    assert (never.not_read, never.outside_the_map, never.total) == (None, None, None)
    assert never.items == ()


def test_D3_outside_the_map_counts_unplaced_steps_that_are_not_rejected() -> None:
    units = {"U1": unit("U1", l3="C1.1"), "U2": unit("U2")}
    steps = [
        step("A", unit_ids=("U1",)),
        step("B", unit_ids=("U2",)),
        step("C", unit_ids=("U2",), review="rejected"),
        step("D", unit_ids=None),  # units not recorded: not counted
    ]
    result = computed_open_items(None, None, steps, units)
    assert [(i.id, i.step_id) for i in result.items] == [("OM-B", "B")]
    assert result.outside_the_map == 1 and result.not_read is None and result.total == 1


def test_D3_the_total_adds_the_parts_that_were_computed() -> None:
    units = {"U2": unit("U2")}
    result = computed_open_items({"S1": [2]}, None, [step("B", unit_ids=("U2",))], units)
    assert (result.not_read, result.outside_the_map, result.total) == (1, 1, 2)
    assert [i.kind for i in result.items] == ["Not Read", "Outside the Map"]

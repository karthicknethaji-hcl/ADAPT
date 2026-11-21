"""Stories: D3 and REF-09 (the reference initiative is read through an adapter and never changed).
Synthetic data in the stored shape of the M2 loader (units/<kind>.json and records/*.json); no BASF
text. The golden comparison on the real file is in test_discover_golden_handovers.py."""

from pathlib import Path
from typing import Any

import pytest
from pydantic import JsonValue

from discover.derive import compute_handovers
from discover.reference_adapter import (
    REFERENCE_MAP_VERSION,
    ReferenceDataUnreadable,
    link_control_path_steps,
    read_reference_view,
)
from discover.views import NOT_RECORDED
from repository.errors import RecordNotFound
from repository.json_store import JsonFileRepository
from repository.models import InitiativeRecord
from tests.backend.helpers import make_unit, sequential_ids, ticking_clock


@pytest.fixture
def repository(tmp_path: Path) -> JsonFileRepository:
    return JsonFileRepository(tmp_path / "data", clock=ticking_clock(), new_id=sequential_ids())


def _step(
    step_id: str, variant: str, lane: str, stage: str, next_ids: list[str], quote: str = "q"
) -> Any:
    return make_unit(
        id=step_id,
        kind="process_step",
        label=f"Synthetic label {step_id}",
        source_id="S1",
        location="s4",
        excerpt=quote,
        basis="Stated",
        confidence="High",
        provenance="Automated",
        verification="proposed",
        origin="reference_import",
        created_by="reference_import:v0.8",
        variant=variant,
        lane=lane,
        stage=stage,
        role="r",
        next=next_ids,
        unit_ids=None,
        questions=[],
    )


def _evidence(unit_id: str, mode: str, l3: str, l4: list[str]) -> Any:
    return make_unit(
        id=unit_id,
        kind="evidence_unit",
        label="q",
        source_id="S1",
        location="s4",
        excerpt="q",
        verification="verified" if mode == "text" else "vision_spot_check_pending",
        origin="reference_import",
        created_by="reference_import:v0.8",
        mode=mode,
        variant="ALL",
        placement={"l3_id": l3, "l4_ids": l4, "tc": None},
    )


LANES: list[JsonValue] = [
    {"id": "RA", "name": "Requester", "refs": [], "hcl": False},
    {"id": "PIS", "name": "Issuer", "refs": [], "hcl": False},
    {"id": "NS", "name": "Role Not Stated in Source", "refs": [], "hcl": False},
]


@pytest.fixture
def reference(repository: JsonFileRepository) -> InitiativeRecord:
    record = repository.create_initiative("Synthetic reference")
    repository.update_initiative(record.id, lambda r: r.model_copy(update={"reference": True}))
    repository.replace_units(
        record.id,
        "process_step",
        [
            _step("CW-01", "CW", "RA", "S1", ["CW-02", "CW-03"], quote="a quoted control line"),
            _step("CW-02", "CW", "PIS", "S2", []),
            _step("CW-03", "CW", "NS", "S2", ["CW-01"]),
            _step("HW-01", "HW", "RA", "S1", ["HW-02"]),
            _step("HW-02", "HW", "PIS", "S1", []),
            _step("CS-01", "CS", "RA", "S1", []),
        ],
    )
    repository.replace_units(
        record.id,
        "evidence_unit",
        [
            _evidence("EU-S1-004-01", "text", "C1.1", ["C1.1.1", "C1.1.2"]),
            _evidence("EU-X", "vision", "", []),
        ],
    )
    repository.write_records(
        record.id,
        "stages",
        [{"id": "S1", "n": 1, "name": "Stage one"}, {"id": "S2", "n": 2, "name": "Stage two"}],
    )
    repository.write_records(record.id, "lanes", {"CW": LANES, "HW": LANES[:2], "CS": LANES[:1]})
    repository.write_records(
        record.id,
        "handovers",
        {
            "CW": [
                {
                    "id": "H-01",
                    "from": "RA",
                    "to": "PIS",
                    "at": "CW-01 > CW-02",
                    "what": "w",
                    "refs": [],
                },
                {
                    "id": "H-02",
                    "from": "PIS",
                    "to": "free text",
                    "at": "CW-03",
                    "what": "w",
                    "refs": [],
                },
                {"id": "H-03", "from": "x", "to": "", "at": "CP-1, CP-9", "what": "w", "refs": []},
            ],
            "HW": [{"id": "H-01", "from": "RA", "to": "PIS", "at": "HW-01 > HW-02", "what": "w"}],
            "CS": [],
        },
    )
    path: dict[str, JsonValue] = {
        "id": "CP-1",
        "name": "A synthetic control path",
        "trigger": "t",
        "ordered": True,
        "steps": [
            ["a quoted control line", ["S1", "s4"]],
            ["a line that matches nothing", ["S1", "s5"]],
        ],
        "lines": [["l", ["S1", "s4"]]],
    }
    repository.write_records(record.id, "control_paths", {"CW": [path], "HW": [], "CS": []})
    repository.write_records(
        record.id,
        "sources",
        {
            "sources": [
                {
                    "id": "S1",
                    "recorded": {"id": "S1", "file": "Synthetic deck.pdf", "pages": "3 slides"},
                    "own_files": [],
                    "slice_of_another_source": False,
                },
                {
                    "id": "S2",
                    "recorded": {"id": "S2", "file": "Synthetic form.pdf", "pages": "2 pages"},
                    "own_files": [],
                    "slice_of_another_source": False,
                },
                {"id": "S3", "recorded": None, "own_files": [], "slice_of_another_source": True},
            ],
            "roles_matrix_sources": [],
        },
    )
    repository.write_records(
        record.id,
        "page_coverage",
        [["s1", "Used", "-"], ["s2", "Used: image slide", "-"]],
    )
    return repository.get_initiative(record.id)


def test_D3_the_adapter_returns_stages_lanes_per_variant_and_steps_with_a_variant(
    repository: JsonFileRepository, reference: InitiativeRecord
) -> None:
    view = read_reference_view(repository, reference.id)
    assert [stage.id for stage in view.stages] == ["S1", "S2"]
    counts = {v: sum(1 for lane in view.lanes if lane.variant == v) for v in ("CW", "HW", "CS")}
    assert counts == {"CW": 3, "HW": 2, "CS": 1}  # ids repeat across variants; each keeps its own
    assert [(s.id, s.variant) for s in view.steps][:2] == [("CW-01", "CW"), ("CW-02", "CW")]
    assert len(view.steps) == 6


def test_D3_a_step_in_the_not_stated_lane_has_no_named_lane_and_the_lane_is_marked(
    repository: JsonFileRepository, reference: InitiativeRecord
) -> None:
    view = read_reference_view(repository, reference.id)
    by_id = {s.id: s for s in view.steps}
    assert by_id["CW-03"].lane_id is None and by_id["CW-02"].lane_id == "PIS"
    assert [lane.id for lane in view.lanes if lane.not_stated] == ["NS"]


def test_D3_a_reference_step_shows_not_recorded_for_what_the_file_does_not_hold(
    repository: JsonFileRepository, reference: InitiativeRecord
) -> None:
    step = read_reference_view(repository, reference.id).steps[0]
    assert step.unit_ids is None and step.is_control is None and step.mode is None
    assert step.review == "not_reviewed" and step.added_by_person is False
    assert (step.basis, step.confidence, step.provenance) == ("Stated", "High", "Automated")


def test_D3_each_recorded_successor_becomes_a_reference_flow_with_not_recorded_fields(
    repository: JsonFileRepository, reference: InitiativeRecord
) -> None:
    view = read_reference_view(repository, reference.id)
    pairs = [(f.from_id, f.to_id) for f in view.flows]
    assert pairs == [
        ("CW-01", "CW-02"),
        ("CW-01", "CW-03"),
        ("CW-03", "CW-01"),
        ("HW-01", "HW-02"),
    ]
    flow = view.flows[0]
    assert flow.kind == "reference" and flow.removed is False and flow.variant == "CW"
    assert (flow.source_id, flow.location) == ("S1", "s4")  # the from-step's first source
    assert (flow.basis, flow.confidence, flow.provenance) == (NOT_RECORDED,) * 3
    assert flow.verification == "proposed"


def test_D3_the_derived_flows_give_handovers_by_the_r3_rule(
    repository: JsonFileRepository, reference: InitiativeRecord
) -> None:
    view = read_reference_view(repository, reference.id)
    result = compute_handovers(view.steps, view.flows, view.stages, view.lanes)
    assert [(h.variant, h.id, h.from_step, h.to_step) for h in result.handovers] == [
        ("CW", "H1", "CW-01", "CW-02"),
        ("HW", "H1", "HW-01", "HW-02"),
    ]
    assert result.unknown_lane_count == 2  # CW-01 to CW-03 and CW-03 to CW-01 end in no named lane
    assert [(b.from_step, b.to_step) for b in result.backward_flows] == [("CW-03", "CW-01")]


def test_D3_units_carry_mode_and_a_placement_against_the_reference_map(
    repository: JsonFileRepository, reference: InitiativeRecord
) -> None:
    view = read_reference_view(repository, reference.id)
    placed, unplaced = view.units
    assert placed.mode == "text" and placed.placement is not None
    assert placed.placement.l3_id == "C1.1" and placed.placement.l4_ids == ("C1.1.1", "C1.1.2")
    assert placed.placement.map_version == REFERENCE_MAP_VERSION == view.map_version
    assert unplaced.mode == "vision" and unplaced.verification == "vision_spot_check_pending"
    assert unplaced.placement is not None and unplaced.placement.l3_id is None


def test_D3_recorded_handovers_are_kept_as_recorded_with_the_step_pair_read_where_it_is_one(
    repository: JsonFileRepository, reference: InitiativeRecord
) -> None:
    view = read_reference_view(repository, reference.id)
    cw = [h for h in view.recorded_handovers if h.variant == "CW"]
    assert [(h.id, h.edge, h.step_ids, h.control_paths) for h in cw] == [
        ("H-01", ("CW-01", "CW-02"), ("CW-01", "CW-02"), ()),  # an edge "A > B"
        ("H-02", None, ("CW-03",), ()),  # one step: a role change point, not an edge
        ("H-03", None, (), ("CP-1",)),  # control paths; CP-9 is not a known path
    ]
    assert (cw[0].from_role, cw[0].to_role, cw[0].at) == ("RA", "PIS", "CW-01 > CW-02")
    assert cw[1].to_role == "free text"  # recorded words, not read as a lane
    assert len([h for h in view.recorded_handovers if h.variant == "HW"]) == 1


def test_D3_recorded_control_paths_hold_text_lines_and_no_step_ids(
    repository: JsonFileRepository, reference: InitiativeRecord
) -> None:
    view = read_reference_view(repository, reference.id)
    (path,) = view.recorded_control_paths
    assert (path.id, path.variant, path.ordered, path.line_count) == ("CP-1", "CW", True, 1)
    assert len(path.step_texts) == 2


def test_D3_control_path_lines_link_to_a_step_only_by_exact_text(
    repository: JsonFileRepository, reference: InitiativeRecord
) -> None:
    view = read_reference_view(repository, reference.id)
    units = repository.list_units(reference.id, "process_step")
    assert link_control_path_steps(view.recorded_control_paths, units) == {"CP-1": ("CW-01",)}
    assert link_control_path_steps(view.recorded_control_paths, []) == {"CP-1": ()}


def test_D3_only_the_first_source_has_recorded_coverage_and_the_others_are_none(
    repository: JsonFileRepository, reference: InitiativeRecord
) -> None:
    """The coverage owner is the 1A source of the real file (the page images' source); this
    synthetic data names its sources S1.. so none has coverage, which is the 'Not recorded' case."""
    view = read_reference_view(repository, reference.id)
    assert [s.id for s in view.sources] == ["S1", "S2", "S3"]
    assert all(source.coverage is None for source in view.sources)
    assert view.sources[0].recorded_pages == "3 slides" and view.sources[2].recorded_file is None
    assert view.sources[2].slice_of_another_source is True


def test_D3_the_coverage_rows_attach_to_the_1a_source_only(
    repository: JsonFileRepository, reference: InitiativeRecord
) -> None:
    sources = repository.read_records(reference.id, "sources")
    assert isinstance(sources, dict)
    entries = sources["sources"]
    assert isinstance(entries, list) and isinstance(entries[0], dict)
    entries[0]["id"] = "1A"
    repository.write_records(reference.id, "sources", sources)
    view = read_reference_view(repository, reference.id)
    assert [(s.id, s.coverage is None) for s in view.sources] == [
        ("1A", False),
        ("S2", True),
        ("S3", True),
    ]
    rows = view.sources[0].coverage
    assert rows is not None and [(r.page_no, r.slide_id) for r in rows] == [(1, "s1"), (2, "s2")]


def test_REF_09_reading_the_reference_changes_nothing(
    repository: JsonFileRepository, reference: InitiativeRecord
) -> None:
    before = (repository.change_marker(reference.id), repository.get_initiative(reference.id))
    first = read_reference_view(repository, reference.id)
    second = read_reference_view(repository, reference.id)
    assert (
        repository.change_marker(reference.id),
        repository.get_initiative(reference.id),
    ) == before
    assert first == second  # the same input gives the same views


def test_D3_a_missing_record_is_the_repositorys_own_error_and_a_misshapen_one_is_named(
    repository: JsonFileRepository, reference: InitiativeRecord
) -> None:
    repository.write_records(reference.id, "stages", {"not": "a list"})
    with pytest.raises(ReferenceDataUnreadable, match="stages"):
        read_reference_view(repository, reference.id)
    other = repository.create_initiative("No records")
    with pytest.raises(RecordNotFound):
        read_reference_view(repository, other.id)

"""The Frame service end to end on a fake gateway and the real prompts (spec 04, stories F1 to F5,
R1, R4, S-F3, A1, A2; M4 plan DR-3). Nothing here calls the live API. Test data is synthetic."""

import json
from pathlib import Path
from typing import Any

import pytest

from ai.gateway import GatewayRequest
from ai.runs import RunConflict, RunRefused
from app.services.initiatives import InitiativeService
from frame.errors import (
    ImportRefused,
    MapExists,
    MapFrozen,
    MapNotFrozen,
    NothingToConfirm,
    ReasonRequired,
    StructureRefused,
)
from frame.inputs import FormRefused
from frame.models import FrameInputs
from frame.tree import TreeError
from frame.workbook import build_template
from tests.backend.frame_support import (
    INPUTS,
    FrameRig,
    node,
    raw_reference_nodes,
    reply,
    synthetic_nodes,
)
from tests.backend.runs_support import FakeGateway, result

STAGES = [
    "Reading what you wrote",
    "Building the map",
    "Reading the reply",
    "Checking the structure",
    "Saving the map",
]


def rig_with(tmp_path: Path, text: str) -> FrameRig:
    return FrameRig(tmp_path, FakeGateway(result(text)))


# --- F1: the form is kept ---------------------------------------------------------------------


def test_F1_the_initiative_keeps_what_was_entered_so_opening_it_shows_the_form_as_left(
    tmp_path: Path,
) -> None:
    rig = FrameRig(tmp_path)
    initiative_id = rig.new_initiative()
    state = rig.frame.state(initiative_id)
    assert state.stage == "describe" and state.map is None and state.badge is None
    assert state.inputs == INPUTS and state.mode == "generate"
    assert state.industry == "Manufacturing"
    entry = InitiativeService(rig.repository).entry(initiative_id)
    assert entry.has_map is False and entry.next == "Generate the capability map"


def test_F1_a_refused_form_creates_nothing(tmp_path: Path) -> None:
    rig = FrameRig(tmp_path)
    with pytest.raises(FormRefused):
        rig.frame.create_initiative("generate", "  ", "Manufacturing", INPUTS)
    with pytest.raises(FormRefused, match="names only"):
        rig.frame.create_initiative(
            "generate", "N", "I", FrameInputs(exercise_about="A", kpis=["Cost down 12%"])
        )
    assert rig.repository.list_initiatives() == []


# --- F2: generation ---------------------------------------------------------------------------


def test_F2_a_good_reply_is_stored_as_a_hypothesis_with_every_stage_done_and_a_live_badge(
    tmp_path: Path,
) -> None:
    rig = FrameRig(tmp_path)
    initiative_id = rig.new_initiative()
    done = rig.generate(initiative_id)
    assert done.status == "completed" and [s.name for s in done.stages] == STAGES
    assert {s.status for s in done.stages} == {"done"}
    assert done.counts.proposed == 15 and done.counts.rejected == 0 and done.kept == 15
    state = rig.frame.state(initiative_id)
    assert state.stage == "review" and state.badge == "live" and state.run is None
    assert state.map is not None
    assert state.map.counts == {"1": 1, "2": 2, "3": 4, "4": 8}
    assert (
        state.map.version is None and state.map.state == "draft" and state.map.mode == "generated"
    )
    assert state.map.framework is not None and state.map.framework.name == "A public framework"
    first = state.map.nodes[0]
    assert (first.origin, first.status, first.basis, first.provenance, first.confidence) == (
        "generated",
        "proposed",
        "Inferred",
        "Automated",
        "Not recorded",
    )
    assert first.source.kind == "run" and first.source.ref == done.run_id
    assert "structure_four_levels" in (state.map.checks.run if state.map.checks else [])


def test_F2_the_framework_may_be_none_and_is_then_stored_as_no_recognised_framework(
    tmp_path: Path,
) -> None:
    rig = rig_with(tmp_path, reply(framework=None))
    initiative_id = rig.generated()
    framework = rig.frame.state(initiative_id).map.framework  # type: ignore[union-attr]
    assert framework is not None and framework.name is None and framework.verify_externally


def test_A6_the_roles_typed_on_the_form_reach_the_prompt_and_an_empty_field_says_not_provided(
    tmp_path: Path,
) -> None:
    rig = FrameRig(tmp_path)
    initiative_id = rig.new_initiative()
    rig.generate(initiative_id)
    sent: GatewayRequest = rig.gateway.requests[0]
    assert "Borrower, Storekeeper" in sent.user_text
    assert "Loan turnaround" in sent.user_text
    assert "Anything else (optional): Not provided" in sent.user_text
    other = FrameRig(tmp_path / "other")
    bare = other.frame.create_initiative(
        "generate", "Bare", "Manufacturing", FrameInputs(exercise_about="About")
    )
    started = other.frame.start_generation(
        bare.id, "Bare", "Manufacturing", FrameInputs(exercise_about="About")
    )
    assert other.runs.wait(bare.id, started.run_id)
    text = other.gateway.requests[0].user_text
    assert "Who it is for (optional): Not provided" in text
    assert "Current KPIs, names only (optional): Not provided" in text


@pytest.mark.parametrize(
    ("label", "nodes", "words"),
    [
        (
            "two roots",
            [*synthetic_nodes(), node("2", 1, "Another root", None)],
            "exactly one level 1",
        ),
        (
            "an orphan",
            [*synthetic_nodes(), node("1.9.9", 3, "Orphan", "1.9")],
            "does not exist",
        ),
        (
            "a duplicate sibling name",
            [*synthetic_nodes(), node("1.1.3", 3, "capability 1.1", "1.1")],
            "same name",
        ),
        (
            "a node with no reason",
            [*synthetic_nodes(), node("1.1.3", 3, "No reason here", "1.1", why="  ")],
            "no reason",
        ),
        (
            "an excluded term",
            [*synthetic_nodes(), node("1.1.3", 3, "Maturity model", "1.1")],
            "excluded term",
        ),
        (
            "a level that skips",
            [*synthetic_nodes(), node("1.1.9", 4, "Skips a level", "1.1")],
            "one level above",
        ),
    ],
)
def test_DR3_a_map_that_fails_the_structure_check_is_not_stored_and_the_failure_is_named(
    tmp_path: Path, label: str, nodes: list[dict[str, Any]], words: str
) -> None:
    rig = rig_with(tmp_path, reply(nodes))
    initiative_id = rig.new_initiative()
    done = rig.generate(initiative_id)
    assert done.status == "failed", label
    assert done.error is not None and done.error.retryable and words in done.error.message
    assert done.error.kept == "No unit was kept." or "none" in done.error.kept
    state = rig.frame.state(initiative_id)
    assert state.map is None and state.stage == "failed" and state.run is not None
    assert state.inputs == INPUTS  # the form is kept (FRM-10, S-F7)
    assert rig.repository.list_runs(initiative_id) == [done.run_id]
    stored = rig.data_dir / "initiatives" / initiative_id / "runs" / done.run_id
    assert (stored / "response.json").exists()  # the raw reply stays in the run record only


def test_A2_a_reply_that_is_not_json_fails_the_run_with_retry_and_stores_no_map(
    tmp_path: Path,
) -> None:
    rig = rig_with(tmp_path, "this is not json")
    initiative_id = rig.new_initiative()
    done = rig.generate(initiative_id)
    assert done.status == "failed" and done.error is not None and done.error.retryable
    assert rig.frame.state(initiative_id).map is None


def test_F2_cancel_stops_the_run_keeps_the_inputs_and_returns_to_the_form(tmp_path: Path) -> None:
    gateway = FakeGateway(result(reply()), hold=True)
    rig = FrameRig(tmp_path, gateway)
    initiative_id = rig.new_initiative()
    started = rig.frame.start_generation(initiative_id, "Equipment loans", "Manufacturing", INPUTS)
    assert gateway.arrived.wait(10)
    assert rig.frame.state(initiative_id).stage == "generating"
    rig.runs.cancel(initiative_id, started.run_id)
    gateway.release.set()
    assert rig.runs.wait(initiative_id, started.run_id)
    state = rig.frame.state(initiative_id)
    assert rig.runs.get(initiative_id, started.run_id).status == "cancelled"
    assert state.stage == "describe" and state.map is None and state.inputs == INPUTS


def test_F2_a_second_generation_while_one_runs_is_refused(tmp_path: Path) -> None:
    gateway = FakeGateway(result(reply()), hold=True)
    rig = FrameRig(tmp_path, gateway)
    initiative_id = rig.new_initiative()
    started = rig.frame.start_generation(initiative_id, "Equipment loans", "Manufacturing", INPUTS)
    assert gateway.arrived.wait(10)
    with pytest.raises(RunConflict):
        rig.frame.start_generation(initiative_id, "Equipment loans", "Manufacturing", INPUTS)
    gateway.release.set()
    assert rig.runs.wait(initiative_id, started.run_id)


def test_F2_once_a_map_exists_the_form_is_closed(tmp_path: Path) -> None:
    rig = FrameRig(tmp_path)
    initiative_id = rig.generated()
    with pytest.raises(MapExists):
        rig.frame.start_generation(initiative_id, "Equipment loans", "Manufacturing", INPUTS)


def test_A4_with_live_ai_off_no_run_starts_and_the_form_is_kept(tmp_path: Path) -> None:
    rig = FrameRig(tmp_path, live_ai_enabled=False)
    initiative_id = rig.new_initiative()
    with pytest.raises(RunRefused, match="Live AI is switched off"):
        rig.frame.start_generation(initiative_id, "Equipment loans", "Manufacturing", INPUTS)
    assert rig.frame.state(initiative_id).inputs == INPUTS
    assert rig.repository.list_runs(initiative_id) == []


def test_F2_the_form_can_be_corrected_and_generation_run_again_after_a_failure(
    tmp_path: Path,
) -> None:
    gateway = FakeGateway(
        *[result("not json")] * 3, result(reply())
    )  # three asks fail, then a good one
    rig = FrameRig(tmp_path, gateway)
    initiative_id = rig.new_initiative()
    assert rig.generate(initiative_id).status == "failed"
    again = rig.frame.start_generation(initiative_id, "Renamed", "Insurance", INPUTS)
    assert rig.runs.wait(initiative_id, again.run_id)
    state = rig.frame.state(initiative_id)
    assert state.stage == "review" and state.name == "Renamed" and state.industry == "Insurance"


# --- F5: baseline and versions ----------------------------------------------------------------


def test_F5_confirming_freezes_the_map_as_version_0_1_and_writes_the_version_record(
    tmp_path: Path,
) -> None:
    rig = FrameRig(tmp_path)
    initiative_id = rig.generated()
    view = rig.frame.confirm_baseline(initiative_id)
    assert view.version == "0.1" and view.state == "confirmed"
    assert {n.status for n in view.nodes} == {"confirmed"}
    state = rig.frame.state(initiative_id)
    assert state.stage == "confirmed" and [v.version for v in state.versions] == ["0.1"]
    record = rig.frame._store.read_versions(initiative_id)[0]  # noqa: SLF001
    assert record.counts == {"1": 1, "2": 2, "3": 4, "4": 8} and record.mode == "generated"
    assert record.confirmed_by == "local" and record.changes_since_generation == 0
    assert any("structure_four_levels" in c for c in record.checks_run)
    assert len(record.nodes) == 15
    with pytest.raises(NothingToConfirm):
        rig.frame.confirm_baseline(initiative_id)
    entry = InitiativeService(rig.repository).entry(initiative_id)
    assert entry.next == "Add documents" and entry.phases[0] == "done"


def test_F5_a_frozen_map_refuses_every_change_until_the_next_version_is_opened(
    tmp_path: Path,
) -> None:
    rig = FrameRig(tmp_path)
    initiative_id = rig.generated()
    with pytest.raises(MapNotFrozen):
        rig.frame.new_version(initiative_id)
    rig.frame.confirm_baseline(initiative_id)
    with pytest.raises(MapFrozen, match="Version 0.1 is frozen"):
        rig.frame.edit_node(initiative_id, "1.1", name="X", why=None, reason="r")
    draft = rig.frame.new_version(initiative_id)
    assert draft.version == "0.2" and draft.state == "draft" and draft.from_baseline
    edited = rig.frame.edit_node(
        initiative_id, "1.1", name="Renamed group", why=None, reason="Clearer"
    )
    assert {n.id: n for n in edited.nodes}["1.1"].status == "edited"
    final = rig.frame.confirm_baseline(initiative_id)
    assert final.version == "0.2"
    versions = rig.frame._store.read_versions(initiative_id)  # noqa: SLF001
    assert [v.version for v in versions] == ["0.1", "0.2"]
    first = {n.id: n for n in versions[0].nodes}
    assert first["1.1"].name == "Group 1"  # version 0.1 is still as it was frozen


def test_F5_a_new_version_lists_what_depends_on_the_map_and_writes_nothing_to_it(
    tmp_path: Path,
) -> None:
    rig = FrameRig(tmp_path)
    initiative_id = rig.generated()
    assert rig.frame.state(initiative_id).stale == []
    rig.frame.confirm_baseline(initiative_id)
    from tests.backend.helpers import make_unit

    placed = make_unit(id="EU-1", kind="evidence_unit", placement={"l3_id": "1.1.1"})
    rig.repository.put_unit(initiative_id, placed)
    assert rig.frame.state(initiative_id).stale == ["1 evidence unit placed on the map"]
    rig.frame.new_version(initiative_id)
    assert rig.repository.get_unit(initiative_id, "evidence_unit", "EU-1") == placed


# --- F4 and FRM-17: direct changes ------------------------------------------------------------


def test_F4_every_change_is_logged_with_its_reason_and_keeps_the_original(tmp_path: Path) -> None:
    rig = FrameRig(tmp_path)
    initiative_id = rig.generated()
    rig.frame.edit_node(initiative_id, "1.1.1", name="Better name", why=None, reason="Clearer")
    added = rig.frame.add_node(initiative_id, "1.1.1", name="Check", why="It comes first.")
    new_id = next(n.id for n in added.nodes if n.name == "Check")
    rig.frame.move_node(initiative_id, "1.1.2", "1.2", reason="It belongs with group 2")
    rig.frame.remove_node(initiative_id, "1.2.2", reason="Not needed")
    changes = rig.frame._store.read_changes(initiative_id)  # noqa: SLF001
    assert [c.action for c in changes] == ["edit", "add", "move", "remove"]
    assert all(c.actor == "local" and c.reason for c in changes)
    first_before = changes[0].before[0]
    assert isinstance(first_before, dict) and first_before["name"] == "Capability 1.1"
    assert changes[1].node_ids == [new_id] and changes[1].before == []
    assert changes[3].node_ids[0] == "1.2.2" and len(changes[3].node_ids) == 3
    view = rig.frame.state(initiative_id).map
    assert view is not None and view.changes == 4
    assert view.counts == {"1": 1, "2": 2, "3": 4 - 1, "4": 8 + 1 - 2}


def test_F4_a_change_needs_a_reason_and_a_bad_one_changes_nothing(tmp_path: Path) -> None:
    rig = FrameRig(tmp_path)
    initiative_id = rig.generated()
    before = rig.frame.state(initiative_id).map
    with pytest.raises(ReasonRequired):
        rig.frame.edit_node(initiative_id, "1.1.1", name="X", why=None, reason="   ")
    with pytest.raises(TreeError):
        rig.frame.edit_node(initiative_id, "9.9", name="X", why=None, reason="r")
    assert rig.frame.state(initiative_id).map == before
    assert rig.frame._store.read_changes(initiative_id) == []  # noqa: SLF001


def test_DR3_a_change_that_would_break_the_structure_is_refused_and_nothing_is_kept(
    tmp_path: Path,
) -> None:
    rig = FrameRig(tmp_path)
    initiative_id = rig.generated()
    before = rig.frame.state(initiative_id).map
    # Removing every level 4 item leaves a map that no longer reaches four levels.
    with pytest.raises(StructureRefused, match="four levels"):
        for capability in ("1.1.1", "1.1.2", "1.2.1", "1.2.2"):
            for sub in (1, 2):
                rig.frame.remove_node(initiative_id, f"{capability}.{sub}", reason="r")
    # The earlier removals in that loop were valid and kept; the refused one changed nothing.
    after = rig.frame.state(initiative_id).map
    assert after is not None and before is not None and after.counts["4"] == 1


# --- R1, R4: the reference initiative ---------------------------------------------------------


def test_R1_the_reference_map_is_read_through_the_adapter_with_a_reference_badge(
    tmp_path: Path,
) -> None:
    rig = FrameRig(tmp_path)
    initiative_id = rig.new_initiative("SWIFT PTW")
    rig.make_reference(initiative_id, raw_reference_nodes())
    state = rig.frame.state(initiative_id)
    assert state.stage == "review" and state.badge == "reference" and state.reference
    assert state.map is not None and state.map.mode == "reference" and state.map.version is None
    assert state.map.counts == {"1": 1, "2": 1, "3": 1, "4": 1}
    entry = InitiativeService(rig.repository).entry(initiative_id)
    assert entry.has_map and entry.capabilities == 4 and entry.phases[0] == "supplied"


def test_R4_the_first_change_copies_the_reference_map_and_the_loaded_records_never_change(
    tmp_path: Path,
) -> None:
    rig = FrameRig(tmp_path)
    initiative_id = rig.new_initiative("SWIFT PTW")
    rig.make_reference(initiative_id, raw_reference_nodes())
    loaded = rig.repository.read_records(initiative_id, "capability_nodes")
    rig.frame.edit_node(initiative_id, "C1.1", name="Request work", why=None, reason="Our wording")
    assert rig.repository.read_records(initiative_id, "capability_nodes") == loaded
    state = rig.frame.state(initiative_id)
    assert state.map is not None and state.badge == "reference"
    edited = {n.id: n for n in state.map.nodes}["C1.1"]
    assert (edited.name, edited.status, edited.origin) == ("Request work", "edited", "supplied")
    final = rig.frame.confirm_baseline(initiative_id)
    assert final.version == "0.1" and final.mode == "reference"
    record = rig.frame._store.read_versions(initiative_id)[0]  # noqa: SLF001
    assert record.sources_used == ["Reference data"]


# --- F3: import -------------------------------------------------------------------------------


def test_F3_a_supplied_model_is_kept_as_written_with_stated_basis_and_manual_provenance(
    tmp_path: Path,
) -> None:
    rig = FrameRig(tmp_path)
    record = rig.frame.create_initiative("import", "Imported", "Insurance", FrameInputs())
    capability_map = rig.frame.import_model(
        record.id, "Imported", "Insurance", "my model.xlsx", build_template()
    )
    assert capability_map.mode == "imported" and capability_map.version is None
    assert {(n.basis, n.provenance, n.status, n.origin, n.why) for n in capability_map.nodes} == {
        ("Stated", "Manual", "supplied", "supplied", None)
    }
    assert capability_map.nodes[0].source.kind == "file"
    assert (capability_map.nodes[0].source.location or "").startswith("Model!")
    state = rig.frame.state(record.id)
    assert state.stage == "review" and state.badge is None and state.import_file == "my model.xlsx"
    entry = InitiativeService(rig.repository).entry(record.id)
    assert entry.phases[0] == "supplied" and entry.next == "Confirm the baseline"
    assert rig.repository.list_uploads(record.id) == []  # Discover's documents are not touched
    view = rig.frame.confirm_baseline(record.id)
    assert view.version == "0.1"


def test_F3_a_file_that_is_not_a_workbook_is_refused_and_nothing_is_kept(tmp_path: Path) -> None:
    rig = FrameRig(tmp_path)
    record = rig.frame.create_initiative("import", "Imported", "Insurance", FrameInputs())
    with pytest.raises(ImportRefused, match="Nothing was kept"):
        rig.frame.import_model(record.id, "Imported", "Insurance", "x.xlsx", b"not a workbook")
    state = rig.frame.state(record.id)
    assert state.map is None and state.import_file is None
    assert not (
        rig.data_dir / "initiatives" / record.id / "records" / "capability_map.json"
    ).exists()


def test_F3_checking_a_workbook_keeps_nothing_and_reports_the_counts() -> None:
    from frame.service import FrameService

    result_, check = FrameService.check_import(build_template())
    assert result_.ok and check.ok and check.problems == []
    assert check.summary is not None and check.summary.startswith("1 top level, ")
    assert check.counts == check.declared
    _, bad = FrameService.check_import(b"nope")
    assert not bad.ok and bad.problems and bad.summary is None


# --- S-F3 and the export ----------------------------------------------------------------------


def test_S_F3_a_generated_map_is_live_and_an_imported_one_has_no_badge(tmp_path: Path) -> None:
    rig = FrameRig(tmp_path)
    assert rig.frame.state(rig.generated()).badge == "live"
    imported = rig.frame.create_initiative("import", "I", "Insurance", FrameInputs())
    rig.frame.import_model(imported.id, "I", "Insurance", "m.xlsx", build_template())
    assert rig.frame.state(imported.id).badge is None


def test_F5_the_download_has_the_flat_layout_the_state_and_reads_back_as_the_same_map(
    tmp_path: Path,
) -> None:
    from frame.workbook import read_model

    rig = FrameRig(tmp_path)
    initiative_id = rig.generated()
    rig.frame.confirm_baseline(initiative_id)
    data, filename = rig.frame.export_xlsx(initiative_id)
    assert filename == "capability-map-equipment-loans-v0.1.xlsx"
    read = read_model(data)
    assert read.ok and read.counts == {1: 1, 2: 2, 3: 4, 4: 8}
    view = rig.frame.state(initiative_id).map
    assert view is not None
    assert [(n.id, n.level, n.name, n.parent_id) for n in read.nodes] == [
        (n.id, n.level, n.name, n.parent_id) for n in view.nodes
    ]
    again, _ = rig.frame.export_xlsx(initiative_id)
    assert again == data  # the same map gives the same bytes


def test_S_F3_the_download_of_the_reference_map_carries_the_confidential_marking(
    tmp_path: Path,
) -> None:
    import io

    from openpyxl import load_workbook  # type: ignore[import-untyped]

    rig = FrameRig(tmp_path)
    initiative_id = rig.new_initiative("SWIFT PTW")
    rig.make_reference(initiative_id, raw_reference_nodes())
    data, _ = rig.frame.export_xlsx(initiative_id)
    about = load_workbook(io.BytesIO(data))["About"]
    text = json.dumps([[str(c.value) for c in row] for row in about.iter_rows()])
    assert "BASF-confidential working data; not hosted" in text
    assert "Reference run" in text and "Supplied" in text

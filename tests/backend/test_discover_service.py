"""Stories: D1 (the evidence screens read from one state: DIS-01 to DIS-07), D2 (the start rules:
DIS-06, R1, R9), D3 (the Process Map read model, the reference initiative: REF-09), S-F3 and S-F6
(a refused or failed change leaves nothing half done: FND-14, FND-15), S-F7 (a state read changes
nothing), A4 (the guard's exact texts) and AIS-17 (a page image comes from the uploaded file).
Everything is synthetic; no test here reaches the network."""

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import JsonValue

from ai.prompt_loader import PromptLibrary
from ai.runs import RunRecord, RunService
from ai.runs.models import Counts
from discover import pdf_pages, pipeline
from discover import service as discover_service
from discover.errors import NoSuchSource, PageNotRendered, RoleRefused, SourceRefused
from discover.guard import OFF_REASON, ON_NOTICE
from discover.schemas import DiscoverState
from discover.service import (
    DiscoverService,
    NoSuchPage,
    NothingToAcknowledge,
    ReferenceProtected,
    RunInProgress,
)
from discover.stores import (
    CitedUnit,
    DiscoverStore,
    LaneRecord,
    LanesFile,
    OpenItemRecord,
    OpenItemsFile,
    StageRecord,
    StagesFile,
    StoredPage,
)
from frame.models import CapabilityMap, VersionRecord
from frame.store import MapStore
from repository.errors import RecordNotFound, WriteFailed
from repository.json_store import JsonFileRepository
from tests.backend.frame_support import PROMPT_DIR
from tests.backend.helpers import make_unit, sequential_ids, ticking_clock
from tests.backend.runs_support import FakeGateway, result
from tests.backend.test_discover_guard import FIXTURES
from tests.backend.test_discover_pages import make_pdf

S1_PDF = "synthetic_s1_equipment_loan_procedure.pdf"
S2_PDF = "synthetic_s2_equipment_loan_quick_guide.pdf"
MIXED_PDF = "synthetic_mixed_pages.pdf"
ALLOW_LIST = FIXTURES / "synthetic_sources.json"


def fixture(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


class Rig:
    def __init__(self, tmp_path: Path, *, switch_on: bool = False) -> None:
        self.repository = JsonFileRepository(
            tmp_path / "data", clock=ticking_clock(), new_id=sequential_ids()
        )
        self.runs = RunService(
            self.repository,
            PromptLibrary(PROMPT_DIR),
            FakeGateway(result("{}")),
            live_ai_enabled=True,
            live_ai_on_reference_data=True,
            clock=ticking_clock(),
        )
        self.service = DiscoverService(
            self.repository,
            self.runs,
            switch_on=switch_on,
            allow_list_path=ALLOW_LIST,
            clock=ticking_clock(),
        )
        self.id = self.repository.create_initiative("Synthetic loans").id
        self.maps = MapStore(self.repository)
        self.store = DiscoverStore(self.repository, clock=ticking_clock())

    def add(self, name: str = S1_PDF, data: bytes | None = None) -> str:
        return self.service.add_source(self.id, name, fixture(name) if data is None else data).id

    def state(self) -> DiscoverState:
        return self.service.state(self.id)

    def confirm_baseline(self, version: str = "0.1") -> None:
        self.maps.append_version(
            self.id,
            VersionRecord(
                version=version,
                date="2026-11-21",
                counts={},
                sources_used=[],
                mode="generated",
                rules_applied=[],
                checks_run=[],
                changes_since_generation=0,
                confirmed_by="local",
                confirmed_at="2026-11-21T12:00:00.000Z",
                input_change_impact=[],
                nodes=[],
            ),
        )

    def put_run(self, status: str, run_number: int = 1) -> None:
        run_id = self.repository.create_run(self.id)
        record = RunRecord(
            run_id=run_id,
            initiative=self.id,
            pipeline=pipeline.PIPELINE_ID,
            mode="live",
            prompts=[],
            models=[],
            status=status,
            stages=[],
            counts=Counts(),
            rejections=[],
            reviews=[],
            parse_failures=[],
            flags=[],
            warnings=[],
            error=None,
            attempts=0,
            started_at="2026-11-21T12:00:00.000Z",
            ended_at=None,
            cancel_requested_at=None,
            request_ref="request",
            response_ref="response",
            result_ref=None,
        )
        self.repository.write_run_file(self.id, run_id, "run", record.model_dump(mode="json"))


@pytest.fixture
def rig(tmp_path: Path) -> Rig:
    return Rig(tmp_path)


def make_unreadable(monkeypatch: pytest.MonkeyPatch, indexes: tuple[int, ...] = (1, 3)) -> None:
    real = pdf_pages._load_page

    def load(doc: object, index: int) -> object:
        if index in indexes:
            raise RuntimeError("damaged page")
        return real(doc, index)

    monkeypatch.setattr(pdf_pages, "_load_page", load)


# --- an empty initiative (D1) ---------------------------------------------------------------------


def test_D1_the_state_of_an_empty_initiative_says_there_is_nothing_and_invents_nothing(
    rig: Rig,
) -> None:
    state = rig.state()
    assert state.screen == "collect" and state.reference is False and state.badge is None
    assert state.sources == [] and state.run is None and state.findings is None
    assert (
        state.mentioned_not_supplied is None
    )  # not run yet: not recorded, never 0 or an empty list
    assert (state.totals.sources, state.totals.pages) == (0, 0)
    assert state.unread.has_unreadable is False and state.unread.acknowledged is False
    assert [(s.name, s.state) for s in state.phase.steps] == [
        ("Collect Evidence", "current"),
        ("Assess", "todo"),
        ("Validate Findings", "todo"),
        ("Approve Baseline", "todo"),
    ]
    assert (state.phase.chip, state.phase.version, state.phase.approved) == (
        "In Progress",
        "0.1",
        False,
    )
    assert state.baseline.status == "not_confirmed" and state.baseline.confirmed is False
    assert state.can_start is False and state.can_retry is False
    assert state.cannot_start_reason == pipeline.REFUSED_NO_AS_IS
    assert state.live_ai is not None and state.live_ai.allowed is True


def test_D1_an_initiative_that_does_not_exist_is_not_found(rig: Rig) -> None:
    with pytest.raises(RecordNotFound):
        rig.service.state("ini-0000ffff")


def test_S_F7_reading_the_state_changes_nothing(rig: Rig) -> None:
    rig.add()
    rig.confirm_baseline()
    before = rig.repository.change_marker(rig.id)
    rig.state()
    rig.state()
    assert rig.repository.change_marker(rig.id) == before


# --- sources and coverage (D1, DIS-02 to DIS-05) --------------------------------------------------


def test_D1_a_synthetic_pdf_is_read_into_a_source_with_its_coverage_counts(rig: Rig) -> None:
    source_id = rig.add(MIXED_PDF)
    state = rig.state()
    (source,) = state.sources
    stored = rig.service._ingest.coverage(rig.id).per_source[0]
    assert source.id == source_id == "S1" and source.role == "As-Is" and source.synthetic is True
    assert source.file_name == MIXED_PDF and source.pages == stored.pages_total
    assert source.coverage is not None
    assert (
        source.coverage.read_as_text,
        source.coverage.read_from_images,
        source.coverage.cannot_be_read,
    ) == (stored.read_as_text, stored.read_from_images, stored.cannot_be_read)
    assert state.screen == "assess"
    assert [s.state for s in state.phase.steps] == ["done", "current", "todo", "todo"]


def test_D1_the_totals_are_the_sums_of_the_sources_and_every_page_is_in_one_count(
    rig: Rig,
) -> None:
    rig.add(S1_PDF)
    rig.add(MIXED_PDF)
    state = rig.state()
    assert state.totals.sources == 2
    assert state.totals.pages == sum(s.pages or 0 for s in state.sources)
    assert state.totals.pages == (
        (state.totals.read_as_text or 0)
        + (state.totals.read_from_images or 0)
        + (state.totals.cannot_be_read or 0)
    )


def test_D1_a_source_with_no_recorded_inventory_has_no_coverage_and_the_totals_say_not_recorded(
    rig: Rig,
) -> None:
    rig.add()
    rig.repository.write_records(rig.id, "pages", {"pages": {}})
    state = rig.state()
    assert state.sources[0].coverage is None
    assert state.totals.read_as_text is None and state.totals.cannot_be_read is None


def test_D1_a_non_pdf_is_refused_by_its_content_and_nothing_is_kept(rig: Rig) -> None:
    with pytest.raises(SourceRefused) as refused:
        rig.service.add_source(rig.id, "plan.pdf", b"plain text, called a pdf")
    assert str(refused.value) == pdf_pages.NOT_A_PDF
    assert rig.state().sources == [] and rig.repository.list_uploads(rig.id) == []


def test_D1_the_same_file_twice_is_refused_and_names_the_first_source(rig: Rig) -> None:
    rig.add()
    with pytest.raises(SourceRefused, match="already added as S1"):
        rig.service.add_source(rig.id, "again.pdf", fixture(S1_PDF))
    assert [s.id for s in rig.state().sources] == ["S1"]


def test_D1_a_role_change_is_kept_and_survives_a_restart(rig: Rig) -> None:
    rig.add()
    rig.service.set_role(rig.id, "S1", "Reference")
    restarted = DiscoverService(
        rig.repository, rig.runs, switch_on=False, allow_list_path=ALLOW_LIST
    )
    assert restarted.state(rig.id).sources[0].role == "Reference"


def test_D1_an_unknown_role_or_source_changes_nothing(rig: Rig) -> None:
    rig.add()
    with pytest.raises(RoleRefused):
        rig.service.set_role(rig.id, "S1", "Boss")
    with pytest.raises(NoSuchSource):
        rig.service.set_role(rig.id, "S9", "Target")
    assert rig.state().sources[0].role == "As-Is"


def test_D1_a_source_cannot_be_added_or_changed_while_a_run_is_active(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig.add()
    monkeypatch.setattr(rig.runs, "has_active_run", lambda _id: True)
    with pytest.raises(RunInProgress):
        rig.add(S2_PDF)
    with pytest.raises(RunInProgress):
        rig.service.set_role(rig.id, "S1", "Target")
    monkeypatch.undo()
    assert [(s.id, s.role) for s in rig.state().sources] == [("S1", "As-Is")]


def test_S_F6_a_write_that_fails_leaves_no_source_and_no_upload(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = rig.repository.write_records

    def failing(initiative_id: str, name: str, data: Any) -> None:
        if name == "sources":
            raise WriteFailed("records/sources.json", "disk full", retryable=True)
        real(initiative_id, name, data)

    monkeypatch.setattr(rig.repository, "write_records", failing)
    with pytest.raises(WriteFailed):
        rig.add()
    monkeypatch.undo()
    assert rig.state().sources == []  # no source names the upload that was written, so none shows


# --- pages that cannot be read (DIS-05, DIS-06) ---------------------------------------------------


def test_D2_acknowledging_is_refused_when_every_page_can_be_read(rig: Rig) -> None:
    rig.add()
    with pytest.raises(NothingToAcknowledge):
        rig.service.acknowledge_unread(rig.id)
    assert rig.state().unread.acknowledged is False


def test_D2_an_acknowledgement_records_who_and_when_and_lifts_the_block(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    make_unreadable(monkeypatch)
    rig.add()
    rig.confirm_baseline()
    before = rig.state()
    assert before.unread.has_unreadable and before.unread.pages[0].pages == [2, 4]
    assert before.unread.acknowledged is False
    assert before.cannot_start_reason == pipeline.REFUSED_UNREAD
    rig.service.acknowledge_unread(rig.id)
    after = rig.state()
    assert after.unread.acknowledged is True and after.unread.acknowledged_by == "local"
    assert after.unread.acknowledged_at is not None
    assert after.can_start is True and after.cannot_start_reason is None
    stored = rig.store.read_state(rig.id).unread_acknowledged
    assert stored is not None and stored.pages == {"S1": [2, 4]} and stored.by == "local"


def test_D2_an_acknowledgement_does_not_cover_a_page_that_became_unreadable_later(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    make_unreadable(monkeypatch, (1,))
    rig.add()
    rig.service.acknowledge_unread(rig.id)
    monkeypatch.undo()
    make_unreadable(monkeypatch, (1, 3))
    rig.add(MIXED_PDF)  # a second source with pages that cannot be read
    state = rig.state()
    assert state.unread.has_unreadable and state.unread.acknowledged is False


# --- the start rules and the guard texts (D2, R1, R9) ---------------------------------------------


def test_D2_start_is_refused_with_the_reason_for_each_rule_in_order(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert rig.state().cannot_start_reason == pipeline.REFUSED_NO_AS_IS
    rig.add()
    assert rig.state().cannot_start_reason == pipeline.REFUSED_NO_BASELINE
    rig.confirm_baseline()
    assert rig.state().can_start is True
    rig.service.set_role(rig.id, "S1", "Reference")
    assert rig.state().cannot_start_reason == pipeline.REFUSED_NO_AS_IS
    rig.service.set_role(rig.id, "S1", "As-Is")
    rig.put_run("running")
    assert rig.state().cannot_start_reason == pipeline.REFUSED_ACTIVE


def test_D2_start_is_refused_once_the_analysis_completed_or_its_sources_changed(rig: Rig) -> None:
    rig.add()
    rig.confirm_baseline()
    rig.store.mark_complete(rig.id, "assembled", fingerprint="not the fingerprint")
    assert rig.state().cannot_start_reason == pipeline.REFUSED_CHANGED
    for stage in ("linked", "items"):
        rig.store.mark_complete(rig.id, stage)
    assert rig.state().cannot_start_reason == pipeline.REFUSED_COMPLETED


def test_D2_the_reason_in_the_state_is_the_pipelines_own_and_nothing_is_started_by_reading_it(
    rig: Rig,
) -> None:
    rig.add()
    for _ in range(2):
        assert rig.state().cannot_start_reason == rig.service._analysis.refusal(rig.id)
        rig.confirm_baseline()
    assert rig.state().cannot_start_reason is None and rig.runs.list_runs(rig.id).runs == []


def test_A4_a_real_file_with_the_switch_off_gives_the_exact_text_and_claims_no_clearance(
    rig: Rig,
) -> None:
    rig.add("a real looking file.pdf", make_pdf("Some words that are not on the synthetic list."))
    rig.confirm_baseline()
    state = rig.state()
    assert state.sources[0].synthetic is False
    assert state.live_ai is not None
    assert (state.live_ai.allowed, state.live_ai.notice) == (False, None)
    assert (
        state.live_ai.reason == OFF_REASON == "Live AI is off: data-handling clearance not recorded"
    )
    assert state.can_start is False and state.cannot_start_reason == OFF_REASON
    shown = json.dumps(state.model_dump(mode="json"))
    assert "LIVE_AI" not in shown and "switch" not in shown.lower()
    assert "cleared" not in shown.lower() and "approved by" not in shown.lower()


def test_A4_with_the_switch_on_a_real_file_gives_the_notice_and_start_is_allowed(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path, switch_on=True)
    rig.add("a real looking file.pdf", make_pdf("Some words that are not on the synthetic list."))
    rig.confirm_baseline()
    state = rig.state()
    assert state.live_ai is not None and state.live_ai.allowed is True
    assert (state.live_ai.reason, state.live_ai.notice) == (None, ON_NOTICE)
    assert state.can_start is True


def test_A4_a_synthetic_file_alone_needs_no_notice_and_a_damaged_list_counts_no_file_as_synthetic(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path)
    rig.add()
    state = rig.state()
    assert state.live_ai is not None and (state.live_ai.reason, state.live_ai.notice) == (
        None,
        None,
    )
    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    service = DiscoverService(rig.repository, rig.runs, switch_on=False, allow_list_path=broken)
    live_ai = service.state(rig.id).live_ai
    assert live_ai is not None and live_ai.allowed is False and live_ai.reason


def test_D2_the_baseline_and_the_version_frame_holds_now_are_read_through_the_frame_store(
    rig: Rig,
) -> None:
    rig.confirm_baseline("0.1")
    state = rig.state()
    assert (state.baseline.status, state.baseline.confirmed, state.baseline.version) == (
        "confirmed",
        True,
        "0.1",
    )
    rig.maps.write_map(
        rig.id, CapabilityMap(version="0.2", state="draft", mode="generated", nodes=[])
    )
    again = rig.state()
    assert (again.baseline.version, again.baseline.current_version) == ("0.1", "0.2")


def test_D2_a_failed_run_can_be_retried_and_a_running_one_cannot(rig: Rig) -> None:
    rig.add()
    rig.confirm_baseline()
    rig.put_run("failed")
    state = rig.state()
    assert state.screen == "assess" and state.run is not None and state.run.status == "failed"
    assert state.can_start is True and state.can_retry is True
    rig.put_run("running")
    running = rig.state()
    assert running.screen == "running" and running.can_start is False and running.can_retry is False


# --- page images (AIS-17) -------------------------------------------------------------------------


def test_AIS17_a_page_image_is_a_png_drawn_from_the_uploaded_file(rig: Rig) -> None:
    rig.add()
    image = rig.service.page_image(rig.id, "S1", 1)
    assert image.media_type == "image/png" and image.data.startswith(b"\x89PNG\r\n\x1a\n")
    assert len(image.data) > 1000


def test_AIS17_a_page_that_does_not_exist_is_refused_and_a_source_that_does_not_exist_too(
    rig: Rig,
) -> None:
    rig.add()
    pages = rig.state().sources[0].pages
    assert pages is not None
    for page in (0, pages + 1, -3):
        with pytest.raises(NoSuchPage):
            rig.service.page_image(rig.id, "S1", page)
    with pytest.raises(NoSuchSource):
        rig.service.page_image(rig.id, "S7", 1)
    with pytest.raises(NoSuchSource):
        rig.service.page_image(rig.id, "../../x", 1)


def test_AIS17_a_page_that_cannot_be_drawn_is_refused_for_that_page_only(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig.add()

    def broken(data: bytes, page_no: int) -> bytes:
        raise PageNotRendered(page_no)

    monkeypatch.setattr(discover_service, "render_page_png", broken)
    with pytest.raises(PageNotRendered):
        rig.service.page_image(rig.id, "S1", 2)


# --- an analysed initiative (D3) ------------------------------------------------------------------


def _unit(unit_id: str, kind: str, **fields: Any) -> Any:
    return make_unit(id=unit_id, kind=kind, source_id="S1", location="p. 1", **fields)


def seed_analysis(
    rig: Rig, *, completed: tuple[str, ...] = ("assembled", "linked", "items")
) -> None:
    """A small stored analysis: 2 stages, 2 lanes, 4 steps (one rejected by a verifier), 3 flows,
    3 evidence units (one image-read and unchecked, one not placed) and 1 Not Supplied item."""
    made = "prompt:p03.extract_steps@v1"
    rig.store.write_stages(
        rig.id,
        StagesFile(
            stages=[
                StageRecord(
                    id=f"STG-0{n}",
                    temp_id=f"s-{n}",
                    name=f"Stage {n}",
                    name_origin="source wording",
                    basis="Stated",
                    confidence="High",
                    why="w",
                    unit_ids=["EU-S1-001-01"],
                    verification="verified" if n < 3 else "rejected",
                    created_by=made,
                    run_id="run-0001",
                )
                for n in (1, 2, 3)
            ]
        ),
    )
    rig.store.write_lanes(
        rig.id,
        LanesFile(
            lanes=[
                LaneRecord(
                    id=f"LN-0{n}",
                    temp_id=f"l-{n}",
                    name=f"Role {n}",
                    unit_ids=["EU-S1-001-01"],
                    verification="verified",
                    created_by=made,
                    run_id="run-0001",
                )
                for n in (1, 2)
            ]
        ),
    )

    def evidence(unit_id: str, mode: str, l3: str | None) -> Any:
        return _unit(
            unit_id,
            "evidence_unit",
            mode=mode,
            verification="verified" if mode == "text" else "vision_spot_check_pending",
            placement={"l3_id": l3, "l4_ids": [], "map_version": "0.1"} if l3 else None,
        )

    rig.repository.replace_units(
        rig.id,
        "evidence_unit",
        [
            evidence("EU-S1-001-01", "text", "1.1"),
            evidence("EU-S1-001-02", "vision", "1.2"),
            evidence("EU-S1-001-03", "text", None),
        ],
    )

    def step(
        step_id: str, lane: str, stage: str, units: list[str], *, control: bool = False, **more: Any
    ) -> Any:
        return _unit(
            step_id,
            "process_step",
            label=f"Step {step_id}",
            lane_id=lane,
            stage_id=stage,
            variant=None,
            unit_ids=units,
            is_control=control,
            **more,
        )

    rig.repository.replace_units(
        rig.id,
        "process_step",
        [
            step("ST-01", "LN-01", "STG-01", ["EU-S1-001-01"]),
            step("ST-02", "LN-02", "STG-02", ["EU-S1-001-02"], control=True),
            step("ST-03", "LN-01", "STG-02", ["EU-S1-001-03"]),
            step("ST-04", "LN-02", "STG-01", ["EU-S1-001-01"], verification="rejected"),
        ],
    )

    def flow(a: str, b: str) -> Any:
        return _unit(
            f"FL-{a}-{b}",
            "process_flow",
            from_id=a,
            to_id=b,
            flow_kind="stated",
            variant=None,
        )

    rig.repository.replace_units(
        rig.id,
        "process_flow",
        [flow("ST-01", "ST-02"), flow("ST-02", "ST-03"), flow("ST-03", "ST-01")],
    )
    rig.store.write_open_items(
        rig.id,
        OpenItemsFile(
            items=[
                OpenItemRecord(
                    id="NS-01",
                    kind="Not Supplied",
                    name="A form the text names",
                    cited=[CitedUnit(unit_id="EU-S1-001-01", source_id="S1", location="p. 1")],
                    disposition_proposal="Needed",
                    created_by="prompt:p07.derive_open_items@v1",
                    run_id="run-0001",
                ),
            ]
        ),
    )
    for stage in completed:
        rig.store.mark_complete(rig.id, stage, map_version="0.1")  # type: ignore[arg-type]


def test_D3_an_analysed_initiative_carries_the_findings_the_rules_derive(rig: Rig) -> None:
    rig.add()
    seed_analysis(rig)
    state = rig.state()
    findings = state.findings
    assert findings is not None and state.screen == "process_map"
    assert [s.id for s in findings.stages] == ["STG-01", "STG-02"]  # the rejected stage is not used
    assert [lane.id for lane in findings.lanes] == ["LN-01", "LN-02"]
    assert [(h.id, h.from_step, h.to_step) for h in findings.handovers] == [
        ("H1", "ST-01", "ST-02"),
        ("H2", "ST-02", "ST-03"),
    ]
    assert [(b.from_step, b.to_step) for b in findings.backward_flows] == [("ST-03", "ST-01")]
    assert [(c.step_id, c.via) for c in findings.control_points] == [("ST-02", "model")]
    by_id = {step.id: step for step in findings.steps}
    assert by_id["ST-04"].review == "rejected" and by_id["ST-04"].verification == "rejected"
    assert by_id["ST-02"].flags.image_read_unchecked and by_id["ST-02"].needs_review
    assert by_id["ST-03"].outside_the_map is True and by_id["ST-03"].flags.has_open_item
    assert by_id["ST-01"].needs_review is False and by_id["ST-01"].outside_the_map is False
    assert by_id["ST-01"].capability_paths is not None
    assert [(p.l3_id, p.l4_id) for p in by_id["ST-01"].capability_paths or []] == [("1.1", None)]
    assert findings.needs_review == 2  # the rejected step is never counted
    assert [(i.kind, i.id) for i in findings.open_items] == [("Outside the Map", "OM-ST-03")]
    assert (
        findings.open_counts.not_read,
        findings.open_counts.outside_the_map,
        findings.open_counts.total,
    ) == (0, 1, 1)
    assert [step.state for step in state.phase.steps] == ["done", "done", "current", "todo"]


def test_D3_the_not_supplied_items_show_once_the_analysis_found_them_with_their_wording(
    rig: Rig,
) -> None:
    rig.add()
    seed_analysis(rig, completed=("assembled",))
    assert rig.state().mentioned_not_supplied is None  # not found yet: not recorded
    rig.store.mark_complete(rig.id, "items")
    items = rig.state().mentioned_not_supplied
    assert items is not None and len(items) == 1
    item = items[0]
    assert (item.name, item.disposition, item.disposition_is_proposal) == (
        "A form the text names",
        "Needed",
        True,
    )
    assert item.provenance == "Automated"
    assert item.provenance_wording == "Proposed by the model, checked by script"
    assert (item.source_id, item.location) == ("S1", "p. 1")


def test_D3_the_computed_counts_stay_not_recorded_until_the_linking_has_run(rig: Rig) -> None:
    rig.add()
    seed_analysis(rig, completed=("assembled",))
    findings = rig.state().findings
    assert findings is not None
    assert findings.open_counts.outside_the_map is None  # no placements yet: nothing is outside
    assert all(step.outside_the_map is None for step in findings.steps)
    assert findings.open_counts.not_read == 0  # computed from the inventory: a real zero


def test_D3_a_new_frame_version_after_the_links_were_made_marks_the_links_stale(rig: Rig) -> None:
    rig.add()
    rig.confirm_baseline("0.1")
    seed_analysis(rig)
    assert rig.state().stale.stale is False
    rig.maps.write_map(
        rig.id, CapabilityMap(version="0.2", state="draft", mode="generated", nodes=[])
    )
    stale = rig.state().stale
    assert (stale.stale, stale.links_made_against, stale.current_version) == (True, "0.1", "0.2")


def test_D3_a_page_that_failed_extraction_is_a_computed_not_read_item(rig: Rig) -> None:
    rig.add()
    seed_analysis(rig)
    rig.store.put_pages(
        rig.id,
        "S1",
        [
            StoredPage(
                page_no=2,
                mode="text",
                status="not_read",
                reason="Extraction failed after retries.",
                serialiser_version="1",
            )
        ],
    )
    counts = rig.state().findings
    assert counts is not None and counts.open_counts.not_read == 1
    assert ("Not Read", "NR-S1-002") in [(i.kind, i.id) for i in counts.open_items]


# --- the reference initiative (D3, REF-09) --------------------------------------------------------


def make_reference(repo: JsonFileRepository) -> str:
    """A synthetic initiative laid out as the M2 loader stores the reference data."""
    record = repo.create_initiative("Synthetic reference")
    repo.update_initiative(record.id, lambda r: r.model_copy(update={"reference": True}))
    ref = record.id

    def step(step_id: str, lane: str, stage: str, nxt: list[str], variant: str = "CW") -> Any:
        return make_unit(
            id=step_id,
            kind="process_step",
            label=f"Synthetic label {step_id}",
            source_id="1A",
            location="s4",
            excerpt="a quoted control line" if step_id == "CW-01" else "q",
            origin="reference_import",
            created_by="reference_import:v0.8",
            variant=variant,
            lane=lane,
            stage=stage,
            next=nxt,
            unit_ids=None,
            questions=[],
        )

    repo.replace_units(
        ref,
        "process_step",
        [step("CW-01", "RA", "S1", ["CW-02"]), step("CW-02", "PIS", "S2", [])],
    )
    repo.replace_units(
        ref,
        "evidence_unit",
        [
            make_unit(
                id="EU-1A-001-01",
                kind="evidence_unit",
                origin="reference_import",
                created_by="reference_import:v0.8",
                mode="text",
                placement={"l3_id": "C1.1", "l4_ids": [], "tc": None},
            )
        ],
    )
    repo.replace_units(
        ref,
        "open_item",
        [
            make_unit(
                id="NS-1",
                kind="open_item",
                label="A document the deck names",
                origin="reference_import",
                created_by="reference_import:v0.8",
                provenance="Not recorded",
                open_type="Not Supplied",
                disposition="Needed",
            ),
            make_unit(
                id="DF-1",
                kind="open_item",
                label="A difference",
                origin="reference_import",
                created_by="reference_import:v0.8",
                open_type="Difference",
            ),
        ],
    )
    repo.write_records(
        ref, "stages", [{"id": "S1", "n": 1, "name": "One"}, {"id": "S2", "n": 2, "name": "Two"}]
    )
    lanes: list[JsonValue] = [
        {"id": "RA", "name": "Requester", "refs": []},
        {"id": "PIS", "name": "Issuer", "refs": []},
    ]
    repo.write_records(ref, "lanes", {"CW": lanes, "HW": [], "CS": []})
    repo.write_records(ref, "handovers", {"CW": [], "HW": [], "CS": []})
    repo.write_records(
        ref,
        "control_paths",
        {
            "CW": [
                {
                    "id": "CP-1",
                    "name": "A synthetic control path",
                    "ordered": True,
                    "steps": [["a quoted control line", ["1A", "s4"]]],
                    "lines": [["l", ["1A", "s4"]]],
                }
            ],
            "HW": [],
            "CS": [],
        },
    )
    repo.write_records(
        ref,
        "sources",
        {
            "sources": [
                {
                    "id": "1A",
                    "recorded": {"id": "1A", "file": "Synthetic deck.pdf", "pages": "3 slides"},
                    "own_files": [],
                    "slice_of_another_source": False,
                },
                {"id": "CS", "recorded": None, "own_files": [], "slice_of_another_source": True},
            ],
            "roles_matrix_sources": [],
        },
    )
    repo.write_records(ref, "page_coverage", [["s1", "Used", "-"]])
    repo.write_upload(ref, "1A_s001.jpg", b"\xff\xd8\xff\xe0 a synthetic slide", subfolder="pages")
    return ref


def test_D3_the_reference_state_carries_the_findings_with_the_reference_badge_and_nothing_made_up(
    rig: Rig,
) -> None:
    state = rig.service.state(make_reference(rig.repository))
    assert state.reference is True and state.badge == "reference" and state.screen == "process_map"
    assert state.live_ai is None and state.run is None
    assert [(s.id, s.file_name, s.pages, s.pages_recorded, s.coverage) for s in state.sources] == [
        ("1A", "Synthetic deck.pdf", None, "3 slides", None),
        ("CS", None, None, None, None),
    ]
    assert state.sources[1].slice_of_another_source is True
    assert state.totals.pages is None and state.totals.read_as_text is None
    findings = state.findings
    assert findings is not None and findings.variants == ["CW"]
    assert [(h.id, h.from_lane, h.to_lane) for h in findings.handovers] == [("H1", "RA", "PIS")]
    step = findings.steps[0]
    assert step.unit_ids is None and step.is_control is None and step.mode is None
    assert step.capability_paths is None and step.outside_the_map is None
    assert [(c.step_id, c.via, c.path_names) for c in findings.control_points] == [
        ("CW-01", "recorded_path", ["A synthetic control path"])
    ]
    assert findings.open_counts.total is None  # not computed for the reference: Not recorded
    assert findings.flows[0].basis == "Not recorded" and findings.flows[0].kind == "reference"
    ns = state.mentioned_not_supplied
    assert ns is not None and [(i.id, i.disposition, i.provenance) for i in ns] == [
        ("NS-1", "Needed", "Not recorded")
    ]
    assert ns[0].disposition_is_proposal is False


def test_D3_the_reference_initiative_refuses_uploads_roles_acknowledgement_and_analysis(
    rig: Rig,
) -> None:
    ref = make_reference(rig.repository)
    with pytest.raises(ReferenceProtected):
        rig.service.add_source(ref, "x.pdf", fixture(S1_PDF))
    with pytest.raises(ReferenceProtected):
        rig.service.set_role(ref, "1A", "Target")
    with pytest.raises(ReferenceProtected):
        rig.service.acknowledge_unread(ref)
    state = rig.service.state(ref)
    assert state.can_start is False and state.cannot_start_reason == pipeline.REFUSED_REFERENCE


def test_D3_reading_the_reference_never_writes_to_it(rig: Rig) -> None:
    ref = make_reference(rig.repository)
    before = rig.repository.change_marker(ref)
    rig.service.state(ref)
    assert rig.repository.change_marker(ref) == before


def test_AIS17_the_reference_slide_image_is_the_file_the_loader_stored_and_no_other(
    rig: Rig,
) -> None:
    ref = make_reference(rig.repository)
    image = rig.service.page_image(ref, "1A", 1)
    assert image.media_type == "image/jpeg" and image.data.startswith(b"\xff\xd8\xff")
    with pytest.raises(NoSuchPage):
        rig.service.page_image(ref, "1A", 2)
    with pytest.raises(NoSuchPage):
        rig.service.page_image(ref, "CS", 1)  # a slice of another source: no image of its own
    with pytest.raises(NoSuchSource):
        rig.service.page_image(ref, "..", 1)


def test_D3_a_reference_whose_data_was_not_loaded_shows_no_findings_and_invents_none(
    rig: Rig,
) -> None:
    record = rig.repository.create_initiative("Half loaded")
    rig.repository.update_initiative(record.id, lambda r: r.model_copy(update={"reference": True}))
    state = rig.service.state(record.id)
    assert state.reference is True and state.findings is None and state.sources == []
    assert state.mentioned_not_supplied is None


def test_H6_home_gets_a_computed_count_only_once_the_analysis_has_made_the_map(rig: Rig) -> None:
    rig.add()
    assert rig.service.computed_open_item_count(rig.id) is None  # not analysed: Not recorded
    seed_analysis(rig, completed=("assembled",))
    # Built, not linked: Outside the Map cannot be computed yet, Not Read can (a real zero here).
    assert rig.service.computed_open_item_count(rig.id) == 0
    rig.store.mark_complete(rig.id, "linked")
    findings = rig.state().findings
    assert findings is not None and findings.open_counts.total == 1
    assert rig.service.computed_open_item_count(rig.id) == 1


def test_H6_the_reference_initiative_has_no_computed_count(rig: Rig) -> None:
    assert rig.service.computed_open_item_count(make_reference(rig.repository)) is None

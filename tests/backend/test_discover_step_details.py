"""Stories: DIS-15 (the Details of a step: source text or page image, variant, role, stage, basis,
confidence, provenance, capability, flow from and to, checks), DIS-18 (comments), FND-12
(a step with no source statement says "Not stated in source" and gives the reason a person
gave), S-F4 (every unit shows its six fields) and A2 (a relation read from a drawn arrow).
Everything is synthetic."""

import json
import re
from pathlib import Path

import pytest
from pydantic import JsonValue

from ai.verifier_registry import BUILT
from discover.schemas import AddStepBody, StepEditBody
from discover.step_details import CHECK_WORDS, UNKNOWN_CHECK_WORDS, check_sentence
from frame.models import CapabilityMap
from frame.store import MapStore
from repository.models import Unit
from tests.backend.discover_edit_support import analysed, reference
from tests.backend.discover_support import baseline_nodes
from tests.backend.test_discover_service import Rig


@pytest.fixture
def rig(tmp_path: Path) -> Rig:
    return analysed(tmp_path)


def update(rig: Rig, kind: str, unit_id: str, **fields: JsonValue) -> None:
    rig.repository.update_unit(
        rig.id, kind, unit_id, lambda u: Unit.from_json({**u.to_json(), **fields})
    )


def test_DIS15_a_text_step_shows_its_evidence_checks_and_the_words_of_its_provenance(
    rig: Rig,
) -> None:
    update(
        rig, "evidence_unit", "EU-S1-001-01", line_index=3, relation_from_arrow=False, excerpt="Q"
    )
    details = rig.service.step_details(rig.id, "ST-01")
    assert (details.id, details.label, details.variant) == (
        "ST-01",
        "Step ST-01",
        "Not named in source",
    )
    assert (details.lane, details.stage) == ("Role 1", "Stage 1")
    assert (details.basis, details.confidence, details.confidence_source) == (
        "Stated",
        "High",
        None,
    )
    assert details.provenance_text == "Automated" and details.verification == "verified"
    assert details.review == "not_reviewed" and details.review_label == "No Issues Found"
    (evidence,) = details.evidence
    assert (evidence.unit_id, evidence.source_id, evidence.page, evidence.mode) == (
        "EU-S1-001-01",
        "S1",
        1,
        "text",
    )
    assert evidence.source_file is not None and evidence.line_index == 3
    assert evidence.relation_from_arrow is False and evidence.quote == "Q"
    assert [(c.ok, c.text) for c in details.checks] == [
        (True, "Quote found on page 1"),
        (True, "Location matches the source"),
    ]
    assert details.checks_recorded is True and details.roles is None
    assert (details.can_accept, details.can_edit, details.can_reject) == (True, True, True)
    assert (details.can_restore, details.can_reset) == (False, False)
    assert details.page_checks == [] and details.added_reason is None


def test_DIS15_flows_in_and_out_are_chips_and_a_backward_flow_is_listed_as_backward(
    rig: Rig,
) -> None:
    first = rig.service.step_details(rig.id, "ST-01")
    assert [(c.step_id, c.kind, c.added_by_you, c.backward) for c in first.flow_to] == [
        ("ST-02", "stated", False, False)
    ]
    assert [(c.step_id, c.backward) for c in first.flow_from] == [("ST-03", True)]
    assert not any(c.inferred for c in first.flow_to + first.flow_from)  # these are stated flows
    third = rig.service.step_details(rig.id, "ST-03")
    assert [(c.step_id, c.backward) for c in third.flow_to] == [("ST-01", True)]


def test_A2_a_vision_step_carries_the_warning_the_pages_to_check_and_the_arrow_note(
    rig: Rig,
) -> None:
    update(rig, "evidence_unit", "EU-S1-001-02", line_index=2, relation_from_arrow=True)
    update(rig, "process_step", "ST-02", verification="vision_spot_check_pending")
    details = rig.service.step_details(rig.id, "ST-02")
    assert details.provenance_text == "Automated, pending a page check"
    assert details.flags == ["Image Page to Check"] and details.review_label == "Not Reviewed"
    assert details.control_point.value is True and details.control_point.set_by_person is False
    (evidence,) = details.evidence
    assert evidence.mode == "vision" and evidence.relation_from_arrow is True
    texts = [(c.ok, c.text) for c in details.checks]
    assert (True, "Quote found in the transcription of page 1") in texts
    assert (False, "Read from an image, not yet checked by a person") in texts
    assert [(p.source_id, p.page, p.units_to_check, p.checked) for p in details.page_checks] == [
        ("S1", 1, 1, False)
    ]


def test_DIS15_the_capability_paths_are_built_from_the_stored_map_from_the_root(rig: Rig) -> None:
    MapStore(rig.repository).write_map(
        rig.id,
        CapabilityMap(version="0.1", state="confirmed", mode="generated", nodes=baseline_nodes()),
    )
    update(
        rig,
        "evidence_unit",
        "EU-S1-001-01",
        placement={"l3_id": "1.1.1", "l4_ids": ["1.1.1.2"], "map_version": "0.1"},
    )
    details = rig.service.step_details(rig.id, "ST-01")
    assert details.capability_paths == [
        "1 Equipment loans / 1.1 Group 1 / 1.1.1 Capability 1.1 / 1.1.1.2 Sub 1.1.2"
    ]
    assert details.outside_the_map is False
    outside = rig.service.step_details(rig.id, "ST-03")
    assert outside.capability_paths == [] and outside.outside_the_map is True
    assert outside.flags == ["Outside the Map"]


def test_FND12_an_added_step_says_not_stated_in_source_and_gives_the_reason(rig: Rig) -> None:
    details = rig.service.add_step(
        rig.id,
        AddStepBody(
            label="A new step", lane="LN-01", stage="STG-01", reason="Nobody wrote it down"
        ),
    )
    assert details.provenance_text == "Added by you, not stated in source"
    assert details.added_reason == "Nobody wrote it down" and details.evidence == []
    assert details.basis == "Added by You" and details.verification == "verified_by_human"
    assert details.review == "not_reviewed" and details.history == []
    edited = rig.service.edit_step(
        rig.id, details.id, StepEditBody(label="A newer step", reason="Better wording")
    )
    assert edited.provenance_text == "Added by you, not stated in source"  # still a person's step
    assert edited.original_label == "A new step" and edited.added_reason == "Nobody wrote it down"


def test_DIS18_comments_and_history_are_listed_in_order_with_who_and_when(rig: Rig) -> None:
    rig.service.comment_step(rig.id, "ST-01", "First")
    rig.service.review_step(rig.id, "ST-01", "accept", None)
    details = rig.service.comment_step(rig.id, "ST-01", "Second")
    assert [(c.actor, c.text) for c in details.comments] == [
        ("local", "First"),
        ("local", "Second"),
    ]
    assert [h.action for h in details.history] == ["comment", "accept", "comment"]
    assert all(h.actor == "local" and h.at for h in details.history)
    assert details.can_reset is True and details.review_label == "Accepted"


def test_DIS15_a_step_a_verifier_rejected_lists_what_failed_and_offers_no_accept(rig: Rig) -> None:
    update(
        rig,
        "process_step",
        "ST-04",
        flags=[{"kind": "rejected", "verifier": "stage_in_list", "reason": "The stage is unknown"}],
    )
    details = rig.service.step_details(rig.id, "ST-04")
    assert details.checks[0].ok is False
    assert details.checks[0].text == (
        "Failed a check: The stage the step names is not one of the stages found in the sources."
    )
    assert details.flags == []  # a rejected step is never flagged


def test_DIS15_a_reference_step_shows_nothing_made_up_and_its_flows_from_the_derived_ones(
    rig: Rig,
) -> None:
    ref = reference(rig)
    first = rig.service.step_details(ref, "CW-01")
    assert (first.variant, first.lane, first.stage) == ("CW", "Requester", "One")
    assert first.checks == [] and first.checks_recorded is False
    assert first.capability_paths == [] and first.outside_the_map is None
    assert first.roles is None and first.control_point.value is None
    (evidence,) = first.evidence
    assert (evidence.unit_id, evidence.source_id, evidence.page, evidence.mode) == (
        None,
        "1A",
        4,
        None,
    )
    assert (
        evidence.source_file == "Synthetic deck.pdf" and evidence.quote == "a quoted control line"
    )
    assert [(c.step_id, c.kind, c.added_by_you) for c in first.flow_to] == [
        ("CW-02", "reference", False)
    ]
    assert first.control_point.path_names == ["A synthetic control path"]
    second = rig.service.step_details(ref, "CW-02")
    assert [c.step_id for c in second.flow_from] == ["CW-01"] and second.flow_to == []
    assert second.provenance_text == "Automated"  # as this fixture's unit says
    rig.repository.update_unit(
        ref,
        "process_step",
        "CW-02",
        lambda u: Unit.from_json(
            {**u.to_json(), "provenance": "Not recorded", "basis": "Not recorded"}
        ),
    )
    unrecorded = rig.service.step_details(ref, "CW-02")
    assert unrecorded.provenance_text == "Not recorded" and unrecorded.basis == "Not recorded"


# --- O1: the check lines are plain words ----------------------------------------------------------

ROOT = Path(__file__).resolve().parents[2]
SIX_DISCOVER_PROMPTS = (
    "p02.transcribe_page",
    "p03.extract_evidence_units",
    "p03.propose_stages_and_lanes",
    "p03.extract_steps",
    "p06.map_units_to_capabilities",
    "p07.derive_open_items",
    "p12.refine_process",
)
INTERNAL_NAME = re.compile(r"[A-Za-z]+(?:_[A-Za-z0-9]+)+")


def test_DIS15_every_verifier_the_discover_prompts_name_has_a_plain_sentence_for_both_results() -> (
    None
):
    named: set[str] = set()
    for prompt in SIX_DISCOVER_PROMPTS:
        meta = json.loads((ROOT / "prompts" / prompt / "v1" / "meta.json").read_text("utf-8"))
        named.update(meta["verifiers"])
    # The verifiers the Discover code itself reports under (they are in the registry's built list).
    discover_files = [
        path
        for path in (ROOT / "backend" / "ai" / "verifiers").glob("*.py")
        if path.name.startswith("discover_")
        or path.name in {"steps.py", "text.py", "coverage.py", "terms.py", "schema.py"}
    ]
    used = {
        name
        for path in discover_files
        for name in re.findall(r'"([a-z][a-z0-9_]+)"', path.read_text("utf-8"))
        if name in BUILT
    }
    missing = sorted((named | used) - set(CHECK_WORDS))
    assert missing == []
    for name, sentences in CHECK_WORDS.items():
        assert len(sentences) == 2 and all(sentences), name
        assert not any(INTERNAL_NAME.search(sentence) for sentence in sentences), name
        assert check_sentence(name, rejected=True) == sentences[0]
        assert check_sentence(name, rejected=False) == sentences[1]


def test_DIS15_a_check_line_never_carries_a_verifier_name_a_reason_or_an_unknown_name(
    rig: Rig,
) -> None:
    update(
        rig,
        "process_step",
        "ST-04",
        flags=[
            {
                "kind": "rejected",
                "verifier": "low_if_only_unchecked_vision",
                "reason": "the step rests only on image-read units; EU-S1-001-01 not Low",
            },
            {"kind": "rejected", "verifier": "a_check_nobody_described", "reason": "x_y"},
        ],
    )
    texts = [c.text for c in rig.service.step_details(rig.id, "ST-04").checks]
    assert texts[0].startswith("Failed a check: The step rests only on text read from an image")
    assert texts[1] == f"Failed a check: {UNKNOWN_CHECK_WORDS[0]}"
    assert not any(INTERNAL_NAME.search(text) for text in texts)


def test_DIS15_a_review_flag_reads_as_what_to_do_not_as_a_check_name(rig: Rig) -> None:
    update(
        rig,
        "process_step",
        "ST-01",
        flags=[{"kind": "needs_review", "verifier": "order_source_present", "reason": "r"}],
    )
    texts = [c.text for c in rig.service.step_details(rig.id, "ST-01").checks]
    assert any(
        t.startswith("Needs review: The line cited for the order has no sequence word")
        and "Check that the step really comes after" in t
        for t in texts
    )
    assert not any(INTERNAL_NAME.search(text) for text in texts)

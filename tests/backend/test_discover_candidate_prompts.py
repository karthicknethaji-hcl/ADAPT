"""Stories: D2 (analysis: DIS-08, DIS-09, DIS-10, DIS-40, DIS-41). The new prompt versions are run
through the real pipeline with a scripted model, while they are still NOT the active versions in
`prompts/registry.json` (CLAUDE.md rule 5a: a new version goes live only after a live comparison).
A copy of the prompts folder names them active, and the rig reads that copy. Every page and every
reply here is synthetic."""

import json
import shutil
from pathlib import Path
from typing import Any

from repository.models import InitiativeRecord
from tests.backend.discover_support import (
    MIXED_PDF,
    PROMPT_DIR,
    DiscoverRig,
    ScriptedGateway,
    block,
    p02_reply,
    p03_reply,
    unit,
)

LANE_BORROWER = "Borrower"
LANE_STORE = "Store keeper / Issuer"


def candidate_prompts(tmp_path: Path, versions: dict[str, int]) -> Path:
    """A copy of the prompts folder in which the named versions are the active ones."""
    folder = tmp_path / "candidate_prompts"
    shutil.copytree(PROMPT_DIR, folder)
    registry = json.loads((folder / "registry.json").read_text(encoding="utf-8"))
    registry["active"].update(versions)
    (folder / "registry.json").write_text(json.dumps(registry), encoding="utf-8")
    return folder


def lane_block(
    kind: str,
    text: str,
    *,
    lane: str | None = None,
    label: str | None = None,
    from_text: str | None = None,
    to_text: str | None = None,
) -> dict[str, Any]:
    """A version 2 block: the version 1 fields, plus the lane and the label."""
    made = block(kind, text, from_text=from_text, to_text=to_text)
    made["lane"] = lane
    made["label"] = label
    return made


SWIMLANE = p02_reply(
    [
        lane_block("heading", "Equipment loan flow"),
        lane_block("heading", LANE_BORROWER),
        lane_block("heading", LANE_STORE),
        lane_block("diagram_box", "Request an item", lane=LANE_BORROWER),
        lane_block("diagram_box", "Check stock level", lane=LANE_STORE),
        lane_block(
            "connector", "", from_text="Request an item", to_text="Check stock level", label="Yes"
        ),
    ]
)


def rig_with_candidates(tmp_path: Path, gateway: ScriptedGateway) -> DiscoverRig:
    folder = candidate_prompts(
        tmp_path, {"p02.transcribe_page": 2, "p03.extract_evidence_units": 2}
    )
    rig = DiscoverRig(tmp_path, gateway, prompt_dir=folder)
    rig.confirm_baseline()
    rig.add(MIXED_PDF)
    return rig


def test_D2_p02_version_2_keeps_the_lane_and_the_arrow_label_in_the_page_text(
    tmp_path: Path,
) -> None:
    gateway = ScriptedGateway().script("p02.transcribe_page", SWIMLANE)
    rig = rig_with_candidates(tmp_path, gateway)
    run, _ = rig.go(stages=1)
    assert run.status == "completed", run.error
    page = rig.store.read_page_text(rig.id).page("S1", 2)
    assert page is not None and page.serialiser_version == "serialise-2"
    assert [(line.text, line.kind) for line in page.lines] == [
        ("Equipment loan flow", "heading"),
        ("Borrower", "heading"),
        ("Store keeper / Issuer", "heading"),
        ("[Borrower] Request an item", "diagram_box"),
        ("[Store keeper / Issuer] Check stock level", "diagram_box"),
        ("Request an item → Check stock level (Yes)", "connector"),
    ]


def test_D2_a_unit_on_a_swimlane_box_takes_its_lane_as_subject_and_an_arrow_is_a_unit(
    tmp_path: Path,
) -> None:
    units = p03_reply(
        [
            unit("u-1", "S1", 2, "Request an item", subject=LANE_BORROWER, mode="vision"),
            unit("u-2", "S1", 2, "Check stock level", subject=LANE_STORE, mode="vision"),
            unit(
                "u-3",
                "S1",
                2,
                "Request an item → Check stock level (Yes)",
                kind="other",
                mode="vision",
            ),
        ],
        no_content=[("S1", 1, "title page")],
    )
    gateway = (
        ScriptedGateway()
        .script("p02.transcribe_page", SWIMLANE)
        .script("p03.extract_evidence_units", units)
    )
    rig = rig_with_candidates(tmp_path, gateway)
    run, _ = rig.go(units_only=True)
    assert run.status == "completed", run.error
    stored = {u.excerpt: u for u in rig.units()}
    assert set(stored) == {
        "Request an item",
        "Check stock level",
        "Request an item → Check stock level (Yes)",
    }
    assert (stored["Request an item"].model_extra or {})["subject"] == LANE_BORROWER
    assert (stored["Check stock level"].model_extra or {})["subject"] == LANE_STORE
    arrow = stored["Request an item → Check stock level (Yes)"]
    assert (arrow.model_extra or {})["relation_from_arrow"] is True
    assert (arrow.model_extra or {})["subject"] is None
    assert all(u.verification != "rejected" for u in stored.values())


def test_D2_the_units_prompt_is_given_what_the_user_wrote_when_it_takes_the_input(
    tmp_path: Path,
) -> None:
    gateway = (
        ScriptedGateway()
        .script("p02.transcribe_page", SWIMLANE)
        .script(
            "p03.extract_evidence_units", p03_reply([], no_content=[("S1", 1, "t"), ("S1", 2, "d")])
        )
    )
    rig = rig_with_candidates(tmp_path, gateway)

    def with_frame(record: InitiativeRecord) -> InitiativeRecord:
        frame = {
            "inputs": {
                "exercise_about": "Look at how equipment is loaned out",
                "extra_context": "Two kinds: short loan and long loan",
            }
        }
        return record.model_copy(update={"frame": frame})

    rig.repository.update_initiative(rig.id, with_frame)
    rig.go(units_only=True)
    (request,) = gateway.calls("p03.extract_evidence_units")
    assert "Look at how equipment is loaned out" in request.user_text
    assert "short loan and long loan" in request.user_text
    assert "<exercise>" in request.user_text


def test_D2_a_prompt_version_written_before_the_input_is_not_given_the_exercise(
    tmp_path: Path,
) -> None:
    gateway = (
        ScriptedGateway()
        .script("p02.transcribe_page", p02_reply([block("paragraph", "words")]))
        .script(
            "p03.extract_evidence_units", p03_reply([], no_content=[("S1", 1, "t"), ("S1", 2, "d")])
        )
    )
    rig = DiscoverRig(tmp_path, gateway)  # the real registry: version 1 is active
    rig.confirm_baseline()
    rig.add(MIXED_PDF)
    rig.repository.update_initiative(
        rig.id,
        lambda r: r.model_copy(update={"frame": {"inputs": {"exercise_about": "SECRET-ABOUT"}}}),
    )
    run, _ = rig.go(units_only=True)
    assert run.status == "completed", run.error
    (request,) = gateway.calls("p03.extract_evidence_units")
    assert "SECRET-ABOUT" not in request.user_text

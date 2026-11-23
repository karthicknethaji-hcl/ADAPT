"""Stories: A6 (a prompt is read by id from its folder, and the registry names the active version:
AIS-05) and D2 (analysis: DIS-08, DIS-09, DIS-10, DIS-40, DIS-41). The real registry names the new
extraction versions, switched on by Nethaji on 23 Nov 2026 (CLAUDE.md rule 5a). A change here is a
change of which prompt runs, so it is written out and not derived."""

import json
from pathlib import Path

from ai.prompt_loader import PromptLibrary

PROMPTS = Path(__file__).resolve().parents[2] / "prompts"

ACTIVE_EXTRACTION = {
    "p02.transcribe_page": 2,
    "p03.extract_evidence_units": 2,
    "p03.propose_stages_and_lanes": 3,
    "p03.extract_steps": 3,
    "p08.extract_rules": 3,  # switched on by Nethaji on 23 Nov 2026
}


def test_A6_the_registry_names_the_new_extraction_versions_active() -> None:
    registry = json.loads((PROMPTS / "registry.json").read_text(encoding="utf-8"))
    assert {k: registry["active"][k] for k in ACTIVE_EXTRACTION} == ACTIVE_EXTRACTION


def test_A6_every_active_prompt_loads_with_its_fragments_inputs_and_schema() -> None:
    assert PromptLibrary(PROMPTS).check_all() == []


def test_D2_the_new_step_prompt_declares_the_inputs_the_pipeline_offers_it() -> None:
    prompt = PromptLibrary(PROMPTS).load("p03.extract_steps")
    assert prompt.version == 3
    assert {"exercise", "kind_of_work"} <= set(prompt.inputs)
    older = PromptLibrary(PROMPTS).load("p03.extract_steps", 2)
    assert not {"exercise", "kind_of_work"} & set(older.inputs)  # the old version is untouched

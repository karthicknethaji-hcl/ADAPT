"""Stories: A6 (a prompt is read by id from its folder, and the registry names the active version:
AIS-05). The dev script that makes a folder of prompts with the new extraction versions active, so
they can be tried in the app without changing the registry (CLAUDE.md rule 5a)."""

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

from ai.prompt_loader import PromptLibrary

REPO = Path(__file__).resolve().parents[2]


def _script() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "make_candidate_prompts", REPO / "scripts" / "dev" / "make_candidate_prompts.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_A6_the_copy_names_the_new_versions_active_and_the_repository_does_not(
    tmp_path: Path,
) -> None:
    before = (REPO / "prompts" / "registry.json").read_text(encoding="utf-8")
    done = _script().make_candidate_prompts(tmp_path / "candidate")
    assert done == {
        "p02.transcribe_page": 2,
        "p03.extract_evidence_units": 2,
        "p03.propose_stages_and_lanes": 3,
        "p03.extract_steps": 3,
    }
    library = PromptLibrary(tmp_path / "candidate")
    for prompt_id, version in done.items():
        assert library.active_version(prompt_id) == version
    assert (REPO / "prompts" / "registry.json").read_text(encoding="utf-8") == before


def test_A6_every_active_prompt_of_the_copy_loads_and_its_inputs_and_verifiers_are_built(
    tmp_path: Path,
) -> None:
    from ai.verifier_registry import named_by_prompts, not_built

    _script().make_candidate_prompts(tmp_path / "candidate")
    assert PromptLibrary(tmp_path / "candidate").check_all() == []
    # A verifier some other prompt names and nobody has built (p07.draft_workshop_questions) is an
    # old gap; none of the four new versions may name one.
    gaps = not_built(tmp_path / "candidate")
    new_ids = {"p02.transcribe_page", "p03.extract_evidence_units"}
    new_ids |= {"p03.propose_stages_and_lanes", "p03.extract_steps"}
    assert not any(set(ids) & new_ids for ids in gaps.values())
    assert "steps_account_for_units" in named_by_prompts(tmp_path / "candidate")


def test_A6_a_folder_that_is_not_empty_or_a_version_that_does_not_exist_is_refused(
    tmp_path: Path,
) -> None:
    script = _script()
    busy = tmp_path / "busy"
    busy.mkdir()
    (busy / "file.txt").write_text("x", encoding="utf-8")
    with pytest.raises(ValueError, match="not empty"):
        script.make_candidate_prompts(busy)
    with pytest.raises(ValueError, match="no version 9"):
        script.make_candidate_prompts(tmp_path / "other", {"p03.extract_steps": 9})
    with pytest.raises(ValueError, match="inside the prompts folder"):
        script.make_candidate_prompts(REPO / "prompts" / "copy")
    assert not (REPO / "prompts" / "copy").exists()
    registry = json.loads((REPO / "prompts" / "registry.json").read_text(encoding="utf-8"))
    assert registry["active"]["p03.extract_steps"] == 3

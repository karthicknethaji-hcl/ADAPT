"""Stories D4 and A2 for `p08.extract_rules` v3 (23 Nov 2026; DIS-27, AIS-12): the reply
no longer carries `other_reason`, `legal_reference`, `verify_externally` and `question_hint`; the
code sets the two legal marks from the cited units, v2 replies still read, and the check that has
nothing left to verify for v3 is still recorded as run. Recorded replies only; every document is
synthetic."""

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from discover.roles_replies import RulesReply
from discover.stage_rules import VERIFY_EXTERNALLY
from tests.backend.extract_support import (
    AS_IS_UNITS,
    ExtractRig,
    good_rules,
    rules_reply,
)
from tests.backend.legacy_prompts import LEGACY_PROMPT_DIR
from tests.backend.test_discover_pipeline_steps import U_APPROVAL

DROPPED = ("other_reason", "legal_reference", "verify_externally", "question_hint")


def v3_prompts(tmp_path: Path) -> Path:
    """The prompts folder in which p08.extract_rules v3 is the active version."""
    folder = tmp_path / "prompts_v3"
    shutil.copytree(LEGACY_PROMPT_DIR, folder)
    registry = json.loads((folder / "registry.json").read_text(encoding="utf-8"))
    registry["active"]["p08.extract_rules"] = 3
    (folder / "registry.json").write_text(json.dumps(registry), encoding="utf-8")
    return folder


def without_dropped(reply: str) -> str:
    data: dict[str, Any] = json.loads(reply)
    for rule in data["rules"]:
        for name in DROPPED:
            del rule[name]
    return json.dumps(data)


def test_DIS_27_the_reader_takes_a_v2_reply_and_a_v3_reply() -> None:
    v2 = RulesReply.model_validate_json(good_rules())
    v3 = RulesReply.model_validate_json(without_dropped(good_rules()))
    assert v2.rules[0].verify_externally is False and v3.rules[0].verify_externally is None
    assert [r.statement for r in v2.rules] == [r.statement for r in v3.rules]


def test_AIS_12_the_v3_schema_leaves_out_the_four_fields_and_nothing_else() -> None:
    root = Path(__file__).resolve().parents[2] / "prompts" / "p08.extract_rules"
    old = json.loads((root / "v2" / "schema.json").read_text(encoding="utf-8"))
    new = json.loads((root / "v3" / "schema.json").read_text(encoding="utf-8"))
    old_item = old["properties"]["rules"]["items"]
    new_item = new["properties"]["rules"]["items"]
    assert set(old_item["properties"]) - set(new_item["properties"]) == set(DROPPED)
    assert set(old_item["required"]) - set(new_item["required"]) == set(DROPPED)
    for name in new_item["properties"]:
        assert new_item["properties"][name] == old_item["properties"][name]
    meta = json.loads((root / "v3" / "meta.json").read_text(encoding="utf-8"))
    assert "verify_externally_follows_unit" not in meta["verifiers"]


def test_D4_with_v3_the_code_marks_a_rule_from_the_legal_mark_of_the_units_it_cites(
    tmp_path: Path,
) -> None:
    # The same units as the good reply, so every unit is accounted for.
    data = json.loads(good_rules())
    for rule in data["rules"]:
        for name in DROPPED:
            del rule[name]
    rules = json.dumps(data)
    rig = ExtractRig(tmp_path / "rig", rules=[rules], prompt_dir=v3_prompts(tmp_path))
    rig.analyse()
    store = rig.rig.store
    units = store.units(rig.id, "evidence_unit")
    marked = [
        u.model_copy(update={"legal_reference": True}) if u.id == U_APPROVAL else u for u in units
    ]
    store.replace_units(rig.id, "evidence_unit", marked)
    run = rig.run_extract()
    assert run.status == "completed", run.error
    stored = {u.id: u for u in rig.units("rule")}
    approved = next(u for u in stored.values() if U_APPROVAL in (u.model_extra or {})["unit_ids"])
    assert VERIFY_EXTERNALLY in approved.flags
    assert (approved.model_extra or {})["legal_reference"] is True
    other = next(u for u in stored.values() if U_APPROVAL not in (u.model_extra or {})["unit_ids"])
    assert VERIFY_EXTERNALLY not in other.flags
    assert (other.model_extra or {})["legal_reference"] is False
    assert (approved.model_extra or {})["question_hint"] is None


def test_A2_with_v3_the_check_on_a_flag_the_model_did_not_state_does_not_run(
    tmp_path: Path,
) -> None:
    rules = without_dropped(good_rules())
    rig = ExtractRig(tmp_path / "rig", rules=[rules], prompt_dir=v3_prompts(tmp_path))
    run = rig.go()
    assert run.status == "completed", run.error
    # The prompt's own list names the checks that must have run (`ctx.account`); a v3 list that
    # still named the dropped check would leave every rule unverified.
    stored = rig.units("rule")
    assert stored and all(u.verification == "verified" for u in stored)


@pytest.mark.parametrize("name", DROPPED)
def test_A2_with_v3_a_reply_that_still_carries_a_dropped_field_is_refused_by_the_schema(
    tmp_path: Path, name: str
) -> None:
    """The v3 schema forbids extra properties, so a reply in the v2 shape fails and is asked
    again: nothing is repaired."""
    data = json.loads(good_rules())
    for rule in data["rules"]:
        for other in DROPPED:
            if other != name:
                del rule[other]
    rig = ExtractRig(tmp_path / "rig", rules=[json.dumps(data)], prompt_dir=v3_prompts(tmp_path))
    run = rig.go()
    assert run.status != "completed"
    # The first reply was refused and the same part was asked again (the script then ran dry).
    assert len(rig.gateway.calls("p08.extract_rules")) >= 2
    assert rig.units("rule") == []


@pytest.mark.parametrize("version", [2, 3])
def test_A2_a_call_that_proposes_no_rule_still_passes_its_checks_in_v2_and_v3(
    tmp_path: Path, version: int
) -> None:
    """A part of headings and labels has no rule. The check on the legal mark is recorded as run
    even when there is nothing to check, because v2's prompt names it (review of 23 Nov 2026)."""
    only_labels = rules_reply([], not_a_rule=[(unit, "label") for unit in AS_IS_UNITS])
    prompts = v3_prompts(tmp_path) if version == 3 else None
    rig = ExtractRig(tmp_path / "rig", rules=[only_labels], prompt_dir=prompts)
    run = rig.go()
    assert run.status == "completed", run.error
    assert rig.units("rule") == []

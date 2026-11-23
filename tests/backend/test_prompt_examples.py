"""Stories: A6 (a prompt is read by id from its folder: AIS-05), A2 (a quote that is not on the page
is rejected: AIS-08) and D2 (analysis: DIS-08, DIS-09, DIS-40, DIS-41). The worked examples written
into the prompts are tested like any other reply: they fit the schema, they are the same text as the
prompt shows, and they pass the script checks on their own page. A prompt version that is not active
yet is still loaded and checked here, so a mistake in one is found before it is switched on. Every
page here is synthetic."""

import json
from pathlib import Path
from typing import Any

import jsonschema
import pytest

from ai.prompt_loader import PromptLibrary
from ai.verifiers import quote_ok
from ai.verifiers.discover_units import (
    UnitClaim,
    subject_appears_in_page_text,
    variant_appears_in_page_heading,
)
from discover.serialise import Block, serialise_blocks

PROMPTS = Path(__file__).resolve().parents[2] / "prompts"


def _versions() -> list[tuple[str, int]]:
    found: list[tuple[str, int]] = []
    for folder in sorted(PROMPTS.glob("p[0-9][0-9].*/v*")):
        if folder.is_dir() and folder.name[1:].isdigit():
            found.append((folder.parent.name, int(folder.name[1:])))
    return found


@pytest.mark.parametrize(("prompt_id", "version"), _versions())
def test_A6_every_prompt_version_on_disk_loads_and_its_schema_is_valid(
    prompt_id: str, version: int
) -> None:
    prompt = PromptLibrary(PROMPTS).load(prompt_id, version)
    assert prompt.id == prompt_id and prompt.version == version
    jsonschema.Draft7Validator.check_schema(prompt.schema)


def _example(prompt_id: str, version: int) -> dict[str, Any]:
    path = PROMPTS / prompt_id / f"v{version}" / "tests" / "example_reply.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def _prompt_text(prompt_id: str, version: int) -> str:
    return (PROMPTS / prompt_id / f"v{version}" / "prompt.md").read_text(encoding="utf-8")


def _schema(prompt_id: str, version: int) -> dict[str, Any]:
    path = PROMPTS / prompt_id / f"v{version}" / "schema.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


# The page the worked example of p03.extract_evidence_units v2 is about, written as the page text
# the serialiser (p02 version 2, serialise-2) would make from a swimlane transcription.
EXAMPLE_PAGE_BLOCKS = [
    Block("heading", "SHORT LOAN FORM"),
    Block("heading", "Borrower"),
    Block("heading", "Store keeper / Issuer"),
    Block("heading", "Department head"),
    Block("diagram_box", "Request item", lane="Borrower"),
    Block("diagram_box", "Check stock", lane="Store keeper / Issuer"),
    Block("diagram_box", "Item in stock?", lane="Store keeper / Issuer"),
    Block("diagram_box", "Approve loan", lane="Department head"),
    Block("connector", "", from_text="Request item", to_text="Check stock"),
    Block("connector", "", from_text="Item in stock?", to_text="Approve loan", label="Yes"),
    Block("form_field", "Tick here if the item is fragile"),
]


def test_D2_the_units_example_fits_its_schema_and_is_the_text_the_prompt_shows() -> None:
    reply = _example("p03.extract_evidence_units", 2)
    jsonschema.Draft7Validator(_schema("p03.extract_evidence_units", 2)).validate(reply)
    prompt = _prompt_text("p03.extract_evidence_units", 2)
    for unit in reply["units"]:
        assert json.dumps(unit, ensure_ascii=False, separators=(",", ":")) in prompt


def test_D2_the_page_of_the_units_example_is_the_page_text_the_prompt_shows() -> None:
    prompt = _prompt_text("p03.extract_evidence_units", 2)
    page = serialise_blocks(EXAMPLE_PAGE_BLOCKS).text
    assert page in prompt


def test_A2_every_unit_of_the_example_passes_the_script_checks_on_its_own_page() -> None:
    """The example teaches the model what is accepted, so it must itself be accepted."""
    reply = _example("p03.extract_evidence_units", 2)
    text = serialise_blocks(EXAMPLE_PAGE_BLOCKS).text
    for unit in reply["units"]:
        assert quote_ok(unit["quote"], text) == [], unit["quote"]
    claims = [
        UnitClaim(f"u-{n}", u["source_id"], u["location"], u["subject"]) for n, u in _num(reply)
    ]
    assert subject_appears_in_page_text(claims, {("S9", "p. 1"): text}) == []
    variants = [
        UnitClaim(f"u-{n}", u["source_id"], u["location"], u["variant"]) for n, u in _num(reply)
    ]
    assert variant_appears_in_page_heading(variants, {("S9", "p. 1"): text}) == []


def _num(reply: dict[str, Any]) -> list[tuple[int, dict[str, Any]]]:
    return list(enumerate(reply["units"], start=1))


def test_D2_the_example_follows_its_own_rules() -> None:
    units = _example("p03.extract_evidence_units", 2)["units"]
    by_quote = {unit["quote"]: unit for unit in units}
    assert by_quote["Check stock"]["subject"] == "Store keeper / Issuer"
    assert by_quote["Item in stock?"]["kind"] == "condition"
    assert by_quote["Tick here if the item is fragile"]["kind"] == "field"
    arrows = [u for u in units if "→" in u["quote"]]
    assert len(arrows) == 2 and all(u["subject"] is None and u["kind"] == "other" for u in arrows)
    assert {u["variant"] for u in units} == {"SHORT LOAN"}
    assert not any(u["quote"] in {"Borrower", "Department head"} for u in units)


# --- p03.propose_stages_and_lanes version 3 -------------------------------------------------------


def test_D2_the_stages_example_fits_its_schema_and_is_the_text_the_prompt_shows() -> None:
    reply = _example("p03.propose_stages_and_lanes", 3)
    jsonschema.Draft7Validator(_schema("p03.propose_stages_and_lanes", 3)).validate(reply)
    prompt = _prompt_text("p03.propose_stages_and_lanes", 3)
    for item in [*reply["lanes"], *reply["variants"]]:
        assert json.dumps(item, ensure_ascii=False, separators=(",", ":")) in prompt
    path = PROMPTS / "p03.propose_stages_and_lanes" / "v3" / "tests" / "example_units.json"
    for row in json.loads(path.read_text(encoding="utf-8"))["units"]:
        assert json.dumps(row, ensure_ascii=False, separators=(",", ":")) in prompt


def test_A2_the_stages_example_passes_the_lane_and_variant_checks_on_its_own_units() -> None:
    from ai.verifiers.discover_stages import LaneDraft, lane_name_is_substring_of_a_cited_unit
    from ai.verifiers.discover_variants import (
        VariantDraft,
        lane_aliases_are_in_cited_units,
        variant_names_are_unit_variants,
    )

    reply = _example("p03.propose_stages_and_lanes", 3)
    path = PROMPTS / "p03.propose_stages_and_lanes" / "v3" / "tests" / "example_units.json"
    units = json.loads(path.read_text(encoding="utf-8"))["units"]
    quotes = {u["id"]: u["quote"] for u in units}
    subjects = {u["id"]: u["subject"] for u in units}
    variants = {u["id"]: u["variant"] for u in units}
    lanes = [
        LaneDraft(x["temp_id"], x["name"], tuple(x["unit_ids"]), tuple(x["aliases"]))
        for x in reply["lanes"]
    ]
    assert lane_name_is_substring_of_a_cited_unit(lanes, quotes, subjects) == []
    assert lane_aliases_are_in_cited_units(lanes, quotes, subjects) == []
    kinds = [
        VariantDraft(x["temp_id"], x["name"], tuple(x["aliases"]), tuple(x["unit_ids"]))
        for x in reply["variants"]
    ]
    assert variant_names_are_unit_variants(kinds, variants) == []


def test_D2_the_stages_example_follows_its_own_rules() -> None:
    reply = _example("p03.propose_stages_and_lanes", 3)
    names = {lane["name"]: lane for lane in reply["lanes"]}
    assert names["Store keeper"]["aliases"] == ["Issuer"]
    assert "Issuer" not in names  # one role, one lane
    assert not any("borrowers" in lane["name"].lower() for lane in reply["lanes"])  # a group
    assert {v["name"] for v in reply["variants"]} == {"SHORT LOAN", "LONG LOAN"}
    assert not any("slip" in v["name"].lower() for v in reply["variants"])  # a form, not a kind

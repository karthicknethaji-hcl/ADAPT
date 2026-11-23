"""Stage and lane verifiers for p03.propose_stages_and_lanes (M5; spec 05 DIS-08, DIS-09; M5 plan
section 6).

Words only, never meaning: a lane name that is exact words in a cited unit may still be the wrong
role for that step, and a stage named in the source's words may still not be a chapter of the
process. The limit is shown to the user.

Decisions taken here, each [P] (a proposal, not agreed):
- Names are compared as the label verifier compares exact words (`exact_words_in_any`): line breaks
  and repeated spaces ignored, case and spelling kept, whole words only, no cut with an ellipsis.
- [P] A lane name has no minimum length: a role can be two letters. A blank name is rejected.
- [P] A stage whose name_origin is "HCLTech label" is not checked against the units: the name is
  ours, not the source's, so there is nothing to find. `stated_matches_source_wording` is what holds
  that case: an HCLTech label can only be Inferred.
- [P] A cited unit id that is not among the supplied units is left to `id_resolves`; here it simply
  offers no text to match.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from ai.verifiers.findings import Finding
from ai.verifiers.steps import exact_words_in_any
from ai.verifiers.structure import shown

SOURCE_WORDING: Final = "source wording"
HCLTECH_LABEL: Final = "HCLTech label"
MAX_ID_SHOWN: Final = 40


@dataclass(frozen=True)
class StageDraft:
    temp_id: str
    name: str
    #: "source wording" or "HCLTech label".
    name_origin: str
    #: "Stated" or "Inferred".
    basis: str
    unit_ids: tuple[str, ...]


@dataclass(frozen=True)
class LaneDraft:
    temp_id: str
    name: str
    unit_ids: tuple[str, ...]
    #: Other names the source gives the same role ("A / B" is one lane: name A, alias B).
    aliases: tuple[str, ...] = ()


def _cited_texts(unit_ids: Sequence[str], unit_texts: Mapping[str, str]) -> list[str]:
    return [unit_texts[unit_id] for unit_id in unit_ids if unit_id in unit_texts]


def cited_words(
    unit_ids: Sequence[str],
    unit_texts: Mapping[str, str],
    unit_subjects: Mapping[str, str | None] | None = None,
) -> list[str]:
    """The quotes of the cited units and, when subjects are given, their subjects. A box of a
    swimlane diagram has the lane header as its subject, and the header is the source's own word for
    the role even when the box text names nobody (p03.extract_evidence_units version 2)."""
    found = _cited_texts(unit_ids, unit_texts)
    if unit_subjects is not None:
        found.extend(
            subject
            for unit_id in unit_ids
            if (subject := unit_subjects.get(unit_id)) is not None and subject.strip()
        )
    return found


def lane_name_is_substring_of_a_cited_unit(
    lanes: Sequence[LaneDraft],
    unit_texts: Mapping[str, str],
    unit_subjects: Mapping[str, str | None] | None = None,
) -> list[Finding]:
    """A lane is a role written exactly as the source writes it: its name is exact words in at
    least one of the units the lane cites (its quote, or its subject when subjects are given)."""
    found: list[Finding] = []
    for lane in lanes:
        ref = shown(lane.temp_id, MAX_ID_SHOWN)
        if not lane.name.strip():
            found.append(
                Finding("lane_name_is_substring_of_a_cited_unit", "the lane name is blank", ref)
            )
        elif not exact_words_in_any(
            lane.name, cited_words(lane.unit_ids, unit_texts, unit_subjects)
        ):
            found.append(
                Finding(
                    "lane_name_is_substring_of_a_cited_unit",
                    "the lane name is not exact words from any unit the lane cites",
                    ref,
                )
            )
    return found


def stage_source_wording_is_substring_of_a_cited_unit(
    stages: Sequence[StageDraft], unit_texts: Mapping[str, str]
) -> list[Finding]:
    """A stage that says its name is the source's own wording has that name as exact words in at
    least one unit it cites. A stage named with an HCLTech label is not checked here."""
    found: list[Finding] = []
    for stage in stages:
        if stage.name_origin != SOURCE_WORDING:
            continue
        ref = shown(stage.temp_id, MAX_ID_SHOWN)
        if not stage.name.strip():
            found.append(
                Finding(
                    "stage_source_wording_is_substring_of_a_cited_unit",
                    "the stage name is blank",
                    ref,
                )
            )
        elif not exact_words_in_any(stage.name, _cited_texts(stage.unit_ids, unit_texts)):
            found.append(
                Finding(
                    "stage_source_wording_is_substring_of_a_cited_unit",
                    "the stage says its name is the source's wording but the name is not exact "
                    "words from any unit the stage cites",
                    ref,
                )
            )
    return found


def stated_matches_source_wording(stages: Sequence[StageDraft]) -> list[Finding]:
    """The basis is Stated if and only if the name is the source's wording: a stage named in the
    source's words is Stated, and a stage named with an HCLTech label is Inferred."""
    found: list[Finding] = []
    for stage in stages:
        ref = shown(stage.temp_id, MAX_ID_SHOWN)
        if stage.name_origin not in (SOURCE_WORDING, HCLTECH_LABEL):
            found.append(
                Finding(
                    "stated_matches_source_wording",
                    'the name origin is neither "source wording" nor "HCLTech label"',
                    ref,
                )
            )
        elif (stage.basis == "Stated") != (stage.name_origin == SOURCE_WORDING):
            found.append(
                Finding(
                    "stated_matches_source_wording",
                    f"the basis is {stage.basis} but the name origin is {stage.name_origin}; "
                    "Stated goes with source wording and only with it",
                    ref,
                )
            )
    return found

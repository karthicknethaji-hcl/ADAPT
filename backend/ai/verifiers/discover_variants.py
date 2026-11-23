"""Lane aliases and variants (23 Nov 2026; p03.propose_stages_and_lanes version 3; spec 05 DIS-10,
DIS-40).

Words only, never meaning: a variant whose words are in the cited units may still be a heading that
is not a kind of the work, and an alias may still name a different role. The prompt holds those
rules and the limit is shown to the user.

Decisions taken here, each [P] (a proposal, not agreed):
- [P] A lane alias is another name for the SAME role ("A / B" is one lane). It is exact words in a
  quote or a subject of a unit the lane cites, it is not blank, and it is not the name or an alias
  of an earlier lane: one name is one lane. An alias that repeats the lane's own name is harmless.
  An alias that fails is dropped and listed for review; the lane itself is kept, because the
  alias is a second claim and the lane's own name is proven separately.
- [P] A variant is a kind of the work (a type of permit, a type of loan). Its name and each alias
  are word for word inside the `variant` of at least one unit it cites, case and punctuation ignored
  (those units already passed `variant_appears_in_page_heading`). One wording belongs to one
  variant: the later variant that repeats a wording is rejected.
- [P] A rejected variant is simply left out of the list the steps are asked for; the units that
  carry its wording are then treated as applying to every kind.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from ai.verifiers.discover_stages import LaneDraft, cited_words
from ai.verifiers.findings import REVIEW, Finding
from ai.verifiers.steps import exact_words_in_any
from ai.verifiers.structure import shown

MAX_ID_SHOWN = 40
ALIAS_RULE = "lane_aliases_are_in_cited_units"
VARIANT_RULE = "variant_names_are_unit_variants"


@dataclass(frozen=True)
class VariantDraft:
    temp_id: str
    name: str
    aliases: tuple[str, ...]
    unit_ids: tuple[str, ...]


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def variant_key(text: str) -> str:
    """Two writings of a name are the same when their words are: lower case, punctuation ignored."""
    return " ".join(_tokens(text))


def words_inside(words: str, text: str) -> bool:
    """The words of `words` are a run of whole words of `text`, case and punctuation ignored."""
    wanted, have = _tokens(words), _tokens(text)
    if not wanted or len(wanted) > len(have):
        return False
    return any(have[i : i + len(wanted)] == wanted for i in range(len(have) - len(wanted) + 1))


def _alias_problems(
    lanes: Sequence[LaneDraft],
    unit_texts: Mapping[str, str],
    unit_subjects: Mapping[str, str | None],
) -> list[tuple[str, str, str]]:
    """(lane temp id, alias, reason) for each alias that cannot be kept, in lane order."""
    problems: list[tuple[str, str, str]] = []
    owner: dict[str, str] = {}
    for lane in lanes:
        if lane.name.strip():
            owner.setdefault(variant_key(lane.name), lane.temp_id)
    for lane in lanes:
        for alias in lane.aliases:
            key = variant_key(alias)
            holder = owner.get(key)
            if not key:
                problems.append((lane.temp_id, alias, "a lane alias is blank"))
            elif holder is not None and holder != lane.temp_id:
                problems.append(
                    (
                        lane.temp_id,
                        alias,
                        "a lane alias is already the name or an alias of another lane, and one "
                        "name is one lane",
                    )
                )
            elif not exact_words_in_any(
                alias, cited_words(lane.unit_ids, unit_texts, unit_subjects)
            ):
                problems.append(
                    (
                        lane.temp_id,
                        alias,
                        "a lane alias is not exact words from any unit the lane cites",
                    )
                )
            else:
                owner.setdefault(key, lane.temp_id)
    return problems


def lane_aliases_are_in_cited_units(
    lanes: Sequence[LaneDraft],
    unit_texts: Mapping[str, str],
    unit_subjects: Mapping[str, str | None],
) -> list[Finding]:
    """A finding for each alias that cannot be kept: not exact words in a cited unit, blank, or the
    name of another lane. An alias is a second claim about a lane that is otherwise proven, so the
    finding is for review and the lane is kept; `proven_aliases` is what the code then records."""
    return [
        Finding(ALIAS_RULE, reason, shown(lane_id, MAX_ID_SHOWN), REVIEW)
        for lane_id, _, reason in _alias_problems(lanes, unit_texts, unit_subjects)
    ]


def proven_aliases(
    lanes: Sequence[LaneDraft],
    unit_texts: Mapping[str, str],
    unit_subjects: Mapping[str, str | None],
) -> dict[str, tuple[str, ...]]:
    """For each lane (by temp id) the aliases that passed, in the order given, each once."""
    refused = {
        (lane_id, alias) for lane_id, alias, _ in _alias_problems(lanes, unit_texts, unit_subjects)
    }
    kept: dict[str, tuple[str, ...]] = {}
    for lane in lanes:
        seen: set[str] = set()
        good: list[str] = []
        for alias in lane.aliases:
            key = variant_key(alias)
            if (lane.temp_id, alias) in refused or key in seen or key == variant_key(lane.name):
                continue
            seen.add(key)
            good.append(alias)
        kept[lane.temp_id] = tuple(good)
    return kept


def variant_names_are_unit_variants(
    variants: Sequence[VariantDraft], unit_variants: Mapping[str, str | None]
) -> list[Finding]:
    """A variant's name and each alias are word for word inside the variant of a unit it cites, and
    one wording belongs to one variant."""
    found: list[Finding] = []
    claimed: dict[str, str] = {}
    for variant in variants:
        ref = shown(variant.temp_id, MAX_ID_SHOWN)
        if not variant.name.strip():
            found.append(Finding(VARIANT_RULE, "the variant name is blank", ref))
            continue
        wordings = [variant.name, *variant.aliases]
        cited = [
            text
            for unit_id in variant.unit_ids
            if (text := unit_variants.get(unit_id)) is not None and text.strip()
        ]
        if any(not any(words_inside(w, text) for text in cited) for w in wordings):
            found.append(
                Finding(
                    VARIANT_RULE,
                    "a variant name or alias is not written in the variant of any unit it cites",
                    ref,
                )
            )
        elif any(claimed.get(variant_key(w), variant.temp_id) != variant.temp_id for w in wordings):
            found.append(
                Finding(
                    VARIANT_RULE,
                    "a variant wording already belongs to another variant, and one wording is "
                    "one variant",
                    ref,
                )
            )
        else:
            claimed.update({variant_key(w): variant.temp_id for w in wordings})
    return found


__all__ = [
    "ALIAS_RULE",
    "VARIANT_RULE",
    "VariantDraft",
    "lane_aliases_are_in_cited_units",
    "proven_aliases",
    "variant_key",
    "variant_names_are_unit_variants",
    "words_inside",
]

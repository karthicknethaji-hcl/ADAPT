"""Verifiers of the fit-gap (spec 06 DSV-09, DSV-10, DSV-20, DSV-22; prompts p10.classify_fit_gap
and
p12.refine_fitgap). Pure: they read what they are given and return findings, nothing else.

Definitions that no spec gives, taken here and marked [P] (M7 amendment F):

- [P] `unsupported_trigger_is_negative` looks for a negation in the words that are said to show an
  Unsupported line. The list below is ENGLISH ONLY. On text in another language none of its words is
  found, so an Unsupported line cannot pass and is turned into Not Evidenced with a question
  (DSV-10). That is the safe direction: the check can only stop a claim, never make one.
- [P] `gap_type_matches_disposition`: a gap type of "None" goes with Standard Fit, Configurable and
  Not Evidenced and with nothing else; the other two dispositions need a real gap type.
- [P] Words are matched like quotes are everywhere else (`norm`: letters and digits, lower case), so
  a quote with a different line break or curly quote still matches.

A finding names the line (its requirement id) and the rule, never the target document's text.
"""

import re
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from ai.verifiers.findings import Finding
from ai.verifiers.text import norm

#: English words and phrases that say a target cannot or does not do something. [P] English only.
NEGATION_PHRASES: Final = (
    "cannot",
    "can not",
    "can't",
    "does not",
    "doesn't",
    "do not",
    "don't",
    "is not",
    "are not",
    "isn't",
    "aren't",
    "not support",
    "not supported",
    "unsupported",
    "unable",
    "no option",
    "no support",
    "not available",
    "not possible",
    "not provided",
    "not offered",
    "not included",
    "not allowed",
    "not able",
    "never",
    "no way",
)
_WORDS: Final = re.compile(r"[A-Za-z0-9']+")


@dataclass(frozen=True, slots=True)
class FitGapClaim:
    """One line of a reply, as the verifiers read it."""

    ref: str
    req_id: str
    disposition: str
    gap_type: str
    target_unit_ids: Sequence[str]
    trigger_words: Sequence[str]
    question_to_ask: str | None
    search_partial: bool


def _find(name: str, reason: str, ref: str) -> Finding:
    return Finding(name, reason, ref)


def has_negation(text: str) -> bool:
    """True when the text holds one of the negation phrases as whole words (English only)."""
    flat = " ".join(_WORDS.findall(text.lower().replace("’", "'")))
    padded = f" {flat} "
    return any(f" {phrase} " in padded for phrase in NEGATION_PHRASES)


# --- reply-level -------------------------------------------------------------------------------


def every_requirement_has_an_item(
    requirement_ids: Collection[str], item_req_ids: Sequence[str]
) -> list[Finding]:
    """Every requirement sent has a line in the reply."""
    seen = set(item_req_ids)
    return [
        Finding("every_requirement_has_an_item", "a requirement has no line in the reply", rid)
        for rid in sorted(set(requirement_ids) - seen)
    ]


def one_item_per_requirement(item_req_ids: Sequence[str]) -> list[Finding]:
    """No requirement has two lines in the reply."""
    seen: set[str] = set()
    found: list[Finding] = []
    for rid in item_req_ids:
        if rid in seen:
            found.append(
                Finding("one_item_per_requirement", "a requirement has more than one line", rid)
            )
        seen.add(rid)
    return found


# --- per line ----------------------------------------------------------------------------------


def units_are_target_only(
    claims: Sequence[FitGapClaim], target_unit_ids: Collection[str]
) -> list[Finding]:
    """A line cites only units of the target documents (DSV-09: the as-is side is never evidence
    about the target)."""
    found: list[Finding] = []
    for claim in claims:
        if any(unit not in target_unit_ids for unit in claim.target_unit_ids):
            found.append(
                _find(
                    "units_are_target_only",
                    "the line cites a unit that is not from a target document",
                    claim.ref,
                )
            )
    return found


def trigger_words_in_unit(
    claims: Sequence[FitGapClaim], quotes: Mapping[str, str]
) -> list[Finding]:
    """The words that show a disposition are words of a unit the line cites; a line that cites units
    gives words."""
    found: list[Finding] = []
    for claim in claims:
        if claim.disposition == "Not Evidenced" or not claim.target_unit_ids:
            continue
        haystacks = [norm(quotes.get(unit, "")) for unit in claim.target_unit_ids]
        if not claim.trigger_words:
            found.append(
                _find("trigger_words_in_unit", "the line cites units and gives no words", claim.ref)
            )
            continue
        for word in claim.trigger_words:
            if not norm(word) or not any(norm(word) in text for text in haystacks):
                found.append(
                    _find(
                        "trigger_words_in_unit",
                        "a trigger word is not words of a unit the line cites",
                        claim.ref,
                    )
                )
                break
    return found


def unsupported_has_explicit_quote(claims: Sequence[FitGapClaim]) -> list[Finding]:
    """Unsupported cites at least one unit and the words from it (DSV-10, DSV-22)."""
    return [
        _find(
            "unsupported_has_explicit_quote",
            "Unsupported needs a cited unit and the words that show it",
            claim.ref,
        )
        for claim in claims
        if claim.disposition == "Unsupported"
        and (not claim.target_unit_ids or not claim.trigger_words)
    ]


def unsupported_trigger_is_negative(
    claims: Sequence[FitGapClaim], quotes: Mapping[str, str]
) -> list[Finding]:
    """The words of an Unsupported line say, in so many words, that the target cannot or does not do
    it: the cited text holds a negation. English only (module note)."""
    found: list[Finding] = []
    for claim in claims:
        if claim.disposition != "Unsupported" or not claim.trigger_words:
            continue
        shown = [word for word in claim.trigger_words if norm(word)]
        text = " ".join([*shown, *(quotes.get(unit, "") for unit in claim.target_unit_ids)])
        if not shown or not has_negation(text):
            found.append(
                _find(
                    "unsupported_trigger_is_negative",
                    "the cited words do not say the target cannot or does not do it",
                    claim.ref,
                )
            )
    return found


def not_evidenced_cites_nothing(claims: Sequence[FitGapClaim]) -> list[Finding]:
    """Silence cites nothing: Not Evidenced names no unit and gives no words (DSV-22)."""
    return [
        _find("not_evidenced_cites_nothing", "Not Evidenced cites a unit or words", claim.ref)
        for claim in claims
        if claim.disposition == "Not Evidenced" and (claim.target_unit_ids or claim.trigger_words)
    ]


def not_evidenced_has_question(claims: Sequence[FitGapClaim]) -> list[Finding]:
    """Not Evidenced adds a question to the log, so it carries one (DSV-10, DSV-22)."""
    return [
        _find("not_evidenced_has_question", "Not Evidenced gives no question to ask", claim.ref)
        for claim in claims
        if claim.disposition == "Not Evidenced" and not (claim.question_to_ask or "").strip()
    ]


def gap_type_matches_disposition(claims: Sequence[FitGapClaim]) -> list[Finding]:
    """None goes with a fit or with silence; a gap needs a gap type [P]."""
    found: list[Finding] = []
    for claim in claims:
        none = claim.gap_type == "None"
        if (claim.disposition in {"Standard Fit", "Configurable", "Not Evidenced"}) != none:
            found.append(
                _find(
                    "gap_type_matches_disposition",
                    "the gap type does not go with the disposition",
                    claim.ref,
                )
            )
    return found


def search_partial_follows_coverage(claims: Sequence[FitGapClaim], coverage: str) -> list[Finding]:
    """A Not Evidenced line says the search was partial exactly when it was (DSV-20); no other line
    says it."""
    found: list[Finding] = []
    for claim in claims:
        expected = claim.disposition == "Not Evidenced" and coverage == "partial"
        if claim.search_partial != expected:
            found.append(
                _find(
                    "search_partial_follows_coverage",
                    "the line's partial-search mark does not follow the search coverage",
                    claim.ref,
                )
            )
    return found


# --- p12.refine_fitgap ------------------------------------------------------------------------


def units_are_target_only_for_dispositions(
    changes: Sequence[tuple[str, Sequence[str]]], target_unit_ids: Collection[str]
) -> list[Finding]:
    """A proposal that changes a disposition cites only units of the target documents. `changes` is
    (proposal id, the unit ids it cites)."""
    return [
        Finding(
            "units_are_target_only_for_dispositions",
            "the change cites a unit that is not from a target document",
            ref,
        )
        for ref, cited in changes
        if any(unit not in target_unit_ids for unit in cited)
    ]


def evidence_unit_exists_if_present(
    cited: Sequence[tuple[str, Sequence[str]]], all_target_unit_ids: Collection[str]
) -> list[Finding]:
    """A unit a proposal cites exists. A proposal that cites none passes: the unit is optional (the
    line is then labelled as added by the person)."""
    return [
        Finding("evidence_unit_exists_if_present", "a cited unit does not exist", ref)
        for ref, ids in cited
        if any(unit not in all_target_unit_ids for unit in ids)
    ]


__all__ = [
    "NEGATION_PHRASES",
    "FitGapClaim",
    "every_requirement_has_an_item",
    "evidence_unit_exists_if_present",
    "gap_type_matches_disposition",
    "has_negation",
    "not_evidenced_cites_nothing",
    "not_evidenced_has_question",
    "one_item_per_requirement",
    "search_partial_follows_coverage",
    "trigger_words_in_unit",
    "units_are_target_only",
    "units_are_target_only_for_dispositions",
    "unsupported_has_explicit_quote",
    "unsupported_trigger_is_negative",
]

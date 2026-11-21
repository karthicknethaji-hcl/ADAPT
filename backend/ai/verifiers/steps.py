"""Step verifiers (spec 02 section 4.3): label_is_substring_of_cited_unit and order_source_present.

Both work on words, not meaning. A step label can be exact words and still mislead, and a unit can
hold a sequence word without stating the order of these two steps. That is why a doubtful case is
returned as "review" for a person, not rejected, and why the limit is shown to the user."""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from ai.verifiers.findings import REVIEW, Finding

# Exact words are compared with line breaks and repeated spaces ignored (evidence rules), and with
# case and spelling kept: a label is the source's own words, not a normalised form of them.
_ELLIPSIS: Final = re.compile("…|\\.{3}")

# What a cut must not drop: a negation, a condition, a number. A role would need the role list,
# which this verifier does not have, so a dropped role is not detected (a known limit).
_NEGATION: Final = re.compile(
    r"\b(?:not|no|never|none|neither|nor|without|cannot)\b|n['’]t\b",
    re.IGNORECASE,
)
_CONDITION: Final = re.compile(
    r"\b(?:if|when|whenever|where|only|provided|until|before|after|once|while|otherwise|unless|except)\b",
    re.IGNORECASE,
)
_NUMBER: Final = re.compile(r"\d")

_SEQUENCE_CUE: Final = re.compile(
    r"\b(?:then|after|before|next|followed|following|once|first|second|third|fourth|finally|"
    r"prior|subsequently|upon|afterwards|thereafter)\b|\bstep\s*\d+|\bstage\s*\d+|"
    r"→|->|-->|=>|(?:^|\s)\d+\s*[.)]\s",
    re.IGNORECASE,
)


def _tidy(text: str) -> str:
    return " ".join(text.split())


def _cut_findings(dropped: str, ref: str | None, number: int) -> list[Finding]:
    reasons = [
        name
        for name, pattern in (
            ("a negation", _NEGATION),
            ("a condition", _CONDITION),
            ("a number", _NUMBER),
        )
        if pattern.search(dropped)
    ]
    if not reasons:
        return []
    return [
        Finding(
            "label_is_substring_of_cited_unit",
            f"the cut after part {number} of the label drops {', '.join(reasons)}: check that the "
            "meaning is kept",
            ref,
            REVIEW,
        )
    ]


def _fit(parts: Sequence[str], quote: str) -> list[tuple[int, int]] | None:
    """Where each part sits in the quote, in order, or None if the parts do not all fit."""
    spans: list[tuple[int, int]] = []
    position = 0
    for part in parts:
        found = quote.find(part, position)
        if found < 0:
            return None
        spans.append((found, found + len(part)))
        position = found + len(part)
    return spans


def label_is_substring_of_cited_unit(
    label: str, cited_quotes: Sequence[str], *, unit_ref: str | None = None
) -> list[Finding]:
    """A step label is exact words from a cited unit's quote, cut only with an ellipsis. A cut that
    drops a negation, a condition or a number is flagged for review, not rejected."""
    parts = [_tidy(piece) for piece in _ELLIPSIS.split(label) if _tidy(piece)]
    if not parts:
        return [Finding("label_is_substring_of_cited_unit", "the label has no words", unit_ref)]
    for quote in cited_quotes:
        tidy = _tidy(quote)
        spans = _fit(parts, tidy)
        if spans is None:
            continue
        findings: list[Finding] = []
        for number in range(1, len(parts)):
            dropped = tidy[spans[number - 1][1] : spans[number][0]]
            findings.extend(_cut_findings(dropped, unit_ref, number))
        return findings
    return [
        Finding(
            "label_is_substring_of_cited_unit",
            "the label is not exact words from any cited unit",
            unit_ref,
        )
    ]


@dataclass(frozen=True)
class OrderEdge:
    """One stated order: `step_id` follows `follows_step_id`, and `order_unit_id` is the unit that
    says so."""

    step_id: str
    follows_step_id: str
    order_unit_id: str


def order_source_present(
    edges: Sequence[OrderEdge], unit_texts: Mapping[str, str], step_ids: Sequence[str]
) -> list[Finding]:
    """Every order between steps cites a unit that exists and appears to state an order.

    A missing unit or step is rejected. A unit with no sequence word, numbering or connector is
    flagged for review: a transcribed diagram or a layout can state an order without a word, so the
    script cannot reject it."""
    known = set(step_ids)
    found: list[Finding] = []
    for edge in edges:
        if edge.follows_step_id not in known:
            found.append(
                Finding(
                    "order_source_present",
                    f"it follows the step {edge.follows_step_id}, which does not exist",
                    edge.step_id,
                )
            )
        text = unit_texts.get(edge.order_unit_id)
        if text is None:
            found.append(
                Finding(
                    "order_source_present",
                    f"the order cites the unit {edge.order_unit_id}, which does not exist",
                    edge.step_id,
                )
            )
        elif not _SEQUENCE_CUE.search(text):
            found.append(
                Finding(
                    "order_source_present",
                    f"the unit {edge.order_unit_id} has no sequence word, numbering or connector, "
                    "so it may not state an order",
                    edge.step_id,
                    REVIEW,
                )
            )
    return found

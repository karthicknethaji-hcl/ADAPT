"""The question a Not Evidenced line adds to the log (spec 06 DSV-10, DSV-22).

It is its own unit kind (`fitgap_question`, ids FQ-001, ...), not a unit of the clarification list
the
Gaps tab of Discover reads. That list is Discover's and is left exactly as M6 built it (M7 rule 3);
the spec's "one clarification log" is met by the question being stored, listed on the line and
carried to the version record, and the spec change list says the two should be one entity.

A question is made by code from the requirement's own words ("What do the target documents say
about: ..."), or is the model's own `question_to_ask` when it gave one that passed its checks.
Nothing is invented.
"""

from collections.abc import Sequence
from typing import Final

from design import lines
from design.models import KIND_QUESTION, NOT_RECORDED
from discover.findings_edits import next_id
from repository.models import Unit

NAMESPACE: Final = "F"


def question_req(question: Unit) -> str | None:
    value = (question.model_extra or {}).get("req_id")
    return value if isinstance(value, str) else None


def make_question(
    existing: Sequence[Unit], requirement: Unit, text: str, at: str, how: str
) -> Unit:
    """A question for one requirement. `how` says what made it: `deterministic`, `edit` or the
    prompt that asked it."""
    return Unit.from_json(
        {
            "id": next_id("FQ", existing),
            "kind": KIND_QUESTION,
            "label": " ".join(text.split()),
            "source_id": requirement.source_id or NOT_RECORDED,
            "location": requirement.location or NOT_RECORDED,
            "excerpt": "",
            "basis": "Inferred",
            "confidence": "High",
            "provenance": "Automated",
            "verification": "verified",
            "review": "not_reviewed",
            "phase": "design",
            "version": 1,
            "links": [{"kind": "requirement", "id": requirement.id}],
            "flags": [],
            "created_by": f"design:{how}",
            "origin": "live",
            "reviewed_by": None,
            "reviewed_at": None,
            "history": [],
            "namespace": NAMESPACE,
            "req_id": requirement.id,
            "fg_id": lines.fg_id(requirement.id),
            "added_at": at,
        }
    )


def with_questions_for(
    existing: Sequence[Unit], requirement: Unit, text: str, at: str, how: str
) -> list[Unit]:
    """The questions with one for this requirement added, unless it already has one."""
    if any(question_req(q) == requirement.id for q in existing):
        return list(existing)
    return [*existing, make_question(existing, requirement, text, at, how)]


__all__ = ["NAMESPACE", "make_question", "question_req", "with_questions_for"]

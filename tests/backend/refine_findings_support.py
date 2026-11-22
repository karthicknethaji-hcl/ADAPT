"""Support for the tests of Refine with AI on the Roles and RACI tab and on the workshop questions
(M6c): reply builders in the shapes of the two prompts' schemas, and a rig that runs the analysis
and the extraction on synthetic documents and then the refine service over the same repository.
Synthetic data only; recorded replies only."""

from collections.abc import Sequence
from pathlib import Path
from typing import Any

from discover.edit_errors import EditConflict
from discover.findings_refine_service import FindingsRefineService
from discover.findings_refine_store import FindingsRefineState, RefineBody
from discover.findings_service import FindingsService
from tests.backend.discover_support import j
from tests.backend.extract_support import ExtractRig

FROZEN = "Process Map baseline approved. Version 0.1 is frozen. Open version 0.2 to change it."


def roles_proposal(
    op: str, reason: str = "The documents support it.", **fields: Any
) -> dict[str, Any]:
    base: dict[str, Any] = {
        "op": op,
        "row_id": None,
        "role": None,
        "letter": None,
        "evidence_unit_id": None,
        "verb": None,
        "rule_id": None,
        "new_type": None,
        "actors": None,
        "must_have": None,
        "new_role_name": None,
        "comment": None,
        "reason": reason,
    }
    return {**base, **fields}


def questions_proposal(
    op: str, reason: str = "One answer settles both.", **fields: Any
) -> dict[str, Any]:
    base: dict[str, Any] = {
        "op": op,
        "question_ids": [],
        "new_text": None,
        "new_questions": None,
        "new_priority": None,
        "new_batch_group": None,
        "new_position": None,
        "open_item_id": None,
        "reason": reason,
    }
    return {**base, **fields}


def new_question(temp: str, text: str, units: Sequence[str] = ()) -> dict[str, Any]:
    return {
        "temp_id": temp,
        "question": text,
        "why_it_matters": "It changes who signs.",
        "how_answer_helps": "It settles the step.",
        "unit_ids": list(units),
        "open_item_ids": [],
    }


def refine_reply(
    proposals: Sequence[dict[str, Any]],
    message: str = "I have proposed a change.",
    question: str | None = None,
    flags: Sequence[dict[str, str]] = (),
) -> str:
    return j(
        {
            "message": message,
            "needs_clarification": question,
            "proposals": list(proposals),
            "flags": list(flags),
        }
    )


class RefineRig:
    """The analysis and the extraction, completed, and the refine service over the same data."""

    def __init__(
        self,
        tmp_path: Path,
        *,
        roles: Sequence[str] = (),
        questions: Sequence[str] = (),
    ) -> None:
        self.extract = ExtractRig(tmp_path)
        self.extract.gateway.script("p12.refine_roles", *roles)
        self.extract.gateway.script("p12.refine_questions", *questions)
        self.frozen = False
        self.findings = FindingsService(
            self.extract.rig.repository,
            ensure_editable=self._editable,
            open_items_computed=lambda _initiative: [],
        )
        self.service = FindingsRefineService(
            self.extract.rig.repository,
            self.extract.rig.runs,
            self.extract.rig.library,
            self.findings,
            ensure_editable=self._editable,
        )
        self.extract.go()

    def _editable(self, _initiative_id: str) -> None:
        if self.frozen:
            raise EditConflict(FROZEN)

    @property
    def id(self) -> str:
        return self.extract.id

    def ask(
        self, kind: str, text: str = "Please look at this.", ids: list[str] | str = "all"
    ) -> FindingsRefineState:
        """Ask, wait for the run, and read the conversation."""
        body = RefineBody(message=text, ids=ids)  # type: ignore[arg-type]
        started = self.service.start(kind, self.id, body)  # type: ignore[arg-type]
        assert self.extract.rig.runs.wait(self.id, started.run_id, 30), "the run did not end"
        return self.service.state(kind, self.id)  # type: ignore[arg-type]

    def last_proposals(self, state: FindingsRefineState) -> list[Any]:
        message = next(m for m in reversed(state.messages) if m.role == "assistant")
        return list(message.proposals)

    def last_text(self, state: FindingsRefineState) -> str:
        return next(m.text for m in reversed(state.messages) if m.role == "assistant")

    def units(self, kind: str) -> list[Any]:
        return self.extract.rig.repository.list_units(self.id, kind)

"""The Refine with AI API of the Roles and RACI tab and of the workshop questions (M6c; spec 05
DIS-45; spec 02 AIS-18, AIS-19), mirroring the Process Map's Refine routes. `{kind}` is `roles` or
`questions`:

    POST  /api/initiatives/{id}/discover/refine/{kind}                    ask (starts P-12)
    GET   /api/initiatives/{id}/discover/refine/{kind}                    the conversation
    POST  /api/initiatives/{id}/discover/refine/{kind}/proposals/{proposal}/apply
    POST  /api/initiatives/{id}/discover/refine/{kind}/proposals/{proposal}/discard
    POST  /api/initiatives/{id}/discover/refine/{kind}/proposals/{proposal}/undo

The request is `{"message": "...", "ids": ["RC-ST-01", ...] | "all"}`. Every state-changing route
needs the app's own Origin (loopback_guard.py). A refusal is plain text, as for the Process Map's
Refine: 404 for a proposal or initiative that does not exist, 409 when the state does not allow it,
422 when what was sent is not acceptable.
"""

from typing import Literal, cast

from fastapi import APIRouter, Request

from ai.runs import RunRecord
from app.routes.discover_refine import _HANDLED, _fail
from discover.findings_refine_service import FindingsRefineService
from discover.findings_refine_store import FindingsRefineState, RefineBody

router = APIRouter()
Kind = Literal["roles", "questions"]
BASE = "/api/initiatives/{initiative_id}/discover/refine/{kind}"


def _service(request: Request) -> FindingsRefineService:
    return cast(FindingsRefineService, request.app.state.findings_refine)


@router.post(BASE, response_model=RunRecord)
def ask(initiative_id: str, kind: Kind, body: RefineBody, request: Request) -> RunRecord:
    try:
        return _service(request).start(kind, initiative_id, body)
    except _HANDLED as error:
        _fail(error)


@router.get(BASE, response_model=FindingsRefineState)
def conversation(initiative_id: str, kind: Kind, request: Request) -> FindingsRefineState:
    try:
        return _service(request).state(kind, initiative_id)
    except _HANDLED as error:
        _fail(error)


@router.post(BASE + "/proposals/{proposal_id}/apply", response_model=FindingsRefineState)
def apply_proposal(
    initiative_id: str, kind: Kind, proposal_id: str, request: Request
) -> FindingsRefineState:
    try:
        return _service(request).apply(kind, initiative_id, proposal_id)
    except _HANDLED as error:
        _fail(error)


@router.post(BASE + "/proposals/{proposal_id}/discard", response_model=FindingsRefineState)
def discard_proposal(
    initiative_id: str, kind: Kind, proposal_id: str, request: Request
) -> FindingsRefineState:
    try:
        return _service(request).discard(kind, initiative_id, proposal_id)
    except _HANDLED as error:
        _fail(error)


@router.post(BASE + "/proposals/{proposal_id}/undo", response_model=FindingsRefineState)
def undo_proposal(
    initiative_id: str, kind: Kind, proposal_id: str, request: Request
) -> FindingsRefineState:
    try:
        return _service(request).undo(kind, initiative_id, proposal_id)
    except _HANDLED as error:
        _fail(error)

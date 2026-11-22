"""The Refine with AI API of the Fit-Gap and Requirements screen (M7c; spec 06 5.3; spec 02 AIS-18,
AIS-19), mirroring the Refine routes of the findings tabs:

    POST  /api/initiatives/{id}/design/refine                    ask (starts P-12)
    GET   /api/initiatives/{id}/design/refine                    the conversation
    POST  /api/initiatives/{id}/design/refine/proposals/{proposal}/apply
    POST  /api/initiatives/{id}/design/refine/proposals/{proposal}/discard
    POST  /api/initiatives/{id}/design/refine/proposals/{proposal}/undo

The request is `{"message": "...", "ids": ["FG-002", ...] | "all"}`. Every state-changing route
needs
the app's own Origin (loopback_guard.py). A refusal is plain text: 404 for a proposal or initiative
that does not exist, 409 when the state does not allow it, 422 when what was sent is not acceptable.
The router is included only while `design.refine.ENABLED` is true.
"""

from typing import cast

from fastapi import APIRouter, Request

from ai.runs import RunRecord
from app.routes.discover_refine import _HANDLED, _fail
from design.refine import DesignRefine
from design.refine_store import FitGapRefineState, RefineBody

router = APIRouter()
BASE = "/api/initiatives/{initiative_id}/design/refine"


def _service(request: Request) -> DesignRefine:
    return cast(DesignRefine, request.app.state.design_refine)


@router.post(BASE, response_model=RunRecord)
def ask(initiative_id: str, body: RefineBody, request: Request) -> RunRecord:
    try:
        return _service(request).start(initiative_id, body)
    except _HANDLED as error:
        _fail(error)


@router.get(BASE, response_model=FitGapRefineState)
def conversation(initiative_id: str, request: Request) -> FitGapRefineState:
    try:
        return _service(request).state(initiative_id)
    except _HANDLED as error:
        _fail(error)


@router.post(BASE + "/proposals/{proposal_id}/apply", response_model=FitGapRefineState)
def apply_proposal(initiative_id: str, proposal_id: str, request: Request) -> FitGapRefineState:
    try:
        return _service(request).apply(initiative_id, proposal_id)
    except _HANDLED as error:
        _fail(error)


@router.post(BASE + "/proposals/{proposal_id}/discard", response_model=FitGapRefineState)
def discard_proposal(initiative_id: str, proposal_id: str, request: Request) -> FitGapRefineState:
    try:
        return _service(request).discard(initiative_id, proposal_id)
    except _HANDLED as error:
        _fail(error)


@router.post(BASE + "/proposals/{proposal_id}/undo", response_model=FitGapRefineState)
def undo_proposal(initiative_id: str, proposal_id: str, request: Request) -> FitGapRefineState:
    try:
        return _service(request).undo(initiative_id, proposal_id)
    except _HANDLED as error:
        _fail(error)

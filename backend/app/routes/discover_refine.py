"""The Refine with AI API of the Process Map (spec 05 DIS-38; spec 02 AIS-18, AIS-19), mirroring the
Frame Refine's routes, under the Discover prefix:

    POST  /api/initiatives/{id}/discover/refine                             ask (starts P-12)
    GET   /api/initiatives/{id}/discover/refine                              the conversation
    POST  /api/initiatives/{id}/discover/refine/proposals/{proposal}/apply
    POST  /api/initiatives/{id}/discover/refine/proposals/{proposal}/discard
    POST  /api/initiatives/{id}/discover/refine/proposals/{proposal}/undo

The request is `{"message": "...", "scope": {"kind": "steps", "ids": ["ST-01"] | "all"}}`. Every
state-changing route needs the app's own Origin (loopback_guard.py). A refusal is plain text: 404
for a proposal or initiative that does not exist, 409 when the state does not allow it (live AI is
off for this data with the guard's own text, a request is being answered, the proposal was already
settled, the map has moved on, the baseline is frozen), 422 when what was sent is not acceptable
(a blank message, a scope that is not on the map). The run is read by asking the runs API again.
"""

from typing import NoReturn, cast

from fastapi import APIRouter, HTTPException, Request

from ai.runs import RunConflict, RunRecord, RunRefused
from app.routes.discover import _fail as discover_fail
from discover.edit_errors import EditRefused
from discover.errors import DiscoverError
from discover.pipeline import StartRefused
from discover.refine_errors import NoSuchProposal, RefineConflict, RefineRefused
from discover.refine_schemas import RefineBody, RefineState
from discover.refine_service import DiscoverRefineService
from repository.errors import RepositoryError

router = APIRouter()

_HANDLED = (RepositoryError, DiscoverError, RunRefused, RunConflict, StartRefused, EditRefused)


def _service(request: Request) -> DiscoverRefineService:
    return cast(DiscoverRefineService, request.app.state.discover_refine)


def _fail(error: Exception) -> NoReturn:
    """A typed error as an HTTP error. Refine's own refusals first; the rest are the Discover
    routes' (so a refusal the approval adds to the Process Map is worded the same way)."""
    if isinstance(error, RefineConflict):
        raise HTTPException(409, str(error)) from None
    if isinstance(error, RefineRefused):
        raise HTTPException(422, str(error)) from None
    if isinstance(error, NoSuchProposal):
        raise HTTPException(404, str(error)) from None
    discover_fail(error)


@router.post("/api/initiatives/{initiative_id}/discover/refine", response_model=RunRecord)
def ask(initiative_id: str, body: RefineBody, request: Request) -> RunRecord:
    try:
        return _service(request).start(initiative_id, body)
    except _HANDLED as error:
        _fail(error)


@router.get("/api/initiatives/{initiative_id}/discover/refine", response_model=RefineState)
def conversation(initiative_id: str, request: Request) -> RefineState:
    try:
        return _service(request).state(initiative_id)
    except _HANDLED as error:
        _fail(error)


@router.post(
    "/api/initiatives/{initiative_id}/discover/refine/proposals/{proposal_id}/apply",
    response_model=RefineState,
)
def apply_proposal(initiative_id: str, proposal_id: str, request: Request) -> RefineState:
    try:
        return _service(request).apply(initiative_id, proposal_id)
    except _HANDLED as error:
        _fail(error)


@router.post(
    "/api/initiatives/{initiative_id}/discover/refine/proposals/{proposal_id}/discard",
    response_model=RefineState,
)
def discard_proposal(initiative_id: str, proposal_id: str, request: Request) -> RefineState:
    try:
        return _service(request).discard(initiative_id, proposal_id)
    except _HANDLED as error:
        _fail(error)


@router.post(
    "/api/initiatives/{initiative_id}/discover/refine/proposals/{proposal_id}/undo",
    response_model=RefineState,
)
def undo_proposal(initiative_id: str, proposal_id: str, request: Request) -> RefineState:
    try:
        return _service(request).undo(initiative_id, proposal_id)
    except _HANDLED as error:
        _fail(error)

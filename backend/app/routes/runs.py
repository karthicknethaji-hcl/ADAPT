"""The runs API (spec 02 AIS-11 to AIS-13, story A3).

    GET   /api/initiatives/{id}/runs                       every run of the initiative
    GET   /api/initiatives/{id}/runs/{run_id}              one run as it is now (progress)
    POST  /api/initiatives/{id}/runs/{run_id}/cancel       ask a run to stop at its next safe point

There is no route that starts a run: each module adds its own with its own pipeline and inputs (M4
onward). Progress is read by asking again; a screen asks about once a second while a run is active.
The progress stream (server-sent events) is left to M4, where it can be tried through a real screen.

Both GETs only read. The POST changes a run and needs the app's own Origin (loopback_guard.py).
"""

from typing import Final, NoReturn, cast

from fastapi import APIRouter, HTTPException, Request

from ai.runs import RunListing, RunNotActive, RunRecord, RunService
from repository.errors import (
    RecordNotFound,
    RecordUnreadable,
    RepositoryError,
    UnsafeIdentifier,
)

router = APIRouter(prefix="/api/initiatives/{initiative_id}/runs")

NO_SUCH_RUN: Final = "No such run exists. Nothing was changed."


def _service(request: Request) -> RunService:
    return cast(RunService, request.app.state.runs)


def _fail(error: Exception) -> NoReturn:
    """Turn a typed error into an HTTP error. The message names what failed and never repeats a
    rejected value."""
    if isinstance(error, RecordNotFound | UnsafeIdentifier):
        raise HTTPException(404, NO_SUCH_RUN) from None
    if isinstance(error, RunNotActive):
        raise HTTPException(409, str(error)) from None
    if isinstance(error, RecordUnreadable | RepositoryError):
        raise HTTPException(500, str(error)) from None
    raise error


@router.get("", response_model=RunListing)
def list_runs(initiative_id: str, request: Request) -> RunListing:
    try:
        return _service(request).list_runs(initiative_id)
    except RepositoryError as error:
        _fail(error)


@router.get("/{run_id}", response_model=RunRecord)
def get_run(initiative_id: str, run_id: str, request: Request) -> RunRecord:
    try:
        return _service(request).get(initiative_id, run_id)
    except RepositoryError as error:
        _fail(error)


@router.post("/{run_id}/cancel", response_model=RunRecord)
def cancel_run(initiative_id: str, run_id: str, request: Request) -> RunRecord:
    try:
        return _service(request).cancel(initiative_id, run_id)
    except (RunNotActive, RepositoryError) as error:
        _fail(error)

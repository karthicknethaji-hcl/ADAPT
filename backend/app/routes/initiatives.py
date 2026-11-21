"""The initiatives API for Home (spec 03 HOM-03 to HOM-13; M2 change request gap 13).

    GET    /api/initiatives         the list, the unreadable folders and the reference load state
    PATCH  /api/initiatives/{id}    rename
    DELETE /api/initiatives/{id}    delete, with its uploads

The only write a GET makes is the Home index, a derived file that is rebuilt from the initiatives
whenever it is missing or stale. It holds nothing the initiatives do not, so a stray GET cannot
change what the user sees.

PATCH and DELETE are refused by the guard unless they carry the app's own Origin
(loopback_guard.py).
"""

from typing import Final, NoReturn, cast

from fastapi import APIRouter, HTTPException, Request

from app.schemas import (
    DeleteResponse,
    HomeEntry,
    InitiativesResponse,
    ReferenceStatusModel,
    RenameRequest,
)
from app.services.initiatives import (
    InitiativeBusy,
    InitiativeProtected,
    InitiativeService,
    NameRefused,
)
from loaders.reference_status import StatusHolder
from repository.errors import (
    DataFolderUnreadable,
    DeleteFailed,
    RecordNotFound,
    RecordUnreadable,
    RepositoryError,
    UnsafeIdentifier,
    WriteFailed,
)

router = APIRouter(prefix="/api/initiatives")

NO_SUCH_INITIATIVE: Final = "No initiative with that id exists. Nothing was changed."


def _service(request: Request) -> InitiativeService:
    return cast(InitiativeService, request.app.state.initiatives)


def _status(request: Request) -> StatusHolder:
    return cast(StatusHolder, request.app.state.reference_status)


def _fail(error: Exception) -> NoReturn:
    """Turn a typed error into an HTTP error. The message already says what failed and what was
    kept; it never repeats a rejected value."""
    if isinstance(error, NameRefused):
        raise HTTPException(422, str(error)) from None
    if isinstance(error, InitiativeProtected | InitiativeBusy):
        raise HTTPException(409, str(error)) from None
    if isinstance(error, RecordNotFound | UnsafeIdentifier):
        raise HTTPException(404, NO_SUCH_INITIATIVE) from None
    if isinstance(error, DataFolderUnreadable):
        raise HTTPException(
            503, f"Home could not read the data folder. {error} Nothing was changed."
        ) from None
    if isinstance(error, DeleteFailed | WriteFailed):
        raise HTTPException(503 if error.retryable else 500, str(error)) from None
    if isinstance(error, RecordUnreadable | RepositoryError):
        raise HTTPException(500, str(error)) from None
    raise error


@router.get("", response_model=InitiativesResponse)
def list_initiatives(request: Request) -> InitiativesResponse:
    try:
        listing = _service(request).listing()
    except RepositoryError as error:
        _fail(error)
    status = _status(request).get()
    return InitiativesResponse(
        initiatives=listing.entries,
        unreadable=listing.unreadable,
        reference=ReferenceStatusModel(
            state=status.state,
            step=status.step,
            steps_done=status.steps_done,
            steps_total=status.steps_total,
            message=status.message,
            problems=[*status.problems],
        ),
    )


@router.patch("/{initiative_id}", response_model=HomeEntry)
def rename_initiative(initiative_id: str, body: RenameRequest, request: Request) -> HomeEntry:
    try:
        return _service(request).rename(initiative_id, body.name)
    except (NameRefused, InitiativeProtected, RepositoryError) as error:
        _fail(error)


@router.delete("/{initiative_id}", response_model=DeleteResponse)
def delete_initiative(initiative_id: str, request: Request) -> DeleteResponse:
    try:
        leftover = _service(request).delete(initiative_id)
    except (InitiativeProtected, InitiativeBusy, RepositoryError) as error:
        _fail(error)
    return DeleteResponse(deleted=True, leftover=leftover)

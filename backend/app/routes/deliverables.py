"""The API of the Overview, Deliverables, Decide and Deliver screens (M8; spec 07).

    GET   /api/initiatives/{id}/overview       next action, pipeline, counts, decisions, activity
    GET   /api/initiatives/{id}/deliverables   the 14 rows with status, contents and formats
    GET   /api/initiatives/{id}/decide         the business case preview (Upcoming)
    GET   /api/initiatives/{id}/deliver        the roadmap preview (Upcoming)

Every route reads and stores nothing. A refusal is plain text: 404 for an initiative that is not
there, 500 for a file that cannot be read.
"""

from typing import cast

from fastapi import APIRouter, Request

from app.routes.discover import _fail
from deliverables.schemas import DecideState, DeliverablesState, DeliverState, OverviewState
from deliverables.service import DeliverableService
from discover.errors import DiscoverError
from repository.errors import RepositoryError

router = APIRouter()
BASE = "/api/initiatives/{initiative_id}"


def _service(request: Request) -> DeliverableService:
    return cast(DeliverableService, request.app.state.deliverables)


@router.get(f"{BASE}/overview", response_model=OverviewState)
def get_overview(initiative_id: str, request: Request) -> OverviewState:
    try:
        return _service(request).overview(initiative_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.get(f"{BASE}/deliverables", response_model=DeliverablesState)
def get_deliverables(initiative_id: str, request: Request) -> DeliverablesState:
    try:
        return _service(request).state(initiative_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.get(f"{BASE}/decide", response_model=DecideState)
def get_decide(initiative_id: str, request: Request) -> DecideState:
    try:
        return _service(request).decide(initiative_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.get(f"{BASE}/deliver", response_model=DeliverState)
def get_deliver(initiative_id: str, request: Request) -> DeliverState:
    try:
        return _service(request).deliver(initiative_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)

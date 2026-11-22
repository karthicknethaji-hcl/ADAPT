"""The API of Design and validate (M7; spec 06).

    GET   /api/initiatives/{id}/design                       the whole screen's state
    POST  .../design/target            {vendor, product, ...}: save the Target Solution Profile
    POST  .../design/target/pick       {pick_id}: choose a suggested product
    POST  .../design/suggest           ask the model for target suggestions (a run)
    POST  .../design/documents?name=<file>   add one target document (the raw bytes)
    GET   .../design/lines/{req}       Details of a requirement and its fit-gap line
    PATCH .../design/lines/{req}       {reason, disposition?, gap_type?, must_have?, ...}
    POST  .../design/requirements/{req}/delete   {reason?}: remove a requirement and its line
    POST  .../design/fitgap/run        {from_stage?}: run the fit-gap (a run, or none with no target
                                       document)
    POST  .../design/confirm           confirm the fit-gap: freeze a version
    POST  .../design/open-next-version open the next version as a draft

A refusal is plain text: 404 for something that is not there, 409 when the state does not allow it
(frozen, a run going, a gate blocker), 422 when what was sent is not acceptable. Every
state-changing route needs the app's own Origin (loopback_guard.py).
"""

from typing import NoReturn, cast

from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from app.routes.discover import _fail as _discover_fail
from app.routes.discover import _Name, _read_upload
from design.schemas import (
    DeleteBody,
    DesignStateOut,
    LineDetails,
    LineEditBody,
    PickBody,
    RunBody,
    TargetBody,
)
from design.service import DesignService, NoSuchLine
from discover.errors import DiscoverError
from repository.errors import RepositoryError

router = APIRouter()
BASE = "/api/initiatives/{initiative_id}/design"


def _service(request: Request) -> DesignService:
    return cast(DesignService, request.app.state.design)


def _fail(error: Exception) -> NoReturn:
    if isinstance(error, NoSuchLine):
        raise HTTPException(404, str(error)) from None
    _discover_fail(error)


@router.get(BASE, response_model=DesignStateOut)
def get_design(initiative_id: str, request: Request) -> DesignStateOut:
    try:
        return _service(request).state(initiative_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.post(f"{BASE}/target", response_model=DesignStateOut)
def put_target(initiative_id: str, body: TargetBody, request: Request) -> DesignStateOut:
    try:
        return _service(request).set_target(initiative_id, body)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.post(f"{BASE}/target/pick", response_model=DesignStateOut)
def pick_target(initiative_id: str, body: PickBody, request: Request) -> DesignStateOut:
    try:
        return _service(request).pick_suggestion(initiative_id, body.pick_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.post(f"{BASE}/suggest", response_model=DesignStateOut, status_code=202)
def suggest(initiative_id: str, request: Request) -> DesignStateOut:
    try:
        return _service(request).start_suggest(initiative_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)
    except Exception as error:  # RunRefused and RunConflict are mapped by the discover helper
        _fail(error)


@router.post(f"{BASE}/documents", response_model=DesignStateOut, status_code=201)
async def add_document(initiative_id: str, request: Request, name: _Name) -> DesignStateOut:
    data = await _read_upload(request)
    service = _service(request)
    try:
        await run_in_threadpool(service.add_document, initiative_id, name, data)
        return await run_in_threadpool(service.state, initiative_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.get(f"{BASE}/lines/{{req_id}}", response_model=LineDetails)
def get_line(initiative_id: str, req_id: str, request: Request) -> LineDetails:
    try:
        return _service(request).line_details(initiative_id, req_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.patch(f"{BASE}/lines/{{req_id}}", response_model=LineDetails)
def patch_line(
    initiative_id: str, req_id: str, body: LineEditBody, request: Request
) -> LineDetails:
    try:
        return _service(request).edit_line(initiative_id, req_id, body)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.post(f"{BASE}/requirements/{{req_id}}/delete", response_model=DesignStateOut)
def delete_requirement(
    initiative_id: str, req_id: str, body: DeleteBody, request: Request
) -> DesignStateOut:
    service = _service(request)
    try:
        service.delete_requirement(initiative_id, req_id, body.reason)
        return service.state(initiative_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.post(f"{BASE}/fitgap/run", response_model=DesignStateOut, status_code=202)
def run_fitgap(initiative_id: str, body: RunBody, request: Request) -> DesignStateOut:
    try:
        return _service(request).run_fitgap(initiative_id, body.from_stage)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)
    except Exception as error:  # RunRefused and RunConflict are mapped by the discover helper
        _fail(error)


@router.post(f"{BASE}/confirm", response_model=DesignStateOut)
def confirm(initiative_id: str, request: Request) -> DesignStateOut:
    try:
        return _service(request).confirm(initiative_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.post(f"{BASE}/open-next-version", response_model=DesignStateOut)
def open_next_version(initiative_id: str, request: Request) -> DesignStateOut:
    try:
        return _service(request).open_next_version(initiative_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)

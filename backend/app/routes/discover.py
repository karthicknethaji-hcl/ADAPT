"""The Discover API (spec 05; M5 plan section 5).

    GET   /api/initiatives/{id}/discover                           the whole state in one read
    POST  /api/initiatives/{id}/discover/sources?name=<file>       add one PDF (the raw bytes)
    PATCH /api/initiatives/{id}/discover/sources/{source}          change the role of a source
    POST  /api/initiatives/{id}/discover/acknowledge               acknowledge the unread pages
    POST  /api/initiatives/{id}/discover/analyse                   start the analysis run (P-03)
    POST  /api/initiatives/{id}/discover/analyse/retry             run again what did not finish
    GET   /api/initiatives/{id}/discover/extract            can roles, rules and RACI be extracted
    POST  /api/initiatives/{id}/discover/extract            start the extraction run (P-08)
    POST  /api/initiatives/{id}/discover/extract/retry      run the stages that did not finish
    GET   /api/initiatives/{id}/discover/pages/{source}/{page}.png one page, drawn from the file

The Process Map's edit side (M5b; spec 05 DIS-13 to DIS-18), all under the same prefix:
    GET   steps/{step}                     the Details of a step
    POST  steps/{step}/review              {action: accept | reject | restore | reset, note?}
    PATCH steps/{step}                     {label?, lane?, stage?, control_point?, reason}
    POST  steps/{step}/comments            {text}
    POST  steps                            {label, lane, stage, comes_after?, flows_into?, reason}
    POST  flows                            {from_step, to_step}: the state's flows
    POST  flows/remove                     {from_step, to_step, reason?}: the state's flows
    POST  pages/{source}/{page}/check      {confirm}: what Mark This Page as Checked counts or did

Approving the Process Map baseline (M5b; spec 05 DIS-37, R6) and the Not Supplied dispositions:
    POST  approve                  freeze the baseline as the next version (no body)
    POST  versions                 open the next version as a draft (no body)
    PATCH items/{item}             {disposition: Needed | Decide, reason}: a Not Supplied item
While the baseline is approved every edit above is refused with one sentence (409).

A refusal is plain text: 404 for a step or an item that does not exist, 409 when the state does
not allow it (already accepted, already connected, a verifier rejected the step, an analysis is
running, the baseline is approved), 422 when what was sent is not acceptable (an empty reason, a
connection that runs right to left).

Uploads are sent as the raw bytes of the file (no multipart), read up to a size limit and treated as
data: a file is parsed, never run. Every state-changing route needs the app's own Origin
(loopback_guard.py). The two GETs only read: the state changes nothing, and a page is drawn from the
stored file on request and not kept.

A run is read by asking the runs API again (GET /api/initiatives/{id}/runs/{run}); Cancel is its
cancel route. A start that is refused says why in the plain words Start shows when it is disabled,
and starts nothing. The R1 text is the guard's own.

A personal or document text never appears in a URL: the file name travels in a query value and is
cleaned before it is kept, and a page is addressed by a source id and a number.
"""

import re
from typing import Annotated, Final, NoReturn, cast

from fastapi import APIRouter, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool

from ai.runs import RunConflict, RunRecord, RunRefused
from discover.config import MAX_UPLOAD_BYTES
from discover.dispositions import NoSuchItem
from discover.edit_errors import EditConflict, EditRefused, NoSuchStep
from discover.errors import (
    DiscoverError,
    NoSuchSource,
    PageNotRendered,
    RoleRefused,
    SourceRefused,
)
from discover.pipeline import StartRefused
from discover.schemas import (
    AddStepBody,
    CommentBody,
    DiscoverState,
    DispositionBody,
    ExtractState,
    FlowBody,
    FlowOut,
    NotSuppliedItem,
    PageCheckBody,
    PageCheckResult,
    RemoveFlowBody,
    RoleBody,
    StepDetails,
    StepEditBody,
    StepReviewBody,
)
from discover.service import (
    DiscoverRefused,
    DiscoverService,
    NoSuchPage,
)
from repository.errors import (
    RecordNotFound,
    RecordUnreadable,
    RepositoryError,
    UnsafeIdentifier,
    WriteFailed,
)

router = APIRouter()

NO_SUCH_INITIATIVE: Final = "No initiative with that id exists. Nothing was changed."
NO_FILE: Final = "No file was received. Nothing was kept."
MAX_NAME_QUERY: Final = 300
PAGE_NUMBER: Final = re.compile(r"[0-9]{1,6}")

_Name = Annotated[str, Query(max_length=MAX_NAME_QUERY)]


def _service(request: Request) -> DiscoverService:
    return cast(DiscoverService, request.app.state.discover)


#: What was missing, by the repository's own word for it (M5 review, finding 12): the message says
#: which thing it was, never "initiative" for a step or a file. No id or document text is echoed.
_MISSING_TEXT: Final = {
    "initiative": NO_SUCH_INITIATIVE,
    "unit": "No step, flow or evidence unit with that id exists. Nothing was changed.",
    "upload": "No such uploaded file exists. Nothing was changed.",
    "run": "No such run exists. Nothing was changed.",
}


def _not_found_text(error: RecordNotFound | UnsafeIdentifier) -> str:
    if isinstance(error, RecordNotFound):
        return _MISSING_TEXT.get(
            error.what, f"No {error.what} with that id exists. Nothing was changed."
        )
    if error.what == "initiative id":  # an id that cannot name an initiative names none
        return NO_SUCH_INITIATIVE
    return f"The {error.what} is not valid. Nothing was changed."


def _fail(error: Exception) -> NoReturn:
    """A typed error as an HTTP error. The message already says what failed and what was kept, and
    never repeats a document's text."""
    if isinstance(error, EditConflict):
        raise HTTPException(409, str(error)) from None
    if isinstance(error, SourceRefused | RoleRefused | EditRefused):
        raise HTTPException(422, str(error)) from None
    if isinstance(error, DiscoverRefused | StartRefused | RunRefused | RunConflict):
        raise HTTPException(409, str(error)) from None
    if isinstance(error, NoSuchSource | NoSuchPage | PageNotRendered | NoSuchStep | NoSuchItem):
        raise HTTPException(404, str(error)) from None
    if isinstance(error, RecordNotFound | UnsafeIdentifier):
        raise HTTPException(404, _not_found_text(error)) from None
    if isinstance(error, WriteFailed):
        raise HTTPException(503 if error.retryable else 500, str(error)) from None
    if isinstance(error, RecordUnreadable | RepositoryError | DiscoverError):
        raise HTTPException(500, str(error)) from None
    raise error


async def _read_upload(request: Request) -> bytearray:
    """The request body, up to the size limit. A larger file is refused as it arrives. The chunks
    go into ONE buffer, handed on as it is: the file is never copied again into a second `bytes` of
    the same size (M5 review, finding 6; a file may be 200 MB)."""
    received = bytearray()
    async for chunk in request.stream():
        received.extend(chunk)
        if len(received) > MAX_UPLOAD_BYTES:
            raise HTTPException(
                413,
                f"The file is larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB. "
                "It was not added.",
            )
    if not received:
        raise HTTPException(422, NO_FILE)
    return received


@router.get("/api/initiatives/{initiative_id}/discover", response_model=DiscoverState)
def get_discover(initiative_id: str, request: Request) -> DiscoverState:
    try:
        return _service(request).state(initiative_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.post(
    "/api/initiatives/{initiative_id}/discover/sources",
    response_model=DiscoverState,
    status_code=201,
)
async def add_source(initiative_id: str, request: Request, name: _Name) -> DiscoverState:
    data = await _read_upload(request)
    service = _service(request)
    try:
        # Reading a PDF page by page is slow work: it runs off the event loop, so polling and
        # Cancel on every other initiative are not held up while it runs.
        await run_in_threadpool(service.add_source, initiative_id, name, data)
        return await run_in_threadpool(service.state, initiative_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.patch(
    "/api/initiatives/{initiative_id}/discover/sources/{source_id}",
    response_model=DiscoverState,
)
def change_role(
    initiative_id: str, source_id: str, body: RoleBody, request: Request
) -> DiscoverState:
    service = _service(request)
    try:
        service.set_role(initiative_id, source_id, body.role)
        return service.state(initiative_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.post("/api/initiatives/{initiative_id}/discover/acknowledge", response_model=DiscoverState)
def acknowledge(initiative_id: str, request: Request) -> DiscoverState:
    service = _service(request)
    try:
        service.acknowledge_unread(initiative_id)
        return service.state(initiative_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.post("/api/initiatives/{initiative_id}/discover/analyse", response_model=RunRecord)
def analyse(initiative_id: str, request: Request) -> RunRecord:
    try:
        return _service(request).start_analysis(initiative_id)
    except (RepositoryError, DiscoverError, StartRefused, RunRefused, RunConflict) as error:
        _fail(error)


@router.post("/api/initiatives/{initiative_id}/discover/analyse/retry", response_model=RunRecord)
def retry(initiative_id: str, request: Request) -> RunRecord:
    try:
        return _service(request).retry(initiative_id)
    except (RepositoryError, DiscoverError, StartRefused, RunRefused, RunConflict) as error:
        _fail(error)


@router.get("/api/initiatives/{initiative_id}/discover/extract", response_model=ExtractState)
def get_extract(initiative_id: str, request: Request) -> ExtractState:
    try:
        return _service(request).extract_state(initiative_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.post("/api/initiatives/{initiative_id}/discover/extract", response_model=RunRecord)
def extract(initiative_id: str, request: Request) -> RunRecord:
    try:
        return _service(request).start_extract(initiative_id)
    except (RepositoryError, DiscoverError, StartRefused, RunRefused, RunConflict) as error:
        _fail(error)


@router.post("/api/initiatives/{initiative_id}/discover/extract/retry", response_model=RunRecord)
def retry_extract(initiative_id: str, request: Request) -> RunRecord:
    try:
        return _service(request).retry_extract(initiative_id)
    except (RepositoryError, DiscoverError, StartRefused, RunRefused, RunConflict) as error:
        _fail(error)


@router.get("/api/initiatives/{initiative_id}/discover/pages/{source_id}/{page}.png")
def get_page(initiative_id: str, source_id: str, page: str, request: Request) -> Response:
    if not PAGE_NUMBER.fullmatch(page) or int(page) < 1:
        raise HTTPException(404, str(NoSuchPage()))
    try:
        image = _service(request).page_image(initiative_id, source_id, int(page))
    except (RepositoryError, DiscoverError) as error:
        _fail(error)
    return Response(
        content=image.data,
        media_type=image.media_type,
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"},
    )


# --- the Process Map's edit side (M5b) -----------------------------------------------------------


@router.get("/api/initiatives/{initiative_id}/discover/steps/{step_id}", response_model=StepDetails)
def get_step(initiative_id: str, step_id: str, request: Request) -> StepDetails:
    try:
        return _service(request).step_details(initiative_id, step_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.post(
    "/api/initiatives/{initiative_id}/discover/steps/{step_id}/review",
    response_model=StepDetails,
)
def review_step(
    initiative_id: str, step_id: str, body: StepReviewBody, request: Request
) -> StepDetails:
    try:
        return _service(request).review_step(initiative_id, step_id, body.action, body.note)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.patch(
    "/api/initiatives/{initiative_id}/discover/steps/{step_id}", response_model=StepDetails
)
def edit_step(
    initiative_id: str, step_id: str, body: StepEditBody, request: Request
) -> StepDetails:
    try:
        return _service(request).edit_step(initiative_id, step_id, body)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.post(
    "/api/initiatives/{initiative_id}/discover/steps/{step_id}/comments",
    response_model=StepDetails,
)
def comment_step(
    initiative_id: str, step_id: str, body: CommentBody, request: Request
) -> StepDetails:
    try:
        return _service(request).comment_step(initiative_id, step_id, body.text)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.post(
    "/api/initiatives/{initiative_id}/discover/steps",
    response_model=StepDetails,
    status_code=201,
)
def add_step(initiative_id: str, body: AddStepBody, request: Request) -> StepDetails:
    try:
        return _service(request).add_step(initiative_id, body)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.post("/api/initiatives/{initiative_id}/discover/flows", response_model=list[FlowOut])
def connect_steps(initiative_id: str, body: FlowBody, request: Request) -> list[FlowOut]:
    try:
        return _service(request).connect_steps(initiative_id, body.from_step, body.to_step)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.post("/api/initiatives/{initiative_id}/discover/flows/remove", response_model=list[FlowOut])
def disconnect_steps(initiative_id: str, body: RemoveFlowBody, request: Request) -> list[FlowOut]:
    try:
        return _service(request).disconnect_steps(
            initiative_id, body.from_step, body.to_step, body.reason
        )
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.post(
    "/api/initiatives/{initiative_id}/discover/pages/{source_id}/{page}/check",
    response_model=PageCheckResult,
)
def check_page(
    initiative_id: str, source_id: str, page: str, body: PageCheckBody, request: Request
) -> PageCheckResult:
    if not PAGE_NUMBER.fullmatch(page) or int(page) < 1:
        raise HTTPException(404, str(NoSuchPage()))
    try:
        return _service(request).check_page(
            initiative_id, source_id, int(page), confirm=body.confirm
        )
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


# --- approving the baseline, the next version, the dispositions (M5b) ----------------------------


@router.post("/api/initiatives/{initiative_id}/discover/approve", response_model=DiscoverState)
def approve_baseline(initiative_id: str, request: Request) -> DiscoverState:
    try:
        return _service(request).approve_baseline(initiative_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.post("/api/initiatives/{initiative_id}/discover/versions", response_model=DiscoverState)
def open_next_version(initiative_id: str, request: Request) -> DiscoverState:
    try:
        return _service(request).open_next_version(initiative_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.patch(
    "/api/initiatives/{initiative_id}/discover/items/{item_id}", response_model=NotSuppliedItem
)
def edit_item(
    initiative_id: str, item_id: str, body: DispositionBody, request: Request
) -> NotSuppliedItem:
    try:
        return _service(request).edit_item(initiative_id, item_id, body)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)

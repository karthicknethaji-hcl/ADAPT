"""The Frame API (spec 04; M4 plan section 5).

    POST  /api/initiatives                              create with the form (FRM-01 to FRM-05)
    POST  /api/initiatives/import                       create from a supplied workbook (FRM-06)
    GET   /api/initiatives/{id}/frame                   the whole Frame state in one read
    POST  /api/initiatives/{id}/frame/generate          save the form and start the P-04 run
    POST  /api/initiatives/{id}/frame/import            keep a supplied workbook on this initiative
    POST  /api/frame/import/check                       what a workbook holds; nothing is kept
    GET   /api/frame/import-template.xlsx               the import template
    POST  /api/initiatives/{id}/frame/nodes             add an item (FRM-17)
    PATCH /api/initiatives/{id}/frame/nodes/{node}      edit an item
    POST  /api/initiatives/{id}/frame/nodes/{node}/move
    POST  /api/initiatives/{id}/frame/nodes/{node}/remove
    POST  /api/initiatives/{id}/frame/baseline          confirm the baseline (FRM-18)
    POST  /api/initiatives/{id}/frame/versions          open the next version (FRM-19)
    POST  /api/initiatives/{id}/frame/refine            ask Refine with AI (starts the P-12 run)
    POST  /api/initiatives/{id}/frame/refine/proposals/{proposal}/apply | /discard | /undo
    GET   /api/initiatives/{id}/frame/export.xlsx       the Excel download (FRM-21)
    GET   /api/initiatives/{id}/frame/export.pdf        the PDF download (FRM-21, DR-1)

Uploads are sent as the raw bytes of the file (no multipart), read up to a size limit, and
treated as data. Every state-changing route needs the app's own Origin (loopback_guard.py).
"""

from typing import Annotated, Final, NoReturn, cast

from fastapi import APIRouter, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

from ai.runs import RunConflict, RunRecord, RunRefused
from app.schemas import HomeEntry
from app.services.initiatives import InitiativeService
from frame.errors import (
    FrameError,
    ImportRefused,
    MapExists,
    MapFrozen,
    MapNotFrozen,
    NoSuchMap,
    NoSuchProposal,
    NothingToConfirm,
    ProposalRefused,
    ReasonRefused,
    ReasonRequired,
    RefineRequestRefused,
    StructureRefused,
)
from frame.inputs import FormRefused
from frame.models import FrameInputs
from frame.schemas import (
    AddBody,
    EditBody,
    FormBody,
    FrameState,
    ImportCheck,
    MapView,
    MoveBody,
    RefineBody,
    RemoveBody,
)
from frame.service import FrameService
from frame.tree import TreeError
from frame.workbook import MAX_IMPORT_BYTES
from repository.errors import (
    RecordNotFound,
    RecordUnreadable,
    RepositoryError,
    UnsafeIdentifier,
    WriteFailed,
)

router = APIRouter()

NO_SUCH_INITIATIVE: Final = "No initiative with that id exists. Nothing was changed."
XLSX_TYPE: Final = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
PDF_TYPE: Final = "application/pdf"
MAX_NAME_QUERY: Final = 300

_Name = Annotated[str, Query(max_length=MAX_NAME_QUERY)]


def _service(request: Request) -> FrameService:
    return cast(FrameService, request.app.state.frame)


def _initiatives(request: Request) -> InitiativeService:
    return cast(InitiativeService, request.app.state.initiatives)


def _fail(error: Exception) -> NoReturn:
    """A typed error as an HTTP error. The message already says what failed and what was kept, and
    never repeats a document's text."""
    if isinstance(error, FormRefused):
        raise HTTPException(422, str(error)) from None
    if isinstance(error, ImportRefused):
        raise HTTPException(422, str(error)) from None
    if isinstance(
        error,
        TreeError | StructureRefused | ReasonRequired | ReasonRefused | RefineRequestRefused,
    ):
        raise HTTPException(422, str(error)) from None
    if isinstance(error, MapExists | MapFrozen | MapNotFrozen | NothingToConfirm | RunConflict):
        raise HTTPException(409, str(error)) from None
    if isinstance(error, RunRefused | ProposalRefused):
        raise HTTPException(409, str(error)) from None
    if isinstance(error, NoSuchMap | NoSuchProposal):
        raise HTTPException(404, str(error)) from None
    if isinstance(error, RecordNotFound | UnsafeIdentifier):
        raise HTTPException(404, NO_SUCH_INITIATIVE) from None
    if isinstance(error, WriteFailed):
        raise HTTPException(503 if error.retryable else 500, str(error)) from None
    if isinstance(error, RecordUnreadable | RepositoryError | FrameError):
        raise HTTPException(500, str(error)) from None
    raise error


def _refused(error: FormRefused) -> JSONResponse:
    """A form refusal carries the field, so the screen can show it under the right label."""
    return JSONResponse({"detail": str(error), "field": error.field}, status_code=422)


async def _read_upload(request: Request) -> bytes:
    """The request body, up to the size limit. A larger file is refused as it arrives."""
    received = bytearray()
    async for chunk in request.stream():
        received.extend(chunk)
        if len(received) > MAX_IMPORT_BYTES:
            raise HTTPException(
                413,
                f"The file is larger than {MAX_IMPORT_BYTES // (1024 * 1024)} MB. "
                "Nothing was kept.",
            )
    if not received:
        raise HTTPException(422, "No file was received. Nothing was kept.")
    return bytes(received)


def _file_name(raw: str) -> str:
    # The query string was decoded once by the framework; decoding again would change a name that
    # holds a percent sign. Control characters never reach the stored name.
    cleaned = "".join(ch for ch in raw if ch.isprintable())
    return cleaned.replace("\\", "/").rsplit("/", 1)[-1][:200] or "model.xlsx"


# --- the form and the run -----------------------------------------------------------------------


@router.post("/api/initiatives", response_model=HomeEntry, status_code=201)
def create_initiative(body: FormBody, request: Request) -> HomeEntry | JSONResponse:
    try:
        record = _service(request).create_initiative(
            body.mode, body.name, body.industry, body.inputs()
        )
        return _initiatives(request).entry(record.id)
    except FormRefused as error:
        return _refused(error)
    except RepositoryError as error:
        _fail(error)


@router.get("/api/initiatives/{initiative_id}/frame", response_model=FrameState)
def get_frame(initiative_id: str, request: Request) -> FrameState:
    try:
        return _service(request).state(initiative_id)
    except (RepositoryError, FrameError) as error:
        _fail(error)


@router.post("/api/initiatives/{initiative_id}/frame/generate", response_model=RunRecord)
def generate(initiative_id: str, body: FormBody, request: Request) -> RunRecord | JSONResponse:
    try:
        return _service(request).start_generation(
            initiative_id, body.name, body.industry, body.inputs()
        )
    except FormRefused as error:
        return _refused(error)
    except (RepositoryError, FrameError, RunRefused, RunConflict) as error:
        _fail(error)


# --- importing ----------------------------------------------------------------------------------


@router.post("/api/frame/import/check", response_model=ImportCheck)
async def check_import(request: Request) -> ImportCheck:
    data = await _read_upload(request)
    # Parsing a workbook is slow work: it runs off the event loop, so polling and Cancel on every
    # other initiative are not held up while it runs.
    checked = await run_in_threadpool(_service(request).check_import, data)
    return checked[1]


@router.get("/api/frame/import-template.xlsx")
def import_template(request: Request) -> Response:
    return Response(
        content=_service(request).import_template(),
        media_type=XLSX_TYPE,
        headers={"Content-Disposition": 'attachment; filename="capability-model-template.xlsx"'},
    )


@router.post("/api/initiatives/import", response_model=HomeEntry, status_code=201)
async def create_by_import(
    request: Request, name: _Name, industry: _Name, filename: _Name = "model.xlsx"
) -> HomeEntry | JSONResponse:
    data = await _read_upload(request)
    service = _service(request)
    try:
        # Read once and checked before anything is created, so a refused file leaves no
        # initiative behind and the file is not parsed a second time.
        checked = await run_in_threadpool(service.read_import, data)
        if not checked.ok:
            raise ImportRefused(checked.problems)
        record = service.create_initiative("import", name, industry, FrameInputs())
        try:
            service.import_model(
                record.id, name, industry, _file_name(filename), data, read=checked
            )
        except FrameError, RepositoryError:
            _initiatives(request).delete(record.id)
            raise
        return _initiatives(request).entry(record.id)
    except FormRefused as error:
        return _refused(error)
    except (RepositoryError, FrameError) as error:
        _fail(error)


@router.post("/api/initiatives/{initiative_id}/frame/import", response_model=FrameState)
async def import_into(
    initiative_id: str,
    request: Request,
    name: _Name,
    industry: _Name,
    filename: _Name = "model.xlsx",
) -> FrameState | JSONResponse:
    data = await _read_upload(request)
    service = _service(request)
    try:
        await run_in_threadpool(
            service.import_model, initiative_id, name, industry, _file_name(filename), data
        )
        return service.state(initiative_id)
    except FormRefused as error:
        return _refused(error)
    except (RepositoryError, FrameError) as error:
        _fail(error)


# --- changing the map ---------------------------------------------------------------------------


@router.post("/api/initiatives/{initiative_id}/frame/nodes", response_model=MapView)
def add_node(initiative_id: str, body: AddBody, request: Request) -> MapView:
    try:
        return _service(request).add_node(
            initiative_id, body.parent_id, name=body.name, why=body.why
        )
    except (TreeError, RepositoryError, FrameError) as error:
        _fail(error)


@router.patch("/api/initiatives/{initiative_id}/frame/nodes/{node_id}", response_model=MapView)
def edit_node(initiative_id: str, node_id: str, body: EditBody, request: Request) -> MapView:
    try:
        return _service(request).edit_node(
            initiative_id, node_id, name=body.name, why=body.why, reason=body.reason
        )
    except (TreeError, RepositoryError, FrameError) as error:
        _fail(error)


@router.post("/api/initiatives/{initiative_id}/frame/nodes/{node_id}/move", response_model=MapView)
def move_node(initiative_id: str, node_id: str, body: MoveBody, request: Request) -> MapView:
    try:
        return _service(request).move_node(
            initiative_id, node_id, body.parent_id, reason=body.reason
        )
    except (TreeError, RepositoryError, FrameError) as error:
        _fail(error)


@router.post(
    "/api/initiatives/{initiative_id}/frame/nodes/{node_id}/remove", response_model=MapView
)
def remove_node(initiative_id: str, node_id: str, body: RemoveBody, request: Request) -> MapView:
    try:
        return _service(request).remove_node(initiative_id, node_id, reason=body.reason)
    except (TreeError, RepositoryError, FrameError) as error:
        _fail(error)


# --- Refine with AI -----------------------------------------------------------------------------


@router.post("/api/initiatives/{initiative_id}/frame/refine", response_model=RunRecord)
def refine(initiative_id: str, body: RefineBody, request: Request) -> RunRecord:
    try:
        return _service(request).start_refine(initiative_id, body.message, body.scope_ids)
    except (RepositoryError, FrameError, RunRefused, RunConflict) as error:
        _fail(error)


@router.post(
    "/api/initiatives/{initiative_id}/frame/refine/proposals/{proposal_id}/apply",
    response_model=FrameState,
)
def apply_proposal(initiative_id: str, proposal_id: str, request: Request) -> FrameState:
    try:
        return _service(request).apply_proposal(initiative_id, proposal_id)
    except (RepositoryError, FrameError) as error:
        _fail(error)


@router.post(
    "/api/initiatives/{initiative_id}/frame/refine/proposals/{proposal_id}/discard",
    response_model=FrameState,
)
def discard_proposal(initiative_id: str, proposal_id: str, request: Request) -> FrameState:
    try:
        return _service(request).discard_proposal(initiative_id, proposal_id)
    except (RepositoryError, FrameError) as error:
        _fail(error)


@router.post(
    "/api/initiatives/{initiative_id}/frame/refine/proposals/{proposal_id}/undo",
    response_model=FrameState,
)
def undo_proposal(initiative_id: str, proposal_id: str, request: Request) -> FrameState:
    try:
        return _service(request).undo_proposal(initiative_id, proposal_id)
    except (RepositoryError, FrameError) as error:
        _fail(error)


# --- baseline, versions, download ---------------------------------------------------------------


@router.post("/api/initiatives/{initiative_id}/frame/baseline", response_model=MapView)
def confirm_baseline(initiative_id: str, request: Request) -> MapView:
    try:
        return _service(request).confirm_baseline(initiative_id)
    except (RepositoryError, FrameError) as error:
        _fail(error)


@router.post("/api/initiatives/{initiative_id}/frame/versions", response_model=MapView)
def new_version(initiative_id: str, request: Request) -> MapView:
    try:
        return _service(request).new_version(initiative_id)
    except (RepositoryError, FrameError) as error:
        _fail(error)


@router.get("/api/initiatives/{initiative_id}/frame/export.xlsx")
def export_xlsx(initiative_id: str, request: Request) -> Response:
    try:
        content, filename = _service(request).export_xlsx(initiative_id)
    except (RepositoryError, FrameError) as error:
        _fail(error)
    return Response(
        content=content,
        media_type=XLSX_TYPE,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/api/initiatives/{initiative_id}/frame/export.pdf")
def export_pdf(initiative_id: str, request: Request) -> Response:
    try:
        content, filename = _service(request).export_pdf(initiative_id)
    except (RepositoryError, FrameError) as error:
        _fail(error)
    return Response(
        content=content,
        media_type=PDF_TYPE,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

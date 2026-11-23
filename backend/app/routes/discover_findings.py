"""The API of the findings tabs after the Process Map (M6a; spec 05 DIS-17, DIS-20 to DIS-35).

    GET   /api/initiatives/{id}/discover/roles                          the Roles and RACI tab
    GET   .../discover/roles/{role}                                     Details of a role
    POST  .../discover/raci/{row}/{role}/review      {action: accept | reject | reset, note?}
    PATCH .../discover/raci/{row}/{role}             {letters, reason}: choose the letters of a cell
    POST  .../discover/raci/{row}/{role}/comments    {text}
    POST  .../discover/raci/{row}/reviewed           {reviewed}: mark a row reviewed, or take it
    back
    POST  .../discover/raci/review-shown     {action, row_ids | unit_ids, dry_run}: accept the
    letters of the rows shown, or put back the ones an accept made (Undo)
    POST  .../discover/roles/review                  {action, ids, dry_run}: mark roles reviewed
    POST  .../discover/rules/review                  {action, ids, dry_run}: mark rules reviewed
    POST  .../discover/rules/{rule}/requirement      make a requirement stub from a rule (once)
    POST  .../discover/rules/send-to-requirements    {rule_ids}: the same for many rules, saved
    together; a rule sent before is listed and left alone
    GET   .../discover/coverage                      Map vs Evidence
    GET   .../discover/coverage/{capability}         Details of a capability
    GET   .../discover/gaps                          the open items and the workshop questions
    GET   .../discover/gaps/items/{item}             Details of an open item
    POST  .../discover/gaps/items/{item}/question    {included}: tick or untick an item
    POST  .../discover/gaps/high-priority            add every item recorded as High
    POST  .../discover/gaps/questions                {text, priority?}: add a question by hand
    PATCH .../discover/gaps/questions/{question}     {text?, priority?}
    POST  .../discover/gaps/questions/{question}/move   {direction: up | down}
    DELETE .../discover/gaps/questions/{question}

A refusal is plain text: 404 for something that is not there, 409 when the state does not allow it
(the
baseline is approved, already sent), 422 when what was sent is not acceptable (no reason, no letters
change). Every state-changing route needs the app's own Origin (loopback_guard.py).
"""

from typing import cast

from fastapi import APIRouter, HTTPException, Request

from app.routes.discover import _fail as _discover_fail
from discover.errors import DiscoverError
from discover.findings_schemas import (
    BulkReviewResult,
    BulkSendBody,
    BulkSendResult,
    CellEditBody,
    CellOut,
    CellReviewBody,
    CommentBody,
    CoverageDetails,
    CoverageState,
    GapsState,
    HighPriorityResult,
    IdsReviewBody,
    ItemQuestionBody,
    OpenItemDetails,
    QuestionAddBody,
    QuestionEditBody,
    QuestionMoveBody,
    QuestionRow,
    RequirementOut,
    RoleDetails,
    RolesState,
    RowReviewBody,
    ShownReviewBody,
)
from discover.findings_service import FindingsService, NoSuchFinding
from repository.errors import RepositoryError

router = APIRouter()
BASE = "/api/initiatives/{initiative_id}/discover"


def _service(request: Request) -> FindingsService:
    return cast(FindingsService, request.app.state.findings)


def _fail(error: Exception) -> None:
    if isinstance(error, NoSuchFinding):
        raise HTTPException(404, str(error)) from None
    _discover_fail(error)


@router.get(f"{BASE}/roles", response_model=RolesState)
def get_roles(initiative_id: str, request: Request) -> RolesState:
    try:
        return _service(request).roles(initiative_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)
        raise


@router.get(f"{BASE}/roles/{{role_id}}", response_model=RoleDetails)
def get_role(initiative_id: str, role_id: str, request: Request) -> RoleDetails:
    try:
        return _service(request).role_details(initiative_id, role_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)
        raise


@router.post(f"{BASE}/raci/review-shown", response_model=BulkReviewResult)
def review_shown(initiative_id: str, body: ShownReviewBody, request: Request) -> BulkReviewResult:
    try:
        return _service(request).review_shown(
            initiative_id,
            action=body.action,
            row_ids=body.row_ids,
            unit_ids=body.unit_ids,
            stated_only=body.stated_only,
            dry_run=body.dry_run,
        )
    except (RepositoryError, DiscoverError) as error:
        _fail(error)
        raise


@router.post(f"{BASE}/roles/review", response_model=BulkReviewResult)
def review_roles(initiative_id: str, body: IdsReviewBody, request: Request) -> BulkReviewResult:
    try:
        return _service(request).review_many(
            initiative_id, kind="role", action=body.action, ids=body.ids, dry_run=body.dry_run
        )
    except (RepositoryError, DiscoverError) as error:
        _fail(error)
        raise


@router.post(f"{BASE}/rules/review", response_model=BulkReviewResult)
def review_rules(initiative_id: str, body: IdsReviewBody, request: Request) -> BulkReviewResult:
    try:
        return _service(request).review_many(
            initiative_id, kind="rule", action=body.action, ids=body.ids, dry_run=body.dry_run
        )
    except (RepositoryError, DiscoverError) as error:
        _fail(error)
        raise


@router.post(f"{BASE}/raci/{{row_id}}/{{role_id}}/review", response_model=CellOut)
def review_cell(
    initiative_id: str, row_id: str, role_id: str, body: CellReviewBody, request: Request
) -> CellOut:
    try:
        return _service(request).review_cell(initiative_id, row_id, role_id, body.action, body.note)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)
        raise


@router.patch(f"{BASE}/raci/{{row_id}}/{{role_id}}", response_model=CellOut)
def edit_cell(
    initiative_id: str, row_id: str, role_id: str, body: CellEditBody, request: Request
) -> CellOut:
    try:
        return _service(request).edit_cell(
            initiative_id, row_id, role_id, body.letters, body.reason
        )
    except (RepositoryError, DiscoverError) as error:
        _fail(error)
        raise


@router.post(f"{BASE}/raci/{{row_id}}/{{role_id}}/comments", response_model=CellOut)
def comment_cell(
    initiative_id: str, row_id: str, role_id: str, body: CommentBody, request: Request
) -> CellOut:
    try:
        return _service(request).comment_cell(initiative_id, row_id, role_id, body.text)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)
        raise


@router.post(f"{BASE}/raci/{{row_id}}/reviewed", response_model=RowReviewBody)
def mark_row(
    initiative_id: str, row_id: str, body: RowReviewBody, request: Request
) -> RowReviewBody:
    try:
        _service(request).set_row_reviewed(initiative_id, row_id, body.reviewed)
        return body
    except (RepositoryError, DiscoverError) as error:
        _fail(error)
        raise


@router.post(
    f"{BASE}/rules/{{rule_id}}/requirement", response_model=RequirementOut, status_code=201
)
def send_rule(initiative_id: str, rule_id: str, request: Request) -> RequirementOut:
    try:
        return _service(request).send_to_requirements(initiative_id, rule_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)
        raise


@router.post(f"{BASE}/rules/send-to-requirements", response_model=BulkSendResult)
def send_rules(initiative_id: str, body: BulkSendBody, request: Request) -> BulkSendResult:
    try:
        return _service(request).send_many_to_requirements(initiative_id, body.rule_ids)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)
        raise


@router.get(f"{BASE}/coverage", response_model=CoverageState)
def get_coverage(initiative_id: str, request: Request) -> CoverageState:
    try:
        return _service(request).coverage(initiative_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)
        raise


@router.get(f"{BASE}/coverage/{{node_id}}", response_model=CoverageDetails)
def get_capability(initiative_id: str, node_id: str, request: Request) -> CoverageDetails:
    try:
        return _service(request).coverage_details(initiative_id, node_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)
        raise


@router.get(f"{BASE}/gaps", response_model=GapsState)
def get_gaps(initiative_id: str, request: Request) -> GapsState:
    try:
        return _service(request).gaps(initiative_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)
        raise


@router.get(f"{BASE}/gaps/items/{{item_id}}", response_model=OpenItemDetails)
def get_item(initiative_id: str, item_id: str, request: Request) -> OpenItemDetails:
    try:
        return _service(request).item_details(initiative_id, item_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)
        raise


@router.post(f"{BASE}/gaps/items/{{item_id}}/question", response_model=GapsState)
def set_item_question(
    initiative_id: str, item_id: str, body: ItemQuestionBody, request: Request
) -> GapsState:
    try:
        return _service(request).set_item_question(initiative_id, item_id, body.included)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)
        raise


@router.post(f"{BASE}/gaps/high-priority", response_model=HighPriorityResult)
def add_high(initiative_id: str, request: Request) -> HighPriorityResult:
    try:
        return _service(request).add_high_priority(initiative_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)
        raise


@router.post(f"{BASE}/gaps/questions", response_model=GapsState, status_code=201)
def add_question(initiative_id: str, body: QuestionAddBody, request: Request) -> GapsState:
    try:
        return _service(request).add_question(initiative_id, body.text, body.priority)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)
        raise


@router.patch(f"{BASE}/gaps/questions/{{question_id}}", response_model=QuestionRow)
def edit_question(
    initiative_id: str, question_id: str, body: QuestionEditBody, request: Request
) -> QuestionRow:
    try:
        return _service(request).edit_question(initiative_id, question_id, body.text, body.priority)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)
        raise


@router.post(f"{BASE}/gaps/questions/{{question_id}}/move", response_model=GapsState)
def move_question(
    initiative_id: str, question_id: str, body: QuestionMoveBody, request: Request
) -> GapsState:
    try:
        return _service(request).move_question(initiative_id, question_id, body.direction)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)
        raise


@router.delete(f"{BASE}/gaps/questions/{{question_id}}", response_model=GapsState)
def remove_question(initiative_id: str, question_id: str, request: Request) -> GapsState:
    try:
        return _service(request).remove_question(initiative_id, question_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)
        raise

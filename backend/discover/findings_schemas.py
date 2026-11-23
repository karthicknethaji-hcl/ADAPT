"""The payloads of the three findings tabs after the Process Map (M6a; spec 05 DIS-20 to DIS-35,
DIS-39,
DIS-43, DIS-44): Roles and RACI, Map vs Evidence, Gaps and Questions.

A value that is not recorded is None and the screen words it "Not recorded" (non-negotiable 1); the
API
never sends 0, an empty string or an example in its place. A count that was computed and is zero is
0.
Every output is computed on read from stored units and records, and is Deterministic: no model runs
in
M6a.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

#: The longest text a person may send in one change: a comment, a reason or a question.
MAX_TEXT = 5000
_OUT = ConfigDict(frozen=True)
_STRICT = ConfigDict(extra="forbid", strict=True)

ReviewState = Literal["not_reviewed", "accepted", "edited", "rejected"]
LetterKind = Literal["stated", "inferred", "added"]
RowFlag = Literal["No A", "Joint A", "No Role"]
Letter = Literal["R", "A", "C", "I"]
CoverageStatus = Literal["Evidenced", "Partly Evidenced", "Not Evidenced"]
QuestionReviewAction = Literal["accept", "reject", "reset"]
CellReviewAction = Literal["accept", "reject", "reset"]
OpenItemType = Literal[
    "Outside the Map",
    "Not Supplied",
    "Not Evidenced",
    "Role Gap",
    "Role Conflict",
    "Not Read",
    "Difference",
]


# --- Roles and RACI ------------------------------------------------------------------------------


class LetterOut(BaseModel):
    """One letter of one cell: its own stored unit. `kind` says stated (solid), inferred (dashed) or
    added by a person (ringed), so the matrix never relies on colour (DIS-21)."""

    model_config = _OUT

    unit_id: str
    letter: Letter
    meaning: str
    kind: LetterKind
    basis: str
    confidence: str
    review: ReviewState
    #: The quote the letter rests on, or None when none is recorded.
    quote: str | None
    source_id: str
    location: str
    #: The source verb quoted for an Inferred letter (DIS-25); None when not recorded.
    verb: str | None
    note: str | None
    rejected: bool


class CellOut(BaseModel):
    model_config = _OUT

    row_id: str
    role_id: str
    letters: list[LetterOut]
    #: The review of the cell as a whole, from its letters.
    review: ReviewState
    #: Not Reviewed, Accepted, Edited, Rejected, No Issues Found or Nothing Stated.
    review_label: str
    needs_review: bool
    comments: list[str]
    original: str | None
    edit_reason: str | None
    can_accept: bool
    can_reject: bool
    can_reset: bool


class RowOut(BaseModel):
    model_config = _OUT

    id: str
    step_id: str | None
    #: The permit type of the row: a plain column, never a switcher (DIS-24). None when not named.
    variant: str | None
    label: str
    #: "S1, page 6" as recorded, or None when no source is recorded for the row.
    foot: str | None
    kind: Literal["step", "control_path"]
    flags: list[RowFlag]
    needs_review: bool
    reviewed_by_you: bool
    cells: list[CellOut]


class RoleCounts(BaseModel):
    model_config = _OUT

    r: int
    a: int
    c: int
    i: int


class RoleOut(BaseModel):
    model_config = _OUT

    id: str
    name: str
    tier: str | None
    counts: RoleCounts
    responsibilities: int
    rules: int
    status: str
    #: One of "framed_found", "framed_not_found", "documents": picks the chip's look.
    status_kind: Literal["framed_found", "framed_not_found", "documents"]
    #: The person's review of the role (BRV-10), not the status above.
    review: ReviewState
    review_label: str
    can_review: bool
    can_reset_review: bool


class CoverageNumbers(BaseModel):
    """The Accountable Role Coverage, as counts (DIS-22): never a percentage."""

    model_config = _OUT

    total: int
    one: int
    joint: int
    no_a: int
    no_role: int
    sentence: str


class RuleOut(BaseModel):
    model_config = _OUT

    id: str
    rule_type: str
    statement: str
    roles: list[str]
    variants: list[str]
    source_id: str
    location: str
    foot: str | None
    verify_externally: bool
    #: Yes, Unsure or No, always "proposed until the client defines Must-Have" (DIS-43).
    must_have: str | None
    must_have_status: str | None
    criteria: list[str] | None
    trigger_words: list[str] | None
    basis: str
    #: The requirement made from this rule (DIS-28), or None.
    requirement_id: str | None
    #: The person's review of the rule (BRV-10).
    review: ReviewState
    review_label: str
    can_review: bool
    can_reset_review: bool


class ConflictOut(BaseModel):
    model_config = _OUT

    id: str
    topic: str
    roles: list[str]
    variants: list[str]
    says: list[str]
    interpretation: str | None
    source_id: str
    location: str
    #: The Gaps item made from it (DIS-30).
    item_id: str | None
    in_questions: bool


class RoleQuestionOut(BaseModel):
    model_config = _OUT

    item_id: str
    type: OpenItemType
    priority: str | None
    title: str
    in_questions: bool


class RoleDetailsRow(BaseModel):
    model_config = _OUT

    row_id: str
    step_id: str | None
    label: str
    letters: str


class RoleDetails(BaseModel):
    model_config = _OUT

    id: str
    name: str
    tier: str | None
    status: str
    status_kind: Literal["framed_found", "framed_not_found", "documents"]
    status_note: str
    counts: RoleCounts
    involvement: list[RoleDetailsRow]
    responsibilities: list[EvidenceLine]
    authority: list[EvidenceLine]
    rules: list[str]
    question: str | None


class EvidenceLine(BaseModel):
    model_config = _OUT

    text: str
    foot: str | None


class RolesState(BaseModel):
    """Everything the Roles and RACI tab shows. `extracted` is false when no roles, rules or RACI
    exist
    yet for this initiative: the tab then shows its one empty state."""

    model_config = _OUT

    extracted: bool
    reference: bool
    #: Why Extract is not offered, or None when it is.
    cannot_extract_reason: str | None
    roles: list[RoleOut]
    rows: list[RowOut]
    variants: list[str]
    coverage: CoverageNumbers | None
    needs_review: int | None
    rules: list[RuleOut]
    conflicts: list[ConflictOut]
    #: Why the Conflicts section is empty, in words, for a live initiative; None for the reference.
    conflicts_note: str | None
    role_questions: list[RoleQuestionOut]
    rule_types: list[str]


# --- Map vs Evidence -----------------------------------------------------------------------------


class CoverageRow(BaseModel):
    model_config = _OUT

    id: str
    number: str
    name: str
    level: Literal[2, 3]
    #: Evidence units behind it, counted by code (DIS-31); None before the units are placed.
    units: int | None
    #: Steps those units support; None when the steps' units are not recorded.
    steps: int | None
    status: CoverageStatus | None
    group_id: str | None


class CoverageGroup(BaseModel):
    model_config = _OUT

    id: str
    number: str
    name: str
    evidenced: int | None
    total: int
    rows: list[CoverageRow]


class OutsideStep(BaseModel):
    model_config = _OUT

    id: str
    label: str


class CoverageState(BaseModel):
    model_config = _OUT

    #: False when no capability map exists for this initiative.
    has_map: bool
    #: False when the evidence units are not placed on the map yet: no status, no count.
    computed: bool
    reference: bool
    groups: list[CoverageGroup]
    #: None when it was not computed (the steps' units are not recorded).
    outside: list[OutsideStep] | None
    #: The sentence under the list: how the status was worked out, and what is not recorded.
    note: str


class CoverageUnit(BaseModel):
    model_config = _OUT

    id: str
    source_id: str
    location: str
    quote: str
    mode: str | None
    awaiting_check: bool


class CoverageDetails(BaseModel):
    model_config = _OUT

    id: str
    path: str
    status: CoverageStatus | None
    text: str
    units: list[CoverageUnit]
    placed_on_l4: list[str]
    steps: list[OutsideStep] | None


# --- Gaps and Questions --------------------------------------------------------------------------


class OpenItemRow(BaseModel):
    model_config = _OUT

    id: str
    type: OpenItemType
    #: High, Medium, Low, or the word the source gives (Needed, Decide); None is "Not recorded".
    chip: str | None
    title: str
    in_questions: bool
    question_id: str | None


class OpenItemDetails(BaseModel):
    model_config = _OUT

    id: str
    type: OpenItemType
    chip: str | None
    says: list[str]
    question: str | None
    cited: list[str]


class QuestionRow(BaseModel):
    model_config = _OUT

    id: str
    #: The number the person sees in the list: 1, 2, 3 by position.
    number: int
    text: str
    #: The namespace and original id (Q-01, OQ-01, RQ-01) or "Added by you".
    source_label: str
    source_kind: Literal["recorded", "from_item", "added"]
    priority: str | None
    can_remove: bool
    item_id: str | None
    edited: bool


class GapsState(BaseModel):
    model_config = _OUT

    reference: bool
    items: list[OpenItemRow]
    types: list[OpenItemType]
    questions: list[QuestionRow]
    high_count: int
    #: Why a kind of item is missing (for example roles not extracted); None when nothing is.
    notes: list[str]


# --- changes -------------------------------------------------------------------------------------


class CellReviewBody(BaseModel):
    model_config = _STRICT

    action: CellReviewAction
    note: str | None = None


class CellEditBody(BaseModel):
    """The letters a cell should hold after the edit, and why (DIS-25)."""

    model_config = _STRICT

    letters: list[Letter] = Field(max_length=4)
    reason: str = Field(max_length=MAX_TEXT)


class CommentBody(BaseModel):
    model_config = _STRICT

    text: str = Field(max_length=MAX_TEXT)


class RowReviewBody(BaseModel):
    model_config = _STRICT

    reviewed: bool


class QuestionAddBody(BaseModel):
    model_config = _STRICT

    text: str = Field(max_length=MAX_TEXT)
    #: None is "Not recorded": a question the person added has the priority they choose, or none.
    priority: Literal["High", "Medium", "Low"] | None = None


class QuestionEditBody(BaseModel):
    model_config = _STRICT

    text: str | None = Field(default=None, max_length=MAX_TEXT)
    priority: Literal["High", "Medium", "Low"] | None = None


class QuestionMoveBody(BaseModel):
    model_config = _STRICT

    direction: Literal["up", "down"]


class ItemQuestionBody(BaseModel):
    model_config = _STRICT

    included: bool


class HighPriorityResult(BaseModel):
    model_config = _OUT

    added: int
    already: int


#: The most rules one bulk send may name. The register holds hundreds; the cap only stops a runaway
#: request, it is not a limit a person meets.
MAX_BULK_RULES = 5000


class BulkSendBody(BaseModel):
    """The rules to send to Requirements in one go (DIS-28)."""

    model_config = _STRICT

    rule_ids: list[str] = Field(min_length=1, max_length=MAX_BULK_RULES)


class RequirementOut(BaseModel):
    """The stub a rule becomes (DIS-28; the Requirements screen is M7). The id format is provisional
    until spec 06 is read in full."""

    model_config = _OUT

    id: str
    rule_id: str
    statement: str
    source_id: str
    location: str
    must_have: str
    disposition: str


MAX_BULK_ROWS = 5000
MAX_BULK_UNITS = 20000


class ShownReviewBody(BaseModel):
    """Accept the letters of the rows shown, or put back the ones an earlier accept made (BRV-01 to
    BRV-06). With `dry_run` nothing is written and the counts are those the real call would give."""

    model_config = _STRICT

    action: Literal["accept", "reset"]
    #: The rows the person sees, for accept.
    row_ids: list[str] = Field(default_factory=list, max_length=MAX_BULK_ROWS)
    #: The letters an earlier accept made, for reset (Undo).
    unit_ids: list[str] = Field(default_factory=list, max_length=MAX_BULK_UNITS)
    #: With Stated Only on, the inferred letters are not shown, so they are not accepted.
    stated_only: bool = False
    dry_run: bool = False

    @model_validator(mode="after")
    def _names_what_to_act_on(self) -> ShownReviewBody:
        if self.action == "accept" and not self.row_ids:
            raise ValueError("Accept needs the rows to act on.")
        if self.action == "reset" and not self.unit_ids:
            raise ValueError("Reset needs the letters to put back.")
        return self


class IdsReviewBody(BaseModel):
    """Mark roles or rules reviewed, or take the mark back (BRV-12, BRV-15)."""

    model_config = _STRICT

    action: Literal["accept", "reset"]
    ids: list[str] = Field(min_length=1, max_length=MAX_BULK_ROWS)
    dry_run: bool = False


class BulkReviewResult(BaseModel):
    """What a bulk review did, or with `dry_run` would do. The counts are the stored data read
    again, never the screen's. `unit_ids` are the units changed, kept by the screen for Undo."""

    model_config = _OUT

    action: Literal["accept", "reset"]
    dry_run: bool
    changed: int
    unit_ids: list[str]
    #: Inferred with Low confidence: left for Review Next.
    skipped_low: int
    #: Resting on an image page nobody has checked.
    skipped_pending: int
    #: Rejected by a check or by a person, or (for a reset) not accepted so not put back.
    skipped_other: int
    #: Already accepted or edited: left as they were.
    already: int
    #: Rows among those shown that still carry No A, Joint A or No Role and were not marked.
    rows_left_flagged: int | None


class BulkSendResult(BaseModel):
    """What a bulk send did. `sent` holds the requirement each rule made, in the order the rules
    were named; `already` lists the rules sent before, which are left as they were. An id that
    names no rule refuses the whole request (404) and sends nothing."""

    model_config = _OUT

    sent: list[RequirementOut]
    already: list[str]


RoleDetails.model_rebuild()

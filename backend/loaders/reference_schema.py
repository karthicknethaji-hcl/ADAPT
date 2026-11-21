"""What the loader reads from each kind of entry in the v0.8 file.

Only the fields the loader uses are declared, with their types, so a missing or mistyped field fails
the load with the block, the position and the field named (and never the value). Every other field
passes through (extra="allow"), and the whole original entry is kept as `recorded` on the stored
unit, so nothing is renamed or lost (M2 change request, section 5.1).

Field names are the file's own, which is why they are terse. The mapping to product names is in
reference_mapping.py.
"""

from pydantic import BaseModel, ConfigDict


class Rec(BaseModel):
    model_config = ConfigDict(extra="allow", strict=True, frozen=True)


class EvRec(Rec):
    """A quote with its source and location: the evidence entries of cells, rules and conflicts."""

    doc: str
    loc: str
    quote: str


class SourceRec(Rec):
    id: str
    file: str


class NodeRec(Rec):
    id: str
    lv: int
    name: str
    p: str | None


class EvidenceUnitRec(Rec):
    id: str
    src: str
    pg: str
    loc: str
    q: str
    ty: str
    va: str
    mo: str
    l3: str
    l4: list[str]
    tc: str
    fl: list[str]
    nt: str
    vf: str


class StepRec(Rec):
    id: str
    stage: str
    lane: str
    role: str
    label: str
    quote: str
    next: list[str]
    qs: list[str]
    refs: list[list[str]]
    basis: str
    conf: str
    mode: str


class QualRec(Rec):
    src: list[str] | None


class RoleRec(Rec):
    id: str
    name: str
    tier: str
    qual: dict[str, QualRec]


class RespRec(Rec):
    id: str
    role: str
    heading: str
    letter: str
    slide: str
    text: str
    num: int
    applic: str
    cat: str


class DutyRec(Rec):
    id: str
    doc: str
    loc: str
    quote: str
    section: str
    roles: list[str]
    ptypes: list[str]


class AuthRec(Rec):
    role: str
    doc: str
    loc: str
    quote: str
    kind: str
    pts: list[str]


class SigRec(Rec):
    id: str
    pt: str
    section: str
    role: str | None
    doc: str
    loc: str
    line: str
    row: str


class CellRec(Rec):
    role: str
    letter: str
    tag: str
    conf: str
    ev: list[EvRec]


class RowRec(Rec):
    id: str
    pt: str
    kind: str
    cells: list[CellRec]
    flags: list[str]


class RuleRec(Rec):
    id: str
    type: str
    text: str
    must: str
    roles: list[str]
    pts: list[str]
    ev: list[EvRec]
    verify: bool | None = None


class AnomRec(Rec):
    id: str
    topic: str
    interp: str
    roles: list[str]
    pts: list[str]
    stmts: list[EvRec]


class DifferenceRec(Rec):
    """cm.flags: a difference between two sources."""

    id: str
    diff: str
    sev: str
    status: str
    eu: list[str]


class NotSuppliedRec(Rec):
    """cm.rns: a document that is referred to and not supplied."""

    id: str
    item: str
    disp: str
    eu: list[str]


class QuestionRec(Rec):
    """reg.questions, the Q log."""

    id: str
    question: str
    says: str
    source: str
    priority: str
    status: str


class OpenQuestionRec(Rec):
    """cm.oq, the OQ log."""

    id: str
    q: str
    reading: str
    pri: str
    flags: list[str]


class RoleQuestionRec(Rec):
    """rm.rq, the RQ log."""

    id: str
    q: str
    says: str
    prio: str
    src: str
    roles: list[str]

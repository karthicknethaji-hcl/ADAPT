"""The names, values and stored records of Design and validate (spec 06 section 5.2).

Stored in `records/<name>.json` through the repository, one atomic write each:

- `design_target`     the Target Solution Profile (DSV-04) and the changes made to it.
- `target_sources`    the target documents (DSV-05, DSV-06): their own collection, ids T1, T2, ...,
                      never mixed into the as-is `sources` of Discover (M7 amendment D).
- `target_pages`      the page inventory of the target documents.
- `target_page_text`, `target_state`  what reading the target documents stored, in the shapes
                      Discover uses (see `design.target_store`).
- `design_state`      how the last fit-gap was made, per-stage timing, the sample, the completed
                      stages.
- `design_versions`   the version records of the confirmed fit-gap (DSV-19) and the open draft.
- `design_suggestions` the answer of `p09.suggest_targets` (DSV-03).

Units: `requirement` (made by M6's Send to Requirements; the fit-gap line is its `fit_gap` field),
`target_unit` (the evidence units of the target documents), `fitgap_question` (the question a Not
Evidenced line adds to the log).
"""

from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field

PIPELINE_FITGAP: Final = "P-10"
PIPELINE_SUGGEST: Final = "P-09"

RECORD_TARGET: Final = "design_target"
RECORD_TARGET_SOURCES: Final = "target_sources"
RECORD_TARGET_PAGES: Final = "target_pages"
RECORD_STATE: Final = "design_state"
RECORD_VERSIONS: Final = "design_versions"
RECORD_SUGGESTIONS: Final = "design_suggestions"

KIND_REQUIREMENT: Final = "requirement"
KIND_TARGET_UNIT: Final = "target_unit"
KIND_QUESTION: Final = "fitgap_question"

NOT_RECORDED: Final = "Not recorded"
NOT_STATED: Final = "Not stated in source"

DISPOSITIONS: Final = (
    "Standard Fit",
    "Configurable",
    "Local Process Change",
    "Unsupported",
    "Not Evidenced",
)
#: Migration Blocker is added to the prototype's four by Nethaji's decision (M7 approval, Q1).
GAP_TYPES: Final = ("Process", "Compliance or Control", "Feature", "Migration Blocker", "None")
DEPLOYMENTS: Final = ("Not Decided", "Cloud", "On-Premises", "Hybrid")
STANDS: Final = ("Already in Use", "Selected", "Shortlisted")
#: The dispositions that need no gap type: the requirement is met, or nothing can be said.
NO_GAP_DISPOSITIONS: Final = frozenset({"Standard Fit", "Configurable", "Not Evidenced"})
#: The dispositions that cite target units and the exact words that show them.
CITING_DISPOSITIONS: Final = frozenset(
    {"Standard Fit", "Configurable", "Local Process Change", "Unsupported"}
)

SCHEMA_VERSION: Final = 1

Disposition = Literal[
    "Standard Fit", "Configurable", "Local Process Change", "Unsupported", "Not Evidenced"
]
GapType = Literal["Process", "Compliance or Control", "Feature", "Migration Blocker", "None"]
Deployment = Literal["Not Decided", "Cloud", "On-Premises", "Hybrid"]
Stands = Literal["Already in Use", "Selected", "Shortlisted"]
SearchCoverage = Literal["complete", "partial"]
StageKey = Literal["reading", "drafting", "classifying"]


class _Stored(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


# --- the target ---------------------------------------------------------------------------------


class TargetProfile(_Stored):
    """The Target Solution Profile (DSV-04). A blank optional field is None and reads "Not
    recorded"."""

    vendor: str
    product: str
    edition: str | None = None
    version: str | None = None
    deployment: Deployment = "Not Decided"
    #: None when the product came from a suggestion: the person has not said where it stands.
    stands: Stands | None = None
    chosen_from: Literal["entered", "suggestion"] = "entered"
    #: For a suggestion: the category it was suggested under, as the model named it.
    category: str | None = None
    chosen_at: str
    chosen_by: str


class TargetChange(_Stored):
    at: str
    actor: str
    before: str | None
    after: str


class DesignTargetFile(_Stored):
    schema_version: int = SCHEMA_VERSION
    profile: TargetProfile | None = None
    changes: list[TargetChange] = Field(default_factory=list)


# --- the state of the last fit-gap --------------------------------------------------------------


class StageTiming(_Stored):
    """How long a stage of a run took (M7 amendment G). Seconds are measured, never estimated."""

    stage: str
    status: Literal["done", "failed", "cancelled", "skipped"]
    started_at: str
    ended_at: str
    seconds: float
    reason: str | None = None


class Generated(_Stored):
    """How the fit-gap lines were made: by a run (live) or by the deterministic path when there is
    no
    target document. Shown as "Generated <date>, run <id>" (amendment B)."""

    at: str
    mode: Literal["live", "deterministic"]
    run_id: str | None
    discover_version: str | None
    target_label: str | None
    search_coverage: SearchCoverage | None
    documents: int


class Sample(_Stored):
    """The lines a person is asked to read (DSV-23, Q3 minimum). Selected by code, deterministic.
    Reviewer agreement stays "Not recorded" until a reviewer has read the sample."""

    line_ids: list[str]
    selected_at: str
    rule: str


class DesignState(_Stored):
    schema_version: int = SCHEMA_VERSION
    generated: Generated | None = None
    run_ids: list[str] = Field(default_factory=list)
    timings: dict[str, list[StageTiming]] = Field(default_factory=dict)
    #: The stages of the current fit-gap that finished, so a Retry runs only the others.
    completed: list[StageKey] = Field(default_factory=list)
    sample: Sample | None = None
    #: Stages to do again for every line a person has not edited, until the run that asked for it
    #: finishes them (a Retry after a failed fresh run carries on with the same redo).
    redo: list[StageKey] = Field(default_factory=list)
    #: Which requirements the draft stage wrote text for, and which the classify stage did.
    drafted: list[str] = Field(default_factory=list)
    #: The target (label) the lines were made for, to tell a change of target after the run.
    target_signature: str | None = None
    #: The verifiers that ran over the lines of the last run, for the version record.
    checks_run: list[str] = Field(default_factory=list)


# --- versions -----------------------------------------------------------------------------------

Count = int | Literal["Not recorded"]


class DesignCounts(_Stored):
    requirements: Count
    with_disposition: Count
    standard_fit: Count
    configurable: Count
    local_process_change: Count
    unsupported: Count
    not_evidenced: Count
    must_have_proposed: Count


class DesignVersionRecord(_Stored):
    """The version record of a confirmed fit-gap (DSV-19, as FRM-18 for Frame)."""

    version: str
    date: str
    status: Literal["confirmed"] = "confirmed"
    confirmed_by: str
    confirmed_at: str
    mode: Literal["reference", "live"]
    discover_version: str
    target: str
    counts: DesignCounts
    generated: Generated | None
    frozen: list[str]
    not_built: list[str]
    checks_run: list[str]


class DesignVersionsFile(_Stored):
    schema_version: int = SCHEMA_VERSION
    versions: list[DesignVersionRecord] = Field(default_factory=list)
    draft: str | None = None


def target_label(profile: TargetProfile) -> str:
    """ "Vendor Product", as the prototype writes the target in its titles and foot."""
    return f"{profile.vendor} {profile.product}".strip()

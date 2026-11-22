"""The 14 deliverables of spec 07 DLV-03, in the order the prototype lists them (M8 plan v2).

A deliverable is a name, a phase, a kind and the screen that shows it. Nothing here is a value:
statuses, counts and readiness come from what is stored (`facts`, `rows`). The formats listed are
the ones the product offers once built (spec 07 5.3 Option A plus the Capability Map PDF of M4);
`rows` offers only those whose builder exists, so a menu never lists a format that fails.
"""

from dataclasses import dataclass
from typing import Final, Literal

PHASES: Final = ("Frame", "Discover", "Design and Validate", "Decide", "Deliver")
PHASE_LINES: Final = (
    "Capability Map Creation",
    "As-Is Assessment",
    "Future-State Assessment",
    "Business Case Establishment",
    "Roadmap and Features",
)

Kind = Literal["Document", "Dataset", "Record"]

FORMAT_LABELS: Final = {
    "xlsx": "Excel Workbook (.xlsx)",
    "csv": "CSV (.zip of .csv files)",
    "pdf": "PDF (.pdf)",
    "docx": "Word Document (.docx)",
}


@dataclass(frozen=True)
class DeliverableSpec:
    key: str
    phase: int
    name: str
    kind: Kind
    description: str
    #: Where Open goes, under /initiatives/<id>/. A query names the tab (DLV-08).
    open_path: str
    #: The formats the product will offer, in menu order.
    formats: tuple[str, ...]
    #: What a person has to have done first, in a few words, for the reason on a disabled row.
    needs: str


CATALOG: Final[tuple[DeliverableSpec, ...]] = (
    DeliverableSpec(
        "map",
        0,
        "Capability Map",
        "Document",
        "Four levels, numbered, with a status on every item.",
        "frame",
        ("xlsx", "pdf"),
        "a capability map",
    ),
    DeliverableSpec(
        "hierarchy",
        0,
        "Capability Hierarchy",
        "Dataset",
        "Every group, capability and sub-capability with its number and status.",
        "frame",
        ("xlsx", "csv"),
        "a capability map",
    ),
    DeliverableSpec(
        "sources",
        1,
        "As-Is Sources",
        "Dataset",
        "Each source with its ID, role and reading coverage.",
        "discover",
        ("xlsx", "csv"),
        "added documents",
    ),
    DeliverableSpec(
        "steps",
        1,
        "Process Steps and Evidence",
        "Dataset",
        "Each step with its source page, quote, basis and confidence.",
        "discover?tab=process",
        ("xlsx", "csv"),
        "analysed documents",
    ),
    DeliverableSpec(
        "process",
        1,
        "As-Is Process Map",
        "Document",
        "Stages and roles, with arrows where the sources give an order.",
        "discover?tab=process",
        ("xlsx",),
        "analysed documents",
    ),
    DeliverableSpec(
        "coverage",
        1,
        "Map Against Evidence",
        "Document",
        "How far the documents support each capability.",
        "discover?tab=coverage",
        ("xlsx",),
        "analysed documents",
    ),
    DeliverableSpec(
        "items",
        1,
        "Open Items",
        "Dataset",
        "Gaps, differences and missing documents, each with a question.",
        "discover?tab=gaps",
        ("xlsx",),
        "analysed documents",
    ),
    DeliverableSpec(
        "roles",
        1,
        "Roles and RACI Matrix",
        "Document",
        "Who does and who owns each step, with the evidence for every letter.",
        "discover?tab=roles",
        ("xlsx", "csv"),
        "extracted roles",
    ),
    DeliverableSpec(
        "questions",
        1,
        "Workshop Questions",
        "Document",
        "The questions you chose and edited for the workshop.",
        "discover?tab=gaps",
        ("docx", "xlsx"),
        "chosen questions",
    ),
    DeliverableSpec(
        "target",
        2,
        "Target Solution Profile",
        "Record",
        "The product you compare against, with enough detail to identify it.",
        "design",
        ("docx",),
        "a chosen target",
    ),
    DeliverableSpec(
        "fitgap",
        2,
        "Fit-Gap Analysis",
        "Document",
        "Each requirement against the target, with its evidence.",
        "design?tab=fitgap",
        ("xlsx",),
        "a fit-gap",
    ),
    DeliverableSpec(
        "requirements",
        2,
        "Requirements",
        "Document",
        "What has to change to go from today to the target.",
        "design?tab=requirements",
        ("xlsx", "docx"),
        "a fit-gap",
    ),
    DeliverableSpec(
        "business_case",
        3,
        "Business Case",
        "Document",
        "Options, costs, benefits and a recommendation.",
        "decide",
        (),
        "",
    ),
    DeliverableSpec(
        "roadmap",
        4,
        "Roadmap and Features",
        "Document",
        "The features to build, in order.",
        "deliver",
        (),
        "",
    ),
)

BY_KEY: Final = {spec.key: spec for spec in CATALOG}

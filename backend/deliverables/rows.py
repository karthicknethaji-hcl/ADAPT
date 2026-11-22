"""The 14 rows of the Deliverables list, from recorded facts only (spec 07 DLV-02 to DLV-05; M8 plan
v2). A status is read from a stored version record or from the existence of the artefact, never
typed. A blank is None. Pure and deterministic: the same facts give the same rows."""

from collections.abc import Mapping
from dataclasses import dataclass

from deliverables import available
from deliverables.catalog import CATALOG, FORMAT_LABELS, PHASE_LINES, PHASES, DeliverableSpec
from deliverables.facts import ArtefactFacts
from deliverables.schemas import DeliverableRow, FormatOut, StaleState, StatusVariant

NOT_RECORDED = "Not recorded"
GEN_AI = "Gen AI"
DETERMINISTIC = "Deterministic"
AUGMENTED = "Augmented LLM workflow"
NO_FORMAT = "No download format in this version"
NOT_CREATED = "Not Created Yet"
LAYER = "Internal working draft, not a client deliverable"


@dataclass(frozen=True)
class Contents:
    """Counts read from the screens' own states, for the rows that say what they hold. A field that
    could not be read is None and the row says "Not recorded"."""

    pages: int | None = None
    steps: int | None = None
    stages: int | None = None
    lanes: int | None = None
    capabilities_checked: int | None = None
    open_items: int | None = None
    raci_rows: int | None = None
    roles: int | None = None
    fit_gap_lines: int | None = None


@dataclass(frozen=True)
class Staleness:
    """The two stale rules that exist today (Discover links older than the map; Design lines older
    than Discover or the target). None means the rule could not be read."""

    discover: bool | None = None
    design: bool | None = None


def _exists(key: str, f: ArtefactFacts) -> bool:
    match key:
        case "map" | "hierarchy":
            return f.capability_map is not None
        case "sources":
            return f.sources > 0
        case "steps" | "process":
            return f.steps > 0
        case "coverage":
            return f.evidence_units > 0 and f.capability_map is not None
        case "items":
            return f.evidence_units > 0
        case "roles":
            return f.roles > 0
        case "questions":
            return f.questions > 0
        case "target":
            return f.target is not None
        case "fitgap":
            return f.generated is not None
        case "requirements":
            return f.generated is not None and f.requirements > 0
    return False


def _ready(key: str, f: ArtefactFacts) -> bool:
    if key in ("map", "hierarchy"):
        return f.capability_map is not None and f.map_confirmed
    return _exists(key, f)


def output_type(key: str, f: ArtefactFacts) -> str:
    """Spec 00 section 3 output labels and spec 02 table 4.1. Business Case and Roadmap have no
    pipeline, so there is nothing to derive and the label is "Not recorded"."""
    match key:
        case "map" | "hierarchy":
            made = f.capability_map
            return GEN_AI if made is not None and made.mode == "generated" else DETERMINISTIC
        case "sources":
            return DETERMINISTIC
        case "steps" | "process" | "coverage" | "roles":
            return AUGMENTED
        case "items" | "questions":
            return GEN_AI
        case "target":
            return (
                GEN_AI
                if f.target is not None and f.target.chosen_from == "suggestion"
                else DETERMINISTIC
            )
        case "fitgap" | "requirements":
            live = f.generated is not None and f.generated.mode == "live"
            return AUGMENTED if live else DETERMINISTIC
    return NOT_RECORDED


def _status(key: str, f: ArtefactFacts) -> tuple[str, StatusVariant]:
    if key in ("business_case", "roadmap"):
        return "Upcoming", "purple"
    if not _exists(key, f):
        return NOT_CREATED, "neutral"
    if key in ("map", "hierarchy"):
        if f.map_confirmed:
            return (f"Baseline v{f.map_version}" if f.map_version else "Baseline"), "green"
        mode = f.capability_map.mode if f.capability_map is not None else "generated"
        return ("Draft, to confirm" if mode == "generated" else "Supplied, not confirmed"), "amber"
    if key in ("sources", "target"):
        return "Recorded", "green"
    if key == "questions":
        return NOT_RECORDED, "neutral"  # no recorded state other than existence (decision D-07)
    if key in ("fitgap", "requirements"):
        if f.design_frozen:
            return f"Confirmed v{f.design_label}", "green"
        return f"Draft v{f.design_label}", "amber"
    if f.discover_frozen:
        return f"Approved v{f.discover_label}", "green"
    return (f"Draft v{f.discover_label}" if f.discover_draft else "Draft"), "amber"


def _plural(count: int, noun: str) -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def _contents(key: str, f: ArtefactFacts, c: Contents) -> str | None:
    if not _exists(key, f):
        return None
    match key:
        case "map":
            levels = f.map_levels
            return ", ".join(f"Level {n}: {levels.get(n, 0)}" for n in (1, 2, 3, 4))
        case "hierarchy":
            return _plural(sum(f.map_levels.values()), "item")
        case "sources":
            pages = "pages not recorded" if c.pages is None else _plural(c.pages, "page")
            return f"{_plural(f.sources, 'document')}, {pages}"
        case "steps":
            return None if c.steps is None else _plural(c.steps, "step")
        case "process":
            if c.stages is None or c.lanes is None:
                return None
            return f"{_plural(c.stages, 'stage')}, {_plural(c.lanes, 'role')}"
        case "coverage":
            if c.capabilities_checked is None:
                return None
            word = "capability" if c.capabilities_checked == 1 else "capabilities"
            return f"{c.capabilities_checked} {word} checked"
        case "items":
            return None if c.open_items is None else _plural(c.open_items, "item")
        case "roles":
            if c.raci_rows is None or c.roles is None:
                return None
            return f"{_plural(c.raci_rows, 'row')}, {_plural(c.roles, 'role')}"
        case "questions":
            return _plural(f.questions, "question")
        case "target":
            return f"One target: {f.target.vendor} {f.target.product}".strip() if f.target else None
        case "fitgap":
            return None if c.fit_gap_lines is None else _plural(c.fit_gap_lines, "line")
        case "requirements":
            return _plural(f.requirements, "requirement")
    return None


def _stale(key: str, f: ArtefactFacts, rules: Staleness) -> StaleState:
    if not _exists(key, f):
        return "not_evaluated"
    if key in ("steps", "process", "coverage", "items", "roles", "questions"):
        flag = rules.discover
    elif key in ("fitgap", "requirements"):
        flag = rules.design
    else:
        return "not_evaluated"
    if flag is None:
        return "not_evaluated"
    return "stale" if flag else "current"


def _reason(spec: DeliverableSpec, f: ArtefactFacts, formats: tuple[str, ...]) -> str | None:
    if spec.key in ("business_case", "roadmap"):
        return NO_FORMAT
    if not _exists(spec.key, f):
        return f"Needs: {spec.needs}"
    if not _ready(spec.key, f):
        return "Needs: a confirmed baseline"
    return None if formats else NO_FORMAT


def build_rows(
    facts: ArtefactFacts,
    contents: Contents | None = None,
    staleness: Staleness | None = None,
    offered: Mapping[str, tuple[str, ...]] | None = None,
) -> list[DeliverableRow]:
    counts = contents if contents is not None else Contents()
    rules = staleness if staleness is not None else Staleness()
    offer = offered if offered is not None else available.AVAILABLE
    rows: list[DeliverableRow] = []
    for spec in CATALOG:
        formats = tuple(fmt for fmt in spec.formats if fmt in offer.get(spec.key, ()))
        status, variant = _status(spec.key, facts)
        ready = _ready(spec.key, facts)
        reason = _reason(spec, facts, formats)
        rows.append(
            DeliverableRow(
                key=spec.key,
                phase=spec.phase,
                phase_name=PHASES[spec.phase],
                name=spec.name,
                kind=spec.kind,
                description=spec.description,
                output_type=output_type(spec.key, facts),
                status=status,
                status_variant=variant,
                contents=_contents(spec.key, facts, counts),
                exists=_exists(spec.key, facts),
                ready=ready,
                reason=reason,
                stale=_stale(spec.key, facts, rules),
                formats=[FormatOut(id=fmt, label=FORMAT_LABELS[fmt]) for fmt in formats]
                if ready
                else [],
                open_path=spec.open_path,
                open_enabled=_exists(spec.key, facts) or spec.key in ("business_case", "roadmap"),
            )
        )
    return rows


def ready_count(facts: ArtefactFacts) -> int:
    """The deliverables Home counts: those whose artefact is recorded and downloadable."""
    return sum(1 for spec in CATALOG if _ready(spec.key, facts))


def phase_line(phase: int) -> str:
    return PHASE_LINES[phase]

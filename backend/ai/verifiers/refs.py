"""Reference and count verifiers (spec 02 section 4.3): id_resolves, count_equals,
units_are_as_is_sources_only, not_supplied_is_not_a_source, name_appears_in_cited_unit."""

from collections.abc import Collection, Iterable, Mapping

from ai.verifiers.findings import Finding
from ai.verifiers.text import norm


def id_resolves(
    references: Iterable[tuple[str, str]], known: Collection[str], *, what: str = "id"
) -> list[Finding]:
    """Every referenced id exists. Each reference is (the thing that refers, the id it names)."""
    return [
        Finding("id_resolves", f"it refers to the {what} {target}, which does not exist", owner)
        for owner, target in references
        if target not in known
    ]


def count_equals(label: str, actual: int, declared: int) -> list[Finding]:
    """A count equals the total declared for it. Counts are computed by code, never asked of the
    model, so a difference is a fault in the data, not a rounding."""
    if actual == declared:
        return []
    return [Finding("count_equals", f"{label}: counted {actual} but {declared} was declared")]


def units_are_as_is_sources_only(
    cited: Iterable[tuple[str, str]],
    unit_source: Mapping[str, str],
    source_role: Mapping[str, str],
) -> list[Finding]:
    """No unit from a source whose role is not As-Is counts as evidence of today's practice.

    `cited` is (the step or item that cites, the unit id it cites)."""
    found: list[Finding] = []
    for owner, unit_id in cited:
        source = unit_source.get(unit_id)
        if source is None:
            found.append(
                Finding(
                    "units_are_as_is_sources_only",
                    f"the cited unit {unit_id} is not among the supplied units",
                    owner,
                )
            )
        elif source_role.get(source) != "As-Is":
            found.append(
                Finding(
                    "units_are_as_is_sources_only",
                    f"the cited unit {unit_id} comes from source {source}, whose role is not As-Is",
                    owner,
                )
            )
    return found


def not_supplied_is_not_a_source(
    name: str, supplied_names: Iterable[str], *, unit_ref: str | None = None
) -> list[Finding]:
    """A document said to be "not supplied" is not among the supplied sources."""
    wanted = norm(name)
    if wanted and any(norm(supplied) == wanted for supplied in supplied_names):
        return [
            Finding(
                "not_supplied_is_not_a_source",
                "the document is listed as not supplied but it is among the supplied sources",
                unit_ref,
            )
        ]
    return []


def name_appears_in_cited_unit(
    name: str, cited_texts: Iterable[str], *, unit_ref: str | None = None
) -> list[Finding]:
    """The name the model gives appears in at least one cited unit's text."""
    wanted = norm(name)
    if wanted and any(wanted in norm(text) for text in cited_texts):
        return []
    return [
        Finding(
            "name_appears_in_cited_unit",
            "the name does not appear in any of the cited units",
            unit_ref,
        )
    ]

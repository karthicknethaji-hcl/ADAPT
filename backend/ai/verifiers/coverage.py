"""Coverage verifier (spec 02 section 4.3, spec 05 DIS-04): coverage_pages_accounted."""

from collections.abc import Collection, Mapping, Sequence

from ai.verifiers.findings import Finding


def coverage_pages_accounted(
    inventory: Mapping[str, Sequence[str]],
    unit_pages: Collection[tuple[str, str]],
    listed: Mapping[tuple[str, str], str],
) -> list[Finding]:
    """Every page of every file yields at least one unit, or is listed with a reason. Nothing is
    skipped silently.

    `inventory` is each source id with its page keys. `unit_pages` is the (source, page) of every
    unit. `listed` is a page with the reason it gave no unit."""
    covered = set(unit_pages)
    found: list[Finding] = []
    for source in sorted(inventory):
        for page in inventory[source]:
            key = (source, page)
            if key in covered:
                continue
            if listed.get(key, "").strip():
                continue
            found.append(
                Finding(
                    "coverage_pages_accounted",
                    "the page gave no unit and is not listed with a reason",
                    f"{source}/{page}",
                )
            )
    return found

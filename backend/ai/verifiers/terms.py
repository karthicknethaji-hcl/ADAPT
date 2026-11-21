"""Excluded-terms verifier (spec 02 section 4.3): forbidden_terms_absent.

The terms come from the engagement profile or the prompt's meta. The default is the list in the
spec. A term is matched as whole words, case-insensitively; it is matched in text a model wrote,
never in a document."""

import re
from collections.abc import Mapping, Sequence
from typing import Final

from ai.verifiers.findings import Finding

DEFAULT_FORBIDDEN_TERMS: Final = (
    "maturity",
    "archetype",
    "big rock",
    "big rocks",
    "investment bucket",
    "investment buckets",
    "archetypes",
    "TCO",
    "ROI",
)


def _pattern(term: str) -> re.Pattern[str]:
    # A space in a term also matches a hyphen: "big-rock" is the same excluded term.
    words = r"[\s\-]+".join(re.escape(word) for word in term.split())
    return re.compile(rf"(?<![A-Za-z0-9]){words}(?![A-Za-z0-9])", re.IGNORECASE)


def forbidden_terms_absent(
    texts: Mapping[str, str], terms: Sequence[str] = DEFAULT_FORBIDDEN_TERMS
) -> list[Finding]:
    """None of the excluded terms appears in the generated text. `texts` maps a reference (a node
    id, a field path) to the text a model wrote there."""
    patterns = [(term, _pattern(term)) for term in terms if term.strip()]
    found: list[Finding] = []
    for ref, text in texts.items():
        for term, pattern in patterns:
            if pattern.search(text):
                found.append(
                    Finding(
                        "forbidden_terms_absent",
                        f"the excluded term “{term}” appears in the text",
                        ref,
                    )
                )
    return found

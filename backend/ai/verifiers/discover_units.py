"""Evidence-unit verifiers for p02 and p03.extract_evidence_units (M5; spec 02 section 4.3; spec 05
DIS-01 to DIS-05; M5 plan sections 3 and 6).

Each is a pure function over plain data. All of them work on words and ids, never on meaning: a unit
whose mode matches its page, whose id carries the right page, whose variant is a word on the page,
can still be the wrong reading of that page. The limit is shown to the user, not hidden.

Decisions taken here, each [P] (a proposal, not agreed):
- [P] `mode_matches_page`: a page of kind "text" needs mode "text"; a page of kind "no_text" or
  "vision" needs mode "vision". A page that is not in the inventory, or a mode that is neither word,
  is rejected.
- [P] `temp_ids_unique` takes any list of temporary ids (units u-n, stages s-n, lanes l-n, steps
  t-n). A repeated id fails the reply, so the caller asks again (plan A4); nothing is renumbered.
- [P] `unit_id_page_matches_location` also checks that the source id inside the unit id is the
  unit's source, and refuses a unit id that is not of the form EU-<source>-<page, 3 digits>-<seq, 2
  digits>. Run it on live units only: a unit loaded from the reference data may have another form.
  The location form is "p. N" (the PDF's physical page, 1-based).
- [P] `force_vision_spot_check_pending` leaves "rejected" and "verified_by_human" alone: a unit that
  failed a verifier stays rejected (non-negotiable 3) and a person's check is not undone by code.
  Every other state of a vision unit becomes "vision_spot_check_pending". The check
  `status_forced_to_vision_spot_check_pending_by_code` also refuses a unit that is not a vision unit
  but is pending a spot check, because only an image-read unit has one.
- [P] `scope_scan_if_profile_sets_terms` runs `forbidden_terms_absent` only on terms the profile
  sets. With none it returns no finding and `scope_scan_note` returns the sentence that says it did
  not run, for the run record.
- [P] `variant_appears_in_page_heading` and `subject_appears_in_page_text` match whole words in
  order, case and punctuation ignored, in the text the caller passes. The caller chooses what that
  text is (the cited page, and for a variant a heading that sits on an earlier page of the same
  source if it wants to allow that). The heading check cannot tell a heading from a body line: the
  serialised page text carries no line kinds here. `subject_appears_in_page_text` is the plan's
  `subject_appears_in_quote` renamed, because a subject need not be in the quote.

A reason names the rule and the unit, never the text of a document or a value a model wrote.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from ai.verifiers.findings import Finding
from ai.verifiers.structure import shown
from ai.verifiers.terms import forbidden_terms_absent

#: An id a model wrote is shown in a reason at most this long.
MAX_ID_SHOWN: Final = 40

VISION_SPOT_CHECK_PENDING: Final = "vision_spot_check_pending"
#: Verification states code never overwrites with the spot-check state.
_KEEP_VERIFICATION: Final = frozenset({"rejected", "verified_by_human"})

_UNIT_ID: Final = re.compile(r"EU-(?P<source>.+)-(?P<page>[0-9]{3})-(?P<sequence>[0-9]{2,3})")
_LOCATION: Final = re.compile(r"p\. ?(?P<page>[0-9]+)")
_WORD: Final = re.compile(r"[^\W_]+")


@dataclass(frozen=True)
class UnitMode:
    """The mode a unit says it was read in, and the page it cites."""

    ref: str
    source_id: str
    location: str
    mode: str


@dataclass(frozen=True)
class UnitLocation:
    """A unit's id and the source and location stored on it."""

    unit_id: str
    source_id: str
    location: str


@dataclass(frozen=True)
class UnitStatus:
    """A unit's mode and its verification state."""

    unit_id: str
    mode: str
    verification: str


@dataclass(frozen=True)
class UnitClaim:
    """A value a unit carries (a variant, a subject) and the page it cites."""

    ref: str
    source_id: str
    location: str
    value: str | None


def _id(text: str) -> str:
    return shown(text, MAX_ID_SHOWN)


# --- mode_matches_page ---------------------------------------------------------------------------


def mode_matches_page(
    units: Sequence[UnitMode], page_kinds: Mapping[tuple[str, str], str]
) -> list[Finding]:
    """A unit's mode equals the kind of the page it cites: text for a text page, vision for a page
    with no text layer or a page read as an image. `page_kinds` maps (source id, location) to the
    page's kind: "text", "no_text" or "vision"."""
    found: list[Finding] = []
    for unit in units:
        kind = page_kinds.get((unit.source_id, unit.location))
        if kind is None:
            found.append(
                Finding(
                    "mode_matches_page",
                    "the unit cites a page that is not in the inventory",
                    unit.ref,
                )
            )
            continue
        if unit.mode not in ("text", "vision"):
            found.append(
                Finding("mode_matches_page", "the unit's mode is neither text nor vision", unit.ref)
            )
            continue
        expected = "text" if kind == "text" else "vision"
        if unit.mode != expected:
            found.append(
                Finding(
                    "mode_matches_page",
                    f"the unit says mode {unit.mode} but its page is of kind {kind}, which is "
                    f"read in mode {expected}",
                    unit.ref,
                )
            )
    return found


# --- ids (A4) ------------------------------------------------------------------------------------


def temp_ids_unique(temp_ids: Sequence[str]) -> list[Finding]:
    """No two entries of one reply have the same temporary id. A temporary id means something
    only inside one call, so a repeat makes the reply a failed ask (plan A4). Each repeat is a
    finding."""
    seen: set[str] = set()
    found: list[Finding] = []
    for temp_id in temp_ids:
        if temp_id in seen:
            found.append(
                Finding(
                    "temp_ids_unique",
                    f"the temporary id {_id(temp_id)} is used more than once in this reply",
                    temp_id,
                )
            )
        seen.add(temp_id)
    return found


def unit_id_page_matches_location(units: Sequence[UnitLocation]) -> list[Finding]:
    """A real unit id EU-<source>-<page>-<sequence> names the page and the source that the unit's
    stored location and source_id name (plan A4)."""
    found: list[Finding] = []
    for unit in units:
        parsed = _UNIT_ID.fullmatch(unit.unit_id)
        if parsed is None:
            found.append(
                Finding(
                    "unit_id_page_matches_location",
                    "the unit id is not of the form "
                    "EU-<source>-<page, 3 digits>-<n, 2 or 3 digits>",
                    unit.unit_id,
                )
            )
            continue
        located = _LOCATION.fullmatch(unit.location)
        if located is None:
            found.append(
                Finding(
                    "unit_id_page_matches_location",
                    "the unit's location is not of the form p. <number>",
                    unit.unit_id,
                )
            )
        elif int(located["page"]) != int(parsed["page"]):
            found.append(
                Finding(
                    "unit_id_page_matches_location",
                    f"the unit id names page {int(parsed['page'])} but its location is page "
                    f"{int(located['page'])}",
                    unit.unit_id,
                )
            )
        if parsed["source"] != unit.source_id:
            found.append(
                Finding(
                    "unit_id_page_matches_location",
                    "the source in the unit id is not the unit's source",
                    unit.unit_id,
                )
            )
    return found


# --- p02: status forced by code ------------------------------------------------------------------


def force_vision_spot_check_pending(mode: str, said: str) -> str:
    """The verification state code stores, whatever the model said: "vision_spot_check_pending" for
    a vision unit. A unit that failed a verifier stays "rejected" and a unit a person checked stays
    "verified_by_human". A unit that is not a vision unit keeps the state it was given."""
    if mode != "vision" or said in _KEEP_VERIFICATION:
        return said
    return VISION_SPOT_CHECK_PENDING


def status_forced_to_vision_spot_check_pending_by_code(
    units: Sequence[UnitStatus],
) -> list[Finding]:
    """A stored unit conforms: a vision unit is pending a spot check, rejected, or checked by a
    person, and never "verified" or "proposed" on the model's say-so; a unit that is not a vision
    unit is never pending a spot check."""
    found: list[Finding] = []
    for unit in units:
        if unit.mode == "vision":
            allowed = _KEEP_VERIFICATION | {VISION_SPOT_CHECK_PENDING}
            if unit.verification not in allowed:
                found.append(
                    Finding(
                        "status_forced_to_vision_spot_check_pending_by_code",
                        f"the unit was read from an image but its verification is "
                        f"{unit.verification}, not {VISION_SPOT_CHECK_PENDING}",
                        unit.unit_id,
                    )
                )
        elif unit.verification == VISION_SPOT_CHECK_PENDING:
            found.append(
                Finding(
                    "status_forced_to_vision_spot_check_pending_by_code",
                    "the unit was not read from an image but waits for an image spot check",
                    unit.unit_id,
                )
            )
    return found


# --- scope scan ----------------------------------------------------------------------------------

SCOPE_SCAN_NOT_RUN: Final = (
    "no excluded terms are set in the engagement profile, so the scope scan did not run"
)


def _terms_set(profile_terms: Sequence[str] | None) -> list[str]:
    return [term for term in (profile_terms or ()) if term.strip()]


def scope_scan_note(profile_terms: Sequence[str] | None) -> str | None:
    """The sentence for the run record when the scan did not run, or None when it did."""
    return None if _terms_set(profile_terms) else SCOPE_SCAN_NOT_RUN


def scope_scan_if_profile_sets_terms(
    texts: Mapping[str, str], profile_terms: Sequence[str] | None
) -> list[Finding]:
    """Run the excluded-terms check on text a model wrote, only when the engagement profile sets
    terms. With none this is a no-op: no finding, and `scope_scan_note` says it did not run. The
    default list of the spec is not used here: a profile that sets nothing asks for no scan."""
    terms = _terms_set(profile_terms)
    if not terms:
        return []
    return [
        Finding("scope_scan_if_profile_sets_terms", finding.reason, finding.unit_ref)
        for finding in forbidden_terms_absent(texts, terms)
    ]


# --- variant and subject -------------------------------------------------------------------------


def _words(text: str) -> list[str]:
    return [word.casefold() for word in _WORD.findall(text)]


def _contains_words(value: str, text: str) -> bool | None:
    """True if the value's words are in the text as whole words, in order and next to each other;
    None if the value has no word to look for."""
    wanted = _words(value)
    if not wanted:
        return None
    haystack = _words(text)
    size = len(wanted)
    return any(
        haystack[start : start + size] == wanted for start in range(len(haystack) - size + 1)
    )


def _claims_in_text(
    verifier: str,
    claims: Sequence[UnitClaim],
    pages: Mapping[tuple[str, str], str],
    where: str,
    what: str,
) -> list[Finding]:
    found: list[Finding] = []
    for claim in claims:
        if claim.value is None:
            continue
        text = pages.get((claim.source_id, claim.location))
        if text is None:
            found.append(
                Finding(verifier, "the unit cites a page that is not available", claim.ref)
            )
            continue
        present = _contains_words(claim.value, text)
        if present is None:
            found.append(Finding(verifier, f"the {what} has no letters or digits", claim.ref))
        elif not present:
            found.append(Finding(verifier, f"the {what} does not appear in {where}", claim.ref))
    return found


def variant_appears_in_page_heading(
    claims: Sequence[UnitClaim], pages: Mapping[tuple[str, str], str]
) -> list[Finding]:
    """A variant a unit names is a set of words that appears in the page text; a null variant needs
    nothing. A variant is set only from the source's own heading, never from the topic of a
    sentence (the prompt's rule), so one that is not on the page is invented."""
    return _claims_in_text(
        "variant_appears_in_page_heading", claims, pages, "the cited page text", "variant"
    )


def subject_appears_in_page_text(
    claims: Sequence[UnitClaim], pages: Mapping[tuple[str, str], str]
) -> list[Finding]:
    """A subject a unit names (a role or actor) is a set of words that appears in the page text; a
    null subject needs nothing. The subject need not be in the quote, so the page is searched."""
    return _claims_in_text(
        "subject_appears_in_page_text", claims, pages, "the cited page text", "subject"
    )


__all__ = [
    "SCOPE_SCAN_NOT_RUN",
    "VISION_SPOT_CHECK_PENDING",
    "UnitClaim",
    "UnitLocation",
    "UnitMode",
    "UnitStatus",
    "force_vision_spot_check_pending",
    "mode_matches_page",
    "scope_scan_if_profile_sets_terms",
    "scope_scan_note",
    "status_forced_to_vision_spot_check_pending_by_code",
    "subject_appears_in_page_text",
    "temp_ids_unique",
    "unit_id_page_matches_location",
    "variant_appears_in_page_heading",
]

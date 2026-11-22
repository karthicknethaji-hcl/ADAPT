"""Verifiers for roles, RACI and rules (M6b; spec 05 DIS-20 to DIS-30, DIS-43; the prompts
p08.extract_roles, p08.assign_raci, p08.extract_rules and, in M6c, p12.refine_roles and
p12.refine_questions).

They compare ids, words and counts, never meaning: a role whose name is in a cited unit is not
thereby
a role the unit describes, and a letter with an allowed trigger is not thereby the right letter. The
semantic correctness of C and I is not verified by script (spec 02 4.3, "Known limits"); a person
reads
a sample. A finding names the rule and the position, never the text of a document.

Decisions taken here, each [P] (a proposal, not agreed):
- [P] A role is "named in a unit" when its name, or one of its aliases, is a normalised substring
  of a
  cited unit's quote. `norm` keeps letters and digits only, so case, spacing and punctuation do not
  matter.
- [P] A unit whose statement kind the model did not give is not a field and not not-a-field: the
  signature check then asks for a review and does not reject (the reference initiative's units carry
  no kind).
- [P] Which trigger earns which letter, from the p08.assign_raci prompt: R rests on a signature
  line,
  the lane, responsibility wording or a responsibility item; A only on a signature line or wording
  of
  accountability (a lane alone earns R, never A); C and I only on a verb, always Inferred.
- [P] A letter R or A tagged Inferred is not rejected: the prompt says they are Stated when earned,
  so
  an Inferred one is asked about in review.
- [P] A rule's Must-Have: Yes needs at least one criterion; Unsure needs a reason; No needs none
  and a
  reason. Trigger words must be words of a cited unit (`trigger_words_in_unit`).
- [P] A rule's statement is the source's own words, cut only with an ellipsis: every part must be a
  normalised substring of a cited unit's quote (any one of them).
"""

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from ai.verifiers.findings import REVIEW, Finding
from ai.verifiers.structure import shown
from ai.verifiers.text import norm, quote_parts

MAX_REF_SHOWN: Final = 40
RULE_TRIGGERS: Final = {
    "R": frozenset({"signature_line", "lane", "responsibility_wording", "responsibility_item"}),
    "A": frozenset({"signature_line", "accountability_wording"}),
}
INFERRED_LETTERS: Final = frozenset({"C", "I"})
CONFIDENCES: Final = frozenset({"High", "Medium", "Low"})
CRITERIA: Final = frozenset(
    {
        "safety_critical",
        "check_or_approval",
        "legal_regulatory_compliance",
        "financial_regulation",
        "explicitly_mandated",
        "blocks_other_work",
    }
)
NOT_STATED: Final = "Not stated in source"


def _ref(value: str) -> str:
    return shown(value, MAX_REF_SHOWN)


def _texts(unit_ids: Sequence[str], quotes: Mapping[str, str]) -> list[str]:
    return [quotes[unit] for unit in unit_ids if unit in quotes]


# --- roles (p08.extract_roles) --------------------------------------------------------------------


@dataclass(frozen=True)
class RoleClaim:
    ref: str
    name: str
    aliases: Sequence[str]
    #: Every unit the role cites: tier, qualification, authority, responsibilities and its aliases.
    unit_ids: Sequence[str]


def role_named_in_unit(roles: Sequence[RoleClaim], quotes: Mapping[str, str]) -> list[Finding]:
    """A role's name, or one of its aliases, appears in a unit the role cites."""
    found: list[Finding] = []
    for role in roles:
        haystack = " ".join(norm(text) for text in _texts(role.unit_ids, quotes))
        names = [norm(role.name), *(norm(alias) for alias in role.aliases)]
        if not any(name and name in haystack for name in names):
            found.append(
                Finding(
                    "role_named_in_unit",
                    "neither the name of the role nor an alias appears in any unit the role cites",
                    _ref(role.ref),
                )
            )
    return found


@dataclass(frozen=True)
class SignatureClaim:
    ref: str
    unit_id: str


def signature_unit_is_field(
    lines: Sequence[SignatureClaim], kinds: Mapping[str, str | None]
) -> list[Finding]:
    """A signature line cites a unit of kind field. A unit whose kind is not given is asked about in
    review; it is not rejected."""
    found: list[Finding] = []
    for line in lines:
        kind = kinds.get(line.unit_id)
        if kind == "field":
            continue
        if kind is None:
            found.append(
                Finding(
                    "signature_unit_is_field",
                    "the cited unit has no statement kind, so it cannot be told to be a field",
                    _ref(line.ref),
                    REVIEW,
                )
            )
        else:
            found.append(
                Finding(
                    "signature_unit_is_field",
                    "a signature line cites a unit that is not a field",
                    _ref(line.ref),
                )
            )
    return found


def no_silent_merge(
    roles: Sequence[RoleClaim], possible_duplicates: Sequence[tuple[str, str]]
) -> list[Finding]:
    """Two roles are not merged unless a unit says so: no alias of one role is the name of another.
    A possible duplicate is a note, not a role: one that names a role that is not in the list is
    listed for a person and not stored, and never fails the roles that were found (a finding that
    names no proposed role would fail the whole reply)."""
    found: list[Finding] = []
    names = {norm(role.name): role.ref for role in roles}
    for role in roles:
        for alias in role.aliases:
            other = names.get(norm(alias))
            if other is not None and other != role.ref:
                found.append(
                    Finding(
                        "no_silent_merge",
                        "an alias of this role is the name of another role: two roles were merged",
                        _ref(role.ref),
                    )
                )
    for number, (role_a, role_b) in enumerate(possible_duplicates, start=1):
        if norm(role_a) not in names or norm(role_b) not in names:
            found.append(
                Finding(
                    "no_silent_merge",
                    "a possible duplicate names a role that is not in the list",
                    f"possible duplicate {number}",
                    REVIEW,
                )
            )
    return found


# --- RACI (p08.assign_raci, p12.refine_roles) ---------------------------------------------------


@dataclass(frozen=True)
class CellClaim:
    ref: str
    role: str
    letter: str
    tag: str
    trigger_kind: str
    trigger_unit_id: str
    verb: str | None
    confidence: str | None


def role_in_list(cells: Sequence[CellClaim], role_names: Collection[str]) -> list[Finding]:
    """A cell names a role exactly as the roles list spells it."""
    known = set(role_names)
    return [
        Finding("role_in_list", "the cell names a role that is not in the roles list", _ref(c.ref))
        for c in cells
        if c.role not in known
    ]


def a_trigger_allowed(cells: Sequence[CellClaim]) -> list[Finding]:
    """The trigger a letter rests on is one that earns it. A lane alone earns R, never A."""
    found: list[Finding] = []
    for cell in cells:
        if cell.letter in RULE_TRIGGERS and cell.trigger_kind not in RULE_TRIGGERS[cell.letter]:
            found.append(
                Finding(
                    "a_trigger_allowed",
                    f"the trigger does not earn the letter {cell.letter}",
                    _ref(cell.ref),
                )
            )
    return found


def c_and_i_are_inferred(cells: Sequence[CellClaim]) -> list[Finding]:
    """C and I are always Inferred and rest on a verb. R or A tagged Inferred is asked about."""
    found: list[Finding] = []
    for cell in cells:
        if cell.letter in INFERRED_LETTERS:
            if cell.tag != "Inferred":
                found.append(
                    Finding(
                        "c_and_i_are_inferred", "C and I are Inferred, never Stated", _ref(cell.ref)
                    )
                )
            elif cell.trigger_kind != "verb":
                found.append(
                    Finding("c_and_i_are_inferred", "C and I rest on a verb", _ref(cell.ref))
                )
        elif cell.tag == "Inferred":
            found.append(
                Finding(
                    "c_and_i_are_inferred",
                    "an R or an A is Inferred; the prompt says they are Stated when earned",
                    _ref(cell.ref),
                    REVIEW,
                )
            )
    return found


def inferred_has_verb(cells: Sequence[CellClaim]) -> list[Finding]:
    """An Inferred letter quotes its verb and gives a confidence of High, Medium or Low."""
    found: list[Finding] = []
    for cell in cells:
        if cell.tag != "Inferred":
            continue
        if not (cell.verb or "").strip():
            found.append(
                Finding("inferred_has_verb", "an Inferred letter has no verb", _ref(cell.ref))
            )
        elif cell.confidence not in CONFIDENCES:
            found.append(
                Finding(
                    "inferred_has_verb",
                    "an Inferred letter has no confidence of High, Medium or Low",
                    _ref(cell.ref),
                )
            )
    return found


def verb_is_substring_of_cited_unit(
    cells: Sequence[CellClaim], quotes: Mapping[str, str]
) -> list[Finding]:
    """The quoted verb is words of the unit the letter cites."""
    found: list[Finding] = []
    for cell in cells:
        verb = norm(cell.verb or "")
        if not verb:
            continue
        if cell.trigger_unit_id not in quotes or verb not in norm(quotes[cell.trigger_unit_id]):
            found.append(
                Finding(
                    "verb_is_substring_of_cited_unit",
                    "the verb is not in the unit the letter cites",
                    _ref(cell.ref),
                )
            )
    return found


def every_step_has_a_row(step_ids: Collection[str], row_step_ids: Sequence[str]) -> list[Finding]:
    """There is one row for every step, and no row for a step that is not there."""
    found: list[Finding] = []
    wanted = set(step_ids)
    seen: set[str] = set()
    for step in row_step_ids:
        if step not in wanted:
            found.append(
                Finding("every_step_has_a_row", "a row is for a step that is not there", _ref(step))
            )
        elif step in seen:
            found.append(
                Finding("every_step_has_a_row", "a step has more than one row", _ref(step))
            )
        seen.add(step)
    found.extend(
        Finding("every_step_has_a_row", "a step has no row", _ref(step))
        for step in sorted(wanted - seen)
    )
    return found


# --- rules (p08.extract_rules, p12.refine_roles) ------------------------------------------------


@dataclass(frozen=True)
class RuleClaim:
    ref: str
    statement: str
    unit_ids: Sequence[str]
    rule_type: str
    actors: Sequence[str]
    condition: str | None
    legal_reference: bool
    verify_externally: bool
    must_have: str
    criteria: Sequence[str]
    trigger_words: Sequence[str]
    reason: str | None


#: Where each unit stands in the batch the model was given: its source and its index in the order of
#: the document. Units may only be joined when they are neighbours in one source.
Positions = Mapping[str, tuple[str, int]]
#: The most units a statement may be joined from. The prompt asks for at most three.
MAX_JOINED_UNITS: Final = 4


def _neighbours(unit_ids: Sequence[str], positions: Positions | None) -> bool:
    """The units follow one another in one source, with none between. With no positions given the
    check is not made (a caller that has no document order)."""
    if positions is None:
        return True
    places = [positions.get(unit) for unit in unit_ids]
    if any(place is None for place in places):
        return False
    found = [place for place in places if place is not None]
    return all(
        later[0] == earlier[0] and later[1] == earlier[1] + 1
        for earlier, later in zip(found, found[1:], strict=False)
    )


def _whole_units_in_order(
    part: str, cited: Sequence[tuple[str, str]], positions: Positions | None
) -> bool:
    """`part` is the whole text of two or more of the cited units, in the order they were cited, and
    those units are neighbours in the document.

    A sentence is often spread over consecutive units (a condition in one, the obligation in the
    next). A statement that joins their whole quotes is still the source's own words, with nothing
    added or left out; it is accepted without an ellipsis between them. Units that are far apart,
    or from two sources, are never joined: the source did not write that sentence."""
    if len(cited) > MAX_JOINED_UNITS:
        return False

    def walk(rest: str, start: int, chosen: Sequence[str]) -> bool:
        if not rest:
            return len(chosen) >= 2 and _neighbours(chosen, positions)
        return any(
            cited[i][1] != ""
            and rest.startswith(cited[i][1])
            and walk(rest[len(cited[i][1]) :], i + 1, [*chosen, cited[i][0]])
            for i in range(start, len(cited))
        )

    return walk(part, 0, [])


def statement_is_substring_of_cited_unit(
    rules: Sequence[RuleClaim],
    quotes: Mapping[str, str],
    positions: Positions | None = None,
) -> list[Finding]:
    """Every part of the statement (cut only with an ellipsis) is words of a cited unit, or is the
    whole quotes of several neighbouring cited units joined in the order cited."""
    found: list[Finding] = []
    for rule in rules:
        cited = [(unit, norm(quotes[unit])) for unit in rule.unit_ids if unit in quotes]
        haystacks = [text for _, text in cited]
        parts = quote_parts(rule.statement)
        if not parts or any(
            not (
                any(part in text for text in haystacks)
                or _whole_units_in_order(part, cited, positions)
            )
            for part in parts
        ):
            found.append(
                Finding(
                    "statement_is_substring_of_cited_unit",
                    "the statement is not the words of a unit the rule cites",
                    _ref(rule.ref),
                )
            )
    return found


#: The fewest words a rule's statement may have. Two words are a topic, not a rule.
MIN_RULE_WORDS: Final = 3
_ELLIPSES: Final = ("…", "...")
#: A statement that ends on one of these has stopped before its clause is finished: it is the
#: lead-in of a list ("... whenever"), not the rule. Trailing dashes and the replacement character
#: a bad PDF read leaves behind are looked past.
_DANGLING: Final = frozenset(
    {
        "whenever",
        "when",
        "if",
        "unless",
        "until",
        "and",
        "or",
        "but",
        "that",
        "which",
        "where",
        "while",
        "before",
        "after",
        "because",
        "the",
        "a",
        "an",
        "of",
        "to",
        "by",
        "for",
        "with",
        "as",
        "than",
        "per",
    }
)
_TRAILING_MARKS: Final = "-–—­� "


def _last_word(text: str) -> str:
    """The last word as written: "Annex A" ends in a letter, not in the word "a"."""
    words = text.rstrip(_TRAILING_MARKS).split()
    return words[-1] if words else ""


def _word_count(text: str) -> int:
    return sum(1 for word in text.split() if any(character.isalnum() for character in word))


def statement_is_complete_rule(rules: Sequence[RuleClaim]) -> list[Finding]:
    """The statement is built like a rule and not like a piece of one (p08.extract_rules v2).

    Rejected, because no reading of the words can repair them: a statement that begins or ends with
    an ellipsis (it starts or stops in the middle of the source's sentence), one that ends with a
    colon (it introduces a list and says nothing itself), one that ends on a connecting word such as
    "whenever" or "if" (the lead-in of a list, without its items), and one of fewer than three
    words (a topic or a label). A statement whose first letter is lower case is asked about in
    review: it may be the second half of a sentence, but a source also has bullets that begin in
    lower case.

    It checks the shape of the words, never their meaning: a rule that passes is not thereby a good
    rule, and a person still reads a sample."""
    found: list[Finding] = []
    for rule in rules:
        text = rule.statement.strip()
        ref = _ref(rule.ref)
        # An ellipsis in brackets, "[…]" or "(...)", is still an ellipsis at the edge.
        if text.lstrip("[( ").startswith(_ELLIPSES):
            found.append(
                Finding(
                    "statement_is_complete_rule",
                    "the statement begins with an ellipsis, so it starts mid-sentence",
                    ref,
                )
            )
        if text.rstrip(")] ").endswith(_ELLIPSES):
            found.append(
                Finding(
                    "statement_is_complete_rule",
                    "the statement ends with an ellipsis, so it stops before the sentence does",
                    ref,
                )
            )
        if text.endswith(":"):
            found.append(
                Finding(
                    "statement_is_complete_rule",
                    "the statement ends with a colon: it introduces something, it states nothing",
                    ref,
                )
            )
        if text.rstrip(_TRAILING_MARKS).endswith(","):
            found.append(
                Finding(
                    "statement_is_complete_rule",
                    "the statement ends with a comma, so its sentence goes on",
                    ref,
                )
            )
        if _last_word(text) in _DANGLING:
            found.append(
                Finding(
                    "statement_is_complete_rule",
                    "the statement ends on a connecting word, so its clause is unfinished",
                    ref,
                )
            )
        if _word_count(text) < MIN_RULE_WORDS:
            found.append(
                Finding(
                    "statement_is_complete_rule",
                    f"the statement has fewer than {MIN_RULE_WORDS} words: it names a topic or a "
                    "label and states no rule",
                    ref,
                )
            )
        # The first character as written: a line that opens with a number or a bracket is not a
        # sentence that lost its start.
        if text[:1].isalpha() and text[:1].islower():
            found.append(
                Finding(
                    "statement_is_complete_rule",
                    "the statement begins with a lower case letter and may be the middle of a "
                    "sentence",
                    ref,
                    REVIEW,
                )
            )
    return found


def must_have_has_criteria(rules: Sequence[RuleClaim]) -> list[Finding]:
    """Yes names a criterion, Unsure says why, No names none and says why. Every criterion is one of
    the six."""
    found: list[Finding] = []
    for rule in rules:
        unknown = [c for c in rule.criteria if c not in CRITERIA]
        if unknown:
            found.append(
                Finding(
                    "must_have_has_criteria", "a criterion is not one of the six", _ref(rule.ref)
                )
            )
        elif rule.must_have == "Yes" and not rule.criteria:
            found.append(
                Finding(
                    "must_have_has_criteria", "Must-Have Yes names no criterion", _ref(rule.ref)
                )
            )
        elif rule.must_have == "No" and rule.criteria:
            found.append(
                Finding(
                    "must_have_has_criteria",
                    "Must-Have No names a criterion that fired",
                    _ref(rule.ref),
                )
            )
        elif rule.must_have in ("Unsure", "No") and not (rule.reason or "").strip():
            found.append(
                Finding(
                    "must_have_has_criteria",
                    f"Must-Have {rule.must_have} gives no reason",
                    _ref(rule.ref),
                )
            )
    return found


def trigger_words_in_unit(rules: Sequence[RuleClaim], quotes: Mapping[str, str]) -> list[Finding]:
    """The words that made a criterion fire are words of a cited unit; a Yes with criteria and no
    words is rejected."""
    found: list[Finding] = []
    for rule in rules:
        haystacks = [norm(text) for text in _texts(rule.unit_ids, quotes)]
        if rule.criteria and not rule.trigger_words:
            found.append(
                Finding(
                    "trigger_words_in_unit", "criteria fired with no trigger words", _ref(rule.ref)
                )
            )
        for word in rule.trigger_words:
            if not norm(word) or not any(norm(word) in text for text in haystacks):
                found.append(
                    Finding(
                        "trigger_words_in_unit",
                        "a trigger word is not words of a unit the rule cites",
                        _ref(rule.ref),
                    )
                )
                break
    return found


def condition_in_unit(
    rules: Sequence[RuleClaim],
    quotes: Mapping[str, str],
    positions: Positions | None = None,
) -> list[Finding]:
    """A condition is the exact words of a cited unit, or null. No value is supplied that the unit
    does not hold. Where the cited units are neighbours in one source (a lead-in and its list
    item), a condition may run from one into the next."""
    found: list[Finding] = []
    for rule in rules:
        if rule.condition is None or not rule.condition.strip():
            continue
        texts = [norm(text) for text in _texts(rule.unit_ids, quotes)]
        joined = (
            ["".join(texts)]
            if 2 <= len(texts) <= MAX_JOINED_UNITS and _neighbours(rule.unit_ids, positions)
            else []
        )
        wanted = norm(rule.condition)
        if not any(wanted in text for text in [*texts, *joined]):
            found.append(
                Finding(
                    "condition_in_unit",
                    "the condition is not words of a unit the rule cites",
                    _ref(rule.ref),
                )
            )
    return found


def actor_in_list(rules: Sequence[RuleClaim], role_names: Collection[str]) -> list[Finding]:
    """An actor is a role of the roles list, or the words "Not stated in source"."""
    known = set(role_names) | {NOT_STATED}
    return [
        Finding("actor_in_list", "an actor is not in the roles list", _ref(rule.ref))
        for rule in rules
        if any(actor not in known for actor in rule.actors)
    ]


def type_in_profile_list(rules: Sequence[RuleClaim], types: Collection[str]) -> list[Finding]:
    """A rule's type is one the engagement profile lists, or "other"."""
    known = {norm(name) for name in types} | {"other"}
    return [
        Finding("type_in_profile_list", "the type is not one the profile lists", _ref(rule.ref))
        for rule in rules
        if norm(rule.rule_type) not in known
    ]


def verify_externally_follows_unit(
    rules: Sequence[RuleClaim], legal: Mapping[str, bool]
) -> list[Finding]:
    """verify_externally is set exactly when a cited unit is a legal or regulatory reference."""
    found: list[Finding] = []
    for rule in rules:
        flagged = any(legal.get(unit, False) for unit in rule.unit_ids)
        if flagged != rule.verify_externally:
            found.append(
                Finding(
                    "verify_externally_follows_unit",
                    "verify_externally does not follow the legal reference of the cited units",
                    _ref(rule.ref),
                )
            )
    return found


def units_accounted(
    input_unit_ids: Collection[str],
    rule_unit_ids: Sequence[Sequence[str]],
    not_a_rule: Sequence[str],
) -> list[Finding]:
    """Every input unit is cited by a rule or listed as not a rule. A unit that is neither is
    listed for a person to look at; it is not a rejection, because nothing was proposed for it.

    This is the rules reading of the name the prompt uses: the linking prompt's `units_accounted`
    (discover_linking.py) counts one placement per unit, which a rule does not have."""
    accounted = {unit for units in rule_unit_ids for unit in units} | set(not_a_rule)
    known = set(input_unit_ids)
    found = [
        Finding(
            "units_accounted",
            "the unit is in the input but in no rule and not listed as not a rule",
            _ref(unit),
            REVIEW,
        )
        for unit in sorted(known - accounted)
    ]
    found.extend(
        Finding(
            "units_accounted",
            "a unit listed as not a rule was not supplied",
            _ref(unit),
            REVIEW,
        )
        for unit in not_a_rule
        if unit not in known
    )
    return found


# --- questions (p12.refine_questions; M6c) ------------------------------------------------------


def unit_ids_exist(unit_ids: Sequence[str], known: Collection[str], *, ref: str) -> list[Finding]:
    """Every unit a proposal cites exists."""
    have = set(known)
    return [
        Finding("unit_ids_exist", "a cited unit does not exist", _ref(ref))
        for unit in unit_ids
        if unit not in have
    ]


def duplicate_check(
    new_questions: Sequence[tuple[str, str]], existing: Mapping[str, str]
) -> list[Finding]:
    """A new question is not the same words as one already in the list (matched on letters and
    digits only). `new_questions` is (ref, text); `existing` is id to text."""
    seen = {norm(text): question_id for question_id, text in existing.items() if norm(text)}
    found: list[Finding] = []
    for ref, text in new_questions:
        key = norm(text)
        if key and key in seen:
            found.append(
                Finding(
                    "duplicate_check", "the question repeats one already in the list", _ref(ref)
                )
            )
        seen[key] = ref
    return found

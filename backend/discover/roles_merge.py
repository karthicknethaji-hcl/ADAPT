"""Joining the replies of the parts of the roles stage into one reply (23 Nov 2026; DIS-20, DIS-24,
DIS-26; AIS-12).

The roles are asked in parts, because one call over every unit wanted more than a reply may hold.
The same role is named in many parts, so the parts are joined here, by code and not by the model:

- Two roles are the SAME only when their names are the same after `norm` (case, spacing and
  punctuation), or when a unit states it (the exception below). Nothing looser:
  the prompt's rule "do not merge two roles unless a unit states they are the same" holds across
  parts too. Names that only look alike stay two roles; the model's own
  `possible_duplicates` are carried over, and a pair that differs only in spelling of the same name
  is not made a duplicate of itself.
- Exception, stated by a unit: a role that lists an alias equal to another role's name is that other
  role (see `_groups`).
- The first spelling met names the role (the parts are joined in the order of their units, so the
  result does not depend on which call came back first).
- A role is `core` when any part says it is; every list of cited units, aliases, responsibilities,
  variants and absent items is the union of the parts', in the order met, without repeats.
- Temporary ids are numbered again `r-1`, `r-2` ... over the joined list: each part numbered its own
  from `r-1`, so they would collide.
- Signature lines, notes and flags are added together (a unit is in one part only, so no line is
  repeated). A signature line names its role in the spelling of the joined role, so the check that
  the role is in the list still holds when two parts spelled it differently.

Pure and deterministic: the same parts in the same order give the same reply.
"""

from collections.abc import Iterable, Sequence

from ai.verifiers import norm
from discover.replies import Flag
from discover.roles_replies import (
    AliasItem,
    DuplicateItem,
    ResponsibilityItem,
    RoleItem,
    RolesReply,
)


def _union[T](lists: Iterable[Iterable[T]]) -> list[T]:
    """Every item once, in the order met."""
    found: dict[T, None] = {}
    for items in lists:
        for item in items:
            found.setdefault(item, None)
    return list(found)


def _join_roles(name: str, roles: Sequence[RoleItem], number: int) -> RoleItem:
    aliases: dict[tuple[str, str], AliasItem] = {}
    for role in roles:
        for alias in role.aliases:
            if norm(alias.text) != norm(name):  # an alias that is the joined name says nothing
                aliases.setdefault((norm(alias.text), alias.unit_id), alias)
    responsibilities: dict[str, ResponsibilityItem] = {}
    for role in roles:
        for item in role.responsibilities:
            responsibilities.setdefault(item.unit_id, item)
    hints = [role.question_hint for role in roles if role.question_hint]
    return RoleItem(
        temp_id=f"r-{number}",
        name=name,
        aliases=list(aliases.values()),
        tier="core" if any(role.tier == "core" for role in roles) else "supporting",
        tier_unit_ids=_union(role.tier_unit_ids for role in roles),
        variants=_union(role.variants for role in roles),
        qualification_unit_ids=_union(role.qualification_unit_ids for role in roles),
        authority_unit_ids=_union(role.authority_unit_ids for role in roles),
        responsibilities=list(responsibilities.values()),
        absent_items=_union(role.absent_items for role in roles),
        question_hint=hints[0] if hints else None,
    )


def _duplicates(pages: Sequence[RolesReply]) -> list[DuplicateItem]:
    """The pairs the model listed, each once. A pair whose two names are one role after joining
    says nothing and is dropped."""
    found: dict[tuple[str, str, str], DuplicateItem] = {}
    for page in pages:
        for item in page.possible_duplicates:
            a, b = norm(item.role_a), norm(item.role_b)
            if a == b:
                continue
            first, second = sorted((a, b))
            found.setdefault((first, second, norm(item.reason)), item)
    return list(found.values())


def _groups(pages: Sequence[RolesReply]) -> tuple[list[list[RoleItem]], dict[str, str]]:
    """The roles grouped as one role each, and the joined name for every name met.

    The first rule is the same name after `norm`. The second: a role that lists an alias which is
    the name of another role in the parts IS that role, because a unit states the alias (one call
    would have folded them; parts cannot). Without it the alias check would reject the role that
    has the alias, and the evidence would be lost to where the cut fell. The role met first
    leads."""
    by_name: dict[str, list[RoleItem]] = {}
    for page in pages:
        for role in page.roles:
            by_name.setdefault(norm(role.name), []).append(role)
    order = list(by_name)
    leader = {key: key for key in order}

    def find(key: str) -> str:
        while leader[key] != key:
            key = leader[key]
        return key

    for key, group in by_name.items():
        for role in group:
            for alias in role.aliases:
                other = norm(alias.text)
                if other in by_name and other != key:
                    one, two = find(key), find(other)
                    if one != two:
                        keep, drop = sorted((one, two), key=order.index)
                        leader[drop] = keep
    grouped: dict[str, list[RoleItem]] = {}
    for key, group in by_name.items():
        grouped.setdefault(find(key), []).extend(group)
    names = {key: grouped[find(key)][0].name for key in order}
    return list(grouped.values()), names


def merge_role_replies(pages: Sequence[RolesReply]) -> RolesReply:
    """One reply for the replies of the parts, in the order of the parts' units."""
    groups, names = _groups(pages)
    roles = [
        _join_roles(group[0].name, group, number) for number, group in enumerate(groups, start=1)
    ]
    signatures = [
        line.model_copy(update={"role_name": names.get(norm(line.role_name), line.role_name)})
        for page in pages
        for line in page.signature_lines
    ]
    flags: list[Flag] = [flag for page in pages for flag in page.flags]
    return RolesReply(
        roles=roles,
        signature_lines=signatures,
        possible_duplicates=_duplicates(pages),
        notes=[note for page in pages for note in page.notes],
        flags=flags,
    )


__all__ = ["merge_role_replies"]

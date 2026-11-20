"""Where records live, and the rules that keep every path inside the data folder.

Identifiers become folder and file names, so they are checked before any path is built:
- An initiative id is `ini-` and eight lowercase hex digits, as in spec 03 section 6.
- A unit kind is a lowercase slug. Lowercase only, so two names cannot collide on a case-folding
  file system such as NTFS.
- Windows reserved device names (con, prn, aux, nul, com0 to com9, lpt0 to lpt9) are refused even
  though they fit the slug, because Windows would open the device, not a file.
- Every built path is resolved and must stay inside the resolved data folder, which also stops a
  junction or symbolic link inside it from leading out.

Storage layout (spec 01 section 6):
    <data>/initiatives/<ini-id>/initiative.json
    <data>/initiatives/<ini-id>/units/<kind>.json
"""

import re
from pathlib import Path
from typing import Final

from repository.errors import UnsafeIdentifier

INITIATIVE_ID_PATTERN: Final = re.compile(r"ini-[0-9a-f]{8}")
KIND_PATTERN: Final = re.compile(r"[a-z][a-z0-9_]{0,63}")
# Ids in the specs are STEP-0001, REQ-001, SD-01, DF-01 and QA#12. They are never path parts, but
# they will appear in URLs, so separators, spaces and control characters are refused.
UNIT_ID_PATTERN: Final = re.compile(r"[A-Za-z0-9][A-Za-z0-9._#-]{0,127}")

RESERVED_NAMES: Final = frozenset(
    {"con", "prn", "aux", "nul"}
    | {f"com{digit}" for digit in range(10)}
    | {f"lpt{digit}" for digit in range(10)}
)


def is_reserved_name(name: str) -> bool:
    """True for a Windows device name, with or without an extension or trailing dots and spaces."""
    stem = name.split(".", 1)[0].rstrip(" ")
    return stem.casefold() in RESERVED_NAMES


def initiative_id_problem(value: object) -> str | None:
    if not isinstance(value, str) or not INITIATIVE_ID_PATTERN.fullmatch(value):
        return "it must be ini- followed by eight lowercase hex digits"
    return None


def kind_problem(value: object) -> str | None:
    if not isinstance(value, str) or not KIND_PATTERN.fullmatch(value):
        return "it must be a lowercase slug of letters, digits and underscores, at most 64 long"
    if is_reserved_name(value):
        return "it is a reserved Windows device name"
    return None


def unit_id_problem(value: object) -> str | None:
    if not isinstance(value, str) or not UNIT_ID_PATTERN.fullmatch(value):
        return "it must be 1 to 128 letters, digits, dots, hyphens, underscores or #"
    return None


def check_initiative_id(value: object) -> str:
    problem = initiative_id_problem(value)
    if problem is not None or not isinstance(value, str):
        raise UnsafeIdentifier("initiative id", problem or "it must be text")
    return value


def check_kind(value: object) -> str:
    problem = kind_problem(value)
    if problem is not None or not isinstance(value, str):
        raise UnsafeIdentifier("unit kind", problem or "it must be text")
    return value


def check_unit_id(value: object) -> str:
    problem = unit_id_problem(value)
    if problem is not None or not isinstance(value, str):
        raise UnsafeIdentifier("unit id", problem or "it must be text")
    return value


def plain(path: Path) -> Path:
    """The path without the extended-length prefix (\\\\?\\) that Windows resolve() sometimes
    adds while another thread is creating a folder. Without this, two spellings of one path
    compare as different and a valid path looks like it leads outside the data folder."""
    text = str(path)
    if text.startswith("\\\\?\\") and not text.startswith("\\\\?\\UNC\\"):
        return Path(text[4:])
    return path


class DataLayout:
    """Builds every path under the data folder, checking each identifier and each result."""

    def __init__(self, data_dir: Path) -> None:
        self.root = plain(data_dir.resolve())

    def display(self, path: Path) -> str:
        """The path relative to the data folder, for messages. Never the full path."""
        try:
            return path.relative_to(self.root).as_posix()
        except ValueError:
            return path.name

    def _inside(self, path: Path) -> Path:
        resolved = plain(path.resolve())
        if not resolved.is_relative_to(self.root):
            raise UnsafeIdentifier("path", "it leads outside the data folder")
        return resolved

    def initiatives_dir(self) -> Path:
        return self._inside(self.root / "initiatives")

    def initiative_dir(self, initiative_id: str) -> Path:
        return self._inside(self.root / "initiatives" / check_initiative_id(initiative_id))

    def initiative_file(self, initiative_id: str) -> Path:
        return self._inside(self.initiative_dir(initiative_id) / "initiative.json")

    def units_file(self, initiative_id: str, kind: str) -> Path:
        directory = self.initiative_dir(initiative_id) / "units"
        return self._inside(directory / f"{check_kind(kind)}.json")

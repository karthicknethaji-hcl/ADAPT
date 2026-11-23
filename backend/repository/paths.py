"""Where records live, and the rules that keep every path inside the data folder.

Identifiers become folder and file names, so they are checked before any path is built:
- An initiative id is `ini-` and eight lowercase hex digits, as in spec 03 section 6.
- A unit kind is a lowercase slug. Lowercase only, so two names cannot collide on a case-folding
  file system such as NTFS.
- Windows reserved device names (con, prn, aux, nul, com0 to com9, lpt0 to lpt9) are refused even
  though they fit the slug, because Windows would open the device, not a file.
- Every built path is resolved and must stay inside the resolved data folder, which also stops a
  junction or symbolic link inside it from leading out.

Storage layout (spec 01 section 6; records, uploads and staging added in M2):
    <data>/initiatives/<ini-id>/initiative.json
    <data>/initiatives/<ini-id>/units/<kind>.json
    <data>/initiatives/<ini-id>/records/<name>.json     structural records, stored as recorded
    <data>/initiatives/<ini-id>/uploads/<file>          source files
    <data>/initiatives/<ini-id>/uploads/<subfolder>/<file>   for example page images
    <data>/initiatives/<ini-id>/runs/<run-id>/<name>.json    a run record and what it kept (M3)
    <data>/staging/                                     a load in progress, or a deletion
    <data>/cache/<name>.json                            derived files, always rebuildable

Staging is OUTSIDE initiatives/ on purpose: the repository lists every folder under initiatives/,
including one whose name is not an initiative id, as unreadable.
"""

import re
import time
from pathlib import Path
from typing import Final

from repository.errors import UnsafeIdentifier

INITIATIVE_ID_PATTERN: Final = re.compile(r"ini-[0-9a-f]{8}")
KIND_PATTERN: Final = re.compile(r"[a-z][a-z0-9_]{0,63}")
# Ids in the specs are STEP-0001, REQ-001, SD-01, DF-01 and QA#12. They are never path parts, but
# they will appear in URLs, so separators, spaces and control characters are refused.
UNIT_ID_PATTERN: Final = re.compile(r"[A-Za-z0-9][A-Za-z0-9._#-]{0,127}")

# A file under uploads/. Letters, digits, dots, hyphens and underscores only, so a name taken from
# a source file cannot carry a separator, a space or a control character into a path.
UPLOAD_NAME_PATTERN: Final = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")

# A run is run-0001, run-0002 and so on within one initiative (spec 02 section 4.4). The four files
# of a run: its record, the requests sent, the replies kept, and the verified result.
RUN_ID_PATTERN: Final = re.compile(r"run-[0-9]{4,}")
RUN_FILE_NAMES: Final = ("run", "request", "response", "result")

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


def upload_name_problem(value: object) -> str | None:
    if not isinstance(value, str) or not UPLOAD_NAME_PATTERN.fullmatch(value):
        return (
            "it must be 1 to 128 letters, digits, dots, hyphens or underscores, "
            "starting with a letter or digit"
        )
    if value.endswith("."):
        return "it must not end with a dot, which Windows drops"
    if is_reserved_name(value):
        return "it is a reserved Windows device name"
    return None


def check_record_name(value: object) -> str:
    """A records file name follows the same slug rule as a unit kind."""
    problem = kind_problem(value)
    if problem is not None or not isinstance(value, str):
        raise UnsafeIdentifier("record name", problem or "it must be text")
    return value


def check_upload_name(value: object) -> str:
    problem = upload_name_problem(value)
    if problem is not None or not isinstance(value, str):
        raise UnsafeIdentifier("upload file name", problem or "it must be text")
    return value


def check_upload_subfolder(value: object) -> str:
    """An uploads subfolder follows the slug rule too (for example pages)."""
    problem = kind_problem(value)
    if problem is not None or not isinstance(value, str):
        raise UnsafeIdentifier("uploads subfolder", problem or "it must be text")
    return value


def check_run_id(value: object) -> str:
    if not isinstance(value, str) or not RUN_ID_PATTERN.fullmatch(value):
        raise UnsafeIdentifier("run id", "it must be run- followed by at least four digits")
    return value


def check_run_file(value: object) -> str:
    if not isinstance(value, str) or value not in RUN_FILE_NAMES:
        raise UnsafeIdentifier("run file", f"it must be one of {', '.join(RUN_FILE_NAMES)}")
    return value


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


_EXTENDED_DRIVE: Final = re.compile(r"\\\\\?\\[A-Za-z]:\\")
_EXTENDED_UNC_PREFIX: Final = "\\\\?\\UNC\\"


def plain(path: Path) -> Path:
    """The path without the extended-length prefix (\\\\?\\) that Windows resolve() sometimes
    adds while another thread is creating a folder. Without this, two spellings of one path
    compare as different and a valid path looks like it leads outside the data folder.

    Only two forms are rewritten: \\\\?\\C:\\... becomes C:\\..., and \\\\?\\UNC\\server\\share\\...
    becomes \\\\server\\share\\.... Any other extended form (a volume GUID, GLOBALROOT) is left as
    it is, because stripping it would turn it into a relative path.

    A data folder whose path is about 190 characters or more can fail on Windows with long paths
    switched off; the message then says "No such file or directory". Keep the folder short."""
    text = str(path)
    if text.startswith(_EXTENDED_UNC_PREFIX):
        return Path("\\\\" + text[len(_EXTENDED_UNC_PREFIX) :])
    if _EXTENDED_DRIVE.match(text):
        return Path(text[4:])
    return path


_INSIDE_MEMO_SECONDS: Final = 1.0
_INSIDE_MEMO_LIMIT: Final = 8192


class DataLayout:
    """Builds every path under the data folder, checking each identifier and each result."""

    def __init__(self, data_dir: Path) -> None:
        self.root = plain(data_dir.resolve())
        self._inside_memo: dict[str, tuple[float, Path]] = {}

    def display(self, path: Path) -> str:
        """The path relative to the data folder, for messages. Never the full path."""
        try:
            return path.relative_to(self.root).as_posix()
        except ValueError:
            return path.name

    def _inside(self, path: Path) -> Path:
        """The real path, which must lie inside the data folder (a link that leads out is refused).

        Resolving a path on Windows costs about a millisecond, and one read of one initiative makes
        hundreds of such calls. An answer is kept for ONE second (M9: the ruling was to remove the
        memo; with it removed the Overview of the live initiative took 2.0 s, over the 1 s budget,
        so a 1-second memo was restored, as the ruling said). A burst of reads asks once
        per path; a link made more than a second ago is seen. The identifiers in the path are
        already checked by `check_*`."""
        key = str(path)
        now = time.monotonic()
        held = self._inside_memo.get(key)
        if held is not None and now - held[0] < _INSIDE_MEMO_SECONDS:
            return held[1]
        resolved = plain(path.resolve())
        if not resolved.is_relative_to(self.root):
            raise UnsafeIdentifier("path", "it leads outside the data folder")
        if len(self._inside_memo) >= _INSIDE_MEMO_LIMIT:
            self._inside_memo.clear()
        self._inside_memo[key] = (now, resolved)
        return resolved

    def initiatives_dir(self) -> Path:
        return self._inside(self.root / "initiatives")

    def initiative_dir(self, initiative_id: str) -> Path:
        return self._inside(self.root / "initiatives" / check_initiative_id(initiative_id))

    # Each of these resolves its FINAL path once. The result must lie inside the data folder, which
    # also covers a link anywhere along the way; resolving the folder first and then the file inside
    # it (as M2 to M8 did) asked Windows for the same real path two or three times per read, and a
    # read of one initiative made about a thousand such calls (M9 scale record).
    def initiative_file(self, initiative_id: str) -> Path:
        return self._inside(
            self.root / "initiatives" / check_initiative_id(initiative_id) / "initiative.json"
        )

    def units_file(self, initiative_id: str, kind: str) -> Path:
        return self._inside(
            self.root
            / "initiatives"
            / check_initiative_id(initiative_id)
            / "units"
            / f"{check_kind(kind)}.json"
        )

    def records_file(self, initiative_id: str, name: str) -> Path:
        return self._inside(
            self.root
            / "initiatives"
            / check_initiative_id(initiative_id)
            / "records"
            / f"{check_record_name(name)}.json"
        )

    def uploads_dir(self, initiative_id: str, subfolder: str | None = None) -> Path:
        base = self.root / "initiatives" / check_initiative_id(initiative_id) / "uploads"
        return self._inside(base if subfolder is None else base / check_upload_subfolder(subfolder))

    def upload_file(self, initiative_id: str, filename: str, subfolder: str | None = None) -> Path:
        base = self.root / "initiatives" / check_initiative_id(initiative_id) / "uploads"
        if subfolder is not None:
            base = base / check_upload_subfolder(subfolder)
        return self._inside(base / check_upload_name(filename))

    def runs_dir(self, initiative_id: str) -> Path:
        return self._inside(self.initiative_dir(initiative_id) / "runs")

    def run_dir(self, initiative_id: str, run_id: str) -> Path:
        return self._inside(self.runs_dir(initiative_id) / check_run_id(run_id))

    def run_file(self, initiative_id: str, run_id: str, name: str) -> Path:
        return self._inside(self.run_dir(initiative_id, run_id) / f"{check_run_file(name)}.json")

    def staging_root(self) -> Path:
        return self._inside(self.root / "staging")

    def cache_file(self, name: str) -> Path:
        return self._inside(self.root / "cache" / f"{check_record_name(name)}.json")

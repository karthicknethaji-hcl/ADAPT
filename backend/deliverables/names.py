"""File names of the downloads (spec 07 5.4, decision D-08):
<initiative>_<deliverable>_v<label>.<ext>.

No date is in the name: no per-artefact date is recorded, and a date taken from the clock would make
the same data give a different name (DLV-09). The capability map's own downloads keep the names
Frame gave them in M4. A name is plain ASCII, so it is safe in a header and on every file system."""

import re
from typing import Final

MAX_PART: Final = 40
_UNSAFE = re.compile(r"[^A-Za-z0-9]+")


def slug(text: str) -> str:
    """Letters and digits, words joined by one hyphen, at most 40 characters; never empty."""
    cleaned = _UNSAFE.sub("-", text).strip("-")[:MAX_PART].strip("-")
    return cleaned or "initiative"


def version_part(label: str) -> str:
    """ "0.1" reads v0.1; a version that is not recorded reads vnot-recorded."""
    cleaned = re.sub(r"[^A-Za-z0-9.]+", "-", label).strip("-.").lower()
    return f"v{cleaned or 'not-recorded'}"


def file_name(initiative: str, deliverable: str, version: str, extension: str) -> str:
    return f"{slug(initiative)}_{slug(deliverable)}_{version_part(version)}.{extension}"

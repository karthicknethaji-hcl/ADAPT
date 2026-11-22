"""The formats whose builder exists in this version, by deliverable key. A menu lists only these,
so a format that does not work is never offered (spec 07 5.3: formats not offered are simply
absent). A builder part adds its keys here when it lands."""

from typing import Final

AVAILABLE: Final[dict[str, tuple[str, ...]]] = {}

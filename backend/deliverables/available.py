"""The formats whose builder exists in this version, by deliverable key. A menu lists only these,
so a format that does not work is never offered (spec 07 5.3: formats not offered are simply
absent). Option A of spec 07 (Excel, CSV, Word) plus the Capability Map PDF of M4 (DR-1): no
PowerPoint and no PNG. A builder part adds its keys here when it lands."""

from typing import Final

AVAILABLE: Final[dict[str, tuple[str, ...]]] = {
    "map": ("xlsx", "pdf"),
    "hierarchy": ("xlsx", "csv"),
    "sources": ("xlsx", "csv"),
    "steps": ("xlsx", "csv"),
    "process": ("xlsx",),
    "coverage": ("xlsx",),
    "items": ("xlsx",),
    "roles": ("xlsx", "csv"),
    "questions": ("docx", "xlsx"),
    "target": ("docx",),
    "fitgap": ("xlsx",),
    "requirements": ("xlsx", "docx"),
}

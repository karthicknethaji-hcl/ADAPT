"""Download All (spec 07 DLV-07): one zip of every deliverable that can be downloaded, each in its
default format, with a MANIFEST.csv that lists every deliverable, the file it became or why it was
skipped. Nothing is skipped silently. Same entries, same bytes."""

from collections.abc import Sequence
from dataclasses import dataclass

from deliverables.files import csv_bytes
from export_core.xlsx import zip_parts

MANIFEST = "MANIFEST.csv"
INCLUDED = "Included"
SKIPPED = "Skipped"


@dataclass(frozen=True)
class ArchiveItem:
    """One deliverable's place in the archive: its file, or the reason there is none."""

    deliverable: str
    file_name: str | None
    content: bytes | None
    reason: str | None


def build_archive(items: Sequence[ArchiveItem]) -> bytes:
    rows = [
        (
            item.deliverable,
            item.file_name if item.content is not None and item.file_name else "",
            INCLUDED if item.content is not None else SKIPPED,
            "" if item.content is not None else (item.reason or "Not recorded"),
        )
        for item in items
    ]
    parts: list[tuple[str, bytes]] = [
        (MANIFEST, csv_bytes(("Deliverable", "File", "Result", "Reason"), rows))
    ]
    parts.extend(
        (item.file_name, item.content)
        for item in items
        if item.content is not None and item.file_name
    )
    return zip_parts(parts)

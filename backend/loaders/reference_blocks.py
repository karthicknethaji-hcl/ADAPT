"""Read the data blocks of the v0.8 file (spec 10 REF-02, REF-03).

The file is an HTML page with JSON blocks in <script type="application/json" id="..."> elements.
This module checks the file's size and SHA-256 against the manifest, finds the five blocks the
loader reads by their ids, and parses each as JSON data. It never executes anything from the file:
no script element is run, no text is passed to eval, exec or compile, and a script element that is
not application/json with a wanted id is ignored. A test pins both.

An error names the difference or the block and where to look; it never repeats file content.
"""

import hashlib
import json
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Final

from pydantic import JsonValue

from loaders.errors import ReferenceFileChanged, ReferenceFileMissing, ReferenceFileUnreadable
from loaders.reference_manifest import Manifest

BLOCK_IDS: Final = ("reg", "cm", "rm", "slides", "rmslides")


@dataclass(frozen=True)
class Blocks:
    """The five parsed blocks. `reg`, `cm` and `rm` are objects of lists; the other two map a slide
    number to an image as a data URI."""

    reg: dict[str, JsonValue]
    cm: dict[str, JsonValue]
    rm: dict[str, JsonValue]
    slides: dict[str, JsonValue]
    rmslides: dict[str, JsonValue]


class _BlockCollector(HTMLParser):
    """Collects the text of each wanted script element. Inside a script element the parser is in
    CDATA mode, so the text arrives as written, with no entity or tag handling."""

    def __init__(self, wanted: tuple[str, ...]) -> None:
        super().__init__(convert_charrefs=False)
        self._wanted = wanted
        self._current: str | None = None
        self._pieces: list[str] = []
        self.found: dict[str, list[str]] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "script":
            return
        attributes = dict(attrs)
        block_id = attributes.get("id")
        is_data = (attributes.get("type") or "").lower() == "application/json"
        if is_data and block_id in self._wanted:
            self._current = block_id
            self._pieces = []
        else:
            self._current = None

    def handle_data(self, data: str) -> None:
        if self._current is not None:
            self._pieces.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._current is not None:
            self.found.setdefault(self._current, []).append("".join(self._pieces))
            self._current = None


def _refuse_constant(name: str) -> JsonValue:
    raise ValueError(name)


def _where(manifest: Manifest) -> str:
    return (
        f"Place {manifest.file_name} (the v0.8 Explorer file) in the demo data folder "
        "(engagements/basf-ptw/ by default) and restart the app."
    )


def check_file(path: Path, manifest: Manifest) -> bytes:
    """The file's bytes, after the size and SHA-256 are checked (REF-02). Raises
    ReferenceFileMissing or ReferenceFileChanged; a mismatch names both values."""
    if not path.is_file():
        raise ReferenceFileMissing(
            f"The reference file {manifest.file_name} was not found. " + _where(manifest)
        )
    try:
        raw = path.read_bytes()
    except OSError as error:
        raise ReferenceFileMissing(
            f"The reference file {manifest.file_name} could not be read "
            f"({error.strerror or type(error).__name__}). " + _where(manifest)
        ) from None
    actual = hashlib.sha256(raw).hexdigest()
    if len(raw) != manifest.file_size_bytes or actual != manifest.file_sha256:
        raise ReferenceFileChanged(
            f"The reference file {manifest.file_name} is not the recorded one, so nothing was "
            f"loaded. Recorded: {manifest.file_size_bytes} bytes, SHA-256 {manifest.file_sha256}. "
            f"Found: {len(raw)} bytes, SHA-256 {actual}. " + _where(manifest)
        )
    return raw


def parse_blocks(raw: bytes, manifest: Manifest) -> Blocks:
    """Parse the five blocks. Raises ReferenceFileUnreadable naming the block."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise ReferenceFileUnreadable(
            f"{manifest.file_name} is not UTF-8 text, so nothing was loaded."
        ) from None
    collector = _BlockCollector(BLOCK_IDS)
    collector.feed(text)
    collector.close()
    parsed: dict[str, dict[str, JsonValue]] = {}
    for block_id in BLOCK_IDS:
        pieces = collector.found.get(block_id, [])
        if not pieces:
            raise ReferenceFileUnreadable(
                f"The data block '{block_id}' is missing from {manifest.file_name}, so nothing was "
                "loaded."
            )
        if len(pieces) > 1:
            raise ReferenceFileUnreadable(
                f"The data block '{block_id}' appears {len(pieces)} times in {manifest.file_name}, "
                "so nothing was loaded."
            )
        try:
            data: JsonValue = json.loads(pieces[0], parse_constant=_refuse_constant)
        except json.JSONDecodeError as error:
            raise ReferenceFileUnreadable(
                f"The data block '{block_id}' is not valid JSON (line {error.lineno}), so nothing "
                "was loaded."
            ) from None
        except ValueError, RecursionError:
            raise ReferenceFileUnreadable(
                f"The data block '{block_id}' holds a value JSON does not allow, so nothing was "
                "loaded."
            ) from None
        if not isinstance(data, dict):
            raise ReferenceFileUnreadable(
                f"The data block '{block_id}' is not an object, so nothing was loaded."
            )
        parsed[block_id] = data
    return Blocks(
        reg=parsed["reg"],
        cm=parsed["cm"],
        rm=parsed["rm"],
        slides=parsed["slides"],
        rmslides=parsed["rmslides"],
    )


def read_blocks(path: Path, manifest: Manifest) -> Blocks:
    """Check the file against the manifest, then parse its data blocks."""
    return parse_blocks(check_file(path, manifest), manifest)

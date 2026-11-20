"""A startup warning when DATA_DIR looks like it sits inside a synced folder (spec 01 FND-15).

A sync client that holds a file open can make an atomic write (temp file, then rename) fail, or
leave conflict copies beside the real file. Nethaji confirmed that this repository is not synced;
the warning is a defence for a data folder that someone points at one later.

This is a heuristic. It recognises folder names that start with OneDrive, Dropbox, Google Drive,
iCloud Drive and Box Sync, a folder named exactly Box, and the folders named by the OneDrive
environment variables. It cannot see other sync clients or network shares. It logs the name it
matched, never the full path.
"""

import logging
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Final

logger = logging.getLogger(__name__)

SYNC_ROOT_VARIABLES: Final = ("OneDrive", "OneDriveCommercial", "OneDriveConsumer")


def _name_hint(part: str) -> str | None:
    text = part.casefold()
    if text.startswith("onedrive"):
        return "OneDrive"
    if text == "dropbox" or text.startswith("dropbox "):
        return "Dropbox"
    if text.startswith(("google drive", "googledrive")):
        return "Google Drive"
    if text in ("iclouddrive", "icloud drive"):
        return "iCloud Drive"
    if text == "box" or text.startswith("box sync"):
        return "Box"
    return None


def _folded_parts(path: Path) -> tuple[str, ...]:
    return tuple(part.casefold() for part in path.resolve().parts)


def synced_folder_hint(path: Path, environ: Mapping[str, str]) -> str | None:
    """The name of the sync client the path seems to be inside, or None."""
    resolved_parts = _folded_parts(path)
    for variable in SYNC_ROOT_VARIABLES:
        root = environ.get(variable)
        if root:
            root_parts = _folded_parts(Path(root))
            if resolved_parts[: len(root_parts)] == root_parts:
                return variable
    for part in path.resolve().parts:
        hint = _name_hint(part)
        if hint is not None:
            return hint
    return None


def warn_if_synced(path: Path, environ: Mapping[str, str] = os.environ) -> None:
    """Log one warning if the path seems to be inside a synced folder."""
    try:
        hint = synced_folder_hint(path, environ)
    except OSError, RuntimeError:
        logger.warning("Could not check whether DATA_DIR is inside a synced folder.")
        return
    if hint is not None:
        logger.warning(
            "DATA_DIR appears to be inside a synced folder (%s). A sync client that holds a file "
            "can make a write fail or leave conflict copies. Keep DATA_DIR outside synced folders.",
            hint,
        )

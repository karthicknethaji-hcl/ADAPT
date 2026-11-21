"""Typed errors of the reference load (spec 10 section 5.5: name it, say where to place the file).

A message names what failed and where to look. It never repeats the content of the file, so it is
safe to show and to log. When one of these is raised no initiative was created (spec 10 R1).
"""


class ReferenceLoadError(Exception):
    """The reference data could not be loaded. No initiative was created."""

    #: A short machine-readable kind, for the status the screen reads.
    kind = "failed"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class ReferenceFileMissing(ReferenceLoadError):
    """The v0.8 file is not where it should be."""

    kind = "file_missing"


class ReferenceFileChanged(ReferenceLoadError):
    """The file's size or SHA-256 differs from the recorded value (REF-02)."""

    kind = "file_changed"


class ReferenceFileUnreadable(ReferenceLoadError):
    """The file cannot be parsed, a block is missing, or a record is not what the loader reads."""

    kind = "file_unreadable"


class ReferenceValueNotMapped(ReferenceLoadError):
    """A recorded word has no meaning in the product's enums, or a stated source does not resolve.
    The loader rejects the load; it does not repair or guess (non-negotiable 3)."""

    kind = "value_not_mapped"

"""Typed errors raised by the repository (backend rules: name what failed, what was kept, retry).

A message never repeats the content of a record or a rejected identifier, so it is safe to log or
show. Paths are given relative to the data folder.
"""


class RepositoryError(Exception):
    """Base class for every error the repository raises."""


class UnsafeIdentifier(RepositoryError):
    """An id, kind or path breaks the naming rules. Nothing was read or written."""

    def __init__(self, what: str, rule: str) -> None:
        super().__init__(f"The {what} is not allowed: {rule}. Nothing was read or written.")
        self.what = what
        self.rule = rule


class RecordNotFound(RepositoryError):
    """No such record. Nothing was changed."""

    def __init__(self, what: str, identifier: str) -> None:
        super().__init__(f"No {what} with id {identifier} exists. Nothing was changed.")
        self.what = what
        self.identifier = identifier


class RecordUnreadable(RepositoryError):
    """A stored file exists but cannot be used. The file is left exactly as it was."""

    def __init__(self, path: str, reason: str) -> None:
        super().__init__(f"{path} could not be read: {reason}. The file was left as it was.")
        self.path = path
        self.reason = reason


class DataFolderUnreadable(RepositoryError):
    """The data folder cannot be listed. Retrying may help once the cause is fixed."""

    def __init__(self, path: str, reason: str) -> None:
        super().__init__(f"The data folder {path} could not be read: {reason}. Retry once fixed.")
        self.path = path
        self.reason = reason


class WriteFailed(RepositoryError):
    """A write did not complete. The previous file, if there was one, is intact."""

    def __init__(
        self,
        path: str,
        reason: str,
        *,
        retryable: bool,
        kept: str = "The previous file is intact.",
    ) -> None:
        advice = "Retrying may work." if retryable else "Retrying will not help until it is fixed."
        super().__init__(f"{path} could not be written: {reason}. {kept} {advice}")
        self.path = path
        self.reason = reason
        self.retryable = retryable
        self.kept = kept


class DeleteFailed(RepositoryError):
    """An initiative could not be removed. Nothing was removed: it is still listed and readable."""

    def __init__(self, path: str, reason: str, *, retryable: bool) -> None:
        advice = "Retrying may work." if retryable else "Retrying will not help until it is fixed."
        super().__init__(
            f"{path} could not be deleted: {reason}. Nothing was removed and the initiative is "
            f"unchanged. {advice}"
        )
        self.path = path
        self.reason = reason
        self.retryable = retryable


class LoaderBusy(RepositoryError):
    """Another load already holds the loader lock. This one did nothing."""

    def __init__(self) -> None:
        super().__init__(
            "The reference data is already being loaded by another start of the app. "
            "This start did nothing. Wait for that one to finish."
        )


class InvalidRecord(RepositoryError):
    """A record built in memory does not fit its shape, so it was not written."""

    def __init__(self, what: str, reason: str) -> None:
        super().__init__(f"The {what} was not written: {reason}. The previous file is intact.")
        self.what = what
        self.reason = reason


class ProtectedFieldChanged(RepositoryError):
    """A save tried to change a field that a save may not change. Nothing was written."""

    def __init__(self, fields: tuple[str, ...]) -> None:
        super().__init__(
            f"{' and '.join(fields)} cannot be changed by a save. Nothing was written."
        )
        self.fields = fields


class DuplicateUnit(RepositoryError):
    """The same unit id appears twice in one write. Nothing was written."""

    def __init__(self, unit_id: str) -> None:
        super().__init__(f"The unit id {unit_id} appears more than once. Nothing was written.")
        self.unit_id = unit_id


class KindMismatch(RepositoryError):
    """A unit's kind does not match the kind file it was given for. Nothing was written."""

    def __init__(self, unit_id: str, expected: str) -> None:
        super().__init__(f"Unit {unit_id} does not have kind {expected}. Nothing was written.")
        self.unit_id = unit_id
        self.expected = expected

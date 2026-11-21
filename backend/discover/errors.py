"""Typed errors of Discover. Each message says what is wrong and what was kept, and never repeats a
document's text (backend rules). `str(error)` is safe to show."""


class DiscoverError(Exception):
    """Base class."""


class SourceRefused(DiscoverError):
    """A file was refused whole: nothing was stored and no source id was used."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class NoSuchSource(DiscoverError):
    def __init__(self, source_id: str) -> None:
        super().__init__(f"There is no source {source_id} in this initiative. Nothing was changed.")


class RoleRefused(DiscoverError):
    def __init__(self, roles: tuple[str, ...]) -> None:
        super().__init__("A role is one of " + ", ".join(roles) + ". Nothing was changed.")


class AllowListUnreadable(DiscoverError):
    """The list of synthetic file hashes exists but cannot be read. Live AI stays off."""

    def __init__(self) -> None:
        super().__init__(
            "The list of synthetic files could not be read, so no file counts as synthetic. "
            "Nothing was sent."
        )


class PageNotRendered(DiscoverError):
    """One page could not be loaded or drawn. The other pages are unaffected."""

    def __init__(self, page_no: int) -> None:
        super().__init__(f"Page {page_no} could not be drawn as an image.")
        self.page_no = page_no

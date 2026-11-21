"""Typed errors of Frame. Each message says what is wrong and what was kept, and never repeats a
document's text (backend rules)."""


class FrameError(Exception):
    """Base class. `str(error)` is safe to show."""


class NoSuchMap(FrameError):
    def __init__(self) -> None:
        super().__init__("This initiative has no capability map yet. Nothing was changed.")


class MapExists(FrameError):
    def __init__(self) -> None:
        super().__init__(
            "This initiative already has a capability map, so the form is closed. "
            "Nothing was changed."
        )


class MapFrozen(FrameError):
    def __init__(self, version: str | None) -> None:
        label = f"Version {version}" if version else "The baseline"
        super().__init__(
            f"{label} is frozen. Create the next version to change the map. Nothing was changed."
        )


class MapNotFrozen(FrameError):
    def __init__(self) -> None:
        super().__init__(
            "The map is not frozen, so it can be changed directly. No new version was made."
        )


class NothingToConfirm(FrameError):
    def __init__(self) -> None:
        super().__init__("The baseline is already confirmed. Nothing was changed.")


class ReasonRequired(FrameError):
    def __init__(self) -> None:
        super().__init__("Give a reason for the change. Nothing was changed.")


class ReasonRefused(FrameError):
    def __init__(self, limit: int) -> None:
        super().__init__(f"The reason is longer than {limit} characters. Nothing was changed.")


class StructureRefused(FrameError):
    """A change, or the map, fails the structure check (DR-3). `detail` names the rules and the
    node ids, never a node's text."""

    def __init__(self, what: str, detail: str) -> None:
        super().__init__(
            f"{what} would break the structure of the map: {detail}. Nothing was changed."
        )
        self.detail = detail


class ImportRefused(FrameError):
    """A workbook was not accepted (FRM-07). Nothing was kept."""

    def __init__(self, problems: tuple[str, ...]) -> None:
        super().__init__(" ".join(problems) + " Nothing was kept.")
        self.problems = problems


class ImportTooLarge(FrameError):
    def __init__(self, limit_mb: int) -> None:
        super().__init__(f"The file is larger than {limit_mb} MB. Nothing was kept.")


class PdfFailed(FrameError):
    """The PDF could not be laid out. Nothing was changed; the Excel download has the same map."""

    def __init__(self) -> None:
        super().__init__(
            "The PDF could not be made. Nothing was changed. "
            "The Excel download holds the same map; try that one."
        )


class RefineRequestRefused(FrameError):
    """A Refine request was not accepted (FRM-16): the message or the scope is not usable. Nothing
    was asked and nothing was stored."""

    def __init__(self, problem: str) -> None:
        super().__init__(f"{problem} Nothing was asked.")


class NoSuchProposal(FrameError):
    def __init__(self) -> None:
        super().__init__("There is no such proposal in this chat. Nothing was changed.")


class ProposalRefused(FrameError):
    """Apply, Discard or Undo was refused because of where the proposal or the map stands now
    (AIS-18, AIS-19). The message says why and that nothing was changed."""

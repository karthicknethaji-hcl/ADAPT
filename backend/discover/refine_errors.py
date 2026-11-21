"""Typed refusals of Refine with AI on the Process Map (M5b; spec 05 DIS-38). Each message is a
plain sentence that says why, and every one means nothing was changed. `str(error)` is safe to show
and never repeats a document's text or the model's."""

from typing import Final

from discover.errors import DiscoverError

NOTHING_CHANGED: Final = " Nothing was changed."


class RefineRefused(DiscoverError):
    """What was asked cannot be done as given: a blank message, a scope that is not on the map
    (HTTP 422)."""


class RefineConflict(RefineRefused):
    """What was asked cannot be done in the state things are in: live AI is off for this data, a
    request is already being answered, the proposal has already been settled, the map has moved on
    since the proposal was made (HTTP 409)."""


class NoSuchProposal(DiscoverError):
    def __init__(self) -> None:
        super().__init__("There is no such proposal in this conversation." + NOTHING_CHANGED)


__all__ = ["NOTHING_CHANGED", "NoSuchProposal", "RefineConflict", "RefineRefused"]

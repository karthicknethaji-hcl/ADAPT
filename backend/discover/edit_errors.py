"""Typed refusals of the edit side of the Process Map (M5b; spec 05 DIS-13 to DIS-16). Each message
is a plain sentence that says why, and every one means nothing was changed. `str(error)` is safe to
show and never repeats a document's text."""

from discover.errors import DiscoverError


class EditRefused(DiscoverError):
    """What was asked cannot be done as given: a missing reason, an unknown role, a connection that
    runs right to left. The person fixes the input and asks again (HTTP 422)."""


class EditConflict(EditRefused):
    """What was asked cannot be done in the state things are in: already accepted, already
    connected, a verifier rejected the step, an analysis is running (HTTP 409)."""


class NoSuchStep(DiscoverError):
    def __init__(self, step_id: str) -> None:
        super().__init__(f"There is no step {step_id} in this initiative. Nothing was changed.")
        self.step_id = step_id

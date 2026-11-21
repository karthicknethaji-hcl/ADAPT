"""Measuring each call of the run (M5a synthetic evaluation).

`MeasuringGateway` stands between the run and a gateway (the real one, or the scripted one of the
dry run). It changes nothing: it passes every request on and returns every reply. It records, for
each call, what was sent (characters), what came back (tokens, when the gateway says) and which
rejections, review flags, embedded-instruction flags and parse failures the run record gained
between that call's reply and the next call. That is how a rejection is attributed to a prompt
without guessing from the shape of a unit id: the run accounts for a reply right after it arrives
and before it sends the next request, on one thread.

Characters sent are the characters of the prompt text (and of a system text when there is one). An
image is counted as an image, not in characters.
"""

import threading
from collections.abc import Callable
from dataclasses import dataclass, field

from ai.gateway import GatewayError, GatewayRequest, GatewayResult
from ai.runs import ModelGateway, RunService
from ai.runs.models import ParseFailure, Rejection, ReviewFlag, RunFlag
from repository.errors import RepositoryError


@dataclass
class CallMeasure:
    """One call to the gateway, in the order the run made them (the run's own call number)."""

    number: int
    prompt_id: str
    #: The call's own id (X-S1-001-004 for an extraction call), or the stage's name for the others.
    unit: str | None
    stage: str
    chars: int
    images: int
    outcome: str = "no reply yet"
    input_tokens: int | None = None
    output_tokens: int | None = None
    model: str | None = None
    rejections: list[Rejection] = field(default_factory=list)
    reviews: list[ReviewFlag] = field(default_factory=list)
    flags: list[RunFlag] = field(default_factory=list)
    parse_failures: list[ParseFailure] = field(default_factory=list)


class MeasuringGateway:
    def __init__(self, inner: ModelGateway) -> None:
        self._inner = inner
        self._runs: RunService | None = None
        self._lock = threading.Lock()
        self._seen = (0, 0, 0, 0)
        self._last_run: str | None = None
        self.calls: list[CallMeasure] = []

    def bind(self, runs: RunService) -> None:
        """Say which RunService holds the run, so the gateway can read its record."""
        self._runs = runs

    def _settle(self, run_ref: str | None) -> None:
        """Give the previous call what the run record gained since its reply."""
        if run_ref is None or self._runs is None:
            return
        initiative_id, _, run_id = run_ref.partition("/")
        try:
            record = self._runs.get(initiative_id, run_id)
        except RepositoryError:
            return
        before = self._seen
        self._seen = (
            len(record.rejections),
            len(record.reviews),
            len(record.flags),
            len(record.parse_failures),
        )
        if not self.calls:
            return
        last = self.calls[-1]
        last.rejections.extend(record.rejections[before[0] :])
        last.reviews.extend(record.reviews[before[1] :])
        last.flags.extend(record.flags[before[2] :])
        last.parse_failures.extend(record.parse_failures[before[3] :])

    def complete(
        self,
        request: GatewayRequest,
        *,
        run_id: str | None = None,
        should_stop: Callable[[], bool] | None = None,
    ) -> GatewayResult:
        with self._lock:
            self._settle(run_id)
            self._last_run = run_id
            measure = CallMeasure(
                number=len(self.calls) + 1,
                prompt_id=request.prompt_id,
                unit=request.unit,
                stage=request.stage,
                chars=len(request.user_text) + len(request.system or ""),
                images=len(request.images),
            )
            self.calls.append(measure)
        try:
            result = self._inner.complete(request, run_id=run_id, should_stop=should_stop)
        except GatewayError as error:
            measure.outcome = f"error: {error.kind}"
            raise
        measure.outcome = "reply"
        measure.input_tokens = result.input_tokens
        measure.output_tokens = result.output_tokens
        measure.model = result.model_served
        return result

    def finish(self) -> None:
        """After the run has ended: attribute what the last call left on the record."""
        with self._lock:
            self._settle(self._last_run)


__all__ = ["CallMeasure", "MeasuringGateway"]

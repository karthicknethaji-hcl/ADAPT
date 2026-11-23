"""A pipeline is a list of named stages (spec 02 section 4.1, AIS-11).

A module (Frame, Discover, Design and validate) defines its pipeline by naming its stages and
writing what each one does with the RunContext. The names are what the user sees as progress, so
they are the real steps the product performs and nothing else (spec 04 FRM-09, FRM-23). A module
writes no call code, no retry code, no logging and no run-record code: the context and the runner
do all of that.
"""

from collections.abc import Callable
from dataclasses import dataclass

from ai.runs.context import RunContext


@dataclass(frozen=True)
class StageDef:
    name: str
    run: Callable[[RunContext], None]


@dataclass(frozen=True)
class PipelineDef:
    #: The pipeline id of spec 02 section 4.1, for example "P-03".
    pipeline_id: str
    stages: tuple[StageDef, ...]
    #: True when a run that follows a failed, partial or cancelled run of the same pipeline
    #: carries on from it: its counts and its kept total start where that run ended, so a
    #: Retry does not look as if it began again (23 Nov 2026). The numbers are the earlier
    #: run's own, counted by the verifiers then; nothing is recounted or invented.
    carries_on: bool = False

    def __post_init__(self) -> None:
        names = [stage.name for stage in self.stages]
        if not self.pipeline_id.strip():
            raise ValueError("a pipeline needs an id")
        if not names:
            raise ValueError("a pipeline needs at least one stage")
        if any(not name.strip() for name in names):
            raise ValueError("every stage needs a name the user can read")
        if len(set(names)) != len(names):
            raise ValueError("stage names must be different from each other")

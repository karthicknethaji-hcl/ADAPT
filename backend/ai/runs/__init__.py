"""Runs: how every AI action is performed, checked, recorded and shown (spec 02 AIS-11 to AIS-14).

A module defines a PipelineDef (named stages) and starts it through the RunService. The context
and the runner do the calling, the retry, the schema check, the counting, the cancel and the record.
"""

from ai.runs.context import ModelGateway, ParsedReply, RecordedCall, Recording, RunContext
from ai.runs.models import (
    Counts,
    PromptRef,
    RunCancelled,
    RunError,
    RunFailed,
    RunRecord,
    Stage,
)
from ai.runs.pipeline import PipelineDef, StageDef
from ai.runs.replay import RecordingUnusable, recording_from_run
from ai.runs.service import (
    RunConflict,
    RunListing,
    RunNotActive,
    RunRefused,
    RunService,
)

__all__ = [
    "Counts",
    "ModelGateway",
    "ParsedReply",
    "PipelineDef",
    "PromptRef",
    "RecordedCall",
    "Recording",
    "RecordingUnusable",
    "RunCancelled",
    "RunConflict",
    "RunContext",
    "RunError",
    "RunFailed",
    "RunListing",
    "RunNotActive",
    "RunRecord",
    "RunRefused",
    "RunService",
    "Stage",
    "StageDef",
    "recording_from_run",
]

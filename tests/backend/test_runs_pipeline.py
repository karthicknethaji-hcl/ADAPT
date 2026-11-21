"""Pipeline definitions, and what a failed live run does not do (A3, AIS-11; A4, AIS-14)."""

from pathlib import Path

import pytest

from ai.gateway import GatewayError
from ai.runs import PipelineDef, RunContext, StageDef
from tests.backend.runs_support import FakeGateway, Rig, demo_pipeline


def noop(ctx: RunContext) -> None:
    return None


def test_A3_a_pipeline_needs_an_id_and_at_least_one_stage() -> None:
    with pytest.raises(ValueError, match="needs an id"):
        PipelineDef(" ", (StageDef("Read", noop),))
    with pytest.raises(ValueError, match="at least one stage"):
        PipelineDef("P-X", ())


def test_A3_every_stage_has_a_name_the_user_can_read_and_no_two_share_one() -> None:
    with pytest.raises(ValueError, match="name the user can read"):
        PipelineDef("P-X", (StageDef("Read", noop), StageDef("  ", noop)))
    with pytest.raises(ValueError, match="different from each other"):
        PipelineDef("P-X", (StageDef("Read", noop), StageDef("Read", noop)))


def test_A3_a_valid_pipeline_keeps_its_stages_in_order() -> None:
    pipeline = PipelineDef("P-X", (StageDef("One", noop), StageDef("Two", noop)))
    assert [stage.name for stage in pipeline.stages] == ["One", "Two"]


def test_A4_a_failed_live_run_never_starts_or_offers_a_replay_by_itself(tmp_path: Path) -> None:
    """AIS-14: switching to the Reference run is the user's action, never automatic."""
    error = GatewayError("timeout", "No reply within the configured time.", retryable=True)
    gateway = FakeGateway(error)
    rig = Rig(tmp_path, gateway)
    done = rig.finish(rig.service.start(rig.id, demo_pipeline()).run_id)
    assert done.status == "failed" and done.mode == "live"
    assert rig.repository.list_runs(rig.id) == [done.run_id]  # no second run, replay or retry
    assert len(gateway.requests) == 1
    assert rig.service.has_active_run(rig.id) is False

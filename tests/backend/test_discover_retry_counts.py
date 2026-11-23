"""A Retry carries on (23 Nov 2026; spec 02 AIS-12, AIS-13, FND-06): the run that follows a failed
run of the Discover analysis starts with that run's counts and kept total, so the screen shows
where the analysis stands and not a fresh "Not recorded". The numbers are the earlier run's own,
counted by the verifiers then. A first run, and a run after a completed one, start from nothing."""

from pathlib import Path

from tests.backend.discover_support import ScriptedGateway
from tests.backend.test_discover_pipeline_units import (
    S1_REPLY,
    S2_REPLY,
    S3_REPLY,
    cut_off,
    standard,
)

PROMPT = "p03.extract_evidence_units"


def test_FND06_a_retry_starts_from_the_counts_and_kept_total_of_the_run_it_carries_on_from(
    tmp_path: Path,
) -> None:
    # The second source is cut off twice (16,000 and 32,000 tokens), so the first run fails on it.
    gateway = ScriptedGateway().script(PROMPT, S1_REPLY, cut_off, cut_off, S3_REPLY)
    rig = standard(tmp_path, gateway)
    first, _ = rig.go(units_only=True, carry=True)
    assert first.status == "failed"
    assert not any("carries on" in w for w in first.warnings)  # a first run carries nothing
    assert (first.counts.proposed, first.counts.verified, first.counts.rejected) == (7, 7, 0)
    assert first.kept == 7

    gateway.script(PROMPT, S2_REPLY)
    started, _ = rig.begin(units_only=True, carry=True)
    # The record that is written the moment the run starts already carries the earlier numbers.
    assert (started.counts.proposed or 0) >= 7 and (started.counts.verified or 0) >= 7
    assert (started.kept or 0) >= 7
    assert any(f"carries on from {first.run_id}" in w for w in started.warnings)
    second = rig.finish(started.run_id)
    assert second.status == "completed", second.error
    assert (second.counts.proposed, second.counts.verified, second.counts.rejected) == (8, 8, 0)
    assert second.kept == 8  # the earlier 7 and this run's 1
    assert len(rig.units()) == 8


def test_FND06_a_run_after_a_completed_run_and_a_run_that_does_not_carry_on_start_empty(
    tmp_path: Path,
) -> None:
    gateway = ScriptedGateway(strict=False).script(PROMPT, S1_REPLY, S2_REPLY, S3_REPLY)
    rig = standard(tmp_path, gateway)
    done, _ = rig.go(units_only=True, carry=True)
    assert done.status == "completed"
    again = rig.begin(units_only=True, carry=True)[0]
    assert again.counts.proposed is None and again.kept is None  # nothing is carried on
    assert not any("carries on" in w for w in again.warnings)
    rig.finish(again.run_id)


def test_FND06_a_failed_run_of_a_pipeline_that_does_not_carry_on_is_not_carried_on(
    tmp_path: Path,
) -> None:
    gateway = ScriptedGateway().script(PROMPT, S1_REPLY, cut_off, cut_off, S3_REPLY, S2_REPLY)
    rig = standard(tmp_path, gateway)
    first, _ = rig.go(units_only=True)
    assert first.status == "failed"
    started = rig.begin(units_only=True)[0]  # carry is off, as for every other pipeline
    assert started.counts.proposed is None and started.kept is None
    assert not any("carries on" in w for w in started.warnings)
    rig.finish(started.run_id)

"""Shared support for the tests of the Process Map's edit side (M5b): an analysed synthetic
initiative from the Discover service tests (2 stages, 2 lanes, 4 steps one of which a verifier
rejected, 3 flows, 3 evidence units one of which is image-read and unchecked) and the reference
initiative laid out as the loader stores it. Everything is synthetic."""

import hashlib
from pathlib import Path

from discover.schemas import FlowOut, StepOut
from tests.backend.test_discover_service import Rig, make_reference, seed_analysis

VERIFIER_REJECTED = "ST-04"
IMAGE_STEP = "ST-02"


def analysed(tmp_path: Path) -> Rig:
    """A rig with source S1 and the seeded analysis (the linking has run)."""
    rig = Rig(tmp_path)
    rig.add()
    seed_analysis(rig)
    return rig


def reference(rig: Rig) -> str:
    return make_reference(rig.repository)


def step_out(rig: Rig, step_id: str, initiative_id: str | None = None) -> StepOut:
    findings = rig.service.state(initiative_id or rig.id).findings
    assert findings is not None
    return next(step for step in findings.steps if step.id == step_id)


def flows(rig: Rig, initiative_id: str | None = None) -> list[FlowOut]:
    findings = rig.service.state(initiative_id or rig.id).findings
    assert findings is not None
    return findings.flows


def active_pairs(rig: Rig, initiative_id: str | None = None) -> set[tuple[str, str]]:
    return {(f.from_id, f.to_id) for f in flows(rig, initiative_id) if not f.removed}


def stored_file(tmp_path: Path, initiative_id: str, relative: str) -> Path:
    return tmp_path / "data" / "initiatives" / initiative_id / relative


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else "absent"

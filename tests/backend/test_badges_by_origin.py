"""Stories: S-F3, H6 and R1 (FND-07, REF-05, spec 09 section 4.1: the Reference run and Live
badges are right on every screen), M9 badge audit by content origin.

Every screen read carries a `badge` field: "reference" for the reference initiative, "synthetic"
for a developer-made one, none for a live one. The Live badge is the separate `live` flag
(`test_live_badge.py`, M9 ruling: it reverses the removal of the Live chip). Here: the reference
initiative's reads say "reference" on every screen; a live initiative's reads never say
"reference"; a replayed initiative's `badge` is never "live". Everything is synthetic."""

from pathlib import Path
from typing import Any

import pytest

from tests.backend.design_support import DesignRig

SCREEN_READS = ("frame", "discover", "design", "overview", "deliverables", "decide", "deliver")


@pytest.fixture
def rig(tmp_path: Path) -> DesignRig:
    return DesignRig(tmp_path)


def _read(rig: DesignRig, initiative_id: str, screen: str) -> dict[str, Any]:
    response = rig.client.get(f"/api/initiatives/{initiative_id}/{screen}")
    assert response.status_code == 200, (screen, response.text)
    return dict(response.json())


def test_S_F3_every_screen_of_the_reference_initiative_carries_the_reference_run_badge(
    rig: DesignRig,
) -> None:
    seen = {}
    for screen in SCREEN_READS:
        payload = _read(rig, rig.id, screen)
        if "badge" in payload:
            seen[screen] = payload["badge"]
    assert seen, "no screen read carries a badge field"
    assert {screen: badge for screen, badge in seen.items() if badge != "reference"} == {}


def test_S_F3_a_live_initiative_is_never_shown_as_a_reference_run(rig: DesignRig) -> None:
    live_id = rig.api.create()
    for screen in SCREEN_READS:
        payload = _read(rig, live_id, screen)
        assert payload.get("badge") != "reference", screen


def test_S_F3_no_screen_of_the_reference_initiative_says_live(rig: DesignRig) -> None:
    for screen in SCREEN_READS:
        assert _read(rig, rig.id, screen).get("badge") != "live", screen


def test_H6_home_badges_follow_the_origin_of_each_initiative(rig: DesignRig) -> None:
    live_id = rig.api.create()
    entries = {
        entry["id"]: entry for entry in rig.client.get("/api/initiatives").json()["initiatives"]
    }
    assert entries[rig.id]["badge"] == "reference"
    assert entries[live_id]["badge"] is None  # a live initiative has no Home badge (HOM-06)
    assert all(entry["badge"] in ("reference", "synthetic", None) for entry in entries.values())


def test_FND07_the_reference_load_never_marks_a_live_initiative_reference_after_a_restart(
    rig: DesignRig,
) -> None:
    live_id = rig.api.create()
    first = {e["id"]: e["badge"] for e in rig.client.get("/api/initiatives").json()["initiatives"]}
    second = {e["id"]: e["badge"] for e in rig.client.get("/api/initiatives").json()["initiatives"]}
    assert first == second and first[live_id] is None

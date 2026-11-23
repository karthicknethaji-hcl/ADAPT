"""Stories: S-F3, H6, R1 (FND-07, REF-05, HOM-06; M9 ruling). The Live badge is at initiative level,
in the same slots as the Reference run badge: it is true when a run in live mode ended completed or
partial. A failed or replayed run does not make it. A reference initiative that also has a live run
carries both badges (a unit's own origin is not on screen). Synthetic data only."""

from pathlib import Path
from typing import Any

import pytest

from tests.backend.design_support import DesignRig

SCREENS = ("frame", "discover", "design", "overview", "deliverables", "decide", "deliver")


@pytest.fixture
def rig(tmp_path: Path) -> DesignRig:
    return DesignRig(tmp_path)


def _run(rig: DesignRig, initiative_id: str, *, mode: str, status: str) -> None:
    run_id = rig.api.repository.create_run(initiative_id)
    rig.api.repository.write_run_file(
        initiative_id, run_id, "run", {"run_id": run_id, "mode": mode, "status": status}
    )


def _live(rig: DesignRig, initiative_id: str, screen: str) -> bool:
    response = rig.client.get(f"/api/initiatives/{initiative_id}/{screen}")
    assert response.status_code == 200, (screen, response.text)
    return bool(response.json().get("live"))


def _home(rig: DesignRig, initiative_id: str) -> dict[str, Any]:
    entries = rig.client.get("/api/initiatives").json()["initiatives"]
    return dict(next(e for e in entries if e["id"] == initiative_id))


def test_S_F3_a_live_initiative_with_no_run_has_no_live_badge(rig: DesignRig) -> None:
    live_id = rig.api.create()
    assert _home(rig, live_id)["live"] is False
    assert [s for s in SCREENS if _live(rig, live_id, s)] == []


def test_S_F3_a_completed_live_run_puts_the_live_badge_on_every_screen_and_the_home_card(
    rig: DesignRig,
) -> None:
    live_id = rig.api.create()
    _run(rig, live_id, mode="live", status="completed")
    assert _home(rig, live_id)["live"] is True
    assert _home(rig, live_id)["badge"] is None  # it is live, and neither reference nor synthetic
    assert [s for s in SCREENS if not _live(rig, live_id, s)] == []


def test_S_F3_a_partial_live_run_counts_and_a_failed_or_cancelled_one_does_not(
    rig: DesignRig,
) -> None:
    partial = rig.api.create()
    _run(rig, partial, mode="live", status="partial")
    assert _home(rig, partial)["live"] is True
    for status in ("failed", "cancelled", "running"):
        other = rig.api.create()
        _run(rig, other, mode="live", status=status)
        assert _home(rig, other)["live"] is False, status


def test_S_F3_a_replayed_run_is_never_live(rig: DesignRig) -> None:
    other = rig.api.create()
    _run(rig, other, mode="reference", status="completed")
    assert _home(rig, other)["live"] is False
    assert [s for s in SCREENS if _live(rig, other, s)] == []


def test_S_F3_the_reference_initiative_without_a_live_run_says_reference_run_only(
    rig: DesignRig,
) -> None:
    assert _home(rig, rig.id)["badge"] == "reference" and _home(rig, rig.id)["live"] is False
    assert [s for s in SCREENS if _live(rig, rig.id, s)] == []


def test_S_F3_a_reference_initiative_with_a_live_run_shows_both_at_initiative_level(
    rig: DesignRig,
) -> None:
    _run(rig, rig.id, mode="live", status="completed")
    entry = _home(rig, rig.id)
    assert entry["badge"] == "reference" and entry["live"] is True
    assert [s for s in SCREENS if not _live(rig, rig.id, s)] == []


def test_H2_the_home_card_goes_live_when_a_live_run_ends_the_index_is_not_stale(
    rig: DesignRig,
) -> None:
    live_id = rig.api.create()
    assert _home(rig, live_id)["live"] is False  # this builds and stores the Home index entry
    _run(rig, live_id, mode="live", status="completed")
    assert _home(rig, live_id)["live"] is True

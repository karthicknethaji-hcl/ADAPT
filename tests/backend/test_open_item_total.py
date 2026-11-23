"""Stories: H2, H6 and S-F2 (HOM-13, FND-06; spec 05 D4; M9). One open-item count: the Home entry,
Overview, the Deliverables list and the Gaps and Questions tab give the same number, computed items
(Role Gap, Role Conflict, Not Evidenced, Not Read, Outside the Map) included. The Home index is a
cache; it is dropped when the initiative changes, so a changed count is never read stale.
Synthetic data only."""

from pathlib import Path
from typing import Any

import pytest

from tests.backend.design_support import DesignRig
from tests.backend.helpers import make_unit


@pytest.fixture
def rig(tmp_path: Path) -> DesignRig:
    return DesignRig(tmp_path)


def _entry(rig: DesignRig, initiative_id: str) -> dict[str, Any]:
    entries = rig.client.get("/api/initiatives").json()["initiatives"]
    return dict(next(e for e in entries if e["id"] == initiative_id))


def _listed(rig: DesignRig, initiative_id: str) -> int:
    return len(rig.client.get(f"/api/initiatives/{initiative_id}/discover/gaps").json()["items"])


def test_H6_the_reference_shows_the_same_count_on_home_as_the_gaps_tab(rig: DesignRig) -> None:
    listed = _listed(rig, rig.id)
    assert listed > 0
    assert _entry(rig, rig.id)["open_items"] == listed
    assert _entry(rig, rig.id)["computed_open_items"] is None


def test_H6_the_overview_and_the_deliverables_list_say_the_same_number(rig: DesignRig) -> None:
    listed = _listed(rig, rig.id)
    overview = rig.client.get(f"/api/initiatives/{rig.id}/overview").json()
    text = next(c["value"] for c in overview["counts"] if c["label"] == "Open Items")
    assert text == f"{listed} open item{'s' * (listed != 1)}"
    state = rig.client.get(f"/api/initiatives/{rig.id}/deliverables").json()
    items_row = next(r for r in state["rows"] if r["key"] == "items")
    assert items_row["contents"] is None or str(listed) in items_row["contents"]


def test_FND06_a_live_initiative_with_no_analysis_has_no_recorded_count_not_zero(
    rig: DesignRig,
) -> None:
    live = rig.api.create()
    assert _entry(rig, live)["open_items"] is None


def test_H2_the_home_count_follows_a_change_to_the_open_items_at_once(rig: DesignRig) -> None:
    """The index is a cache keyed to the initiative's change marker: a change drops it."""
    before = _entry(rig, rig.id)["open_items"]
    rig.api.repository.put_unit(
        rig.id,
        make_unit(
            id="OI-M9-1",
            kind="open_item",
            label="A synthetic open item added after the index was built.",
            phase="discover",
            open_type="Difference",
        ),
    )
    after = _entry(rig, rig.id)["open_items"]
    assert after == _listed(rig, rig.id)
    assert after != before

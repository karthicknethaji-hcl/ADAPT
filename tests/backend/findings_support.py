"""Shared support for the tests of the findings tabs after the Process Map (M6a): the synthetic
reference file loaded by the real loader, and a FindingsService over it. Everything is synthetic."""

from pathlib import Path

from discover.edit_errors import EditConflict
from discover.findings_service import FindingsService
from discover.views import ComputedItem
from loaders.reference_loader import ReferenceLoader
from loaders.reference_manifest import INITIATIVE_ID
from repository.json_store import JsonFileRepository
from tests.backend.helpers import ticking_clock
from tests.backend.reference_fixture import write_demo_folder

FROZEN = "Process Map baseline approved. Version 0.1 is frozen. Open version 0.2 to change it."


class Rig:
    """The synthetic reference initiative, loaded, and the service over it. `frozen` switches the
    one rule every change goes through."""

    def __init__(self, tmp_path: Path) -> None:
        folder, manifest = write_demo_folder(tmp_path / "demo")
        data = tmp_path / "data"
        ReferenceLoader(data, folder, manifest=manifest, clock=ticking_clock()).ensure()
        self.repository = JsonFileRepository(data, clock=ticking_clock())
        self.id = INITIATIVE_ID
        self.frozen = False
        #: What the Process Map would count as computed open items (Not Read, Outside the Map).
        self.computed: list[ComputedItem] = []
        self.service = FindingsService(
            self.repository,
            ensure_editable=self._editable,
            open_items_computed=lambda _initiative: self.computed,
            clock=ticking_clock(),
        )

    def _editable(self, _initiative_id: str) -> None:
        if self.frozen:
            raise EditConflict(FROZEN)

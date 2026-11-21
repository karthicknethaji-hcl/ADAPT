"""R4 scenario 2 (spec 10 REF-09): delete the initiative's data folder by hand and restart, and the
reference initiative loads again, with no run left over. Test data is synthetic."""

import shutil
from pathlib import Path

from ai.runs import RunService
from loaders.reference_loader import ReferenceLoader
from loaders.reference_manifest import INITIATIVE_ID
from repository.json_store import JsonFileRepository
from tests.backend.helpers import ticking_clock
from tests.backend.reference_fixture import write_demo_folder
from tests.backend.runs_support import FakeGateway, demo_pipeline, reply_text, result
from tests.backend.test_prompt_loader import make_library


def test_R4_a_hand_removed_folder_with_runs_in_it_loads_the_reference_data_again_without_them(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    folder, manifest = write_demo_folder(tmp_path / "demo")
    loader = ReferenceLoader(data_dir, folder, manifest=manifest, clock=ticking_clock())
    assert loader.ensure().created is True
    repository = JsonFileRepository(data_dir)
    service = RunService(
        repository,
        make_library(tmp_path / "prompts"),
        FakeGateway(result(reply_text(["The borrower must sign the loan form"]))),
        live_ai_enabled=True,
        live_ai_on_reference_data=True,
    )
    started = service.start(INITIATIVE_ID, demo_pipeline())
    assert service.wait(INITIATIVE_ID, started.run_id)
    assert repository.list_runs(INITIATIVE_ID) == [started.run_id]

    shutil.rmtree(data_dir / "initiatives" / INITIATIVE_ID)  # by hand, not through the repository

    again = ReferenceLoader(data_dir, folder, manifest=manifest, clock=ticking_clock()).ensure()
    assert again.created is True
    assert repository.list_runs(INITIATIVE_ID) == []  # the live run went with the folder

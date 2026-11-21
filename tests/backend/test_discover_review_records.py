"""Stories: D1, S-F6 and AIS-18 (M5 review, finding 12): a 404 says WHICH thing was missing (an
initiative, a source, a page, a step, an item, a unit, an uploaded file) and never "initiative" for
the rest; and the run service gives a read-only `library`, so the Discover approval no longer
reaches into a private attribute. Everything is synthetic; no test here reaches the network."""

from pathlib import Path
from typing import Any

import pytest

from ai.prompt_loader import PromptLibrary
from app.routes.discover import NO_SUCH_INITIATIVE, _not_found_text
from repository.errors import RecordNotFound, UnsafeIdentifier
from tests.backend.discover_support import PROMPT_DIR
from tests.backend.test_discover_api import ORIGIN, Api
from tests.backend.test_discover_edit_api import analysed, post
from tests.backend.test_discover_service import Rig


@pytest.fixture
def api(tmp_path: Path) -> Api:
    return Api(tmp_path)


def detail(response: Any) -> str:
    assert response.status_code == 404, response.text
    return str(response.json()["detail"])


def test_D1_each_404_names_the_thing_that_was_missing(api: Api) -> None:
    initiative_id = analysed(api)
    # An initiative that does not exist.
    assert detail(api.client.get(api.url("ini-0000ffff"))) == NO_SUCH_INITIATIVE
    # A source.
    missing_source = post(api, initiative_id, "/sources/S9", {"role": "Target"}, method="PATCH")
    assert "no source S9" in detail(missing_source)
    # A page.
    page = api.client.get(api.url(initiative_id, "/pages/S1/99.png"))
    assert "no such page" in detail(page)
    # A step.
    step = api.client.get(api.url(initiative_id, "/steps/ST-99"))
    assert "no step ST-99" in detail(step)
    # A Not Supplied item.
    body = {"disposition": "Decide", "reason": "The owner decides"}
    item = api.client.patch(api.url(initiative_id, "/items/NS-99"), json=body, headers=ORIGIN)
    assert "no Not Supplied item NS-99" in detail(item)
    for text in (detail(missing_source), detail(page), detail(step), detail(item)):
        assert text != NO_SUCH_INITIATIVE


def test_D1_a_record_the_repository_cannot_find_is_named_by_its_kind() -> None:
    assert _not_found_text(RecordNotFound("initiative", "ini-1")) == NO_SUCH_INITIATIVE
    assert _not_found_text(RecordNotFound("unit", "ST-9")) == (
        "No step, flow or evidence unit with that id exists. Nothing was changed."
    )
    assert _not_found_text(RecordNotFound("upload", "S1_x.pdf")) == (
        "No such uploaded file exists. Nothing was changed."
    )
    assert _not_found_text(RecordNotFound("run", "run-0009")) == (
        "No such run exists. Nothing was changed."
    )
    assert _not_found_text(RecordNotFound("record", "x")) == (
        "No record with that id exists. Nothing was changed."
    )
    for text in (
        _not_found_text(RecordNotFound("unit", "ST-9")),
        _not_found_text(RecordNotFound("upload", "x")),
    ):
        assert "ST-9" not in text and "initiative" not in text


def test_D1_an_id_that_cannot_name_an_initiative_still_names_none_and_other_bad_ids_say_so() -> (
    None
):
    assert _not_found_text(UnsafeIdentifier("initiative id", "it has a dot")) == NO_SUCH_INITIATIVE
    other = _not_found_text(UnsafeIdentifier("unit id", "it has a slash"))
    assert other == "The unit id is not valid. Nothing was changed."


def test_AIS18_the_run_service_gives_a_read_only_library(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    assert isinstance(rig.runs.library, PromptLibrary)
    with pytest.raises(AttributeError):
        rig.runs.library = PromptLibrary(PROMPT_DIR)  # type: ignore[misc]

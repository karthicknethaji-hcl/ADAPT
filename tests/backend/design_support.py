"""Shared support for the Design and validate tests (M7): the synthetic reference initiative loaded
by the real loader behind the real app, with helpers that send rules to requirements, add a target
unit and read the Design state. Everything is synthetic; no test reaches the network."""

from pathlib import Path
from typing import Any

from loaders.reference_loader import ReferenceLoader
from loaders.reference_manifest import INITIATIVE_ID
from tests.backend.helpers import make_unit, ticking_clock
from tests.backend.reference_fixture import write_demo_folder
from tests.backend.test_discover_api import ORIGIN, Api

TARGET_QUOTE = "The target does not support closing a permit remotely."


class DesignRig:
    def __init__(self, tmp_path: Path, **api: Any) -> None:
        self.api = Api(tmp_path, **api)
        folder, manifest = write_demo_folder(tmp_path / "demo")
        ReferenceLoader(
            self.api.data_dir, folder, manifest=manifest, clock=ticking_clock()
        ).ensure()
        self.id = INITIATIVE_ID
        self.client = self.api.client

    def url(self, tail: str = "", initiative_id: str | None = None) -> str:
        return f"/api/initiatives/{initiative_id or self.id}/design{tail}"

    def call(self, method: str, tail: str, body: Any = None, headers: Any = ORIGIN) -> Any:
        return self.client.request(method, self.url(tail), json=body, headers=headers)

    def state(self) -> dict[str, Any]:
        response = self.client.get(self.url())
        assert response.status_code == 200, response.text
        return dict(response.json())

    def send_rule(self, rule_id: str) -> Any:
        return self.client.post(
            f"/api/initiatives/{self.id}/discover/rules/{rule_id}/requirement", headers=ORIGIN
        )

    def send_both(self) -> None:
        for rule in ("SD-01", "LG-01"):
            assert self.send_rule(rule).status_code in (200, 201)

    def choose_target(
        self, vendor: str = "Example Vendor", product: str = "Example Product"
    ) -> Any:
        return self.call("POST", "/target", {"vendor": vendor, "product": product})

    def add_target_unit(self, text: str = TARGET_QUOTE, unit_id: str = "EU-1C-009-01") -> str:
        """A unit of a target document (the recorded 1C source), as the reading would store it."""
        self.api.repository.put_unit(
            self.id,
            make_unit(
                id=unit_id,
                kind="evidence_unit",
                label=text,
                source_id="1C",
                location="page 9",
                excerpt=text,
                phase="discover",
            ),
        )
        return unit_id

    def line(self, req_id: str) -> dict[str, Any]:
        found = [row for row in self.state()["lines"] if row["req_id"] == req_id]
        assert found, req_id
        return dict(found[0])

    def fresh(self) -> DesignRig:
        """A new live initiative (no target document, no rule) in the same app."""
        self.id = self.api.create()
        return self

    def add_requirements(self, count: int = 2) -> None:
        """Requirement units as M6's Send to requirements makes them, with no rule behind them."""
        for number in range(1, count + 1):
            self.api.repository.put_unit(
                self.id,
                make_unit(
                    id=f"REQ-{number:03d}",
                    kind="requirement",
                    label=f"Synthetic requirement {number}",
                    source_id="S1",
                    location="page 1",
                    excerpt=f"Synthetic rule words {number}",
                    basis="Added by you",
                    provenance="Manual",
                    verification="verified_by_human",
                    origin="manual",
                    confidence="High",
                    description=f"Synthetic requirement {number}",
                    sources=[{"kind": "rule", "id": f"R{number}"}],
                    must_have="proposed_yes" if number == 1 else None,
                    must_have_detail={"status": "proposed"},
                    fit_gap={"disposition": None},
                    edited=False,
                ),
            )

"""Load the SWIFT PTW reference initiative from the v0.8 file (spec 10 REF-01 to REF-09; M2 change
request decisions D1, D2, D8, D9 and gaps 3, 4, 9, 10).

The load, in named steps:
  1. Checking the file            size and SHA-256 against the manifest (REF-02). A mismatch
                                  stops the load, names both values, and creates nothing.
  2. Reading the data blocks      the five JSON blocks, parsed as data, nothing executed (REF-03).
  3. Building the records         every kind mapped; a word with no meaning, or a stated source that
                                  does not resolve, rejects the load and creates nothing.
  4. Writing the initiative       in a staging folder, never in initiatives/.
  5. Copying files and images     the source files, hashed, and the 75 page images (REF-08).
  6. Checking the counts          the STORED data against the manifest's counts (REF-06). A mismatch
                                  does not stop the load: the initiative is marked incomplete and
                                  lists the differences.
  7. Installing                   one rename into initiatives/, so a crash before it leaves nothing
                                  that Home could list.

If the initiative already exists the loader does nothing (REF-01). Deleting its folder and starting
the app again loads it afresh (REF-09, story R4). One loader runs at a time (see staging.py).
"""

import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal

from pydantic import JsonValue

from loaders.errors import ReferenceLoadError
from loaders.reference_blocks import Blocks, check_file, parse_blocks
from loaders.reference_manifest import Manifest
from loaders.reference_mapping import Built, build
from repository.clock import Clock, utc_now
from repository.errors import RecordNotFound, RecordUnreadable
from repository.json_store import JsonFileRepository
from repository.staging import StagingArea

STEPS: Final = (
    "Checking the file",
    "Reading the data blocks",
    "Building the records",
    "Writing the initiative",
    "Copying source files and page images",
    "Checking the counts",
    "Installing",
)
LOCK_WAIT_SECONDS: Final = 3.0
INPUTS_FOLDER: Final = "inputs"
PAGES_SUBFOLDER: Final = "pages"

ProgressCallback = Callable[[str, int, int], None]
LoadState = Literal["loaded", "incomplete"]


@dataclass(frozen=True)
class CheckResult:
    name: str
    expected: int
    actual: int | None
    ok: bool

    def to_json(self) -> dict[str, JsonValue]:
        return {"name": self.name, "expected": self.expected, "actual": self.actual, "ok": self.ok}


@dataclass(frozen=True)
class LoadOutcome:
    """`loaded` or `incomplete` is the state of the initiative. `created` is false when it already
    existed and this call did nothing."""

    state: LoadState
    initiative_id: str
    created: bool
    checks: tuple[CheckResult, ...]
    problems: tuple[str, ...]


def _list(value: JsonValue) -> list[JsonValue]:
    return value if isinstance(value, list) else []


def _entries(value: JsonValue) -> list[dict[str, JsonValue]]:
    return [item for item in _list(value) if isinstance(item, dict)]


class ReferenceLoader:
    def __init__(
        self,
        data_dir: Path,
        demo_data_dir: Path,
        *,
        manifest: Manifest | None = None,
        clock: Clock = utc_now,
        progress: ProgressCallback | None = None,
    ) -> None:
        self._data_dir = data_dir
        self._demo_dir = demo_data_dir
        self._manifest = manifest or Manifest()
        self._clock = clock
        self._progress = progress

    # --- the public entry point ---------------------------------------------------------------

    def ensure(self) -> LoadOutcome:
        """Create the reference initiative if it is missing; do nothing if it is there. Raises a
        ReferenceLoadError (nothing created), LoaderBusy (another start is loading) or a repository
        error (nothing created)."""
        staging = StagingArea(self._data_dir)
        with staging.exclusive(wait_seconds=LOCK_WAIT_SECONDS):
            # Every start clears what a crash or a blocked deletion left in staging, whether or not
            # the initiative is there: holding the lock means no load is running.
            staging.clear_orphans()
            present = self._present()
            if present is not None:
                return present
            area = staging.new_area()
            try:
                return self._build_and_install(area, staging)
            except BaseException:
                staging.discard(area)
                raise

    # --- steps --------------------------------------------------------------------------------

    def _step(self, index: int) -> None:
        if self._progress is not None:
            self._progress(STEPS[index], index, len(STEPS))

    def _present(self) -> LoadOutcome | None:
        repository = JsonFileRepository(self._data_dir)
        try:
            record = repository.get_initiative(self._manifest.initiative_id)
        except RecordNotFound:
            return None
        except RecordUnreadable as error:
            raise ReferenceLoadError(
                f"The reference initiative is already stored but {error.path} could not be read "
                f"({error.reason}). It was not replaced. Fix or remove that folder, then restart."
            ) from None
        stored = record.load or {}
        state: LoadState = "incomplete" if stored.get("state") == "incomplete" else "loaded"
        return LoadOutcome(state, record.id, False, (), ())

    def _build_and_install(self, area: Path, staging: StagingArea) -> LoadOutcome:
        manifest = self._manifest
        self._step(0)
        raw = check_file(self._demo_dir / manifest.file_name, manifest)
        self._step(1)
        blocks = parse_blocks(raw, manifest)
        del raw  # 9.6 MB that nothing needs again
        self._step(2)
        built = build(blocks)
        self._step(3)
        repository = JsonFileRepository(
            area, clock=self._clock, new_id=lambda: manifest.initiative_id
        )
        record = repository.create_initiative(manifest.name)
        repository.update_initiative(
            record.id,
            lambda current: current.model_copy(
                update={"industry": manifest.industry, "reference": True}
            ),
        )
        for kind, units in built.units.items():
            repository.replace_units(record.id, kind, units)
        for name, data in built.records.items():
            repository.write_records(record.id, name, data)
        self._step(4)
        problems = self._copy_files(repository, record.id, built, blocks)
        self._step(5)
        checks = self._check(repository, record.id, built)
        failed = [check for check in checks if not check.ok]
        problems.extend(
            f"{check.name}: expected {check.expected}, found "
            f"{'nothing counted' if check.actual is None else check.actual}"
            for check in failed
        )
        state: LoadState = "loaded" if not problems else "incomplete"
        load_record = self._load_record(state, checks, problems, built)
        repository.update_initiative(
            record.id, lambda current: current.model_copy(update={"load": load_record})
        )
        self._step(6)
        staging.install(area, record.id)
        return LoadOutcome(state, record.id, True, tuple(checks), tuple(problems))

    def _copy_files(
        self, repository: JsonFileRepository, initiative_id: str, built: Built, blocks: Blocks
    ) -> list[str]:
        """Copy each source file (hashed) and each page image into uploads, and write the sources
        record. A source file that is not there is a problem the load reports, not a stop."""
        problems: list[str] = []
        recorded = {entry.get("id"): entry for entry in _entries(blocks.reg.get("sources"))}
        sources: list[JsonValue] = []
        for plan in built.source_plan:
            files: list[JsonValue] = []
            for name in plan.own_files:
                upload_name = f"{plan.source_id}_{name}"
                info: dict[str, JsonValue] = {"name": name, "upload_name": upload_name}
                path = self._demo_dir / INPUTS_FOLDER / name
                try:
                    data = path.read_bytes()
                except OSError:
                    info.update({"present": False, "sha256": None, "size_bytes": None})
                    problems.append(
                        f"The source file {name} for {plan.source_id} was not found in "
                        f"{INPUTS_FOLDER}/ of the demo data folder."
                    )
                else:
                    repository.write_upload(initiative_id, upload_name, data)
                    info.update(
                        {
                            "present": True,
                            "sha256": hashlib.sha256(data).hexdigest(),
                            "size_bytes": len(data),
                        }
                    )
                files.append(info)
            sources.append(
                {
                    "id": plan.source_id,
                    "recorded": recorded.get(plan.source_id),
                    "own_files": files,
                    "slice_of_another_source": not plan.own_files,
                }
            )
        for image in built.images:
            repository.write_upload(
                initiative_id, image.file_name, image.data, subfolder=PAGES_SUBFOLDER
            )
        repository.write_records(
            initiative_id,
            "sources",
            {"sources": sources, "roles_matrix_sources": built.roles_matrix_sources},
        )
        return problems

    def _check(
        self, repository: JsonFileRepository, initiative_id: str, built: Built
    ) -> list[CheckResult]:
        actual = self._count_stored(repository, initiative_id, built)
        results: list[CheckResult] = []
        for name, expected in self._manifest.expected.items():
            found = actual.get(name)
            results.append(CheckResult(name, expected, found, found == expected))
        return results

    def _load_record(
        self, state: LoadState, checks: list[CheckResult], problems: list[str], built: Built
    ) -> dict[str, JsonValue]:
        manifest = self._manifest
        return {
            "state": state,
            "manifest_version": manifest.version,
            "loaded_at": self._clock(),
            "file": {
                "name": manifest.file_name,
                "record_name": manifest.record_file_name,
                "sha256": manifest.file_sha256,
                "size_bytes": manifest.file_size_bytes,
            },
            "checks": [check.to_json() for check in checks],
            "problems": [*problems],
            "notes": {
                "multi_l4_units": built.multi_l4_units,
                "page_images": len(built.images),
                "units_without_recorded_source": {**built.without_recorded_source},
            },
        }

    # --- counting the STORED data -------------------------------------------------------------

    def _count_stored(
        self, repository: JsonFileRepository, initiative_id: str, built: Built
    ) -> dict[str, int]:
        """Counts read back from what was written, so a fault in the write path shows up too."""
        counts: dict[str, int] = {}

        def units(kind: str) -> list[dict[str, JsonValue]]:
            return [unit.to_json() for unit in repository.list_units(initiative_id, kind)]

        def records(name: str) -> JsonValue:
            return repository.read_records(initiative_id, name)

        nodes = _entries(records("capability_nodes"))
        level_counts = {level: 0 for level in range(5)}
        for node in nodes:
            level = node.get("lv")
            if isinstance(level, int) and level in level_counts:
                level_counts[level] += 1
        counts["capability_nodes"] = len(nodes)
        counts["capability_nodes_l1_to_l4"] = sum(level_counts[level] for level in range(1, 5))
        for level, number in level_counts.items():
            counts[f"capability_nodes_level_{level}"] = number

        evidence = units("evidence_unit")
        counts["evidence_units"] = len(evidence)
        counts["evidence_units_text"] = sum(1 for unit in evidence if unit.get("mode") == "text")
        counts["evidence_units_vision"] = sum(
            1 for unit in evidence if unit.get("mode") == "vision"
        )
        counts["evidence_units_from_1c"] = sum(1 for unit in evidence if unit["source_id"] == "1C")
        counts["evidence_units_as_is"] = len(evidence) - counts["evidence_units_from_1c"]

        steps = units("process_step")
        counts["process_steps"] = len(steps)
        for variant in ("cw", "hw", "cs"):
            counts[f"process_steps_{variant}"] = sum(
                1 for unit in steps if unit.get("variant") == variant.upper()
            )

        roles = units("role")
        counts["roles"] = len(roles)
        counts["roles_core"] = sum(1 for unit in roles if unit.get("tier") == "Core")
        counts["roles_supporting"] = sum(1 for unit in roles if unit.get("tier") == "Supporting")
        counts["responsibilities"] = len(units("responsibility"))
        counts["duties"] = len(units("duty"))
        counts["authority_statements"] = len(units("authority"))
        counts["signature_lines"] = len(units("signature_line"))

        rows = _entries(records("raci_rows"))
        counts["raci_rows"] = len(rows)
        for variant in ("cw", "hw", "cs"):
            counts[f"raci_rows_{variant}"] = sum(
                1 for row in rows if row.get("pt") == variant.upper()
            )
        row_flags = [flag for row in rows for flag in _list(row.get("flags", []))]
        counts["raci_rows_no_accountable"] = row_flags.count("no-A")
        counts["raci_rows_no_role"] = row_flags.count("no-role")
        counts["raci_rows_joint_accountable"] = row_flags.count("joint-A")

        cells = units("raci_cell")
        counts["raci_cells"] = len(cells)
        counts["raci_cells_stated"] = sum(1 for unit in cells if unit["basis"] == "Stated")
        counts["raci_cells_inferred"] = sum(1 for unit in cells if unit["basis"] == "Inferred")
        for letter in ("r", "a", "c", "i"):
            counts[f"raci_letter_{letter}"] = sum(
                1 for unit in cells if unit.get("letter") == letter.upper()
            )

        counts["rules"] = len(units("rule"))
        counts["role_conflicts"] = len(units("role_conflict"))
        open_items = units("open_item")
        counts["open_items"] = len(open_items)
        counts["open_items_differences"] = sum(
            1 for unit in open_items if unit.get("open_type") == "Difference"
        )
        counts["open_items_not_supplied"] = sum(
            1 for unit in open_items if unit.get("open_type") == "Not Supplied"
        )
        clarifications = units("clarification")
        counts["clarifications"] = len(clarifications)
        for namespace in ("Q", "OQ", "RQ"):
            counts[f"clarifications_{namespace.lower()}"] = sum(
                1 for unit in clarifications if unit.get("namespace") == namespace
            )

        answers = records("answers")
        if isinstance(answers, dict):
            counts["answers"] = len(_list(answers.get("answered")))
            counts["answers_unmapped"] = len(_list(answers.get("unmapped")))
        sources = records("sources")
        if isinstance(sources, dict):
            counts["sources"] = len(_list(sources.get("sources")))
        counts["page_coverage_rows"] = len(_list(records("page_coverage")))
        counts["stages"] = len(_list(records("stages")))
        for record_name, prefix in (
            ("lanes", "lanes"),
            ("handovers", "handovers"),
            ("control_paths", "control_paths"),
        ):
            per_variant = records(record_name)
            if isinstance(per_variant, dict):
                for variant in ("cw", "hw", "cs"):
                    counts[f"{prefix}_{variant}"] = len(_list(per_variant.get(variant.upper())))

        counts["page_images"] = len(
            repository.list_uploads(initiative_id, subfolder=PAGES_SUBFOLDER)
        )
        counts["source_files"] = len(repository.list_uploads(initiative_id))
        # Read back from what was written: a unit that names a source the stored sources record does
        # not hold. An unresolved source also rejects the load earlier; this proves the stored data.
        stored_sources = (
            {entry.get("id") for entry in _entries(sources.get("sources"))}
            if isinstance(sources, dict)
            else set()
        )
        counts["stated_sources_unresolved"] = sum(
            1
            for kind in built.units
            for unit in repository.list_units(initiative_id, kind)
            if unit.source_id and unit.source_id not in stored_sources
        )
        return counts

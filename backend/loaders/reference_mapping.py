"""Map the parsed v0.8 blocks to the product's stored kinds (spec 10 section 4; M2 change request
section 5).

Pure and deterministic: the same blocks give the same units, records and images, in the file's own
order. Nothing is invented. A value the file does not hold is "Not recorded" for an enum field and
null for a free field. A recorded word the product has no meaning for, a stated source that does not
resolve, or a field of the wrong type rejects the whole load (non-negotiable 3). Nothing is
repaired.

Every stored unit keeps the whole original entry, untouched, as `recorded`.

Reading of "every unit's source must resolve" (build record, deviation 2): a source the record
STATES must resolve to a source record. A record that states none (a role, a responsibility, a
question) keeps a blank source and the flag no-source-recorded; the load record counts them.
"""

import base64
import binascii
from collections import Counter
from collections.abc import Collection
from dataclasses import dataclass
from typing import Final

from pydantic import JsonValue, ValidationError

from loaders import reference_schema as schema
from loaders.errors import ReferenceFileUnreadable, ReferenceValueNotMapped
from loaders.reference_blocks import Blocks
from loaders.reference_manifest import (
    BASIS_WORDS,
    CONFIDENCE_WORDS,
    CREATED_BY,
    MULTI_L4_FLAG,
    MUST_HAVE_WORDS,
    NO_SOURCE_FLAG,
    PAGE_IMAGE_SOURCE,
    PHASE,
    PROVENANCE_WORDS,
    SOURCE_ALIASES,
    VARIANTS,
    VERIFICATION_WORDS,
    VERIFY_EXTERNALLY_FLAG,
)
from repository.models import NOT_RECORDED, Unit

DATA_URI_PREFIX: Final = "data:image/jpeg;base64,"
JPEG_MAGIC: Final = b"\xff\xd8\xff"
HIGH_MEDIUM_LOW: Final = {"High", "Medium", "Low"}

Entry = dict[str, JsonValue]


@dataclass(frozen=True)
class PageImage:
    source_id: str
    page: int
    data: bytes

    @property
    def file_name(self) -> str:
        return f"{self.source_id}_s{self.page:03d}.jpg"


@dataclass(frozen=True)
class SourcePlan:
    """The files one source record names. `own_files` is empty for a source that is a slice of
    another source's file (CS is 1A slides 78 to 79)."""

    source_id: str
    recorded_file: str
    own_files: tuple[str, ...]


@dataclass
class Built:
    units: dict[str, list[Unit]]
    records: dict[str, JsonValue]
    images: list[PageImage]
    source_plan: list[SourcePlan]
    roles_matrix_sources: list[JsonValue]
    multi_l4_units: int
    without_recorded_source: dict[str, int]


# --- reading helpers ----------------------------------------------------------------------------


def _entries(block: Entry, key: str, where: str) -> list[Entry]:
    value = block.get(key)
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise ReferenceFileUnreadable(
            f"{where}.{key} is not a list of entries, so nothing was loaded."
        )
    return [item for item in value if isinstance(item, dict)]


def _raw(block: Entry, key: str, where: str) -> JsonValue:
    if key not in block:
        raise ReferenceFileUnreadable(f"{where}.{key} is missing, so nothing was loaded.")
    return block[key]


def _parse[R: schema.Rec](model: type[R], entry: Entry, where: str) -> R:
    try:
        return model.model_validate(entry)
    except ValidationError as error:
        fields = ", ".join(
            sorted({".".join(str(step) for step in e["loc"]) for e in error.errors()})
        )
        raise ReferenceFileUnreadable(
            f"{where} is not shaped as the loader reads it ({fields}), so nothing was loaded."
        ) from None


def _word(table: dict[str, str], recorded: str, where: str, field: str) -> str:
    if recorded not in table:
        raise ReferenceValueNotMapped(
            f"{where}: the recorded value of {field} has no meaning in the product, so nothing was "
            "loaded. It was not guessed."
        )
    return table[recorded]


class SourceResolver:
    """Turns a source id as the file writes it into a source-record id."""

    def __init__(self, source_ids: Collection[str]) -> None:
        self._ids = frozenset(source_ids)

    def resolve(self, raw: str, where: str) -> str:
        candidate = SOURCE_ALIASES.get(raw, raw)
        if candidate not in self._ids:
            raise ReferenceValueNotMapped(
                f"{where}: a stated source does not resolve to a source record, so nothing was "
                "loaded. It was rejected, not repaired."
            )
        return candidate


class _UnitBuilder:
    """Builds a Unit with the fields every reference unit shares, and counts the units that state
    no source of their own."""

    def __init__(self) -> None:
        self.without_source: Counter[str] = Counter()

    def make(
        self,
        *,
        kind: str,
        unit_id: str,
        label: str,
        source_id: str,
        location: str,
        excerpt: str,
        recorded: Entry,
        where: str,
        basis: str = NOT_RECORDED,
        confidence: str = NOT_RECORDED,
        provenance: str = NOT_RECORDED,
        verification: str = "proposed",
        links: list[JsonValue] | None = None,
        flags: list[str] | None = None,
        extra: dict[str, JsonValue] | None = None,
    ) -> Unit:
        flag_list: list[JsonValue] = [*(flags or [])]
        if not source_id:
            flag_list.append(NO_SOURCE_FLAG)
            self.without_source[kind] += 1
        data: dict[str, JsonValue] = {
            "id": unit_id,
            "kind": kind,
            "label": label,
            "source_id": source_id,
            "location": location,
            "excerpt": excerpt,
            "basis": basis,
            "confidence": confidence,
            "provenance": provenance,
            "verification": verification,
            "review": "not_reviewed",
            "phase": PHASE,
            "version": 1,
            "links": links or [],
            "flags": flag_list,
            "created_by": CREATED_BY,
            "origin": "reference_import",
            "reviewed_by": None,
            "reviewed_at": None,
            "history": [],
            "recorded": recorded,
            **(extra or {}),
        }
        try:
            return Unit.from_json(data)
        except ValidationError as error:
            fields = ", ".join(
                sorted({".".join(str(step) for step in e["loc"]) for e in error.errors()})
            )
            raise ReferenceFileUnreadable(
                f"{where} does not fit the unit shape ({fields}), so nothing was loaded."
            ) from None


# --- the kinds ----------------------------------------------------------------------------------


def _evidence_units(
    blocks: Blocks, resolver: SourceResolver, builder: _UnitBuilder
) -> tuple[list[Unit], int]:
    units: list[Unit] = []
    multi_l4 = 0
    for index, entry in enumerate(_entries(blocks.cm, "units", "cm"), start=1):
        where = f"cm.units[{index}]"
        rec = _parse(schema.EvidenceUnitRec, entry, where)
        flags = [*rec.fl]
        if len(rec.l4) >= 2:
            flags.append(MULTI_L4_FLAG)
            multi_l4 += 1
        units.append(
            builder.make(
                kind="evidence_unit",
                unit_id=rec.id,
                label=rec.q,
                source_id=resolver.resolve(rec.src, where),
                location=rec.loc,
                excerpt=rec.q,
                verification=_word(VERIFICATION_WORDS, rec.vf, where, "vf"),
                flags=flags,
                recorded=entry,
                where=where,
                extra={
                    "page": rec.pg,
                    "variant": rec.va,
                    "mode": rec.mo,
                    "statement_kind": None,
                    "subject": None,
                    "legal_reference": None,
                    "placement": {
                        "l3_id": rec.l3,
                        "l3_confidence": NOT_RECORDED,
                        "l3_reason": None,
                        "l4_ids": [*rec.l4],
                        "l4_confidence": NOT_RECORDED,
                        "unplaced_reason": None,
                        "tc": rec.tc or None,
                    },
                    "note": rec.nt or None,
                },
            )
        )
    return units, multi_l4


def _process_steps(blocks: Blocks, resolver: SourceResolver, builder: _UnitBuilder) -> list[Unit]:
    units: list[Unit] = []
    for variant, key in zip(VARIANTS, ("cw_steps", "hw_steps", "cs_steps"), strict=True):
        for index, entry in enumerate(_entries(blocks.reg, key, "reg"), start=1):
            where = f"reg.{key}[{index}]"
            rec = _parse(schema.StepRec, entry, where)
            first = rec.refs[0] if rec.refs else None
            if first is not None and len(first) < 2:
                raise ReferenceFileUnreadable(
                    f"{where}: the first reference has no location, so nothing was loaded."
                )
            units.append(
                builder.make(
                    kind="process_step",
                    unit_id=rec.id,
                    label=rec.label,
                    source_id=resolver.resolve(first[0], where) if first else "",
                    location=first[1] if first else "",
                    excerpt=rec.quote,
                    basis=_word(BASIS_WORDS, rec.basis, where, "basis"),
                    confidence=_word(CONFIDENCE_WORDS, rec.conf, where, "conf"),
                    provenance=_word(PROVENANCE_WORDS, rec.mode, where, "mode"),
                    recorded=entry,
                    where=where,
                    extra={
                        "variant": variant,
                        "lane": rec.lane,
                        "stage": rec.stage,
                        "role": rec.role,
                        "next": [*rec.next],
                        "unit_ids": None,
                        "questions": [*rec.qs],
                    },
                )
            )
    return units


def _roles(blocks: Blocks, resolver: SourceResolver, builder: _UnitBuilder) -> list[Unit]:
    units: list[Unit] = []
    for index, entry in enumerate(_entries(blocks.rm, "roles", "rm"), start=1):
        where = f"rm.roles[{index}]"
        rec = _parse(schema.RoleRec, entry, where)
        # The role's own source: the first qualification source the file records for it, if any.
        first = next((q.src for q in rec.qual.values() if q.src and len(q.src) >= 2), None)
        units.append(
            builder.make(
                kind="role",
                unit_id=rec.id,
                label=rec.name,
                source_id=resolver.resolve(first[0], where) if first else "",
                location=first[1] if first else "",
                excerpt="",
                recorded=entry,
                where=where,
                extra={
                    "tier": rec.tier,
                    "aliases": entry.get("aliases"),
                    "qualification": entry.get("qual"),
                    "mapping": entry.get("map_re"),
                    "note": entry.get("note"),
                },
            )
        )
    return units


def _responsibilities(blocks: Blocks, builder: _UnitBuilder) -> list[Unit]:
    units: list[Unit] = []
    for index, entry in enumerate(_entries(blocks.rm, "resp", "rm"), start=1):
        where = f"rm.resp[{index}]"
        rec = _parse(schema.RespRec, entry, where)
        # The item records its slide and not its document, so no source is named.
        units.append(
            builder.make(
                kind="responsibility",
                unit_id=rec.id,
                label=rec.text,
                source_id="",
                location=rec.slide,
                excerpt=rec.text,
                recorded=entry,
                where=where,
                extra={
                    "role_id": rec.role,
                    "heading": rec.heading,
                    "letter": rec.letter,
                    "slide": rec.slide,
                    "number": rec.num,
                    "applicability": rec.applic,
                    "category": rec.cat,
                },
            )
        )
    return units


def _raci_cells(blocks: Blocks, resolver: SourceResolver, builder: _UnitBuilder) -> list[Unit]:
    units: list[Unit] = []
    for row_index, entry in enumerate(_entries(blocks.rm, "rows", "rm"), start=1):
        where = f"rm.rows[{row_index}]"
        row = _parse(schema.RowRec, entry, where)
        raw_cells = _raw(entry, "cells", where)
        if not isinstance(raw_cells, list):
            raise ReferenceFileUnreadable(f"{where}.cells is not a list, so nothing was loaded.")
        for cell_index, (cell, raw_cell) in enumerate(zip(row.cells, raw_cells, strict=True), 1):
            cell_where = f"{where}.cells[{cell_index}]"
            first = cell.ev[0] if cell.ev else None
            raw_entry = raw_cell if isinstance(raw_cell, dict) else {}
            units.append(
                builder.make(
                    kind="raci_cell",
                    # A role can hold two letters in one row, so the letter is part of the id.
                    unit_id=f"{row.id}.{cell.role}.{cell.letter}",
                    label=f"{cell.role} {cell.letter} on {row.id}",
                    source_id=resolver.resolve(first.doc, cell_where) if first else "",
                    location=first.loc if first else "",
                    excerpt=first.quote if first else "",
                    basis=_word(BASIS_WORDS, cell.tag, cell_where, "tag"),
                    confidence=_word(CONFIDENCE_WORDS, cell.conf, cell_where, "conf"),
                    recorded=raw_entry,
                    where=cell_where,
                    extra={
                        "row_id": row.id,
                        "role_id": cell.role,
                        "letter": cell.letter,
                        "variant": row.pt,
                        "evidence": raw_entry.get("ev"),
                        "note": raw_entry.get("note"),
                    },
                )
            )
    return units


def _rules(blocks: Blocks, resolver: SourceResolver, builder: _UnitBuilder) -> list[Unit]:
    units: list[Unit] = []
    for index, entry in enumerate(_entries(blocks.rm, "rules", "rm"), start=1):
        where = f"rm.rules[{index}]"
        rec = _parse(schema.RuleRec, entry, where)
        first = rec.ev[0] if rec.ev else None
        units.append(
            builder.make(
                kind="rule",
                unit_id=rec.id,
                label=rec.text,
                source_id=resolver.resolve(first.doc, where) if first else "",
                location=first.loc if first else "",
                excerpt=first.quote if first else "",
                flags=[VERIFY_EXTERNALLY_FLAG] if rec.verify else [],
                recorded=entry,
                where=where,
                extra={
                    "rule_type": rec.type,
                    "actors": [*rec.roles],
                    "variants": [*rec.pts],
                    # The file records the flag only. It stays proposed until BASF defines it.
                    "must_have": {
                        "value": _word(MUST_HAVE_WORDS, rec.must, where, "must"),
                        "status": "proposed",
                        "criteria": None,
                        "trigger_words": None,
                        "reason": None,
                    },
                    "evidence": entry.get("ev"),
                },
            )
        )
    return units


def _role_conflicts(blocks: Blocks, resolver: SourceResolver, builder: _UnitBuilder) -> list[Unit]:
    units: list[Unit] = []
    for index, entry in enumerate(_entries(blocks.rm, "anom", "rm"), start=1):
        where = f"rm.anom[{index}]"
        rec = _parse(schema.AnomRec, entry, where)
        first = rec.stmts[0] if rec.stmts else None
        units.append(
            builder.make(
                kind="role_conflict",
                unit_id=rec.id,
                label=rec.topic,
                source_id=resolver.resolve(first.doc, where) if first else "",
                location=first.loc if first else "",
                excerpt=first.quote if first else "",
                recorded=entry,
                where=where,
                extra={
                    "topic": rec.topic,
                    "variants": [*rec.pts],
                    "roles": [*rec.roles],
                    "interpretation": rec.interp,
                    "statements": entry.get("stmts"),
                },
            )
        )
    return units


def _signature_lines(blocks: Blocks, resolver: SourceResolver, builder: _UnitBuilder) -> list[Unit]:
    units: list[Unit] = []
    for index, entry in enumerate(_entries(blocks.rm, "sigs", "rm"), start=1):
        where = f"rm.sigs[{index}]"
        rec = _parse(schema.SigRec, entry, where)
        units.append(
            builder.make(
                kind="signature_line",
                unit_id=rec.id,
                label=rec.line,
                source_id=resolver.resolve(rec.doc, where),
                location=rec.loc,
                excerpt=rec.line,
                recorded=entry,
                where=where,
                extra={
                    "role_id": rec.role,
                    "section": rec.section,
                    "variant": rec.pt,
                    "row_id": rec.row,
                },
            )
        )
    return units


def _duties(blocks: Blocks, resolver: SourceResolver, builder: _UnitBuilder) -> list[Unit]:
    units: list[Unit] = []
    for index, entry in enumerate(_entries(blocks.rm, "duties", "rm"), start=1):
        where = f"rm.duties[{index}]"
        rec = _parse(schema.DutyRec, entry, where)
        units.append(
            builder.make(
                kind="duty",
                unit_id=rec.id,
                label=rec.quote,
                source_id=resolver.resolve(rec.doc, where),
                location=rec.loc,
                excerpt=rec.quote,
                recorded=entry,
                where=where,
                extra={
                    "roles": [*rec.roles],
                    "variants": [*rec.ptypes],
                    "section": rec.section,
                },
            )
        )
    return units


def _authority(blocks: Blocks, resolver: SourceResolver, builder: _UnitBuilder) -> list[Unit]:
    units: list[Unit] = []
    per_role: Counter[str] = Counter()
    for index, entry in enumerate(_entries(blocks.rm, "auth", "rm"), start=1):
        where = f"rm.auth[{index}]"
        rec = _parse(schema.AuthRec, entry, where)
        per_role[rec.role] += 1
        units.append(
            builder.make(
                kind="authority",
                # An authority statement has no id of its own: the role and its order in the file.
                unit_id=f"{rec.role}.AUTH-{per_role[rec.role]}",
                label=rec.quote,
                source_id=resolver.resolve(rec.doc, where),
                location=rec.loc,
                excerpt=rec.quote,
                recorded=entry,
                where=where,
                extra={
                    "role_id": rec.role,
                    "authority_kind": rec.kind,
                    "variants": [*rec.pts],
                },
            )
        )
    return units


def _open_items(blocks: Blocks, evidence: dict[str, Unit], builder: _UnitBuilder) -> list[Unit]:
    units: list[Unit] = []

    def cited(ids: list[str], where: str) -> tuple[str, str, str, list[JsonValue]]:
        missing = [unit_id for unit_id in ids if unit_id not in evidence]
        if missing:
            raise ReferenceValueNotMapped(
                f"{where}: it cites an evidence unit that is not in the file, so nothing was "
                "loaded."
            )
        links: list[JsonValue] = [{"kind": "evidence_unit", "id": unit_id} for unit_id in ids]
        if not ids:
            return "", "", "", links
        first = evidence[ids[0]]
        return first.source_id, first.location, first.excerpt, links

    for index, entry in enumerate(_entries(blocks.cm, "flags", "cm"), start=1):
        where = f"cm.flags[{index}]"
        rec = _parse(schema.DifferenceRec, entry, where)
        source, location, excerpt, links = cited(rec.eu, where)
        units.append(
            builder.make(
                kind="open_item",
                unit_id=rec.id,
                label=rec.diff,
                source_id=source,
                location=location,
                excerpt=excerpt,
                links=links,
                recorded=entry,
                where=where,
                extra={
                    "open_type": "Difference",
                    "severity": rec.sev,
                    "disposition": None,
                    "status": rec.status,
                    "unit_ids": [*rec.eu],
                    "difference_class": entry.get("cls"),
                },
            )
        )
    for index, entry in enumerate(_entries(blocks.cm, "rns", "cm"), start=1):
        where = f"cm.rns[{index}]"
        rec_ns = _parse(schema.NotSuppliedRec, entry, where)
        source, location, excerpt, links = cited(rec_ns.eu, where)
        units.append(
            builder.make(
                kind="open_item",
                unit_id=rec_ns.id,
                label=rec_ns.item,
                source_id=source,
                location=location,
                excerpt=excerpt,
                links=links,
                recorded=entry,
                where=where,
                extra={
                    "open_type": "Not Supplied",
                    "severity": None,
                    "disposition": rec_ns.disp,
                    "status": None,
                    "unit_ids": [*rec_ns.eu],
                },
            )
        )
    return units


def _priority(
    recorded: str, where: str, field: str, *, blocking_word: bool
) -> tuple[str, bool | None]:
    """The product's priority and blocking flag for a recorded priority word. "Blocking" is a fourth
    word in the Q log: the product keeps it as blocking = true and records the priority as "Not
    recorded", rather than choose High (M2 change request, gap 25)."""
    if recorded in HIGH_MEDIUM_LOW:
        return recorded, None
    if blocking_word and recorded == "Blocking":
        return NOT_RECORDED, True
    raise ReferenceValueNotMapped(
        f"{where}: the recorded value of {field} has no meaning in the product, so nothing was "
        "loaded. It was not guessed."
    )


def _clarifications(
    blocks: Blocks, open_item_ids: set[str], role_ids: set[str], builder: _UnitBuilder
) -> list[Unit]:
    units: list[Unit] = []
    for index, entry in enumerate(_entries(blocks.reg, "questions", "reg"), start=1):
        where = f"reg.questions[{index}]"
        rec = _parse(schema.QuestionRec, entry, where)
        priority, blocking = _priority(rec.priority, where, "priority", blocking_word=True)
        units.append(
            builder.make(
                kind="clarification",
                unit_id=rec.id,
                label=rec.question,
                source_id="",
                location="",
                excerpt=rec.says,
                recorded=entry,
                where=where,
                extra={
                    "namespace": "Q",
                    "priority": priority,
                    "blocking": blocking,
                    "status": rec.status,
                    "source_text": rec.source,
                },
            )
        )
    for index, entry in enumerate(_entries(blocks.cm, "oq", "cm"), start=1):
        where = f"cm.oq[{index}]"
        rec_oq = _parse(schema.OpenQuestionRec, entry, where)
        priority, blocking = _priority(rec_oq.pri, where, "pri", blocking_word=False)
        unknown = [flag for flag in rec_oq.flags if flag not in open_item_ids]
        if unknown:
            raise ReferenceValueNotMapped(
                f"{where}: it links a difference that is not in the file, so nothing was loaded."
            )
        units.append(
            builder.make(
                kind="clarification",
                unit_id=rec_oq.id,
                label=rec_oq.q,
                source_id="",
                location="",
                excerpt=rec_oq.reading,
                links=[{"kind": "open_item", "id": flag} for flag in rec_oq.flags],
                recorded=entry,
                where=where,
                extra={
                    "namespace": "OQ",
                    "priority": priority,
                    "blocking": blocking,
                    "status": None,
                    "source_text": None,
                },
            )
        )
    for index, entry in enumerate(_entries(blocks.rm, "rq", "rm"), start=1):
        where = f"rm.rq[{index}]"
        rec_rq = _parse(schema.RoleQuestionRec, entry, where)
        priority, blocking = _priority(rec_rq.prio, where, "prio", blocking_word=False)
        unknown_roles = [role for role in rec_rq.roles if role not in role_ids]
        if unknown_roles:
            raise ReferenceValueNotMapped(
                f"{where}: it names a role that is not in the file, so nothing was loaded."
            )
        units.append(
            builder.make(
                kind="clarification",
                unit_id=rec_rq.id,
                label=rec_rq.q,
                source_id="",
                location="",
                excerpt=rec_rq.says,
                links=[{"kind": "role", "id": role} for role in rec_rq.roles],
                recorded=entry,
                where=where,
                extra={
                    "namespace": "RQ",
                    "priority": priority,
                    "blocking": blocking,
                    "status": None,
                    "source_text": rec_rq.src,
                },
            )
        )
    return units


# --- records, images, source files --------------------------------------------------------------


def _per_variant(block: Entry, names: tuple[str, str, str], where: str) -> JsonValue:
    return {
        variant: _raw(block, name, where) for variant, name in zip(VARIANTS, names, strict=True)
    }


def _records(blocks: Blocks) -> dict[str, JsonValue]:
    reg, cm, rm = blocks.reg, blocks.cm, blocks.rm
    for index, entry in enumerate(_entries(cm, "nodes", "cm"), start=1):
        _parse(schema.NodeRec, entry, f"cm.nodes[{index}]")
    return {
        "capability_nodes": _raw(cm, "nodes", "cm"),
        "page_coverage": _raw(reg, "coverage_1a", "reg"),
        "stages": _raw(reg, "stages", "reg"),
        "lanes": _per_variant(reg, ("lanes", "hw_lanes", "cs_lanes"), "reg"),
        "handovers": _per_variant(reg, ("cw_handovers", "hw_handovers", "cs_handovers"), "reg"),
        "crossovers": _per_variant(reg, ("cw_crossovers", "hw_crossovers", "cs_crossovers"), "reg"),
        "connections": _per_variant(
            reg, ("cw_connections", "hw_connections", "cs_connections"), "reg"
        ),
        "control_paths": _per_variant(
            reg, ("cw_control_paths", "hw_control_paths", "cs_control_paths"), "reg"
        ),
        "answers": {"answered": _raw(cm, "ans", "cm"), "unmapped": _raw(cm, "unm", "cm")},
        "raci_rows": _raw(rm, "rows", "rm"),
        "other_permit_types": _raw(rm, "other", "rm"),
        "role_question_links": {
            "process_map_questions": _raw(rm, "qx", "rm"),
            "role_question_map": _raw(rm, "rqmap", "rm"),
        },
    }


def _images(blocks: Blocks) -> list[PageImage]:
    images: dict[int, PageImage] = {}
    for block_name, block in (("slides", blocks.slides), ("rmslides", blocks.rmslides)):
        for key, value in block.items():
            where = f"{block_name}[{key}]"
            if not key.isdecimal() or not isinstance(value, str):
                raise ReferenceFileUnreadable(
                    f"{where} is not a slide image, so nothing was loaded."
                )
            if not value.startswith(DATA_URI_PREFIX):
                raise ReferenceFileUnreadable(
                    f"{where} is not a JPEG data URI, so nothing was loaded."
                )
            try:
                data = base64.b64decode(value[len(DATA_URI_PREFIX) :], validate=True)
            except binascii.Error, ValueError:
                raise ReferenceFileUnreadable(
                    f"{where} is not valid base64, so nothing was loaded."
                ) from None
            if not data.startswith(JPEG_MAGIC):
                raise ReferenceFileUnreadable(
                    f"{where} is not a JPEG image, so nothing was loaded."
                )
            page = int(key)
            if page in images:
                raise ReferenceFileUnreadable(
                    f"Slide {page} appears in both image blocks, so nothing was loaded."
                )
            images[page] = PageImage(PAGE_IMAGE_SOURCE, page, data)
    return [images[page] for page in sorted(images)]


def _source_plan(blocks: Blocks) -> list[SourcePlan]:
    plans: list[SourcePlan] = []
    for index, entry in enumerate(_entries(blocks.reg, "sources", "reg"), start=1):
        where = f"reg.sources[{index}]"
        rec = _parse(schema.SourceRec, entry, where)
        names: list[str] = []
        for part in (piece.strip() for piece in rec.file.split(";")):
            # "1A_....pdf, slides 78-79" is a slice of another source's file: no file of its own.
            if not part or ", slides" in part:
                continue
            names.append(part.replace(" ", "_"))
        plans.append(SourcePlan(rec.id, rec.file, tuple(names)))
    return plans


def build(blocks: Blocks) -> Built:
    """Everything the loader stores, built from the parsed blocks. Raises ReferenceFileUnreadable
    or ReferenceValueNotMapped, and then nothing is stored."""
    source_plan = _source_plan(blocks)
    resolver = SourceResolver([plan.source_id for plan in source_plan])
    builder = _UnitBuilder()
    evidence, multi_l4 = _evidence_units(blocks, resolver, builder)
    by_id = {unit.id: unit for unit in evidence}
    roles = _roles(blocks, resolver, builder)
    open_items = _open_items(blocks, by_id, builder)
    units: dict[str, list[Unit]] = {
        "evidence_unit": evidence,
        "process_step": _process_steps(blocks, resolver, builder),
        "role": roles,
        "responsibility": _responsibilities(blocks, builder),
        "raci_cell": _raci_cells(blocks, resolver, builder),
        "rule": _rules(blocks, resolver, builder),
        "role_conflict": _role_conflicts(blocks, resolver, builder),
        "open_item": open_items,
        "clarification": _clarifications(
            blocks, {unit.id for unit in open_items}, {unit.id for unit in roles}, builder
        ),
        "signature_line": _signature_lines(blocks, resolver, builder),
        "duty": _duties(blocks, resolver, builder),
        "authority": _authority(blocks, resolver, builder),
    }
    roles_matrix_sources = _raw(blocks.rm, "sources", "rm")
    return Built(
        units=units,
        records=_records(blocks),
        images=_images(blocks),
        source_plan=source_plan,
        roles_matrix_sources=roles_matrix_sources if isinstance(roles_matrix_sources, list) else [],
        multi_l4_units=multi_l4,
        without_recorded_source=dict(sorted(builder.without_source.items())),
    )

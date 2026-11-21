"""A synthetic file with the same block structure as the v0.8 file, for loader tests.

Nothing here is BASF text (CLAUDE.md non-negotiable 9): every name, quote and id is made up, and
only the shape, the field names and the recorded words the loader understands are real. The
expected counts are worked out from the raw synthetic blocks by plain Python, a different route from
the loader's, which counts what it STORED.
"""

import base64
import copy
import hashlib
import json
from pathlib import Path
from typing import Any

from loaders.reference_manifest import Manifest

JPEG = b"\xff\xd8\xff\xe0synthetic image bytes"
DATA_URI = "data:image/jpeg;base64," + base64.b64encode(JPEG).decode("ascii")

SOURCE_FILES = {
    "1A": "S1 Guide.pdf",
    "CW": "S2 Cold Form.pdf",
    "HW": "S3 Hot Form.pdf",
    "QA": "S4 Answers.xlsx",
    "SWIFT": "S5 Print A.pdf; S5 Print B.pdf",
    "BRIEF": "S6 Brief.pdf",
    "1C": "S7 Tool Guide.pdf",
}


def on_disk_names() -> list[str]:
    """The files the loader should find in inputs/: the recorded names, spaces as underscores."""
    names = [
        name.strip().replace(" ", "_") for text in SOURCE_FILES.values() for name in text.split(";")
    ]
    return sorted(names)


def _source(source_id: str, file: str) -> dict[str, Any]:
    return {
        "id": source_id,
        "file": file,
        "desc": "d",
        "issue": "i",
        "pages": "2",
        "status": "s",
        "use": "u",
    }


def _unit(
    unit_id: str, src: str, mode: str, *, l4: list[str], fl: list[str], tc: str = "H", nt: str = ""
) -> dict[str, Any]:
    return {
        "id": unit_id,
        "src": src,
        "pg": "1",
        "loc": "Page 1",
        "q": f"Synthetic quote of {unit_id}",
        "ty": "step",
        "va": "ALL",
        "mo": mode,
        "l3": "C1.1.1",
        "l4": l4,
        "tc": tc,
        "fl": fl,
        "nt": nt,
        "vf": (
            "Quote verified against text layer"
            if mode == "text"
            else "Vision transcription - human spot-check pending"
        ),
    }


def _step(
    step_id: str, doc: str, loc: str, *, next_ids: list[str], stage: str = "S1"
) -> dict[str, Any]:
    return {
        "id": step_id,
        "stage": stage,
        "view": "main",
        "col": 1,
        "lane": "RA",
        "shape": "box",
        "role": "Requester",
        "label": f"Synthetic label of {step_id}",
        "quote": f"Synthetic quote of {step_id}",
        "anchor": "No Form Section",
        "next": next_ids,
        "qs": ["Q-01"],
        "refs": [[doc, loc, "Synthetic reference quote"]],
        "basis": "Stated",
        "conf": "High",
        "mode": "Automated - pending review",
    }


def _ev(doc: str, loc: str) -> dict[str, Any]:
    return {"doc": doc, "loc": loc, "quote": f"Synthetic evidence {doc} {loc}", "key": "k"}


def _cell(role: str, letter: str, tag: str, conf: str, ev: list[dict[str, Any]]) -> dict[str, Any]:
    return {"role": role, "letter": letter, "tag": tag, "conf": conf, "ev": ev, "note": "n"}


def _qual(src: list[str] | None) -> dict[str, Any]:
    return {"src": src, "status": "stated" if src else "ns", "text": "t"}


def synthetic_blocks() -> dict[str, dict[str, Any]]:
    units = [
        _unit("EU-1A-001-01", "1A", "text", l4=["C1.1.1.1"], fl=["DF-01"]),
        _unit("EU-1B-CW-001-01", "1B-CW", "text", l4=[], fl=[], tc="", nt="a note"),
        _unit("EU-1B-HW-001-01", "1B-HW", "vision", l4=["C1.1.1.1", "C1.1.1.2"], fl=["DF-02"]),
        _unit("EU-1C-001-01", "1C", "text", l4=["C1.1.1.1"], fl=[]),
    ]
    nodes = [
        {"id": "C0", "lv": 0, "name": "Wrapper", "p": None, "ch": ["C1"], "agg": {}, "dir": {}},
        {"id": "C1", "lv": 1, "name": "One", "p": "C0", "ch": ["C1.1"], "agg": {}, "dir": {}},
        {"id": "C1.1", "lv": 2, "name": "Two", "p": "C1", "ch": ["C1.1.1"], "agg": {}, "dir": {}},
        {"id": "C1.1.1", "lv": 3, "name": "Three", "p": "C1.1", "ch": [], "agg": {}, "dir": {}},
        {
            "id": "C1.1.1.1",
            "lv": 4,
            "name": "Four A",
            "p": "C1.1.1",
            "ch": [],
            "agg": {},
            "dir": {},
        },
        {
            "id": "C1.1.1.2",
            "lv": 4,
            "name": "Four B",
            "p": "C1.1.1",
            "ch": [],
            "agg": {},
            "dir": {},
        },
    ]
    reg: dict[str, Any] = {
        "meta": {"title": "t"},
        "sources": [
            _source("1A", SOURCE_FILES["1A"]),
            _source("CW", SOURCE_FILES["CW"]),
            _source("HW", SOURCE_FILES["HW"]),
            _source("CS", "S1 Guide.pdf, slides 3-4"),
            _source("QA", SOURCE_FILES["QA"]),
            _source("SWIFT", SOURCE_FILES["SWIFT"]),
            _source("BRIEF", SOURCE_FILES["BRIEF"]),
            _source("1C", SOURCE_FILES["1C"]),
        ],
        "stages": [
            {
                "id": "S1",
                "n": 1,
                "name": "Stage one",
                "anchor": "a",
                "refs": [],
                "label": "l",
                "oneliner": "o",
            }
        ],
        "lanes": [{"id": "RA", "name": "Requester", "refs": []}],
        "hw_lanes": [
            {"id": "RA", "name": "Requester", "refs": []},
            {"id": "PI", "name": "Issuer", "refs": []},
        ],
        "cs_lanes": [{"id": "RA", "name": "Requester", "refs": []}],
        "cw_steps": [
            _step("CW-01", "1A", "s1", next_ids=["CW-02"]),
            _step("CW-02", "CW", "p1 Sect. A", next_ids=[]),
        ],
        "hw_steps": [_step("HW-01", "HW", "p1 Sect. B", next_ids=[], stage="S2")],
        "cs_steps": [_step("CS-01", "1A", "s3", next_ids=[], stage="S2")],
        "cw_handovers": [{"id": "H1", "from": "a", "to": "b", "at": "x", "what": "w", "refs": []}],
        "hw_handovers": [],
        "cs_handovers": [],
        "cw_crossovers": [],
        "hw_crossovers": [],
        "cs_crossovers": [],
        "cw_connections": [],
        "hw_connections": [],
        "cs_connections": [],
        "cw_control_paths": [
            {
                "id": "CP-1",
                "name": "n",
                "trigger": "t",
                "ordered": True,
                "steps": [],
                "lines": [],
                "limits": "l",
                "limits_ref": None,
                "refs": [],
                "qs": [],
            }
        ],
        "hw_control_paths": [],
        "cs_control_paths": [],
        "coverage_1a": [["s1", "text", "-"], ["s2", "image", "-"]],
        "questions": [
            {
                "id": "Q-01",
                "priority": "Blocking",
                "category": "c",
                "question": "Synthetic question one",
                "source": "1A slides 1",
                "says": "Synthetic says",
                "status": "Open",
            },
            {
                "id": "Q-02",
                "priority": "High",
                "category": "c",
                "question": "Synthetic question two",
                "source": "1A slides 2",
                "says": "Synthetic says two",
                "status": "Open",
            },
        ],
    }
    cm: dict[str, Any] = {
        "meta": {"version": "v", "date": "2026-11-20"},
        "nodes": nodes,
        "units": units,
        "flags": [
            {
                "id": "DF-01",
                "cls": "DD1",
                "l3": "C1.1.1",
                "diff": "Synthetic difference one",
                "what": "w",
                "impact": "i",
                "sev": "High",
                "reading": "r",
                "status": "Candidate",
                "oq": ["OQ-01"],
                "eu": ["EU-1A-001-01", "EU-1B-CW-001-01"],
                "euA": ["EU-1A-001-01"],
                "euB": ["EU-1B-CW-001-01"],
            },
            {
                "id": "DF-02",
                "cls": "DD2",
                "l3": "C1.1.1",
                "diff": "Synthetic difference two",
                "what": "w",
                "impact": "i",
                "sev": "Medium",
                "reading": "r",
                "status": "Candidate",
                "oq": [],
                "eu": ["EU-1B-HW-001-01"],
                "euA": ["EU-1B-HW-001-01"],
                "euB": [],
            },
        ],
        "oq": [
            {
                "id": "OQ-01",
                "pri": "High",
                "topic": "t",
                "reading": "Synthetic reading",
                "q": "Synthetic open question",
                "flags": ["DF-01"],
                "ba": [1],
            }
        ],
        "ans": [
            {
                "no": 1,
                "topic": "t",
                "q": "q",
                "a": "a",
                "type": "x",
                "nodes": [],
                "fx": [],
                "note": "",
            }
        ],
        "unm": [{"no": 2, "why": "w"}],
        "rns": [
            {
                "id": "RNS-01",
                "item": "Synthetic missing document",
                "eu": ["EU-1A-001-01"],
                "disp": "Needed",
            }
        ],
    }
    rm: dict[str, Any] = {
        "roles": [
            {
                "id": "R-01",
                "name": "Synthetic requester",
                "tier": "Core",
                "aliases": [["Req"]],
                "map_re": "m",
                "qual": {"CW": _qual(["1A", "s2"]), "HW": _qual(None), "CS": _qual(None)},
                "note": "n",
            },
            {
                "id": "R-02",
                "name": "Synthetic reviewer",
                "tier": "Supporting",
                "aliases": [],
                "map_re": "m",
                "qual": {"CW": _qual(None), "HW": _qual(None), "CS": _qual(None)},
                "note": "n",
            },
            {
                "id": "R-03",
                "name": "Synthetic issuer",
                "tier": "Core",
                "aliases": [],
                "map_re": "m",
                "qual": {"CW": _qual(None), "HW": _qual(["1A", "s3"]), "CS": _qual(None)},
                "note": "n",
            },
        ],
        "resp": [
            {
                "id": "RS-01",
                "role": "R-01",
                "num": 1,
                "heading": "Heading",
                "letter": "a",
                "slide": "s5",
                "text": "Synthetic responsibility one",
                "applic": "all",
                "cat": "c",
            },
            {
                "id": "RS-02",
                "role": "R-03",
                "num": 1,
                "heading": "Heading",
                "letter": "b",
                "slide": "s6",
                "text": "Synthetic responsibility two",
                "applic": "all",
                "cat": "c",
            },
        ],
        "duties": [
            {
                "id": "FD-01",
                "roles": ["R-01"],
                "ptypes": ["CW"],
                "doc": "1A",
                "loc": "s5",
                "quote": "Synthetic duty",
                "section": "A",
            }
        ],
        "auth": [
            {
                "role": "R-01",
                "pts": ["CW"],
                "kind": "approve",
                "doc": "1A",
                "loc": "s7",
                "quote": "Synthetic authority one",
            },
            {
                "role": "R-01",
                "pts": [],
                "kind": "limit",
                "doc": "QA",
                "loc": "no. 9",
                "quote": "Synthetic authority two",
            },
        ],
        "sigs": [
            {
                "id": "SG-CW-01",
                "pt": "CW",
                "section": "A",
                "role": "R-01",
                "line": "Synthetic signature line",
                "doc": "CW",
                "loc": "p1 Sect. J",
                "row": "RC-CW-01",
            }
        ],
        "rows": [
            {
                "id": "RC-CW-01",
                "pt": "CW",
                "step": "CW-01",
                "kind": "step",
                "stage": "S1",
                "label": "l",
                "sub": None,
                "anchor": "a",
                "lane": "RA",
                "map_role": "m",
                "qs": [],
                "flags": [],
                "cells": [
                    _cell("R-01", "R", "Stated", "High", [_ev("1A", "s1")]),
                    _cell("R-01", "A", "Stated", "Med", [_ev("CW", "p1 Sect. A")]),
                    _cell("R-02", "C", "Inferred", "Low", [_ev("QA", "no. 9")]),
                ],
            },
            {
                "id": "RC-CP-01",
                "pt": "CW",
                "step": "CP-1",
                "kind": "cp",
                "stage": "S1",
                "label": "l",
                "sub": None,
                "anchor": "Control path",
                "lane": "RA",
                "map_role": "m",
                "qs": [],
                "trigger": "t",
                "flags": ["no-role"],
                "cells": [],
            },
            {
                "id": "RC-HW-01",
                "pt": "HW",
                "step": "HW-01",
                "kind": "step",
                "stage": "S2",
                "label": "l",
                "sub": None,
                "anchor": "a",
                "lane": "RA",
                "map_role": "m",
                "qs": ["Q-01"],
                "flags": ["no-A"],
                "cells": [
                    _cell("R-03", "R", "Stated", "High", [_ev("HW", "p1 Sect. B")]),
                ],
            },
            {
                "id": "RC-CS-01",
                "pt": "CS",
                "step": "CS-01",
                "kind": "step",
                "stage": "S2",
                "label": "l",
                "sub": None,
                "anchor": "a",
                "lane": "RA",
                "map_role": "m",
                "qs": [],
                "flags": ["joint-A"],
                "cells": [
                    _cell("R-01", "A", "Stated", "High", [_ev("1A", "s3")]),
                    _cell("R-03", "A", "Inferred", "Med", [_ev("1A", "s3")]),
                ],
            },
        ],
        "rules": [
            {
                "id": "SD-01",
                "type": "Segregation of duty",
                "pts": ["CW"],
                "roles": ["R-01"],
                "rc": "RC-1",
                "must": "Y",
                "text": "Synthetic rule one",
                "ev": [
                    {
                        "doc": "1A",
                        "loc": "s6",
                        "quote": "Synthetic rule quote",
                        "table": "t",
                        "where": "w",
                    }
                ],
                "q": [],
            },
            {
                "id": "LG-01",
                "type": "Legal / audit reference",
                "pts": ["CW", "HW"],
                "roles": ["R-03"],
                "rc": "RC-2",
                "must": "Y",
                "text": "Synthetic legal rule",
                "ev": [
                    {
                        "doc": "1A",
                        "loc": "s8",
                        "quote": "Synthetic legal quote",
                        "table": "t",
                        "where": "w",
                    }
                ],
                "q": [],
                "verify": True,
            },
        ],
        "anom": [
            {
                "id": "A-01",
                "topic": "Synthetic conflict",
                "pts": ["CW"],
                "roles": ["R-01"],
                "q": [],
                "stmts": [
                    {
                        "doc": "CW",
                        "loc": "p1 Sect. E",
                        "quote": "Synthetic conflicting statement",
                        "table": "t",
                        "where": "w",
                    }
                ],
                "overlay": None,
                "interp": "Synthetic reading",
            }
        ],
        "other": [{"name": "n", "ev": [], "says": "s"}],
        "qx": [{"id": "Q-01", "prio": "High", "question": "q", "relevance": "r"}],
        "rqmap": [{"rq": "RQ-01", "rel": "covered", "oq": ["OQ-01"], "ext": ""}],
        "rq": [
            {
                "id": "RQ-01",
                "prio": "Low",
                "cat": "c",
                "pts": ["CW"],
                "roles": ["R-01"],
                "q": "Synthetic role question",
                "src": "1A s5",
                "says": "Synthetic role says",
                "interp": "i",
            }
        ],
        "sources": [{"id": "1A", "file": "f", "issue": "i", "use2": "u"}],
    }
    return {
        "reg": reg,
        "cm": cm,
        "rm": rm,
        "slides": {"1": DATA_URI, "2": DATA_URI},
        "rmslides": {"3": DATA_URI},
    }


def expected_counts(blocks: dict[str, dict[str, Any]]) -> dict[str, int]:
    """What the manifest should expect for these blocks, counted from the raw entries."""
    reg, cm, rm = blocks["reg"], blocks["cm"], blocks["rm"]
    units, steps = cm["units"], reg["cw_steps"] + reg["hw_steps"] + reg["cs_steps"]
    cells = [cell for row in rm["rows"] for cell in row["cells"]]
    flags = [flag for row in rm["rows"] for flag in row["flags"]]
    levels = [node["lv"] for node in cm["nodes"]]
    counts = {
        "capability_nodes": len(cm["nodes"]),
        "capability_nodes_l1_to_l4": sum(1 for level in levels if level >= 1),
        "evidence_units": len(units),
        "evidence_units_text": sum(1 for u in units if u["mo"] == "text"),
        "evidence_units_vision": sum(1 for u in units if u["mo"] == "vision"),
        "evidence_units_as_is": sum(1 for u in units if u["src"] != "1C"),
        "evidence_units_from_1c": sum(1 for u in units if u["src"] == "1C"),
        "process_steps": len(steps),
        "process_steps_cw": len(reg["cw_steps"]),
        "process_steps_hw": len(reg["hw_steps"]),
        "process_steps_cs": len(reg["cs_steps"]),
        "roles": len(rm["roles"]),
        "roles_core": sum(1 for r in rm["roles"] if r["tier"] == "Core"),
        "roles_supporting": sum(1 for r in rm["roles"] if r["tier"] == "Supporting"),
        "responsibilities": len(rm["resp"]),
        "duties": len(rm["duties"]),
        "authority_statements": len(rm["auth"]),
        "signature_lines": len(rm["sigs"]),
        "raci_rows": len(rm["rows"]),
        "raci_rows_cw": sum(1 for r in rm["rows"] if r["pt"] == "CW"),
        "raci_rows_hw": sum(1 for r in rm["rows"] if r["pt"] == "HW"),
        "raci_rows_cs": sum(1 for r in rm["rows"] if r["pt"] == "CS"),
        "raci_cells": len(cells),
        "raci_cells_stated": sum(1 for c in cells if c["tag"] == "Stated"),
        "raci_cells_inferred": sum(1 for c in cells if c["tag"] == "Inferred"),
        "raci_rows_no_accountable": flags.count("no-A"),
        "raci_rows_no_role": flags.count("no-role"),
        "raci_rows_joint_accountable": flags.count("joint-A"),
        "rules": len(rm["rules"]),
        "role_conflicts": len(rm["anom"]),
        "open_items": len(cm["flags"]) + len(cm["rns"]),
        "open_items_differences": len(cm["flags"]),
        "open_items_not_supplied": len(cm["rns"]),
        "clarifications": len(reg["questions"]) + len(cm["oq"]) + len(rm["rq"]),
        "clarifications_q": len(reg["questions"]),
        "clarifications_oq": len(cm["oq"]),
        "clarifications_rq": len(rm["rq"]),
        "answers": len(cm["ans"]),
        "answers_unmapped": len(cm["unm"]),
        "sources": len(reg["sources"]),
        "page_coverage_rows": len(reg["coverage_1a"]),
        "stages": len(reg["stages"]),
        "lanes_cw": len(reg["lanes"]),
        "lanes_hw": len(reg["hw_lanes"]),
        "lanes_cs": len(reg["cs_lanes"]),
        "handovers_cw": len(reg["cw_handovers"]),
        "handovers_hw": len(reg["hw_handovers"]),
        "handovers_cs": len(reg["cs_handovers"]),
        "control_paths_cw": len(reg["cw_control_paths"]),
        "control_paths_hw": len(reg["hw_control_paths"]),
        "control_paths_cs": len(reg["cs_control_paths"]),
        "page_images": len(blocks["slides"]) + len(blocks["rmslides"]),
        "source_files": len(on_disk_names()),
        "stated_sources_unresolved": 0,
    }
    for level in range(5):
        counts[f"capability_nodes_level_{level}"] = levels.count(level)
    for letter in "RACI":
        counts[f"raci_letter_{letter.lower()}"] = sum(1 for c in cells if c["letter"] == letter)
    return counts


def render_html(blocks: dict[str, dict[str, Any]]) -> str:
    """An HTML page shaped like the Explorer: data blocks, plus script elements that are not data
    and must be ignored, one of which has a wanted id but is JavaScript."""
    parts = ["<!doctype html><html><head><title>Synthetic explorer</title></head><body>"]
    # A script with a wanted id that is not application/json: it must be ignored, not parsed.
    parts.append(
        '<script type="text/javascript" id="reg">THIS IS NOT JSON; run() would be code</script>'
    )
    for block_id, data in blocks.items():
        parts.append(f'<script id="{block_id}" type="application/json">{json.dumps(data)}</script>')
    parts.append('<script id="cmui">window.__loaded = "this must never be run or parsed";</script>')
    parts.append('<script type="text/javascript" id="titles">var reg = 1;</script>')
    parts.append("</body></html>")
    return "".join(parts)


def write_demo_folder(
    folder: Path,
    blocks: dict[str, dict[str, Any]] | None = None,
    *,
    html: str | None = None,
    file_name: str = "synthetic_explorer.html",
    with_source_files: bool = True,
) -> tuple[Path, Manifest]:
    """Write the synthetic file and the source files into `folder` and return the folder and a
    manifest that matches them."""
    data = copy.deepcopy(blocks) if blocks is not None else synthetic_blocks()
    text = html if html is not None else render_html(data)
    raw = text.encode("utf-8")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / file_name).write_bytes(raw)
    if with_source_files:
        inputs = folder / "inputs"
        inputs.mkdir(exist_ok=True)
        for name in on_disk_names():
            (inputs / name).write_bytes(f"synthetic source file {name}".encode())
    manifest = Manifest(
        file_name=file_name,
        record_file_name="record_name.html",
        file_sha256=hashlib.sha256(raw).hexdigest(),
        file_size_bytes=len(raw),
        expected=expected_counts(data),
    )
    return folder, manifest

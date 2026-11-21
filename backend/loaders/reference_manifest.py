"""The fixed facts about the SWIFT PTW reference initiative and the v0.8 file (spec 10; M2 change
request decisions D4, D9 and gaps 3, 4, 10).

Everything here is a recorded fact or a decision, with its source. Nothing is computed at run time
from the file it describes, so a changed file cannot change what it is checked against.

Counts are from the v0.8 file, computed on 20 and 21 Nov 2026 [F: spec 10 section 4, recomputed in
the M2 change request]. They are what the load check compares the STORED data with (REF-06).
"""

from dataclasses import dataclass, field
from typing import Final

# The id is fixed (decision I). The hash is an attribute of the file, not a source of the id.
INITIATIVE_ID: Final = "ini-00000001"
INITIATIVE_NAME: Final = "SWIFT PTW"
# Entered by Nethaji (rulings of 21 Nov): "Chemicals" is not in the prototype's pick list, so the
# list's own value "Manufacturing" is used. The v0.8 file holds no industry.
INDUSTRY: Final = "Manufacturing"

# The file on disk, and the name the seed version record gives the same bytes.
FILE_NAME: Final = "WS1_AsIsProcessMap_RoleMatrix.html"
RECORD_FILE_NAME: Final = "BASF_PTW_AsIs_Process_Explorer_v0.8.html"
FILE_SHA256: Final = "dbd69db9c995ca27222c331680fc5945c1983842701d9931f0537797249836e7"
FILE_SIZE_BYTES: Final = 9_631_373

MANIFEST_VERSION: Final = "m2-1"
CREATED_BY: Final = "reference_import:v0.8"
PHASE: Final = "discover"

# Unit `src` and quote `doc` values that are not source-record ids, and the record they mean
# (gap 3).
# Every other value must be a source-record id as it stands.
SOURCE_ALIASES: Final = {
    "1B-CW": "CW",
    "1B-HW": "HW",
    "SWIFT-CW": "SWIFT",
    "SWIFT-HW": "SWIFT",
}

# The slide images are the 1A deck's pages (the v0.8 record: "four BASF 1A slide images").
PAGE_IMAGE_SOURCE: Final = "1A"

# Records that state no source of their own cannot name one. They are stored with a blank source
# and the flag NO_SOURCE_FLAG, and the load record counts them. This is a reading of "every unit's
# source must resolve": a source the record STATES must resolve, and a source it does not state is
# not invented (M2 build record, deviation 2).
NO_SOURCE_FLAG: Final = "no-source-recorded"
MULTI_L4_FLAG: Final = "multi-L4"
VERIFY_EXTERNALLY_FLAG: Final = "verify_externally"

# What the file's recorded words mean in the product's enums. An unlisted word fails the load.
VERIFICATION_WORDS: Final = {
    "Quote verified against text layer": "verified",
    "Vision transcription - human spot-check pending": "vision_spot_check_pending",
}
PROVENANCE_WORDS: Final = {"Automated - pending review": "Automated"}
CONFIDENCE_WORDS: Final = {"High": "High", "Med": "Medium", "Medium": "Medium", "Low": "Low"}
BASIS_WORDS: Final = {"Stated": "Stated", "Inferred": "Inferred"}
MUST_HAVE_WORDS: Final = {"Y": "Yes"}

# The three permit types, in the file's order: Cold Work, Hot Work, Confined Space.
VARIANTS: Final = ("CW", "HW", "CS")


def _expected_counts() -> dict[str, int]:
    return {
        "capability_nodes": 119,
        "capability_nodes_l1_to_l4": 118,
        "capability_nodes_level_0": 1,
        "capability_nodes_level_1": 1,
        "capability_nodes_level_2": 7,
        "capability_nodes_level_3": 24,
        "capability_nodes_level_4": 86,
        "evidence_units": 336,
        "evidence_units_text": 288,
        "evidence_units_vision": 48,
        "evidence_units_as_is": 311,
        "evidence_units_from_1c": 25,
        "process_steps": 90,
        "process_steps_cw": 29,
        "process_steps_hw": 31,
        "process_steps_cs": 30,
        "roles": 24,
        "roles_core": 13,
        "roles_supporting": 11,
        "responsibilities": 63,
        "duties": 56,
        "authority_statements": 20,
        "signature_lines": 52,
        "raci_rows": 111,
        "raci_rows_cw": 36,
        "raci_rows_hw": 38,
        "raci_rows_cs": 37,
        "raci_cells": 234,
        "raci_cells_stated": 200,
        "raci_cells_inferred": 34,
        "raci_letter_r": 142,
        "raci_letter_a": 58,
        "raci_letter_c": 3,
        "raci_letter_i": 31,
        "raci_rows_no_accountable": 49,
        "raci_rows_no_role": 7,
        "raci_rows_joint_accountable": 3,
        "rules": 23,
        "role_conflicts": 15,
        "open_items": 49,
        "open_items_differences": 27,
        "open_items_not_supplied": 22,
        "clarifications": 55,
        "clarifications_q": 24,
        "clarifications_oq": 21,
        "clarifications_rq": 10,
        "answers": 17,
        "answers_unmapped": 10,
        "sources": 8,
        "page_coverage_rows": 103,
        "stages": 6,
        "lanes_cw": 6,
        "lanes_hw": 7,
        "lanes_cs": 7,
        "handovers_cw": 14,
        "handovers_hw": 15,
        "handovers_cs": 14,
        "control_paths_cw": 6,
        "control_paths_hw": 6,
        "control_paths_cs": 6,
        "page_images": 75,
        "source_files": 8,
        "stated_sources_unresolved": 0,
    }


@dataclass(frozen=True)
class Manifest:
    """What the loader expects. The default is the real v0.8 file; a test passes its own."""

    initiative_id: str = INITIATIVE_ID
    name: str = INITIATIVE_NAME
    industry: str = INDUSTRY
    file_name: str = FILE_NAME
    record_file_name: str = RECORD_FILE_NAME
    file_sha256: str = FILE_SHA256
    file_size_bytes: int = FILE_SIZE_BYTES
    version: str = MANIFEST_VERSION
    expected: dict[str, int] = field(default_factory=_expected_counts)

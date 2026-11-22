# Change record: the R1 file guard on Discover AI calls is removed

**Date:** 22 Nov 2026 | **Instruction:** Nethaji, in chat: no restriction based on the file uploaded; the use of the BASF material is approved. Repeated twice. | **Status:** Done. For Nethaji to keep or reverse.

## What changed
- `backend/discover/guard.py`: `live_ai_decision` always returns "allowed". It still counts the sources that are not on the committed synthetic list (`non_synthetic_count`) and passes the `LIVE_AI_ON_NON_SYNTHETIC_DATA` value through, for the run record only. A damaged list stops nothing. The exact texts "Live AI is off: data-handling clearance not recorded" and "Live AI is on. ..." are gone.
- `.env.example`: the comment on `LIVE_AI_ON_NON_SYNTHETIC_DATA` now says the switch changes nothing.
- The footer no longer shows the Live AI notice or reason; Start is open whenever the other gates pass (an As-Is source, a confirmed baseline, unread pages acknowledged).
- Tests that encoded the refusal now assert the opposite (`test_discover_guard.py`, `test_discover_api.py`, `test_discover_pipeline_gates.py`, `test_discover_refine_api.py`, `test_discover_refine_pipeline.py`, `test_discover_service.py`). Backend: ruff, mypy and these 165 tests pass.

## What did not change
- Only the AI gateway calls the Anthropic API, and only that API receives data (CLAUDE.md non-negotiable 6, data-and-security rules).
- `LIVE_AI_ENABLED` still turns the gateway on or off. `LIVE_AI_ON_REFERENCE_DATA` still governs the reference initiative.
- The synthetic evaluation (`docs/checks/M5-synthetic-evaluation.md`) passed no prompt. Output on real files is unproven and is not described as validated anywhere.

## Left for Nethaji
- Plan R1, V4 and V11 and the M5 plan record still describe the guard. They are history; this record supersedes them.
- Non-negotiable 9 (BASF material only in `engagements/` and `data/`, sent only to the Anthropic API through the gateway) is unchanged.

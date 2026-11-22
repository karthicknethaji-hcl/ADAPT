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

## Follow-up, same day: a reply cut off at the output limit (first live run on the 1A deck)
- **What happened:** run-0006 failed in "Extracting steps and roles". The extraction call for S1 pages 26 to 30 (6,330 input tokens) filled the whole 16,000-token output limit. Earlier calls on the same file used 3,798, 6,177, 12,671, 13,420 and 8,923 output tokens, so a dense five-page group can exceed the limit. The truncated reply was not stored, and the run stopped for good because the gateway marks a truncated reply as not retryable (the same request would be cut off again).
- **Change (`backend/discover/stage_units.py`):** a cut-off reply is thrown away, never repaired or cut, and the same pages are asked about again as two smaller calls (first half, then the rest), recursively down to one page. Each half is recorded under its own call id. The whole is `done` only when both halves are. A single page whose reply is still cut off fails only its own call: its page is listed Not Read and the run goes on, so a Retry asks again only about what failed. No prompt, limit or schema was changed.
- **Tests:** two new tests in `tests/backend/test_discover_pipeline_units.py` (a cut-off reply is asked again in halves; a single cut-off page fails its own call and the run goes on). The 734 Discover backend tests, ruff and mypy pass.
- **Not changed, and a risk:** `MAX_TOKENS_UNITS` stays 16,000 (at the speed seen, 16,000 tokens took about 90 seconds; the extraction timeout is 180 seconds). The next stages each make one call over the whole map with the same 16,000-token limit (`p03.extract_steps`, `p06.map_units_to_capabilities`). With about 900 units the steps call may be cut off too. It cannot be split the same way, because steps and their order depend on one another. Not built; see the next run.
- **Also seen:** the first attempt of every extraction call fails at once with a "connection" error and the second attempt works. It costs a retry per call. Cause not yet found.

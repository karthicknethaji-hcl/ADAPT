# M5 Discover I: build record, the backend review findings and what became of each, decisions for Nethaji

**Date:** 22 Nov 2026 | **Branch:** `m5-discover`, cut from `m4a-frame`. Local only; nothing is pushed or merged. | **Status:** Built, reviewed once (backend), the review findings fixed or listed. **Not signed off by a human.** The plan and its decision log are in `2026-11-21-m5-build-plan-and-visual-contract.md`; the fidelity record is `docs/checks/M5-prototype-comparison.md`. This file does not repeat either.

## 0. Hard rules that still hold

1. **No live use on any real material until a v2 prompt that Nethaji approved passes the synthetic evaluation and D1 is recorded.** (V4, exact.) The evaluation is never described as showing that the prompts work on BASF-like documents.
2. Live AI is off for any source not known to be synthetic (R1). The text is "Live AI is off: data-handling clearance not recorded". Nothing claims clearance.
3. Nothing in `prompts/` was edited (rule 5a). A change is a proposed v2 text in a change request.
4. BASF content is in no code, test, fixture, doc or commit. The only figures taken from it are counts, ids and one file hash (section 5).
5. Never commit to `master` or `m4a-frame`, never push, never merge without "merge approved" per slice. The tag `demo-fallback-pre-m5` is on `master` (8c7a68d).

## 1. What was built, by slice

Commits are those of `git log --oneline 8557825^..HEAD` (the plan commit is `8557825`).

| Slice | What | Commits |
|---|---|---|
| M5a | The R1 guard and its switch, the R4 and P-03 constants, synthetic PDF fixtures; PyMuPDF pinned; the stored basis "Added by you"; page inventory, page images, ingest, coverage counts, the R4 and V9 report | `9b452ac`, `9ec0291`, `ac48af6`, `85d4594`, `05297a2`, `8d3db09` |
| M5a | The verifiers for units, stages, steps, linking, open items and the Refine proposals, with planted faults | `ca7083d`, `95ca0b2` |
| M5a | The pure read model (R3 handovers, R11 control points, capability paths, flags, staleness, computed items); the read-only reference adapter; the R3 golden | `dde324a`, `a9c202c`, `ae57fbf` |
| M5a | The V1 serialiser, page text, ids by code, call boundaries; the stores and the unit builders; P-03 stages 1 and 2, then 3 to 5; the start service | `5d781c1`, `ef41ec8`, `c06ed5e`, `e75ab1e` |
| M5a | The Discover service, its state read and the source, role, acknowledge, page-image, analyse and retry routes; Home's computed count | `f8469bb`, `919b746`, `3b1600f`, `b2172ab` |
| M5a | The swimlane layout engine and parts, and the V7 checkpoint | `6a63293`, `3f8e860`, `91519ff`, `2fba8f0` |
| M5a | The non-gate synthetic evaluation (dry run and live) and its report; the R5, R3 and R4 reports | `0922ef6`, `7602539`, `4afa8b5`, `2c8399b`, `5dea4d9` |
| M5a | The Collect Evidence, Assess and Running screens, their library parts and the prototype comparison | `01c19ff`, `c19fd06`, `d2df20a`, `0ffb290`, `e70d7b2` |
| M5b | Step review, Edit, Add Step, connect and remove flows, Mark Page Checked, Restore, step Details; every write through one `ensure_editable` | `e95b400`, `61673e5`, `c2581fa`, `d7696c1`, `1638b1f` |
| M5b | Approval of the Process Map baseline, the freeze, version 0.2, Not Supplied dispositions | `32fbbdf`, `87c3d96`, `2899cbd` |
| M5b | Refine on the Process Map: store, P-12 pipeline, Apply, Discard, Undo, routes | `de0948c`, `1be0304`, `4145c29`, `4b07070` |
| M5b | The Process Map screen (swimlane, tables, Details, review, Edit, Add Step, connect mode, approval foot), Home's count and list, Refine dock, Not Supplied editing, the comparisons | `0b9cfd2`, `6c300f6`, `0333a79`, `c3ca90c`, `71a8bb2`, `c19bacc`, `19b5ec9`, `8559381`, `620de37`, `c2a339a`, `be9900a`, `88d06c7` |
| Review | The backend review fixes of section 7 | `61e4e82`, `be1d696`, `0b4e413`, `a596a5e`, `ba3e7b7`, `9ffad7f`, `ee058ca`, `b5def79`, `c2857b5`, and the commit of this record |

Requirement IDs: DIS-01 to DIS-19 and DIS-37 to DIS-42; AIS-05 to AIS-19; FND-03 to FND-17; HOM-03, HOM-06, HOM-13; REF-09; decisions R1 to R14, V1 to V10, A1 to A8; stories D1 to D3, S-F3 to S-F8, A2, A4, A5, H2, H6, USR-05.

## 2. Gate results that were measured

Only what the person who wrote this section ran. Nothing else is claimed.

| Check | Result |
|---|---|
| `ruff check .` | passed, at the end of the backend review work |
| `ruff format --check .` | passed (249 files already formatted) |
| `mypy` (strict, pydantic plugin) | passed (241 source files) |
| pytest, the files named in section 7 for each finding | passed, as each finding was fixed |
| pytest, `tests/backend/test_discover_*.py`, `test_loopback_guard.py`, `test_runs*.py`, `test_progress.py`, `test_verifiers_discover_*.py`, `test_eval_discover_synthetic.py` and the new `test_eval_discover_review.py` | 971 passed and 3 failed in 8 min 30 s; the 3 failures were tests that added a source after the map was built, which finding 10c now refuses; the test helper was changed to go through the ingest and `test_discover_refine_api.py` and `test_discover_refine_pipeline.py` were re-run: 50 passed. The full set was not re-run after that change |
| The whole suite, the golden tests with `GOLDEN_REQUIRED=1`, `scripts/check.ps1`, every frontend check (ESLint, tsc, Prettier, the style check, Vitest), the fidelity check at 1440 x 960 | **not run in this work.** The lead runs the whole suite (about 17 minutes); the frontend was not touched here. A milestone sign-off needs one run where the golden tests ran, not skipped |

## 3. The live synthetic evaluation, as measured

Source: `docs/checks/M5-synthetic-evaluation.md` (run 2026-11-21, live, synthetic input only, model named by the API as `claude-sonnet-5-5`, five fixtures of `tests/fixtures`). **It does not show that the prompts work on real or BASF-like documents.**

- **No prompt passed.** p02, p03 stages and lanes, p03 steps, p06 and p07 are NOT PASSED; p03 evidence units is NOT SHOWN TO PASS (nothing failed, but no purpose-made input existed for some cases). A check that could not be evaluated from the run is never counted as held.
- **Checks that did not hold** (each is a check in the prompt's own `tests/cases.json`, read by the script as printed beside it in section 12 of the report):
  - p02 case 1: a callout line "Condition recorded on LF-1" was not read as a callout (the model read it as a diagram box).
  - p03 stages and lanes case 1: the stages carry the four headings' words in order did not hold (the model's stage names were 'Request', 'Approve', 'Issue item', 'Return item').
  - p03 steps case 1: "order edges cite the numbered headings" did not hold because the run stored 0 flows.
  - p07 case 1: "the target source is not used as As-Is" did not hold: one stored Difference cites an S3 (Target) unit.
- **Planted faults:** p03 evidence units 6 of 6 caught; p03 steps 7 of 7; p07 5 of 5; p06 4 of 5. p02 and p03 stages and lanes have no `tests/planted_faults.json`, so no fault was run for them. **The p06 fault f01** (two level-3 placements for one unit) names `one_parent`, which did not flag it; `units_accounted` did. This is a **harness mismatch** (the file names a verifier that is not the one that checks it), not a verifier that failed to catch the fault, and it is listed for Nethaji. p03 evidence units f03 (`cut_keeps_negation`) is caught by the verifier but the product's stage module does not call it.
- **V5:** three image-read diagram labels (S4 page 2, `EU-S4-002-01` to `-03`, statement kind `step`) were rejected **only** because a quote part was under 10 normalised characters. Every other rejection of the run is one of these three. The change request on `quote_ok` (three options) is in `2026-11-21-m5a-r5-report-and-change-requests.md` section 3.
- One embedded-instruction flag was reported for the injection fixture; the unit count was 24 stored (3 rejected) over 9 pages read, 2.67 a page, a comparison only against 2.32 for the recorded 1A deck.
- The report has no account name in its paths (they read `C:\Users\<user>\...`); the script that writes it does the same (`scripts/eval/eval_report.py`, `anonymise_path`), with a test.

## 4. The R3 and R4 reports

- **R3** (handovers against the recorded 14, 15, 14): the rule was not adjusted. Computed 8, 7 and 10; every recorded handover that names an edge between two steps (5 per variant) matches, 0 missing; 3, 2 and 5 are extra computed edges. The remaining recorded entries are not edges (single-step records and control paths). **"14, 15, 14" is not a count of edges.** Report: `2026-11-21-m5a-r5-report-and-change-requests.md` section 6; the data file is gitignored.
- **R4** (no-text rule, threshold 20 characters): **not computed for the 1A deck.** The 1A file is plain text, not a PDF (SHA-256 `05ae95eeace38f1da84a6db3621f2f76d7665debebb28340bf8ce52cd7dfae60`); it has no PDF marker and the product correctly refuses it. No other real file is a 103-page deck. The V9 figures for the six other real PDFs are in a gitignored data file; in the 1C guide 11 of the 38 text-layer pages carry an image covering more than 0.99 of the page. Section 7 of that file.

## 5. Decisions taken [P] (each is a proposal, not agreed)

From the docstrings of the code; each is also tested. Grouped by module.

- **Ingest and pages:** the page text is its own record, not an addition to `pages.json`; page numbers are text keys in `page_text`; a file name is cut to fit a Windows path; a line is the text between two line breaks of PyMuPDF's plain text; a page that cannot be loaded now is Not Read, never skipped; each page is drawn once at 16 dpi to prove it can be (page text and image limits are named constants in `config.py`: 999 pages, 4000 points a side, 30 million pixels, 100 000 characters a page).
- **The V1 serialiser:** a block with no text is left out unless marked illegible; "[illegible]" is appended to every line such a block makes; an empty table falls back to its text; a connector with a blank end is "[unclear]"; whitespace is collapsed, words never changed.
- **Calls and ids:** the size of a page is its serialised characters; a gap ends a call; call ids are `X-<source>-<first>-<last>` and `T-<source>-<page>`; stage, lane and flow ids (`STG-01`, `LN-01`, `FL-<from>-<to>`) and open-item ids (`OI-NS-01`, `OI-DF-01`) are named by code and never reused; a reply with more than 99 units on a page is a failed ask.
- **Pipeline:** sources, inventory and baseline are read once when a run starts; the baseline is the highest version record Frame wrote, not the working map; `kept` is what was stored and verified; a gateway failure that ended after the gateway's own retries ends the call, not the run; an excluded term is looked for in text the model wrote.
- **Stored units:** an evidence unit is basis Stated; a rejected unit is stored with its reasons and never used; a step on an unchecked image-read unit is pending a check; a flow's verification follows its order unit; the confidence of a stored evidence unit is rule-derived, Low while an image-read unit is unchecked and High once a person checked it (section 7, finding 10).
- **Read model:** a step a verifier rejected shows as `rejected`, the same as a person's rejection, and is never counted; the page check is never stored on a step; "outside the map" means none of the step's units is placed; a slide id `s<N>` is physical page N.
- **Edits:** a lane or stage is given by id (an exact name also matches); a control-point answer is a person's and overrides; a step added to the reference names its variant; an added step has no evidence unit; ids of added steps are one more than the highest `ST-` number; a flow id that was used is never reused (`-M2`, `-M3`); a person-added flow that is taken away is kept as removed.
- **Approval:** the reference initiative's supplied map counts as its baseline; a step counts when it is not rejected; the footer says "Review"; which checks ran is read from the prompts of the finished runs; the next label is one more than the highest minor number; `frozen` and `not_built` in a version record follow what really completed.
- **Refine:** the pills depend on the prompt version (A5); each proposal is checked alone against the map as it is now; an `add_flow` with no unit is refused like an `add_step`; a pending proposal is described from the map as it is now; Discard is allowed while frozen; Undo needs the touched units to be as the Apply left them; a message that fails the wording check is not shown (section 7, finding 8).
- **Verifiers:** each verifier file lists its own readings (for example a lower rank number takes precedence; `two_distinct_units` does not check different sources; `control_unit_cites_control_word` is review level; a lane name has no minimum length).
- **Locks:** one re-entrant lock per initiative shared by every writer; the registry only grows.

## 6. Spec gaps (for Nethaji to record; nothing in `docs/specs/` was edited)

1. **An eighth provenance wording** is needed in spec 05 5.2: "Proposed by the model, applied by you". Until then an applied `add_step` reads "Automated, accepted by you". The code also uses two wordings the spec is silent on (a Not Supplied item "Proposed by the model" and "Proposed by the model, changed by you").
2. **Not Supplied wording:** spec 05 has no wording for a Not Supplied item the model proposed or one a person changed.
3. **DIS-37 wording:** the footer says "Select a step marked "To check""; the cards carry "Review". The product says "Review". The version wording follows R6.
4. **DIS-38 wording:** the panel opens "from a tab on the right edge"; the product keeps the top-bar Help and a panel that opens on selection (FND-04).
5. **The milestone seams:** spec 09 gives DIS-38 to 44 to no milestone. M5 owns 37 to 42, M6 owns 43 and 44.
6. **The slide lists differ:** specs 02 (4.9) and 09 (M5 row) say 24, 26, 29, 78, 79, 97 to 99; spec 10 (section 4) says 24, 26 to 29, 78, 79, 97 to 102. Recorded, not decided.
7. Spec 05 D2 names `p06.map_steps_to_capabilities`; the registry and spec 02 name `p06.map_units_to_capabilities`.
8. Principle 6 is amended by the stored basis "Added by you" (manual units only).

## 7. The backend review: findings and what became of each

Each fix has a test whose name starts with a story or requirement ID; each was shown to fail without the fix where a fault could be planted. The test files are `tests/backend/test_discover_review_*.py` and `test_eval_discover_review.py`.

| # | Finding | What was done | Tests (file) |
|---|---|---|---|
| 1 | Approval could freeze a map with no capability links or open items | The gate needs every stage (`assembled`, `linked`, `items`) for a live initiative, and a recorded link map version; it refuses with "The analysis did not finish: <what is missing>. Run Retry first. Nothing was changed."; the reference's loaded data stands in. The version record's `frozen` follows what completed and anything not built is added to `not_built` with "not built in this version"; a live approval records the map version | `test_DIS37_an_analysis_that_did_not_finish_every_stage_cannot_be_approved` (3 cases), `test_DIS37_a_live_approval_without_a_recorded_link_version_is_refused`, `test_R6_the_record_is_built_from_the_stages_that_really_completed` (`..._approval.py`); the failed-p07-run test in `test_discover_approve.py` was reworded |
| 2 | An extraction call was not atomic: a failure between writes made Retry add a second set of units | The units are written first; a page with units is never planned again; `settle_written_calls` finishes the page marks and the call record before the next plan; each unit stores its call's page set | `test_S_F7_a_failure_after_the_units_write_leaves_no_duplicates_after_retry`, `..._when_the_call_is_recorded_...`, `..._a_page_that_has_units_is_never_planned_again_...`, `..._settling_marks_a_page_...` (`..._extraction.py`) |
| 3 | Services shared no lock or store | One lock per initiative (`discover/locks.py`) taken by the Discover service, the analysis start, the Refine service and store, the ingest, the stores and the run's own writes (`Environment.writing`, which also refuses to write into a frozen baseline); acknowledge refused while a run is active; start and retry check the freeze inside the lock; Refine apply and undo check it inside the same lock; every state-changing service call reads the map inside the lock, so a commit cannot overwrite a concurrent Refine update | `test_S_F6_two_stores_...`, `test_FND11_the_run_cannot_write_into_a_frozen_baseline`, `test_S_F6_unread_pages_cannot_be_acknowledged_while_an_analysis_is_running`, start versus approve (two directions), Refine apply versus approve (two directions), undo versus approve (`..._locks.py`); the six forced-interleaving tests fail when each call gets its own lock |
| 4 | Reference data is rewritten in place, plan section 5 says overlay | **Behaviour not changed.** Tests prove the recorded original is kept in the unit's history for a step edit, a page check and an item edit, and that no other stored file changes. **Variance, a decision for Nethaji: reference edits are in place with the original kept in history, not an overlay (flows use an overlay).** The review rule keeps originals in history and spec 10 R4 says "the loaded data is unchanged in history" | `test_REF09_a_reference_step_edit_...`, `..._page_check_...`, `..._item_edit_...` (`..._reference.py`) |
| 5 | `MAX_PAGES_PER_SOURCE = 1000` breaks unit ids | The limit is 999 (config, message, tests) | `test_D1_the_page_limit_is_999_...`, `test_D2_a_unit_on_page_999_has_an_id_that_names_its_page` (`..._bounds.py`) |
| 6 | Unbounded input | A page over 4000 points a side is listed unreadable and not drawn; a rendered page has at most 30 million pixels (a lower dpi when needed); `P03_MAX_PAGE_CHARS` = 100 000: a page over it is never cut, its call is not made, and the page is Not Read with its own reason (it does not fail the run, because a Retry cannot help); an upload is held in one buffer and not copied again | the page-size, pixel, character and upload tests (`..._bounds.py`) |
| 7 | A step citing no unit that exists was dropped; counts did not follow | It is stored as a rejected step (source, location "Not stated in source", reasons in its flags, no invented citation); a flow whose end is not stored is dropped and listed on the run; the kept count leaves out flows that touch a rejected step | `test_D2_a_step_that_cites_no_unit_that_exists_is_stored_rejected_...`, `test_D3_...` (2 tests) (`..._steps.py`) |
| 8 | A Refine reply that failed the wording check reached the chat unmarked | The chat shows "I could not offer that: the reply failed a wording check."; the finding stays on the run; a failed question is not offered as a clarification. The Frame Refine still shows such a message (M4 decision 40) | `test_AIS19_an_excluded_term_in_the_models_message_is_not_shown_...`, `..._question_...`, `..._a_message_that_passes_...` (`test_discover_refine_pipeline.py`) |
| 9 | `status_forced_to_vision_spot_check_pending_by_code` ran on constants | It runs on the stored page state, so it can fail; a page that fails is listed Not Read and the rejection stays on the run | `test_AIS16_the_check_runs_on_the_stored_state_...`, `..._a_fault_in_how_the_record_is_built_...` (planted), `..._a_page_the_model_could_not_read_...` (`..._read.py`) |
| 10 | Stored claims that stopped being true | (a) a changed Not Supplied item is stored with provenance "Edited" and the wording "Proposed by the model, changed by you"; (b) a rule-derived evidence-unit confidence is worked out again when a page check verifies the unit (High) or is withdrawn (Low), a recorded confidence is left alone; (c) `add_source` and `set_role` are refused after the map is built: "Documents and roles cannot be changed after the analysis has built the map. Nothing was changed." (409) | `test_S_F5_a_live_item_a_person_changed_is_stored_as_edited_...`, `test_S_F4_a_page_check_works_the_units_confidence_out_again_...`, `test_D2_a_source_cannot_be_added_after_...`, `..._a_role_cannot_be_changed_after_...`, the HTTP 409 test (`..._claims.py`) |
| 11 | Removing a person-added flow deleted it and its id was reused | It is kept as a removed flow with its history; a later connection gets a new id (`-M2`, `-M3`); handovers and counts leave it out | `test_DIS14_a_removed_person_added_flow_is_kept_and_its_id_is_never_reused`, `test_DIS37_the_counts_...` (`..._flows.py`); the old delete test was rewritten |
| 12 | A private attribute read; every 404 said "initiative" | `RunService.library` is a read-only property and is used; a 404 names what was missing (initiative, source, page, step, item, unit, uploaded file, run); an unknown source is a 404 before the map-built refusal | `test_D1_each_404_names_the_thing_that_was_missing`, `test_AIS18_the_run_service_gives_a_read_only_library` (`..._records.py`) |
| 13 | Records and docs | This file; the evaluation report and its script no longer carry the account name; section 7 of the R5 report names "the 1A file (plain text, not a PDF)" and no file name or size | `test_V4_...` (`test_eval_discover_review.py`) |

Not fixed here, and why: nothing in the 13 findings was left undone. The frontend was not touched by this work; where a fix changes what the API says (finding 8's text, finding 10's refusal, finding 12's 404 texts, an approval refusal for an unfinished analysis) the screens show the API's words, but no screen was re-checked.

## 8. Open items for Nethaji

1. **D1** (data-handling clearance) is not recorded, so no real material may be used live.
2. **The real 1A PDF** is needed; the file supplied is plain text, so R4 cannot be computed and the page inventory of 1A cannot be built.
3. **Control points, exact-text linking:** the 18 recorded control paths list text lines with a slide number, not step ids; the adapter links only on exact text (3 lines match). Accept that, or supply the link.
4. **Handovers, single-step records:** the recorded 14, 15, 14 are mostly not edges between two steps; how the single-step records should be treated when the numbers are compared.
5. **The `add_step` context widening:** the units a Refine request shows the model, and so the only units a proposal may cite, are the units the steps in scope cite, less the rejected ones; a unit no step uses cannot be named, which narrows what an `add_step` can ever cite. Whether a v2 context should also list units no step uses is for Nethaji to decide (`backend/discover/refine_context.py`).
6. **The PyMuPDF decision** is recorded as "stated by Nethaji" (the licence risk was closed on 21 Nov on his statement; the reference was not seen).
7. **The M4 decisions A8 list** (plan section 8): 48 decisions taken in M4 that rest on nothing Nethaji stated or recorded; each is [P] and none is to be treated as agreed. Decisions 49 and 54 need his confirmation (49 overrides non-negotiable 4 for the screens).
8. **The merge:** `master` is 0 commits ahead of and 94 behind `m4a-frame` and holds none of M0 to M4; a demo from it needs those commits merged first, only on his "merge approved" per green slice, and nothing merges after Monday 23 Nov evening IST.
9. **The variance of finding 4:** reference edits are in place with the original kept in history, not an overlay (flows use an overlay). Accept it, or ask for the overlay.
10. **The p06 f01 harness mismatch** (section 3) and whether the readings of the expected checks in the evaluation are right.
11. **Change requests still to write or decide:** `quote_ok` on short fields (three options), the v2 text for p12 `add_step` and `add_flow`, the Issue and Precedence fields, "Re-link steps", the Home count on the M2 card.
12. **The M4 `Added by you` change request** (`2026-11-21-a7-basis-added-by-you-for-m4-nodes.md`): the M5 part is applied; the M4 part (a person-added map node reads "Added by you") is **proposed, not applied**. Nothing of M4's behaviour changed.

## 9. Sources used, what is missing, assumptions

- **Sources used:** CLAUDE.md and `.claude/rules/`; the M5 plan and decision log; the Discover backend (`backend/discover/*`, the Discover routes, `backend/ai/verifiers/discover_*.py`) and its tests; the synthetic evaluation report and its script; the R5 report; `git log`.
- **What is missing:** the whole-suite and golden-test run; every frontend check; a re-check of the screens after the API wording changes; the real 1A PDF; the BASF material (used by rule not at all).
- **Assumptions [P]:** a person-checked image-read unit takes the confidence a text unit has (no other value has a rule behind it); a page too long for one request does not fail the run; a reconstructed call record rebuilds from the page set stored on each unit (a unit stored before that field existed rebuilds from the pages that hold its units); the registry of locks only grows.

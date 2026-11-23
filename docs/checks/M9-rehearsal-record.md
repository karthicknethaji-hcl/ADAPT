# M9 rehearsal record

**Date:** 23 Nov 2026 (the demo is Monday 30 Nov 2026) | **Where:** this laptop only. **The venue network was not tried.** | **Data:** always a copy or a separate folder, through `DATA_DIR_OVERRIDE` (see "A finding" below), never the real `data/` for anything that writes. **No screen reader, no live run on non-synthetic input other than the reference data.** Counts and ids only; no document text is in this file.

## A finding before the rehearsals: DATA_DIR in the environment did not move the app

The first attempt to run the app on a copy set `DATA_DIR` in the process environment and the app answered with the real data folder. `.env` is read before the process environment (`settings_customise_sources` puts the file first, on purpose, so a stale variable on the machine cannot beat the file), so a `DATA_DIR` in `.env` wins. Only read-only requests had been made against it (Home and screen reads), so nothing was written; the reference initiative's files were last changed on 22 Nov, before this work. **Fix (the smallest switch, logged as decision M9-D5):** `DATA_DIR_OVERRIDE`, set in the process environment, beats `.env`, moves the call log with the data, and is named by the preflight when it is in force. 6 tests (`test_data_dir_override.py`). Every rehearsal below used it, or an in-process app on a separate folder.

## Path B, Reference run (the fallback), twice

| Run | What | Result |
|---|---|---|
| B1 | Empty data folder, start the backend: the reference loads from the file in `engagements/` | `loaded` after 7 s; 1 initiative. `scripts/eval/trace_ledger.py` on the folder: **no difference from the spec 10 counts** (118 map nodes, 336 units of which 288 text, 48 vision and 311 as-is, 90 steps, 24 roles, 111 RACI rows, 234 cells, 23 rules, 27 differences, 24 Q, 21 OQ, 10 RQ, 56 rows with no Accountable role of which 49 and 7 with no role, 3 with joint A) |
| B1 | The browser walk (1440 x 960): Home, Overview, Frame, Discover (Swimlane, Control Points, Handovers, Matrix, Roles, Rules and Conflicts, Map vs Evidence, Gaps and Questions), Design, Deliverables, Decide, Deliver | every screen opened; the **Reference run** badge appears once on each and **Live never**; no "0%" and no bare dash anywhere; blanks read "Not recorded". Numbers on screen equal the ledger: Home "1 initiative, 7 deliverables, 49 open items"; Overview "Level 1: 1, Level 2: 7, Level 3: 24, Level 4: 86", "8 sources", "90 steps"; Frame "7 groups, 24 capabilities, 86 sub-capabilities"; matrix 111 rows, "52 of 111 rows have one Accountable role, 3 have two, 49 have none, and 7 name no role"; 24 roles; "23 of 23 rules"; Deliverables "14 of 14 deliverables, 7 ready", which is Home's 7 |
| B2 | Download All through the page (the bytes are read, no file saved), on the second clean folder | 200, `application/zip`, named `SWIFT-PTW_All-deliverables.zip`, 147,211 bytes |
| B2 | REF-09 / R4: stop the backend, delete **only** `initiatives/ini-00000001` in the copy, start again | `loaded` after 8 s; ledger: no difference from spec 10 |
| B2 | A second clean folder | `loaded` after 6 s; ledger: no difference; Home, Overview, matrix and Download All read again as in B1; 1 tab stop in the matrix |

Tests behind it: `test_reference_reload.py` (a changed file stops the load with nothing left behind; the reload; a second start does nothing), `test_trace_ledger.py` (golden counts on the real file; skipped never: `GOLDEN_REQUIRED=1`).

**Observation for Nethaji (not changed): Home says "Open Items 49" while the Gaps and Questions tab of the same initiative says "Open Items (65)".** Home counts the stored items (27 differences and 22 not-supplied, which the ledger equals) and says "computed: Not recorded" beside it; the tab also lists 16 items the code computes (Role Gap, Not Evidenced and the like) for the reference. Both are true and both are labelled, but a viewer who adds them up will find 16 more on one screen than on the other. Whether Home should count the computed ones for the reference is a design question.

## Path A, offline (the failure drill), twice

`scripts/eval/rehearse_path_a.py --offline` (in process, on separate folders), twice: **no step was not as expected, 0 model calls.** The first model step, the capability map, is refused in plain words: "Live AI is switched off. Set LIVE_AI_ENABLED=true in the environment file to allow model calls. No run was started." (what failed; what was kept: no run). The steps that follow say what they need ("Confirm the capability map baseline in Frame before starting. Nothing was started.", "The analysis has not built the process map yet ...", "There is no requirement yet ..."). Steps that need no model (create an initiative, add two synthetic documents, choose a target and add a target document) worked.

The same refusal in the browser (offline server on a fresh folder): the New Initiative form stays with its text and shows "The map was not started. The backend refused the request (HTTP 409). Live AI is switched off. ... No run was started." Generate is still there, so Retry is pressing it again. A refusal is not a failed run, so it has no "Open reference data" button; the reference initiative is one click away on Home (Reference run is a choice, never automatic: AIS-14, tested in `A4, AIS-14`). **Wording note (open):** the product's button on a failed run reads "Open reference data", not "Use Reference run" (the RunCard says the wording "Use Reference run" is kept for a replay a person chooses). The M9 brief asks for an explicit "Use Reference run" action; what is built is an explicit "Open reference data". Listed as drift.

A request that changes data from the wrong origin (the production preview on port 4173) was refused with "Nothing was saved. The backend refused the request (HTTP 403) ... This app has no authentication, so it only answers requests from this computer ... Do not retry from this address." (USR-05; the origin the backend accepts is `localhost:5173`).

## Path A, the one capped live pass

Spec 00 section 9 order, on the committed synthetic equipment-loan set (`tests/fixtures`). Live AI on the reference data is allowed and cleared; this pass did not need it. `.env` already had `LIVE_AI_ENABLED` on, so nothing was switched and nothing needs restoring; the key was never printed.

| Step | Result | Time | Verifier counts (proposed / verified / rejected), calls |
|---|---|---|---|
| Preflight, one authenticated call from Python | PASS (switches, loopback, data folder, reference file hash, reference load, the call) | n/a | 1 call |
| Smoke test, four calls | steps 2, 3, 4 pass: chat, structured output (fits the full schema), vision (4 of 4 labels read); step 5 (planted instruction) is an observation, not read here | n/a | 4 calls |
| Create the initiative; **Frame: generate the capability map** | completed | 52 s | 85 / 85 / 0, 1 call |
| Frame: confirm the baseline | 200 | 0.1 s | none |
| Discover: add two synthetic documents | added | 0.2 s | none |
| **Discover: the as-is analysis** | completed | 137 s | 63 / 63 / 0, 6 calls |
| **Discover: roles, rules and RACI extraction** | completed | 68 s | 29 / 29 / 0, 3 calls |
| Design: choose a target, add a synthetic target document, send two rules to requirements | worked | 0.3 s | none |
| **Design: the fit-gap** | completed | 20 s | 5 / 5 / 0, 3 calls |
| Frame: Refine with AI (after opening the next version, because v0.1 is frozen) | completed | 8 s | 0 proposals, 1 call: the model asked one question instead ("What should the new returns capability cover, and should it be a level 3 under 1.6 or a level 4 under one of 1.6.1, 1.6.2 or 1.6.3?"); nothing to discard |

The pass wrote 14 calls to the rehearsal call log; with the preflight call and the four smoke calls that is **19 calls in all, no failure, no retry needed, the limit of "3 failures in a row" never came near.** The first run of the script ended with the Refine step refused because the baseline was frozen ("Version 0.1 is frozen. Create the next version to change the map. Nothing was changed."): that is the product behaving, and the script was changed to open the next version first; the Refine tail was then run once on the same initiative with `--resume` (1 further call, counted above).

**What this does and does not show.** It shows the live path works end to end on a small synthetic set, on this computer, today, and the verifiers accepted everything the model proposed. It does not show how the prompts do on the BASF documents (that is the M5 and M6 evaluation records), how long a full BASF analysis takes, or anything about the venue network. A model asking a question to Refine (above) is by design (AIS-18); the demo wording for Refine should be a specific request or one of the suggested pills.

## DLV-09 determinism

`test_download_determinism.py` (4 tests): Download All twice on unchanged data gives **the same archive byte for byte** (for the deliverables the test initiative has: no Capability Map, whose About sheet and PDF cover carry the day they were made, was in it), with 2.1 s between the two (past the two-second resolution of a zip timestamp); each member has the same content and timestamp; each single download is the same twice in every format offered; a change to the stored data changes the download. This is stronger than the brief asks (it allowed the cover date, the file-name date and the archive timestamps to differ): nothing in a download except the capability map's date comes from the clock. **Tension logged (spec drift):** spec 07 section 5.4 puts a date on the cover and in the file name; DLV-09 asks for the same content twice. The build resolved it by the recorded date of the version on the cover (or "Not recorded") and no date in the name (M8 D-08); the capability map's About sheet still carries the day it was made (M8 D-21), which is the one file that differs between days.

## Not rehearsed

The venue network; a second computer; the live path on BASF documents (not in this pass by choice: the M5 and M6 records hold that evidence); a screen reader; Path A through the browser's own forms for the steps after Frame (they were driven by the same routes in process, so the screens were not watched during the live steps).

## After the rulings of 23 Nov

**Path B once more, on the production preview with the final code.** A clean data folder (the reference only, loaded from the file), the built page on port 5173 (the origin the backend allows), 1440 x 960. Every screen opened (Home; Overview, Frame, Design, Deliverables, Decide, Deliver; Discover: Swimlane, Control Points, Handovers, Matrix, Roles, Rules and Conflicts, Map vs Evidence, Gaps and Questions): the **Reference run** badge appears once on each, **Live** on none, no "0%", no bare dash. **One open-item count:** Home "Open Items 65", Overview "65 open items", the Gaps and Questions tab "Open Items (65)" (before: 49, 49 and 65). Overview "Level 1: 1, Level 2: 7, Level 3: 24, Level 4: 86", "8 sources", "90 steps"; matrix "52 of 111 rows have one Accountable role, 3 have two, 49 have none, and 7 name no role"; "23 of 23 rules"; 1 tab stop of 2,799 buttons; Download All 147,211 bytes (the same as before the changes).

**The Live badge, seen.** On the synthetic copy that holds the live pass: the Home card shows **Live** beside no other badge, and the reference card shows **Reference run** alone; the Live badge appears once on each of the seven screens (Overview, Frame, Discover, Design, Deliverables, Decide, Deliver). The Home tiles add the one count (65 + 18 = 83).

**REF-09 and R4, one extra capped live run on a reference copy (3 calls).** Refine with AI on the capability map of the reference copy:

| Call | Request | Result |
|---|---|---|
| 1 | "Add one new level 4 capability ... under C1.2", scope C1.2 | completed, **no proposal, one question asked** |
| 2 | the same, worded differently | completed, no proposal, one question asked |
| 3 | "Add one new level 4 capability named ... under the **level 3** capability C1.1.1, because ...", scope C1.1.1 | completed: 1 proposal (add), 1 verified, 0 rejected; **applied**: 119 nodes; the new node is level 4, origin generated, provenance Edited, verified |

Calls 1 and 2 were my mistake, not the prompt's: C1.2 is a level 2 group, and a level 4 item cannot sit under it, so the question was the right answer (the map levels are 1, 7, 24 and 86 nodes: level 3 ids look like C1.1.1, level 4 like C1.1.1.1). No prompt was changed. The working phrasing is in the README runbook. After the apply: the reference's load record and its stored `capability_nodes` record are **byte-identical** to before (the edit and the Refine chat are stored beside the loaded data, in files the load did not write, not in it); both badges are on (Reference run and Live). Then only that initiative's folder in the copy was deleted and the app started again: loaded, 0 problems, **118 nodes, no live flag, no chat messages**, and the ledger equals spec 10. The call log (outside the initiative's folder) kept its 3 lines. **22 live calls in all in M9** (preflight 1, smoke 4, the pass 14, this check 3).

**Confidentiality scan of the branch** (`scripts/eval/leak_scan.py`; counts and paths only): see the build record, section 7.

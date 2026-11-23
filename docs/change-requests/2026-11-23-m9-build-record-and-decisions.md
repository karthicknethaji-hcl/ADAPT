# M9 Hardening: build record and decision log

**Date:** 23 Nov 2026 | **Branch:** `m9-hardening` (from `master` at `e7c8ab0`) | **Run:** one delegated run, Nethaji's brief of 23 Nov | **Demo:** Monday 30 Nov 2026 | **Status:** built; the gate and review results are in section 7.

Labels: [F] fact from a named file or a run, [P] proposal or my decision, [U] unknown.

## 1. Sources used, what is missing

**Used:** CLAUDE.md and `.claude/rules/`; spec 09 (all) and the execution order; specs 00 (sections 6 to 11), 01 (FND, 5.4), 03, 08, 10 (the requirement lines) and the lines of 02, 05, 06, 07 named below; the prototype README, index and the matrix and swimlane CSS and screenshots; the M5a, M6a, M6bc, M6-fixes and M8 records and the M8 decision log; the stored initiatives (counts and field names only); the code named in the commits.
**Not read in full:** specs 02, 04, 06, 07 beyond the requirement lines and the sections cited; the M7 records beyond a search. The M9 work did not depend on them.
**Missing:** a screen reader; the venue network; a keyboard-only walk of every screen by a person; a live run on BASF documents (not part of M9); Designer review.

## 2. Preflight facts (Phase 0)

- **[F] Spec 09 section 4.1, M9 row:** "Scale test, accessibility checks, rehearsal of both demo paths, README stating what is live, replayed and not built"; spec scope "all"; acceptance "Every number on screen traces to the data or a record; Reference run and Live badges correct on every screen". The execution order says "Scale test, accessibility, rehearsal of live and fallback paths".
- **[F] Baseline gate** on `master` before any change: all twelve steps passed, golden **41 ran, 0 skipped** (`GOLDEN_REQUIRED=1`).
- **[F] The backend running at the start had not been restarted since the M6 fixes** (the M6-fixes record said so); it was restarted. Its replacement and every later restart are described in D-18.
- **[F] Where the badges and the Home notice are specified:** FND-07 and S-F3 (spec 01); HOM-06 and HOM-12 (spec 03); REF-05 and REF-10 (spec 10); AIS-14 (spec 02). REF-10 is [P] and says "Home card and screens"; the notice text is `REFERENCE_HANDLING_NOTE` ("BASF-confidential working data; not hosted.") in `screens/Home/EntryNotice.tsx`. It is drawn on Home and on the Overview, Deliverables, Decide and Deliver screens, and was removed on Frame and Discover on Nethaji's request. The brief says: keep the Home notice, restore nothing. Nothing was restored or removed (drift 2).
- **[F] A data-dir override did not exist in effect:** `DATA_DIR` in the environment is overridden by `.env` (D-5).
- **[F] The "568 stored rules":** the live initiative `ini-97062c2a` ("Permit-to-work discovery", `reference: false`, `synthetic: false`) holds 568 rules from a live extraction run of 22 Nov; the reference initiative (`ini-00000001`) holds the 23 role rules of spec 10. So the 568 is Live content on a **non-reference** initiative; it is not mixed content (mixed content is a live run layered on the reference initiative, REF-09, which the data does not yet hold). Both are real-data initiatives in the user's `data/`, not synthetic.
- **[F] `LIVE_AI_ENABLED` was already on in `.env`** (the brief, and an earlier note in memory, assumed it was off). Nothing was switched and nothing needs restoring.

## 3. Phases and what each produced

| Phase | Produced |
|---|---|
| 1 Demo honesty | `scripts/eval/trace_ledger.py` (stored counts against spec 10; `test_trace_ledger.py`, golden); `scripts/eval/coverage_report.py` and `docs/checks/M9-requirements-coverage.md` (**191 requirements and 49 stories**; 190 and 48 named by a test; DIS-36 and D7 moved to Design: drift 14); `test_badges_by_origin.py`; the language guard over every screen (`languageGuard.test.ts`) and over downloads and the README (`test_language_guard.py`); `test_reference_reload.py` (REF-02 leaves nothing behind; the reload); `backend/app/preflight.py` and `scripts/preflight.ps1`; the root `README.md` with the Monday runbook |
| 2 Accessibility | the RACI matrix as an ARIA data grid with one tab stop (tests first: 16, 15 failed); the scroll-only screen body as a tab stop with an inside focus ring; the avatar's name; `routeCoverage.test.ts`; `scripts/eval/state_matrix.py` and `M9-state-matrix.md`; real-browser axe with contrast (no new dependency); `M9-accessibility-check.md` |
| 3 Scale | `scripts/dev/seed_scale_initiative.py`; `test_scale.py` (marker `scale`); a measured budget failure fixed (reads of 2.0 to 2.4 s down to 0.1 to 0.3 s); `M9-scale-check.md` |
| 4 Determinism and rehearsal | `test_download_determinism.py`; `scripts/eval/rehearse_path_a.py`; Path B twice, Path A offline twice, one live pass; `M9-rehearsal-record.md` |
| 5 Close | `2026-11-23-m9-spec-drift.md` (16 rows); `M9-prototype-comparison.md`; this record |

## 4. Measured numbers against the budgets [P]

All from `M9-scale-check.md`. Budgets are engineering budgets, not requirements.

| Budget | Measured | Met |
|---|---|---|
| Read routes under 1 s | before: overview 2.0 s, deliverables 2.4 s (reference), 1.9 and 2.0 s (live); after: 0.02 to 0.32 s on every route, both initiatives | after the fix, yes |
| Matrix first render under 1 s | 462 ms production, 760 ms development (both include the read) | yes |
| Select, filter, Review Next under 200 ms | production: 57 to 106, 41 to 51, 60 to 86 ms; **development: select 184 to 277 ms** | production yes; development at the edge, 2 of 4 over |
| Download All under 30 s | 1.5 s on both real initiatives; under 30 s at three times the size | yes |
| One tab stop through the matrix | 1 of 2,799 buttons, checked with real Tab and arrow keys | yes |
| Swimlane at 90 steps | measured: canvas 1,386 x 5,162 px, 544 flow paths, no card text under 12 px; known limitation (backward flows can cross labels, M5a); algorithm not changed | reported |

## 5. Decision log (autonomous decisions; each reversible)

| # | Decision | Rationale | Rejected | Reversal cost |
|---|---|---|---|---|
| D-1 | The demo date is 30 Nov; specs 00 and 09 still say 23 Nov: drift 1, not edited | The brief | Editing the specs | none |
| D-2 | Matrix grid details beyond the brief: the permit column holds text and is not a stop; Up from the first row reaches the role header, but not from the Step column (the Step header has no control); Ctrl+Home goes to the first Step cell, Ctrl+End to the last cell; Page keys move 10 rows; the scroll box is no longer a tab stop; table role becomes `grid`, so one existing test (`FindingsTabs.test.tsx`) now asks for `grid` | APG data grid; the smallest change that gives one tab stop | making the permit cell a stop; keeping `table` and adding a skip control (a new visible element) | revert one file and one test line |
| D-3 | The badge audit tests what the build does and logs the gap to FND-07 as drift 4: no screen-level Live chip exists (M4 decision 49, RD-5); adding one is a visible change | The brief: test what exists, log the ambiguity, do not redesign | adding a Live chip | none |
| D-4 | The language guard allows "Not validated." and the phase name "Design and Validate" and bans `validated` otherwise, `validated by`, `AI generated`, `generated by the product`, man-hours, `effort of`, percentage savings and hours or days of work. Frontend: the source of every screen, the shell and the library, comments included. Backend: the string literals (not docstrings) of the download builders; and the README | Brief: the M8 ban list, extended | scanning backend docstrings (they describe the code) | edit two lists |
| D-5 | `DATA_DIR_OVERRIDE` (process environment, beats `.env`, moves the call log, warns in the log, named by the preflight) | `DATA_DIR` in the environment was silently ignored and a rehearsal had opened the real folder (read-only requests only). The brief: add the smallest switch and log it | changing the order of the sources (it was deliberate: a stale machine variable must not beat the file); a flag on the launcher | remove one function and one constant |
| D-6 | A stamped read cache in the repository (a frozen unit list or an initiative record, valid while modified time, size and file index are equal and the file is older than 2 s; dropped on write) and a 5-second memo of the path check; each path is resolved once | The Overview made about 450 reads and 600 `Path.resolve` calls at about 1 ms each. Measured with a profiler. 9 tests | caching raw JSON (callers may mutate it); caching with no age guard (two writes in one timer tick can leave the stamp equal); a cache keyed on a folder stamp (a run record updated in place changes no folder time) | delete `_ReadCache`, `_stamp` and the memo (about 60 lines); the tests go with them |
| D-7 | The matrix looks cells and role names up in maps built once per read (`RolesTab.tsx`) | Each of ~2,700 cells searched all rows and roles | splitting matrix rows into memoised parts (a larger change; the production figure already meets the budget) | revert one block |
| D-8 | A screen body that scrolls and holds nothing focusable is a tab stop, with a ring drawn inside; one that holds a control is not | Axe found a scrolling region a keyboard could not reach (Deliver). The first version's ring was outside and was cut off by the frame (seen in the browser); inside is the fix | `tabindex=0` on every body (an extra stop everywhere); `role=region` (a new landmark) | revert `ScreenFrame` and its CSS |
| D-9 | The account button's name loses the brackets round the initials; the experimental axe rule `label-content-name-mismatch` on two other controls is left | The bracketed initials read as a different word; the others' names contain the visible words and dropping "Open" would lose the action | rewording every name to the visible text | one line |
| D-10 | Four empty cells of the state matrix: two filled by new Deliverables tests (badges, an approved row), the rest explained as not applicable in the script | Report only, plus tests for demo-critical gaps | tests for every cell | none |
| D-11 | The coverage report counts `DLV-05 to DLV-09` style ranges as naming every ID in them | Tests and comments use ranges | exact IDs only (it then reported 5 untested) | one regex |
| D-12 | Live budget: the preflight's one call and the smoke test's four calls are counted with, not inside, the "one pass"; one end-to-end pass, plus one 1-call continuation for the Refine step | The brief caps the smoke and one pass; the first pass ended with Refine refused (v0.1 frozen), so the script was fixed and only that tail was run again, on the same initiative. 19 calls in all, no failure | a second full pass | none |
| D-13 | The rehearsal script runs the app in process on a separate folder, not through the browser | Deterministic, countable, refuses `data/` by construction; the screens after Frame were therefore not watched during the live steps | driving the forms by hand through the file-upload control | none |
| D-14 | The matrix's development-mode select (184 to 277 ms) is reported, not fixed | The production build meets the budget; the README says how to show the production build on the allowed address (checked: a changing request passes the origin guard on port 5173, a refused one gives 409 and not 403) | splitting rows | none |
| D-15 | The README recommends the production preview for a big matrix, and says `DATA_DIR_OVERRIDE` is the way to run on a copy | Measured | leaving the runbook on the dev server | edit the README |
| D-16 | The scale generator writes the units and records the read routes need, not a finished Discover analysis | Enough for the backend budgets and counts; the browser measures use the real initiatives | faking an analysis state | none |
| D-17 | Home "Open Items 49" against the Gaps tab's 65 (reference), the fit-gap chips that do not wrap at 200%, the Fit-Gap heading level, the 603 x 203 matrix window, swimlane C1: logged, not changed | Design questions, not defects | changing them | none |
| D-19 | The Live badge is at initiative level, in the existing slots; a reference initiative with live runs carries both; the earlier removal of the Live chip on request is reversed by the ruling | Ruling of 23 Nov; FND-07, S-F3 | per-unit attribution (not on screen) | revert the `live` prop and the flag |
| D-20 | One open-item count (`FindingsService.open_item_total`); the Home recorded and computed split is gone from screens (the API field stays, always null); Overview and Decide read the Home index entry | Ruling; spec 05 D4 | keeping the two counts | restore the split in `homeModel` and the entry build |
| D-21 | The read cache hands out hand-made copies (pydantic's deep copy cost 1.7 s of one Overview), evicts the oldest at 1,024 entries | Review finding; budget | shared units; clearing at 256 | revert `_fresh` and `_ReadCache` |
| D-22 | A 1 s path memo, after the 5 s one was removed as ruled and the live Overview took 2.0 s | The ruling's own fallback | none | delete the memo |
| D-23 | `app/preflight.py` is allowed in two structure tests (sockets to this computer only; third entry point naming `.env`); the loopback status is read over a raw socket, so no proxy setting can redirect it | The tests' rule is for sending data; the preflight sends none | an HTTP client (banned) | edit two lists |
| D-24 | The matrix keeps a focused cell clear of the fixed header by measuring it (a fixed scroll padding left it under a 149 px header; seen in the browser); the CSS padding stays as a fallback | Found by checking the review's finding in a real browser | CSS only | revert one function |
| D-18 | The processes: I stopped and restarted the user's backend (stale, then on copies through the override, then the normal launcher on the real data at the end), and briefly swapped the Vite dev server on port 5173 for the production preview (to check writes) and restored it with `npm run dev` | Needed to rehearse and to check the runbook's claim | leaving them down | none; both are running as at the start |

## 6. Open items, known limitations, not tested

**Open items for Nethaji:**
1. The drift list `2026-11-23-m9-spec-drift.md` (16 rows).
2. Whether the demo runs on `npm run dev` (a cell select about a quarter of a second on the full matrix) or on the production preview.
3. Designer: the three questions in `M9-prototype-comparison.md`; the M5a swimlane C1 ruling; the REF-10 banner (Home and M8 screens have it, Frame and Discover do not).
4. A keyboard-only walk of the other screens by a person.
5. Earlier records' unfixed items that no budget forced (`RL-` and `WQ-` id reuse, "Cite target unit" at scale, the chat file's growth, Refine split or merge dropping an open-item link).

**Known limitations:** the swimlane at 90 steps (backward flows can cross labels); the matrix window at 1280 x 720 with the Details panel open; the experimental axe rule on two controls; the synthetic scale initiative cannot be opened on the Discover screens.

**Not tested:** a screen reader; the venue network; a second computer; a live run on non-reference BASF data; reduced motion (read from CSS only); a Live badge (none exists: drift 4).

## 7. Gate and reviews

**Gates (all with `GOLDEN_REQUIRED=1`; a skipped golden test counts as a failure).**

| Run | Result |
|---|---|
| Baseline, `master` before M9 | all twelve steps passed; golden 41 ran, 0 skipped |
| First gate on the branch | red: two structure tests (the preflight opened sockets and named `.env`: it is now named in the tests as the one other socket user and a third entry point, with the reasons) and one catalogue axe test that passed alone and did not fail again |
| Gate after the rulings | red: one old Home test still expected 3 open items; the one-count rule gives 5 on the synthetic reference (3 stored, 2 computed); the test now compares Home with the Gaps tab. Pytest 2,843 passed; golden 41 ran, 0 skipped; vitest 1,648 passed |
| Final gate | pytest **2,844 passed**; golden **41 ran, 0 skipped**; ruff, ruff format, mypy (353 files), eslint, tsc, style, licences and the build passed; vitest 1,648 passed; **Prettier failed on one file** (the keyboard test, edited with `sed` after its last format). Prettier was run on it; Prettier, eslint, tsc, the style check and all 1,648 vitest tests were then re-run and passed. Pytest and the golden tests were **not** re-run after that whitespace-only change to a frontend test file |

**Reviews.** `/code-review` (medium): six findings, all minor (observers rebuilt per render, shared nested fields in cached units, the path memo, ref callbacks, preflight creating a folder, a weak assertion): the first two, the preflight one and the assertion are fixed; the memo is kept at 1 s as ruled; the ref callbacks are skipped (the production select meets the budget). `code-reviewer`: no blocker; two major (reveal focus steal on remount, focus under the sticky header) fixed, and the minor ones fixed or listed (Ctrl+Page keys, cache size, `DATA_DIR_OVERRIDE` in the tools, preflight failure reason, label-in-name left as an axe heuristic). `spec-conformance`: seven high gaps; resolved or ruled: the Live badge (ruling), the runbook's `DATA_DIR` text, the origin-on-screen claim, DLV-09 with the map, the open-item count, the ledger test of screen numbers by one pass (kept manual, listed), the missing gate result (this section). Unsupported claims in the records were corrected.

**Confidentiality scan** (`scripts/eval/leak_scan.py`, final tree, counts only): 3,111 distinct values read from the reference data, 3,008 not already in the base commit; **93 files scanned, 0 files with a hit**.

**Requirements coverage:** 191 requirements and 49 stories counted from the spec files (register 178: +2 FRM, +7 DIS, +4 DSV). One requirement and one story have no test naming them: **DIS-36 and D7**, both moved to Design.

## 8. Incident (disclosed)

While reading the shape of the live initiative's stored units, I printed field values (a role's label and aliases, a rule's text, a RACI row's label and question, source file names, a dispute topic) into my own tool output instead of keys only. Nothing was written to a file, a commit or a network call; the M9 records hold counts and ids only (checked by the reviewers' search of the diff). Lesson: print keys and counts, never values, when inspecting `data/`.

## 9. Sources used, what is missing, assumptions, open items

Sources and what is missing: sections 1 and 6. **Assumptions:** the budgets and the thresholds are the brief's [P]; "unchanged data" in DLV-09 means no write between two downloads; the user's `.env` is the settings the demo will run on. **Open items:** section 6.

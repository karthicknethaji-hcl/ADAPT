# Change request: M2 Home and reference data, build record, deviations from the approved change request, and spec issues found

**Date:** 21 Nov 2026 | **Milestone:** M2 | **Raised by:** Claude Code | **Specs affected:** 03 (HOM-06, section 5.2, lines 157 and 205), 10 (REF-08, section 5.5, lines 108 and 205), 02 (multi-L4, lines 102, 147, 175), 05 (lines 90, 229)
**Status:** For Nethaji and the Designer. **No spec was edited.** The approved change request is `2026-11-21-m2-gaps-decisions-and-stored-kinds.md`; this file records what was built against it, where the build differs, and what the build found.
**Branch:** `m2-home-reference-data`, cut from `c0416d9` (decision L). Nothing was pushed and no remote exists. Nothing in this file quotes BASF material: it holds field names, IDs and counts only.

Labels: [F] fact, with its file | [P] proposal, not agreed | [U] unknown.

## 1. What was built, and how it was checked

**Backend.**
- The repository gains reference-aware records, uploads, a rebuildable Home index cache and a delete by move-aside. [F: `backend/repository/`]
- `Unit.origin` (`reference_import`, `live`, `manual`) is required. "Not recorded" is accepted for basis, confidence or provenance only when origin is `reference_import`; the live path rejects it. [F: `backend/repository/models.py`, `tests/backend/test_unit_origin.py`]
- The reference loader parses the five JSON blocks as data (nothing from the file is executed), checks the file's size and SHA-256 against the manifest, maps them to 12 unit kinds plus verbatim `records/`, builds in a staging folder and installs by one rename, under an OS file lock. Orphaned staging folders are removed at every start. Count checks run against the **stored** data. [F: `backend/loaders/`, `backend/repository/staging.py`]
- A hard failure creates nothing. A count mismatch or a missing source file marks the initiative "incomplete" and says so on its card. [F: `test_reference_loader.py`]
- The Home rules (phase states, the Next chain, the attention rule, open items, deliverables) are in `backend/app/services/progress.py`; the initiatives service and API are `services/initiatives.py` and `routes/initiatives.py`. [F]
- Repository hardening after the review: every write takes the initiative's lock first (so a delete never races a write), a change marker over the initiative's files keeps the Home index honest after a hand edit, a `reference_import` unit is refused outside the reference initiative, `update_unit` refuses a change of origin, a live or manual unit must name its source, folder renames and removals retry for about five seconds, and the loader's busy status ends loaded or failed instead of staying busy. [F: `backend/repository/`, `backend/loaders/reference_status.py`]
- The loopback guard now requires an Origin equal to the app's on any method other than GET, HEAD and OPTIONS (decision G); CORS allows GET, PATCH, DELETE and `Content-Type`. [F: `backend/app/loopback_guard.py`]
- `scripts/dev/seed_synthetic_initiatives.py` makes initiatives flagged `synthetic`, in a separate folder only. [F]

**Frontend.**
- Home is composed only from the `src/ui` library, with no CSS module: counts, Where They Are, Needs Your Attention, search, phase filter, sort, Cards and List, rename and delete with their refusals, and the waiting, failing, loading-step, incomplete and unreadable states. [F: `frontend/src/screens/Home/`]
- The initiatives provider polls once a second while the reference state is loading or busy. [F: `frontend/src/initiatives/`]
- Placeholder pages say which milestone builds each screen of an initiative (and `/initiatives/new`), and carry the badge. [F: `frontend/src/screens/Initiative/`]
- Library additions: `ProgressStrip` supplied state, `Badge` synthetic kind, `InitiativeCard` notice slot, `TextInput` ref, the focus trap hook, and a toast region that stays announced under an open dialog. Catalogue entries and required states were updated. [F]

**Checks run** (the build laptop, this branch):
- `scripts/check.ps1` with `GOLDEN_REQUIRED=1`, run again after the review fixes: **ALL CHECKS PASSED**. ruff clean and formatted; mypy strict, 68 source files; pytest 868 passed (of which the 13 golden tests, read from the real reference file); ESLint, tsc and Prettier clean; style check 120 files with `tokens.css` in sync; build check (2 files scanned, 8 font files bundled); Vitest 38 files, 477 tests. The gate printed **"Golden tests: 13 ran, 0 skipped"**, so the sign-off run the ruling asked for exists. [F: the gate output of 21 Nov, after the last code change]
- Mutation checks, each removed and restored, each failing the tests it should: the toast skip, the `Unit` validator, reference protection, the attention rule, the guard origin rule, a wrong manifest count; and, after the review, the initiative lock around writes, the busy retry, the stored-source check, the vanishing initiative, the change marker, the foreign-import refusal, the origin protection, the live-unit source rule, the lock-file race, the Blocking priority, the seed guard, the stale poll, the focus after delete, Dismiss, Retry (twice) and Clear, the attention button name and the waiting page. A control run of the same command on unmutated code passed. [F]
- A live look at the real app (my own pair of servers on 8001 and 5174, a temporary data folder, the real reference file): Home showed one card with the Reference run badge, the Supplied (imported), not confirmed strip, Open items 49, "Next: Confirm the baseline", the Needs Your Attention entry, the disabled Rename and Delete with their reason, the List view, and Overview opening as a placeholder with the badge. This is a developer's look, **not** the Designer's or Nethaji's sign-off. [F: this session]

## 2. Decisions applied

| Decision | What was built |
|---|---|
| A, kinds and fields | As proposed in section 5 of the approved change request. |
| B, multi-L4 | 21 units carry 2 to 3 L4 tags. They are flagged `multi-L4` and counted on the load record; no tag was chosen and the data is unedited. Imported units are exempt from the one-L4 rule through `origin`; the live pipeline keeps it. [F: `reference_manifest.py`, golden test] |
| C, reference map nodes | FRM-08 values; basis Stated, provenance Manual. |
| D, attention rule and Next | Unchanged. Frame reads "Supplied (imported), not confirmed"; Next stays "Confirm the baseline"; the card is in Needs Your Attention by the first clause. |
| E | No capabilities or deliverables counts on the card. |
| F | Load signature lines, duties and authority are stored. |
| G | The guard refuses PATCH and DELETE with no Origin. |
| H | Two script tests stay in the gate: it refuses to write into `data/` (and the folder `DATA_DIR` names), and every synthetic initiative is badged Synthetic. Nothing else about the script is tested. |
| I | Fixed id `ini-00000001`; the hash is an attribute. |
| J | Industry "Manufacturing", taken from the prototype's pick list (it has no "Chemicals"). |
| K | Provisional looks: supplied = hollow with a solid teal edge; synthetic badge = amber. Awaiting the Designer. |
| L | M2 was cut from `c0416d9`. `m1a-backend-foundation` is still at `c0416d9`, so there was no later M1 fix to merge. [F: `git branch -a`, 21 Nov] |

## 3. Deviations from the approved change request

1. **Cell id.** The approved id `<row id>.<role id>` produced 46 duplicates in the data. The stored id is `<row id>.<role id>.<letter>`, which is unique. [F: `reference_mapping.py`] The approved text should be corrected, or Nethaji should say if another form is wanted.
2. **Records that state no source.** The gap 3 ruling says a stated source that does not resolve fails the load check. Every stated source resolves (mapping 1B-CW to CW, 1B-HW to HW, SWIFT-CW and SWIFT-HW to SWIFT). Three kinds state no source at all: 14 roles, 63 responsibility items and 55 questions (132 units in all). They are stored with a blank source and the flag `no-source-recorded`, and the counts are on the load record. This is **my reading** of "every stated source must resolve": a unit with none stated is not rejected, it is marked. **Decided for you while you were away** (section 7, decision 1): keep it. The alternative, rejecting the load, makes the reference initiative impossible to load. To keep non-negotiable 2 honest, only a reference import may now have a blank source (the unit model refuses it otherwise).
3. **The route pin test was rewritten.** This FastAPI wraps included routers, so the old test could not see routes added through one. It now reads `application.openapi()["paths"]`, and the changing routes are pinned too. Decision G's "update the pin test deliberately" is met; the method differs.
4. **`GET /api/initiatives` writes the rebuildable index** (`<data>/cache/home_index.json`, version 2) when it is stale. It writes nothing else and is trusted only while a record's `updated_at` matches. A reader should know a GET is not strictly read-only.
5. **Furthest Along tie-break.** Spec 03 says "then by progress within the phase". Nothing stored in M2 says how far through a phase an initiative is, so the tie-break is the number of phases done or supplied, then the name. [P] [F: `homeModel.ts`] The approved change request (section 4.3) says a supplied state does not change this sort; it does not change the **phase** order, but it does count in the tie-break. Say if you want supplied left out of the count.
6. **The "Updated ..." ladder.** Spec 03 section 5.2 gives examples and no rule. The ladder is: under a minute, minutes, hours, days to a week, weeks to five, months, years; a time that cannot be read is "Not recorded". [P]
7. **Rename refusals beyond HOM-10.** A name over 120 characters, or with a character that cannot be shown (a line break), is refused with a message that says the name was not changed. [P] [F: `services/initiatives.py`]
8. **"In progress" in Where They Are** means "has a current phase" (HOM-03 gives no definition), and a line "N with no current phase recorded" appears when an initiative has none. The change request listed that case as open. [P] [F: `homeModel.ts`, `HomeSummary.tsx`]
9. **The synthetic-script tests.** Ruling H kept two behaviours in the gate. `test_seed_synthetic.py` now holds 13 tests: they all test those two behaviours (the refusal of the data folder, however `DATA_DIR` is set, and the Synthetic badge), but one tests the model rule that a record cannot be both synthetic and reference. Nothing else about the script is tested.
10. **`InitiativeService.delete`** reads the `reference` flag before the repository's delete, not inside its lock, though the docstring of `rename` describes the check as inside the change. The flag is set only at load and never changes, so no result differs. [F: `services/initiatives.py`]
Three more are **as approved**, listed so they are not missed:

- Steps cite (source, location, quote) triples, so a step's `unit_ids` is "Not recorded", not a list (gap 21).
- Cell "Med" is stored as Medium. Q log "Blocking" is kept as `blocking=true` with the priority "Not recorded" (gap 25; the first build stored null, the review caught it, and it now matches).
- A stand-in set (gap 11): the skeleton card, the unreadable card and the "Where They Are" bar are text and Banners until the Designer approves new components.

## 4. Coverage matrix (Full, Partial, Not covered)

From the `spec-conformance` agent's read of the code and tests (it ran nothing; the gate in section 1 is the run). "Full at data level" means the stored data is tested and no screen shows it yet.

| ID | Status | Note |
|---|---|---|
| HOM-01 to HOM-08 | Full | Tests in `HomeScreen.test.tsx`, `homeModel.test.ts`, `test_progress.py`. |
| HOM-09 | Partial by design | Opening goes to placeholder pages until M4 and M8. |
| HOM-10, HOM-11, HOM-12 | Full | Screen and API tests, including the refusals. |
| HOM-13 | Full | The golden service test now runs the rule on the real file and pins 49. |
| HOM-14 | Full by test; the manual check is unsigned | Tested: `aria-pressed`, Escape and focus after a rename, focus after a delete, Dismiss, Retry and Clear, a whole keyboard flow (filters, view switch, card menu with arrow keys, the delete dialog), axe on the states. Focus ring and contrast need the Designer. |
| REF-01, REF-02, REF-03 | Full | Goldens skip without the real file; the recorded run ran them. |
| REF-04 | Partial, decided | 132 units are stored with a blank source and a flag (deviation 2; decision 1 in section 7). Only a reference import may have a blank source. |
| REF-05 | Partial by design | The badge is on the screens that exist. The phase bar is wired in M4. |
| REF-06 | Full | The "stated sources unresolved" check now reads the stored data (it was a constant). |
| REF-07, R2, R3 | Full at data level | No screen shows the 311 until M5. |
| REF-08 | Full for storage | 75 images and 8 files are stored; showing pages is M5. |
| REF-09, R4 s2 | Partial | The reload test deletes through the repository, not a hand-removed folder. The run-record clause needs M3. |
| REF-10 | Full, with deviation | The handling line is small text on the card, not a banner (spec 10 says banner); the text ends in a full stop. |
| H1 | s1 Full; s2 Partial by design | |
| H2, H3 | Full | |
| H4 | Partial by design | The form is M4; Overview is M8. |
| H5 | Partial by design | Every scenario uses synthetic initiatives, since none can be created before M4. |
| H6 | s1, s2 Full; s3 Partial | "Every screen" means the placeholders. |
| R1 | s1, s2 Full; s3 Partial by design | |
| **R4 s1** | **Not covered** | "Refine with AI" needs M3 and M6 or later. It was missing from the approved change request's Partial list; it is listed here. |
| FND-06 | Full | |
| FND-07 | Partial | Card and placeholders only; the phase bar and the Live badge are later. |
| FND-09 | Full for the component | The backend stores "Not recorded" on imported units; `EvidenceBlock` shows it as a neutral chip with the words, and a blank source as Not recorded (gap 18, done, tested). No screen shows units until M5. |
| FND-13, FND-17 | Partial | Home states use the stand-ins (gap 11); focus ring and contrast are in the unsigned manual checklist. |
| USR-05 | Partial | The launcher refuses a bad host and the guard refuses a missing Origin on PATCH and DELETE. A direct `uvicorn --host` start still binds the socket (CLAUDE.md). |

**Partial by design until M4 to M8** (ruling in the approved change request): H1 step 2, H4, R1 step 3, H5. **Added by this record:** R4 step 1 (Not covered), the run-record clause of REF-09.

## 5. Spec issues for Nethaji (nothing was guessed; nothing was edited)

| # | Where | Issue |
|---|---|---|
| 1 | Spec 10, REF-08 | Says 71 page images. The file holds 75 (71 plus 4). All 75 are stored; the spec should say 75. |
| 2 | The seed version record and the file on disk | The seed record names the reference file differently from the file on disk. They are the same bytes under two names (the hash matches). [F: approved change request, section 0] |
| 3 | Spec 10, section 5.5 | It says an empty Home appears only if the file is missing, and also that a missing file is named with where to put it. The build shows the empty state and a Banner naming the path and file name. [F: approved change request, gap 7] |
| 4 | Specs 03 and 10 | The Frame phase-state vocabulary: "Supplied (imported), not confirmed" is a new state. Lines affected: `03:157`, `03:205`, `10:108`, `10:205`. [P] |
| 5 | Spec 03 | Open rule: the current phase when a phase is supplied and none is current. The build says "the first marked current, else the furthest done or supplied". [P] |
| 6 | Specs 02 and 05 | **Open item for M5:** should one statement be allowed more than one capability? Today the live rule is one L4 per unit (spec 02 lines 102, 147, 175; spec 05 lines 90, 229); the reference data has 21 units with more. |
| 7 | Spec 03, HOM-06 | "Closed" is undefined for an open item; the count of 49 is every open item (27 differences plus 22 not-supplied items). [F: approved change request, gap 6] |
| 8 | The placement records | Their field `tc` is one character with three values plus empty (empty on 29). Its meaning is in no file read. Asked of Nethaji and Vijay; stored unchanged. [U] |
| 9 | Spec 03, HOM-06 and section 6 | The card now shows Capabilities, Open Items and Deliverables (as the prototype does), and the Home index has a new `capabilities` field. HOM-06 still lists the open item count only. Decision E of the approved change request is reversed on Nethaji's request. [P] |

## 5a. Observations from the live look (for the Designer, not defects)

- **List, at an 800 px pane:** the Progress column is squeezed to a few pixels per segment. Check it at the widths the Designer cares about (checklist 1.2).
- The Needs Your Attention entry shows the initiative name and the action on separate lines, centred; compare with the prototype (checklist 1.1).

## 6. Review results

Three reviews ran on `c0416d9..HEAD`: the `code-reviewer` agent, the `spec-conformance` agent (section 4) and `/code-review` at high effort. The agents read only; they ran no tests. **Everything they reported is dealt with**: fixed, accepted with a reason, or recorded as a deviation for you. **Fixed** means a test fails without the fix: I broke each fix in turn (17 backend and frontend mutations, plus three earlier ones) and every one made a test fail; the exceptions are marked in the row (a comment). Nothing is open from these reviews except what section 7 lists.

| Finding | Source | Disposition |
|---|---|---|
| Status "busy" never cleared: Home polled for ever and kept saying it was loading | code-reviewer Major 1; `/code-review` | **Fixed.** The loader thread now keeps looking while another start holds the lock (40 looks, about two minutes), picks up the result if the other start made it, and otherwise ends "failed" with what to do. Two tests replace the one that pinned the old behaviour. |
| Focus fell to the page body after a keyboard delete | code-reviewer Major 2; `/code-review` | **Fixed.** Focus goes to the page title after a successful delete. Test added. |
| Code departs from the approved change request: blank sources, cell id, Q-log Blocking | code-reviewer Major 3; spec-conformance | **Cell id and blank sources are recorded** as deviations 1 and 2 above for Nethaji's decision. **Q-log Blocking fixed** to "Not recorded" as the change request says. |
| The seed script's guard missed a `DATA_DIR` set only in `.env` | code-reviewer Major 4; `/code-review` | **Fixed.** The script asks the app's own configuration for the data folder, and refuses if that cannot be worked out. Tests use a temporary env file; the real `.env` is not read by any test. |
| A poll already in flight could undo a rename or delete | code-reviewer minor; `/code-review` | **Fixed.** An answer that started before a local change is dropped. Test added. |
| The "stated sources unresolved" check was a constant | both reviewers; `/code-review` | **Fixed.** It counts stored units whose source is not in the stored sources record. A test plants one. |
| No test plants a duplicate cell id | spec-conformance | **Fixed.** Test added: the load is rejected and nothing is created. |
| No test ran Home's rules on the real file | spec-conformance | **Fixed.** A golden test pins Frame supplied, Discover current, 49 open items, Next and attention "Confirm the baseline". |
| A list request could fail if an initiative was deleted meanwhile | code-reviewer minor; `/code-review` | **Fixed for the list** (the initiative is left out; a test fails without it). The same window in rename (a 404 after the name was saved) is **no change needed**: if the initiative is gone a moment later, "no such initiative" is the true answer and nothing is lost. |
| GET writes the index; the guard's docstring said GETs must have no side effect | spec-conformance; `/code-review` | **Fixed** (the docstring names the one write; a comment, so no test); recorded as deviation 4. |
| Commit `check.ps1` and the checklist | spec-conformance | **Done** (`79dde27`). The golden run is in section 1. |
| R4 step 1 and the REF-09 run-record clause missing from the Partial list | spec-conformance | **Done** in section 4. |
| Delete can race a write and leave a stray folder with no `initiative.json` | code-reviewer; `/code-review` | **Fixed.** Every write now takes the initiative's lock first, and so does delete, so a delete waits for a write that has started and a write after it finds the initiative gone before it writes. Two tests (a thread holds a write open while a delete is attempted). |
| The index trusted `updated_at`: a hand-edited unit file did not show as unreadable while cached | code-reviewer | **Fixed.** The index entry is kept only while `updated_at` and a change marker (the path, size and modification time of every file of the initiative, never file content) both match. A test damages a file by hand. |
| `origin` was self-declared | code-reviewer | **Fixed.** A `reference_import` unit is refused outside the reference initiative (non-negotiable 4), and `update_unit` refuses a change to a unit's origin. |
| A live or manual unit could have a blank source | found while fixing the above | **Fixed.** The unit model refuses a blank `source_id` unless the origin is `reference_import` (non-negotiable 2). One M1 test that stored a unit with no source was changed to say a source is not optional. |
| Install and delete retried for only about a quarter of a second on Windows | code-reviewer | **Fixed.** Folder renames and removals retry for about five seconds (20 tries, 0.25 s apart), separately from the file-replace retry that M1 set. A test pins the budget and the retry. |
| Dismiss, Clear Search and Filter and Retry vanished when pressed and left focus on the page body | code-reviewer | **Fixed.** Dismiss and Retry hand focus to the page title (the content area where a page has no title); Clear puts the cursor in the search box. One shared helper, also used by the route change. A test for each, and each fails without its line. |
| The attention panel's button was named only "SWIFT PTW", like the card's | code-reviewer | **Fixed.** Its accessible name is "Open SWIFT PTW: Confirm the baseline"; the words on screen are unchanged. Listed for the Designer (checklist 4.9). |
| `/initiatives/<reference id>/...` showed Not found while the reference was still loading | code-reviewer | **Fixed.** It shows "Opening the initiative" and opens by itself; once the load has failed it is Page not found. Tests for both. |
| A guard test sent no Origin, so could not show that a value is not logged | code-reviewer | **Fixed.** A test sends a refused Origin and asserts its value is not in the log. |
| Two processes creating `.loader.lock` at the same instant could read as "failed" not "busy" | code-reviewer | **Fixed.** A refused write to the lock file is busy. A test. |
| The unexpected-error log carries a traceback | code-reviewer | **Accepted.** The loader's own messages hold no file text; only an unforeseen exception could, and the log is local. |
| `EvidenceBlock` types omitted "Not recorded" (gap 18) | spec-conformance; `/code-review` | **Fixed.** The three types accept the stored word and show a neutral chip with the words; a new catalogue state and a test (checklist 3.6). |
| No Home-level keyboard-flow test | spec-conformance | **Fixed.** One test walks the filters, the view switch, a card's menu with the arrow keys, and the delete dialog (focus in, Tab stays inside, Escape returns focus). The manual check by the Designer still stands. |
| Weak tests: the 49 pin, an id-order test named H3, "Reference run" found anywhere, the guard log test | spec-conformance; code-reviewer | **Fixed.** The golden service test pins 49; the id-order test is named FND-14; the badge is looked for in the screen's own header; the guard test is above. |

**Not checked by any reviewer:** test results (the gate is the run), visual states, the catalogue entries, and every line of `reference_mapping.py` (the code-reviewer read its helpers and most kinds).

## 7. Open items

- **Designer sign-off for M1 and M2.** M1's 3b approvals are still blank; M2's `docs/checks/M2-manual-visual-checklist.md` has every Result cell and the sign-off blank on purpose.
- **Catalogue approvals** (checklist section 3): the supplied strip state, the Synthetic badge, the card notice slot, the stand-ins for the skeleton, the unreadable card and the "Where They Are" bar.
- **Decisions taken for you** (you were away and asked me to decide; each can be reversed by saying so):
  1. **The 132 units with no stated source: keep them, blank and flagged.** Inventing a source would break non-negotiable 1; rejecting the load would make the demo fallback impossible. What I added to keep non-negotiable 2 honest: only a reference import may have a blank source (the model refuses it on a live or manual unit), the flag `no-source-recorded` and the counts stay on the load record, and every screen words a blank as "Not recorded" (`Value`, and `EvidenceBlock` now has a test for it). To reverse: say which word to store instead and the loader and its golden test change in one place.
  2. **Cell id with the letter: keep.** The approved form produced 46 duplicates, and a duplicate now fails the load (tested).
  3. **A supplied phase counts in the Furthest Along tie-break: keep.** It orders an initiative with a supplied Frame above one with nothing, which is what a reader expects; the phase order is untouched.
  4. **Windows retry time for install and delete: about five seconds.** Long enough for a scanner to let go, short enough that a failed delete answers while the person is still looking.
  5. **The handling line stays small text on the card, not a banner** (spec 10 REF-10 says banner): a banner on every card would shout on the one screen that must stay calm. Wording the spec to match is yours.
  6. **Reference and synthetic stay separate everywhere** (non-negotiable 4): a reference-import unit can no longer be written into any other initiative.
  7. **Home was rebuilt to the prototype's layout** (Nethaji, 21 Nov: "the homepage looks completely different"). The comparison, measured, region by region, with what still differs and why, is `docs/checks/M2-home-prototype-comparison.md`. Spec 03 section 2 already says the layout is "Fixed: as in the prototype"; the first build followed the spec's words and the M1 components instead.
  8. **The card now shows Capabilities, Open Items and Deliverables**, as the prototype's card does. This reverses decision E of the approved change request, on Nethaji's request. **Capabilities** is the number of nodes at levels 1 to 4 in the stored capability map (118 for SWIFT PTW, tested against the load record); it is Not recorded with no map. **Deliverables** reads Not recorded until M8. The definition of "capability" is mine; it needs spec 03 HOM-06 and the section 6 index example (a new `capabilities` field) to say so.
  9. **Search, Phase and Sort by look as the prototype's** (a placeholder, the value) **and keep a real label for screen readers**, out of sight (spec 01 FND-17 asks for labels, not placeholders; this keeps the label and the prototype's look). To reverse: remove `labelHidden` in `HomeFilters.tsx`.
  10. **Controls stay 44 px high** (the prototype's are 40) because `design-system.md` sets 44 as the minimum.
  11. **One new colour token, `sky` (#B5D4F4)**, the prototype's fifth phase colour, proposed for the Designer; and a narrow `fillOnly` allowance in the style check so the five phase colours can fill a bar segment or a swatch in the phase bar's own stylesheet without a text colour. Anywhere else the rule still applies (three tests).
- **Spec edits that are yours to make** (I do not edit specs): spec 03 lines 157 and 205, spec 10 REF-08 (71 to 75), the REF-10 wording and lines 108 and 205, and the one-capability-per-statement question for specs 02 and 05 (M5).
- **The baseline label** stays open.
- **Spec edits** in section 5 are Nethaji's to make; the build neither made nor assumed them.
- **Restart:** the app on the user's ports (5173 and 8000) was running before M2 and answers 404 for `/api/initiatives` until it is restarted.

## Sources used, what is missing, assumptions, open items

**Sources used:** CLAUDE.md and `.claude/rules/`, specs 03 and 10 (and 00, 01, 02, 04, 05, 09 as read for the plan), the approved change request, the M1 build record, `docs/prototype/`, the real reference file in `engagements/basf-ptw/` (read by the loader and the golden tests, never quoted), and the gate output.

**Missing:** the Designer's and Nethaji's reviews; a visual comparison with the prototype (none is automated); the reviewers' triage (section 6).

**Assumptions:** deviations 1, 2, 5 and 6; the provisional looks in K; that `GOLDEN_REQUIRED=1` on the build laptop is a valid recorded run.

**Open items:** section 7.

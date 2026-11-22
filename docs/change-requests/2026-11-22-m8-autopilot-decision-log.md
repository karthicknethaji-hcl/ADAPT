# M8 autopilot decision log

**Run:** M8 autopilot, 22 Nov 2026. Mandate: the autopilot brief pasted in chat (delegated by Nethaji). Labels: [F] fact from a named file | [P] proposal, provisional | [U] unknown.
Each entry: decision, rationale, rejected, what reverses it, affected files.

## Run record
- Master tip at start: `a3552e0` [F: `git rev-parse master`]. `m6-discover-fixes` tip: `a3552e0`, the same commit; merge base `a3552e0`; commits ahead of master: 0 [F: git].
- The main checkout is on `m6-discover-fixes` with 19 modified and 2 untracked files, uncommitted [F: `git status`]. Another session is working there; it was only read.
- Branch `m8-deliverables` is in the worktree `../Blueprint Studio M8` (junctions to the main `.venv`, `engagements/` and `frontend/node_modules`; nothing copied).
- BASF data clearance: stated by Nethaji in chat; the reference is not in the project files [U: source].

## m6-discover-fixes completeness (start of run)
1. Uncommitted or recent changes: **fails** (19 modified, 2 untracked files; the branch has no commits ahead of master).
2. Full gate at its tip in a scratch worktree: not run, nothing committed to test; the tip equals master.
3. Its own record of being finished: none found (no new docs on the branch) [U].
4. Trial merge: nothing to merge (0 commits ahead). Files the uncommitted work touches that M8 also needs: `frontend/src/ui/DataTable/*`, `ui/FilterBar/*`, `ui/index.ts`, `ui/tokens/*`, `RaciMatrix.module.css`, Discover findings tabs.
**Result:** not complete, not merged. M8 avoids editing `DataTable`, `FilterBar` and tokens (see D-06).

## Decisions
| # | Decision | Rationale | Rejected | Reversed by | Files |
|---|---|---|---|---|---|
| D-01 [F] | Home fix: Discover reads as done when the Process Map baseline is frozen (`approve.is_frozen`). A failing test was committed first (`29b424e`), the fix after (`f8bbb20`). | Test failed with `current` instead of `done`; `findings_approved` was never set. Same test as the Discover phase chip uses. | `is_approved` (any version): a reopened draft would still read done | Using `is_approved` | `app/services/initiatives.py`, `tests/backend/test_home_discover_approved.py` |
| D-02 [F] | `INDEX_VERSION` 5 to 6 with the fix. Effect: the Home index (a cache) is rebuilt once; no stored initiative data changes. | Cached entries hold the old phases | Leaving the cache | n/a | `initiatives.py` |
| D-03 [P] | Design uses "any confirmed version" for `fit_gap_reviewed`, Discover uses "frozen". Left as is. | Out of M8 scope; a reopened Design draft still reads done | Changing it | A Designer ruling | `initiatives.py` |
| D-04 [P] | Output type label comes from spec 00 section 3 output labels and spec 02 table 4.1: map Gen AI (generated) or Deterministic (imported, reference); As-Is Sources Deterministic; steps, process map, map vs evidence, roles Augmented LLM workflow; open items and workshop questions Gen AI; target profile Gen AI when chosen from a suggestion, otherwise Deterministic; fit-gap and requirements Augmented LLM workflow when the run was live, Deterministic when made without a target document; Business Case and Roadmap "Not recorded" (no pipeline). Shown as a new column "Output type". | Brief section 2; the spec labels are [P] in spec 00 | Folding it into the Kind chip | Nethaji editing the table | `deliverables/catalog.py` |
| D-05 [P] | Layer: every M8 file and cover reads "Internal working draft, not a client deliverable". | The specs do not define client-safe vs Method (spec 00 decision D3 open) | Marking any file client-safe | A layer decision | builders |
| D-06 [P] | Table with group rows is a new library part `GroupedTable`, not an edit of `DataTable`. | Another session has uncommitted edits to `DataTable`; avoids a conflict, keeps real table semantics | Editing `DataTable` | Merging the two later | `ui/GroupedTable` |
| D-07 [P] | Workshop Questions status: "Not recorded" when questions exist; "Not Created Yet" otherwise. | "Draft" has no recorded state behind it (brief section 2) | "Draft" | A recorded question state | `rows.py` |
| D-08 [P] | File name `<initiative>_<deliverable>_v<label>.<ext>`, sanitised, no date; Frame M4 names unchanged. | No per-artefact date is recorded | A download-day date breaks DLV-09 | A recorded date | `names.py` |
| D-09 [P] | Requirements without a recorded disposition go to a fourth Deliver bucket "No disposition recorded". Standard Fit goes to Now; Configurable and Local Process Change to Next; Unsupported and Not Evidenced to Later. The page says the mapping is proposed. | RDM-02 is a proposal in spec 07 ("P: mapping") | Defaulting unplaced items to Later | A rule decision | `previews.py` |
| D-10 [P] | Disabled Download shows a short reason in the Contents cell, and an accessible description. | M8-V1 as reversed in the brief | Reason only for screen readers | n/a | Deliverables screen |

### Visual rulings (the plan v1 D1 to D6, renamed)
- **M8-V1** disabled Download: visible short reason in the Contents cell plus the accessible description (reversed from the v1 recommendation by the brief).
- **M8-V2** empty Needs Your Decision: the same box reading "Nothing needs you right now", not clickable. Accepted.
- **M8-V3** Banner gets an `upcoming` variant matching the prototype's purple banner, with a catalogue entry. Accepted.
- **M8-V4** pipeline cards stay enabled; each phase page says what it needs. Accepted.
- **M8-V5** the fifth pipeline card full width: reproduced only if free; equal cards are acceptable.
- **M8-V6** Recent Activity shows the latest five with a time. Accepted.

## Added during M8a
| # | Decision | Rationale | Rejected | Reversed by | Files |
|---|---|---|---|---|---|
| D-11 [F] | **The M5 hold on Home is reversed.** M5 plan R6 kept Discover `current` on Home "until M6". M6 is built, so Home now reads the frozen Process Map baseline as Discover done. The test that held the old behaviour (`test_H2_...` in `test_discover_approve_api.py`) is rewritten to the new rule, not deleted: done and Design current after approval, next action "Choose a target solution", current again once the next version is opened. **For Nethaji to confirm.** | Without it the next action for a live initiative stops at "Review the findings" for ever, and the Overview chain (O1) cannot reach the target step. | Leaving Home as it was | Reverting `findings_approved` in `_facts` | `tests/backend/test_discover_approve_api.py` |
| D-12 [F] | Home `deliverables` is a real count (ready rows); zero is 0, shown "None" by the card. `INDEX_VERSION` is 7. Three tests that expected `None` now expect the count or 0. | Brief section 2 | Keeping None | n/a | `initiatives.py`, three tests |
| D-13 [P] | The Frame workbook helpers move to `export_core/xlsx.py` after a byte-identity test (`test_frame_workbook_bytes.py`), committed first. | Brief section 2 | Importing private names across packages | If the hashes change | `frame/workbook.py` |
| D-14 [P] | CSV is a small zip: a cover.csv and one .csv per dataset, labelled "CSV (.zip of .csv files)". | A data CSV must keep its header row first (spec 07 5.4) and every file must state its cover (DLV-06); one file cannot do both | One CSV with cover lines on top | A decision to drop DLV-06 for CSV | `files.py`, `catalog.py` |
| D-15 [P] | A file whose artefact has no recorded version is named `..._vnot-recorded.<ext>` and its cover says "Not recorded". Download All is named `<initiative>_All-deliverables_vnot-recorded.zip`. | No invented version | A made-up version | A recorded version | `names.py` |
| D-16 [F] | Output type for the supplied or reference Capability Map is Deterministic (loaded by code); a generated map is Gen AI (spec 00 section 3 table). | Pipeline contract | "Not recorded" | Nethaji's label table | `rows.py` |
| D-17 [F] | Deliver column for a requirement with a recorded disposition other than the five known ones is "No disposition recorded"; the page says the mapping is proposed. | RDM-02 is [P] in spec 07 | Defaulting to Later | A rule decision | `previews.py` |
| D-18 [P] | The tab deep link is `?tab=<id>` read once as the first state by `useInitialTab` on the Discover findings and the Design fit-gap screens. | Smallest change; DLV-08 | A route per tab | A router change | `shell/useInitialTab.ts` |
| D-19 [P] | `python-docx` 1.2.0 (MIT, 16 Jun 2025) brings `lxml` 6.1.3 (BSD-3-Clause, 2 Sep 2026) and `typing_extensions` 4.16.0 (PSF-2.0, already installed). `pip-audit` in a scratch venv found no vulnerability in them; its only hits were in `pip` 25.3, the installer, never imported. Clean, so Word ships. Installed into the shared `.venv`, which only adds packages. | Brief section 2 | "No download format" | An audit hit | `backend/requirements.txt` (M8c) |

## M8a gate record
Full `scripts/check.ps1` with `GOLDEN_REQUIRED=1`: ruff, format, mypy, golden (36 ran, 0 skipped), eslint, tsc, prettier, style, licences, vitest and build passed. pytest had two failures: the old M5 Home hold (D-11) and the GET-route list of the loopback test, which now names the four M8 routes. Both fixed and rerun green (112 passed in those two files). A full rerun comes with M8b.

## Added after the reviews (code-reviewer and spec-conformance subagents, 23 Nov)
| # | Decision | Rationale | Rejected | Reversed by | Files |
|---|---|---|---|---|---|
| D-20 [P] | The Capability Map and Capability Hierarchy are downloadable only once the baseline is confirmed (status "Supplied, not confirmed" or "Draft, to confirm" before). The reference initiative's map is therefore not downloadable until it is confirmed. | The prototype's `ready` for these two is the baseline; Frame's own Download (M4) appears only when confirmed. DLV-05 names "not created" and "Upcoming" only, so this is a stricter rule than the spec. | Downloading a draft map | A ruling that a draft may be downloaded | `deliverables/rows.py` |
| D-21 [U] | The Capability Map file keeps Frame's M4 name and its About sheet, whose date is the day it is made. So the map file differs between days, though not between two downloads on one day. Left as M4 built it. | Brief: Frame M4 export names stay unchanged; changing the date is a change to M4 | Fixing the date here | A change request on FRM-21 | `frame/service.py` (not touched) |
| D-22 [F] | Review fixes, each with a regression test in `tests/backend/test_deliverables_review.py`: a Frame or Discover failure is a plain message and Download All lists the item as skipped; the cover counts add up to the rows ("Rejected steps", "Lines in the RACI sheet"); an unreadable state is said in "not evaluated" and not shown as nothing waiting; a deliverable is ready only when its download can be made (steps and process map need stored steps, coverage a map); CSV formula guard also covers a leading tab, CR or control; XML-illegal characters are dropped; free text is never an empty cell; "1 requirement feeds the feature list"; Download All is named without a version it does not have. | Reviews | | | `deliverables/*`, `export_core/xlsx.py` |
| D-23 [F] | Frontend review fixes: the header Download is read again on each tab change (`FindingsHeader`, `FitGapHeader`); a download slower than 400 ms says "Preparing ...", as spec 07 5.6 asks; tests for Open, the pipeline tile and a decision going where they say; a language-guard test over the M8 screens and parts. | Reviews | | | `screens/*` |
| D-24 [P] | Not fixed, listed: `read_facts` runs again per Home build and per file in Download All (a performance cost, not a defect); the activity sort compares the stores' timestamps as text, which is safe while every store writes `...Z` (they do today); the unread-pages and role-conflict decisions have no backend test because the synthetic fixture holds neither; `?tab=` on a Design address is read only when the page opens on the fit-gap step, which is where it opens whenever a fit-gap exists. | Scope | | | |
| D-25 [P] | Contents wording: the map reads "Level 1: n, Level 2: n, ..." and the roles row "N rows, M roles" (rows are permit-type RACI rows, not steps); the Workshop Questions status is "Not recorded" where spec 07 and the prototype say "Draft"; fit-gap and requirements read "Confirmed v0.1" where the prototype says "Approved v0.1". All three are in the comparison file. | Recorded state only; Design's own word is "Confirmed" | | | `rows.py` |

## Incident (disclosed)
While removing a scratch worktree (`git worktree remove --force`) Claude Code deleted part of the shared `.venv`, because the worktree held junctions to it. Nothing under `data/`, `engagements/` or `node_modules` was lost (checked: `engagements` still holds its 47 files, `node_modules` its 171 entries). The venv was rebuilt from the pinned `backend/requirements-dev.txt` with `pip install --force-reinstall` (`pip check` clean, mypy and the tests run). The other session's backend or tests may have failed for a few minutes while it was broken. A gate run that was in progress at the time was stopped and discarded; the figures in this log come from the runs after the repair. Lesson: unlink a junction with `cmd /c rmdir` before removing a worktree.

| D-26 [F] | **A regression the byte-identity test caught.** Installing python-docx brings `lxml`, and openpyxl writes with lxml when it is installed, which serialises the same workbook to different bytes. The full gate failed `test_frame_workbook_bytes` for that reason. Fixed by setting `OPENPYXL_LXML=False` in `export_core/__init__.py` and `frame/__init__.py`, before openpyxl is imported, so the bytes are those of M4 on every machine. | The test did its job (D-13) | Changing the recorded hashes | A decision to accept lxml output | `export_core/__init__.py`, `frame/__init__.py` |

## Landing record (23 Nov 2026)
- Master before: `a3552e0`. M8 merged with `--no-ff` as `98fcae0` (tag `m8-merged`). Parts tagged `m8a-done` (`b51dcd6`), `m8b-done` (`3ced82f`), `m8c-done` (`2c61bd1`). Full gate on master after the merge: all twelve steps passed, pytest 2,7xx tests, golden 40 ran and 0 skipped, with `GOLDEN_REQUIRED=1`.
- `m6-discover-fixes` (tip `ec808bb`, three commits ahead of master) was **not merged**. Criterion 1 passed (clean worktree, last commit 00:49 IST, checked at 01:58). Criterion 2 (full gate at its tip in a scratch worktree) was **not run**. Criterion 3 is **unverified**: its record `2026-11-23-m6-discover-fixes-record.md` lists open items for Nethaji and does not say the work is finished. Criterion 4 passed: a trial merge (`git merge-tree`) with master and with the M8 branch is clean. A later merge touches `ui/DataTable/*`, `ui/FilterBar/*`, `ui/index.ts`, `ui/tokens/*`, `catalogue/entries/content.tsx`, `tests/backend/test_loopback_guard.py` and the Discover findings tabs; the text merges without conflict.

## Confirmed by Nethaji (23 Nov 2026, in chat)
- **D-11 confirmed:** Home shows Discover done once the Process Map baseline is frozen (the M5 hold ended with M6).
- **The later merge of `m6-discover-fixes` is agreed:** to be done after its gate has been run at its tip and its record states the work is finished. Not done in the M8 run.

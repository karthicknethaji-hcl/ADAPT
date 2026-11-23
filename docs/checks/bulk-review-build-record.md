# Bulk review in Roles and RACI: build record and prototype comparison, 23 to 24 Nov 2026

Branch `m9-bulk-review-plan` (worktree `Blueprint Studio M9 Perf`), from master 773edc2. Request and plan: `docs/change-requests/2026-11-23-bulk-review.md`. Nethaji approved building "all in autopilot mode" with "sanity test instead of the full gate". Decisions D1 to D5 of the change request were taken as recommended (flagged rows are never marked reviewed; Approve Baseline unchanged; Designer approval still to come; slice 1 before 2 and 3; Undo stays until used). **Not merged. No spec edited.** Requirement IDs: BRV-01 to BRV-18 (local to the change request); DIS-23, DIS-25, DIS-26, DIS-27.

## What was built

**Slice 1: Matrix, "Accept All Shown"** (BRV-01 to BRV-06)
- Server: `POST /discover/raci/review-shown` `{action: accept | reset, row_ids | unit_ids, stated_only, dry_run}`; pure rules in `backend/discover/bulk_review.py`.
- Front end: `AcceptShown.tsx` (button, dialog, toast with Undo), words in `bulkReviewModel.ts`. The button sits after Review Next and before the Key. It acts on the rows shown (search applied; with Needs Review on, only rows that need review) and, with Stated Only on, only on stated letters.
- Checked on the real 1,762-unit initiative (a copy of the data in the worktree, since deleted): the dialog said "Accept 98 letters?", 1 letter waiting for a page check, 1 rejected, 42 rows left flagged; the accept wrote 98 letters with one history entry each and no row marked reviewed; Undo put all 100 back to not reviewed and kept both history entries.

**Slices 2 and 3: Roles and Rules** (BRV-10 to BRV-15)
- Server: `POST /discover/roles/review` and `/rules/review` `{action, ids, dry_run}`; `RoleOut` and `RuleOut` carry `review`, `review_label`, `can_review`, `can_reset_review`.
- Front end: new library component `SelectionBar` (with its catalogue entry in five states), `MarkReviewed.tsx`, a tick column and a Review column on the Roles table, the review chip beside each rule's statement, Mark as Reviewed and Reset Review beside Send Selected.
- **R1 of the plan was real** and is handled: roles, rules and letters keep the `vision_spot_check_pending` they were given at extraction, so a page check never lifted them. `still_waits_for_a_page_check` now reads the evidence units they rest on, so a unit is lifted when every image-read unit it cites has been checked. On the real data 25 of 68 roles still wait (they cite pages nobody has checked), so only 43 can be marked now; the other 25 become markable as pages are checked on the Process Map.
- Behaviour change in the Rules view: a rule already sent to Requirements can now be ticked (for the review). Send Selected still sends only the unsent ones, and the confirm counts only those. Two old tests were updated for it (the checkbox names changed from "Select SD-01 to send" and "was sent as" to "Select SD-01").

## Differences from the prototype, each with its reason

The prototype draws none of these; each needs Designer approval as a deviation (CLAUDE.md).

| Where | Difference | Measured at 1440 x 960 | Reason |
|---|---|---|---|
| Matrix toolbar | New button "Accept All Shown" after Review Next | 149 x 44 px, secondary | BRV-01 |
| Matrix toolbar | Search box is narrower so the Key stays on the row | 200 px became 109 px | The new button made the row 98 px too wide and the Key wrapped (UIR-14 keeps the Key on the row); `.searchFlex` already did this for Rules |
| Roles view | A line above the table: Select All Shown, Mark as Reviewed (and Reset Review when a ticked role was marked) | 44 px high | BRV-11, BRV-12 |
| Roles view | Tick column and a Review column | Review chip: Not Reviewed, Reviewed, Waiting for Page Check | BRV-10, BRV-11 |
| Rules view | The right-hand cluster is the new `SelectionBar`; Mark as Reviewed and Reset Review beside Send Selected | Select All Shown 149, Send Selected 238, Mark as Reviewed 153 | BRV-15 |
| Rules view | A review chip beside each statement (and no column of its own) | Statement column 410 px | A column of its own took 169 px and left the statement 263 px |
| Rules view | Sent rules can be ticked | | BRV-15 (review applies to sent rules too) |
| Dialogs and toasts | Two confirm dialogs and toasts with Undo | Dialog size not measured | BRV-04, BRV-13, UIR-02 |

Screens opened and compared in the built-in browser: Matrix toolbar, the Accept All Shown dialog, the toast with Undo, the Roles view (nothing ticked, 43 ticked, the dialog, the toast), the Rules view. **Not opened in the browser:** the frozen-baseline look (the test copy was a draft), an error toast, the phone width, and the `SelectionBar` states on the catalogue page (covered by the catalogue test, not seen). Marking in the Rules view was not run on the real data (only the Roles view and the Matrix were), and the Details panel open at 1440 wraps the Matrix toolbar's Key to a second line, as it already did for the Rules filters.

## Checks run (sanity, as asked; not the full gate)

- Backend: 22 tests in `tests/backend/test_bulk_review.py` (dry run equals the real run and writes nothing; Low inferred skipped; a letter a check rejected is never accepted; waiting for a page check skipped and lifted when the page was checked; repeat changes nothing; one history entry per unit; Undo puts back exactly those; unknown row or letter refused with nothing changed; frozen refuses every path including the dry run; Stated Only; roles and rules marking; HTTP: Origin refusal and plain refusals); the route-list pins in `test_loopback_guard.py`; 169 findings and loopback tests; `ruff`, `ruff format`, `mypy` strict clean.
- Front end: `eslint`, `tsc`, Prettier, the style check, and Vitest for `src/screens/Discover`, `src/ui` and `src/screens/catalogue`: 73 files, 1,007 tests, and the findings folder again after the last change (92). New: `AcceptShown.test.tsx` (12), `MarkReviewed.test.tsx` (9), `SelectionBar.test.tsx`, with axe.
- **Not run:** the full gate (`scripts/check.ps1`), the golden tests, the rest of the pytest and Vitest suites. One pytest failure, `test_eval_discover_synthetic.py::test_V4...`, already fails on master.
- Reviewer: `code-reviewer` ran on this branch. Fixed: a unit that cites an evidence unit that cannot be found is no longer lifted when another cited unit is checked (test added); a person-rejected unit is counted as rejected and not as "already reviewed"; a refusal from the review module becomes a plain 409, not a 500; the dialog says "that no check rejected" (the server skips only rejected and unchecked-page units); no Undo is offered when the real run changed nothing; the evidence units are read only for the Roles tab and the bulk calls (not for every single-letter edit); the result's action is typed. Tests added for reset leaving edited and rejected units alone, accept skipping them, a rejected role and a rejected rule, and the dry run equal to the real run in every count (25 backend tests now).
- Reviewer findings not acted on, said here: the dialog does not repeat how many ticked roles or rules the filters hide (the bar above it does); `reviewVariant` still reads the server's label words; the atomicity of a failed write is not tested (one `replace_units` call under the lock); `spec-conformance` was not run.
- Differences found by the reviewer and not in the table above: the button has no count ("Accept All Shown (n)" of the change request, BRV-01) because a count needs a server call for every keystroke of the search; the Review filter of BRV-14 is not built.

## Open items

1. Designer approval of the new elements (the button, the bars, the Review column and chips, the dialogs).
2. Spec lines for DIS-26 and DIS-27 (section 7 of the change request) are still to be edited by a person.
3. 25 roles and 140 rules wait for page checks; marking them needs those pages checked first (or review by page, not built).
4. Decide whether to merge. Roles and rules marked in the app are not shown in downloads (not built).

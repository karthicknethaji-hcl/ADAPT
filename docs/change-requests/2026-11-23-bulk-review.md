# Bulk review in Roles and RACI: change request and plan, 23 Nov 2026

**Status: proposal. Nothing is built. Waiting for Nethaji's approval and the decisions in section 8.**
**Asked by:** Nethaji, 23 Nov 2026 ("there is not an easy way to review / approve all the roles in one go"); he asked for both options in the prototype and said "do both".
**Labels:** [F] fact read from the code or the stored data | [P] proposal, not agreed | [A] assumption to confirm | [U] unknown.
**Requirement IDs:** `BRV-nn` are new and local to this file (as `UIR-nn` were). Commits name the BRV ID and the spec ID it changes. **This file does not edit any spec**; section 7 lists the spec lines a person would change if the proposal is accepted.

## 1. The problem [F]

On the Roles and RACI tab of an initiative with 58 steps, 68 roles, 567 rules and 100 letters:
- **Matrix:** a person reviews one letter at a time (Accept, Reject, Reset) or marks one flagged row reviewed. There is no bulk action. "Needs Review (42)" counts rows flagged No A or Joint A that nobody marked reviewed, plus rows with a low-confidence inferred letter.
- **Roles:** there is nothing to review. The status chip on a role is computed from Frame and the documents (`framed_found` and so on), not a review. DIS-26 defines no review state for roles.
- **Rules:** a person can select all shown rules and send them to requirements (DIS-28). There is no accept.
- **Approve Baseline** does not depend on any of this: it blocks only on image-read steps still awaiting a spot-check (`discover/approve.py`).
- Stored data: every role, rule, signature line and letter is `not_reviewed`. 25 roles, 140 rules and 52 signature lines carry `vision_spot_check_pending` (they rest on image-read pages nobody has checked); of the 100 letters, 1 is pending and 1 is rejected by a check.

## 2. What already exists and is reused [F]

- Every stored unit already has `review` (`not_reviewed`, `accepted`, `edited`, `rejected`), `reviewed_by`, `reviewed_at` and a history. `app/services/review.py` has `accept`, `reject`, `reset` for any unit. It refuses to accept a unit a verifier rejected. **No data-model change is needed** for either option.
- `findings_service.review_cell` accepts, rejects or resets one cell's letters under the initiative lock; `set_row_reviewed` marks a row; `send_many_to_requirements` is the pattern for a bulk call with a result of `sent` and `already`.
- Front end: `DataTable` has a `selection` prop (used by Rules), `ConfirmDialog`, `Checkbox`, `LinkButton`, `Chip`, `FilterChips`, toasts with Undo.
- "Mark This Page as Checked" exists for image-read evidence units (`discover/page_check.py`, DIS-15).

## 3. Option 1: Matrix, "Accept All Shown" (BRV-01 to BRV-06)

Needs **no spec change** (DIS-25 already lets a person accept a letter; this accepts many). It is the recommended first slice.

- **BRV-01 The button.** In the Matrix toolbar after Review Next: `Accept All Shown (n)`, secondary style (the Matrix keeps no primary button: Approve Baseline is the one primary in the view). `n` is the number of letters the button would accept now, from the rows the filters show (search, Stated Only, Needs Review). Disabled with the frozen sentence as its tooltip when the baseline is approved.
- **BRV-02 What it accepts.** A letter is accepted when: its check did not reject it, it does not wait for an image spot-check, it is not an inferred letter with low confidence that needs review, and it is not already accepted or edited. Stated and confident inferred letters qualify.
- **BRV-03 What it never does.** It does not mark any row reviewed. A row flagged No A or Joint A keeps its flag and its open item (Role Gap, DIS-30): the gap is a decision for a person, and the spec says a conflict is never resolved silently (DIS-29). So "Needs Review" falls only by the rows that had a low-confidence letter; the flagged rows stay until someone decides.
- **BRV-04 The dialog.** Pressing the button opens a `ConfirmDialog` before anything is written. Its counts come from the server (a dry run), not from the screen: "Accept N letters?", then lines: will accept N; skipped, low confidence M (Review Next); skipped, waiting for a page check K; left open, R rows flagged. Buttons: Cancel, `Accept N letters`. Nothing is selected by default; the focus starts on Cancel.
- **BRV-05 The result.** One toast: "Accepted N letters." with Undo (stays until used or dismissed, as UIR-02 says for toasts with Undo). Undo resets exactly the letters this action accepted and nothing else.
- **BRV-06 One write, one history.** The server accepts all qualifying letters in one write under the initiative lock; each unit gets its own history entry ("accept", actor `local`); a failure leaves nothing changed; asking again changes nothing (idempotent).

**Backend** (`discover/findings_service.py`, `findings_edits.py`, `routes/discover_findings.py`, `findings_schemas.py`):
- `POST /api/initiatives/{id}/discover/raci/review-shown` with `{row_ids: [...], action: "accept" | "reset", unit_ids?: [...], dry_run: bool}`. The client sends the ids of the rows it shows; the server decides which letters qualify and returns `{accepted: [...unit ids], skipped_low: n, skipped_pending: n, skipped_other: n, rows_left_flagged: n}`. With `dry_run` it writes nothing. `reset` with `unit_ids` is the Undo.
- A pure function `accept_shown(cells, row_ids, clock)` in `findings_edits.py` (same input, same output; no clock reads inside).

**Front end** (`RolesTab.tsx`, `rolesModel.ts`, `api/discover*.ts`): the button, the dialog body (a `DetailList` with `Chip`s), the toast. **No new library component.**

## 4. Option 2: Roles and Rules, select and "Mark as Reviewed" (BRV-10 to BRV-18)

Needs a **spec change** (section 7): DIS-26 and DIS-27 would gain a review state. Do not build before it is approved.

- **BRV-10 Review state on a role and a rule.** `review` (from the unit) is shown as a column "Review" with a chip: Not reviewed, Reviewed, or Waiting for page check. The existing "Status" chip on a role is a different thing and stays.
- **BRV-11 Selecting.** A checkbox column, a header checkbox for the rows shown, and "Select All N Shown" (the same text and behaviour as the Rules view has today for sending). Rows that cannot be marked (waiting for a page check, rejected by a check, already reviewed) have a disabled checkbox and say why in their label. Selection survives filter changes and says how many are hidden by the filters (as Rules does).
- **BRV-12 The bar.** When something is selected: "N selected, M hidden by the filters", Clear Selection, and `Mark as Reviewed`. Reviewed rows get `Undo`: `Reset Review` for selected reviewed rows.
- **BRV-13 The dialog.** `Mark N roles as reviewed?` with the same server-counted lines as BRV-04 (will mark, skipped waiting for a page check, skipped rejected). Marking a role reviewed accepts the role unit only; it does not change its rules, letters or responsibilities.
- **BRV-14 Filter.** A "Review" filter: All, Not reviewed, Reviewed.
- **BRV-15 Rules.** The same bar and dialog on the Rules view, next to "Send Selected to Requirements" (the two actions share the selection). A rule sent to requirements and a rule marked reviewed are independent.
- **BRV-16 Signature lines** are not listed on their own screen, so they get no control.
- **BRV-17 Approval is unchanged.** Approve Baseline does not require reviews. [P] The footer line may say "N roles and M rules not reviewed" without blocking (decision D2).
- **BRV-18 Undo and history** as BRV-05 and BRV-06.

**Backend:** `POST .../discover/roles/review` and `POST .../discover/rules/review` with `{ids, action, dry_run}`; `RoleOut` and `RuleOut` gain `review`, `review_label` and `can_review`. Reuses `review.accept` and `review.reset`.

**Front end:** the Roles and Rules tables (`RolesTab.tsx`; the file is already large, so the Roles view and the Rules view move into their own files first, a no-behaviour-change step). **One new library component:** `SelectionBar` (the pattern the Rules view has inline today, lifted so Roles and Rules share it: the third use of the pattern is the abstraction point). It needs a catalogue entry in every state and Designer approval: none selected (not drawn), some selected, all shown selected, some hidden by filters, busy, frozen (disabled with reason).

## 5. Risks and unknowns

- **R1 [U, must be checked first]: do roles and rules leave "waiting for a page check"?** Mark This Page as Checked changes the evidence units; a step recomputes from them, but a stored role or rule keeps the `vision_spot_check_pending` it was given at extraction. If they do not recompute, 25 roles and 140 rules could never be marked reviewed. Slice 2 starts by reading the code and writing a test; if they do not recompute, the role and rule read gets an "effective verification" taken from its cited units (as steps do). This also decides whether Option 2 helps for image-read pages at all.
- **R2: a bulk accept feels like approval.** The dialog states what is skipped; the toast has Undo; flagged rows stay flagged. Nothing here reduces what Approve Baseline checks.
- **R3: concurrency.** The new calls take the same initiative lock as the existing edits and refuse when the baseline is frozen (`_ensure_editable`).
- **R4: the prototype draws none of this.** CLAUDE.md: a pattern the prototype lacks is built as a library component with its catalogue entry and **needs Designer approval as a deviation**, listed with its reason in the prototype-comparison file.
- **R5: the toolbar is crowded.** At 1440 px the Matrix toolbar (three views, search, three buttons, Key) fits one row with the new button; below that it wraps. Checked in the built-in browser at 1440 x 960 and noted in the comparison file.

## 6. Slices, tests, checks

| Slice | What | Needs approval of |
|---|---|---|
| 1 | Option 1, backend and front end | this plan, D1, D3 |
| 2 | Move Roles and Rules views into their own files; R1 check; role review (backend, `SelectionBar`, Roles view) | the spec change, D2, D3 |
| 3 | Rules review on the same bar | slice 2 |

Each slice, as CLAUDE.md asks: its own branch from master; plan first (this file is the plan); tests that name the story ID (pytest for the pure function and the API: the dry run equals the real run, every skip rule, a frozen baseline refuses, a repeat changes nothing, Undo restores exactly the units, one history entry per unit; Vitest and Testing Library with axe for the button, dialog and bar, including keyboard and screen-reader labels); `scripts/check.ps1` green with `GOLDEN_REQUIRED=1` once; `/code-review` and the `code-reviewer` and `spec-conformance` subagents; fidelity: every state opened in the built-in browser at 1440 x 960 (button, dialog, toast, empty selection, some, all, hidden by filters, frozen, busy, error) with a `docs/checks/<slice>-prototype-comparison.md` listing the measured values and every difference with its reason. A screen that cannot be opened is said so and the slice is not done.

## 7. Spec lines that would change if Option 2 is accepted (not edited here)

- 05 DIS-26 (Roles): add the Review column, selection and Mark as Reviewed.
- 05 DIS-27 (Rules): add the same, beside Send to requirements (DIS-28).
- 05 D4 story: add acceptance lines for BRV-10 to BRV-18.
- Option 1 adds one sentence to DIS-25 ("Accept All Shown") and DIS-23 (the toolbar).

## 8. Decisions needed from Nethaji

- **D1 Flagged rows.** Recommended: Accept All Shown never marks a flagged row reviewed (BRV-03). Alternative: a second, separate action "Mark Shown Rows Reviewed" with a required note. It would clear the 42 count but not the gaps, which is why I do not recommend it.
- **D2 Approve Baseline.** Recommended: no block; optionally a count in the footer.
- **D3 Designer.** The button, dialog, `SelectionBar` and the Review column are not in the prototype.
- **D4 Order.** Recommended: slice 1 now, slices 2 and 3 after the spec change.
- **D5 Undo.** Recommended: toast Undo stays until used (UIR-02).

## 9. Not planned

Review by source page (one check clears every role, rule and signature line from that page): worth doing only if R1 shows roles and rules do not recompute, and it would sit with DIS-15. Reviewed state in downloads: not included.

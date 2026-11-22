# M6a Discover II (the three tabs on reference data): build record, decisions, proposed spec changes

**Date:** 22 Nov 2026 | **Branch:** `m6-discover-findings`, cut from `master` at `e932998` (M5 committed, tree clean). Local only; nothing is pushed or merged. | **Status:** M6a built and checked by its author. **Not signed off by a human.** M6b and M6c are not started; this stops here for approval.
The plan and its approval amendments are in the chat of 22 Nov. This file does not repeat them; it records what was built, what was decided without a spec line, what the specs should say, and what is open.

## 1. What M6a is, and what each output is

No model runs in M6a. Every output below is **Deterministic**: code reads stored units and records and computes the result. No output is Gen AI, an Augmented LLM workflow or Agentic, and none is called validated.

| Output | Kind | Where |
| --- | --- | --- |
| Roles and RACI: rows, cells, flags (No A, Joint A, No Role), the coverage counts and sentence, needs-review, role counts and status, rules, recorded conflicts | Deterministic | `roles_read.py` |
| Map vs Evidence: the status of each capability from the evidence units placed on it; Steps Outside the Map | Deterministic | `coverage_read.py` |
| Gaps and Questions: open items from four sources, workshop questions, ordering | Deterministic | `gaps_read.py` |
| Cell review and edit, row reviewed, question edits, Send to Requirements stub | Deterministic (a person's change, kept with its history) | `findings_edits.py`, `findings_service.py` |

## 2. Files

**Backend, new:** `backend/discover/findings_schemas.py`, `source_roles.py`, `roles_read.py`, `coverage_read.py`, `gaps_read.py`, `findings_edits.py`, `findings_service.py`, `backend/app/routes/discover_findings.py`.
**Backend, changed:** `backend/app/main.py` (wires the service and the router), `backend/discover/service.py` (a public `computed_items`), `backend/discover/approve.py` (see decision 14).
**Frontend, new:** `src/api/discoverFindings.ts`; `src/screens/Discover/findings/` (`RolesTab`, `RolesDetails`, `CoverageTab`, `GapsTab`, `rolesModel`, `useLoaded`, a stylesheet and `FindingsTabs.test.tsx`); library parts `RaciLetter`, `RaciMatrix`, `AccountableBar`, `OpenItemRow`, `QuestionCard`, `CoverageList`, `FilterBar` with their catalogue entries (`entries/findings.tsx`); `src/test/findingsFixtures.ts`.
**Frontend, changed:** `FindingsScreen.tsx` (three real tabs, no Solution Options), `discoverModel.ts`, `Initiative/pages.ts` (the pending tab pages are gone), `StepBadge`, `RowButton`, `Icon`, `FilterBar`, `tokens.json`, `client.ts` (a PUT method), the `DiscoverPage` tests.
**Docs:** `docs/checks/M6-prototype-comparison.md`; this file.
**Tests, new:** `tests/backend/test_findings_roles.py`, `test_findings_coverage_gaps.py`, `test_findings_api.py`, `test_findings_golden.py`, `findings_support.py`.
**Not touched:** `prompts/`, the specs, the rail, the Approve wording.

## 3. Decisions taken [P] (none is agreed until Nethaji says so)

1. **As-Is sources of the reference initiative.** Its sources carry no role in the loaded data, so the roles of spec 10 section 4 are a constant (`source_roles.py`): 1A, CW, HW, CS As-Is; QA Reference; 1C, SWIFT Target; BRIEF Brief. That gives the 311 as-is units of R3. A live source uses its record's role.
2. **A matrix row is a RACI row, not a step.** The reference holds 111 RACI rows (93 steps and 18 control paths); the sentence counts rows ("52 of 111 rows have one Accountable role"). A row links to a step only where the record names one.
3. **Flags are computed from the letters.** No letter: No Role. Letters but no A: No A. Two or more roles with an A: Joint A. A rejected letter does not count. On the real file the computed counts equal the recorded flags: 49 No A, 3 Joint A, 7 No Role (golden test).
4. **A row needs review** when it is flagged and no person marked it reviewed, or it holds an Inferred letter at Low confidence that no person reviewed. The "reviewed" mark is a record (`raci_row_reviews`), with who and when.
5. **Editing a cell.** The person names the letters the cell should hold and a reason. A letter taken away is rejected with the reason (it stays on file, struck through, and stops counting). A letter added is a new unit: basis "Added by you", provenance Manual. Letters a verifier rejected cannot be edited back.
6. **One Role Gap item** (`RG-001`) for all rows with no A or no role, as the prototype draws it. A Joint A row creates no item (Nethaji, Q1).
7. **Role Conflicts.** The reference keeps its 15 recorded conflicts with their interpretations. A live initiative says "Not evaluated in live runs. Joint accountability is flagged in the matrix." (Q1). `p07.derive_open_items` is not edited.
8. **Workshop questions** are one clarification entity with a namespace (DIS-35): the 55 recorded Q, OQ and RQ questions keep their ids; a question made here is `WQ-001` and so on, namespace W. A question made from an item takes the item's recorded question, else the item's own title. A recorded question can be edited and moved but not removed. Editing keeps the original in history with the reason "Edited in Gaps and Questions".
9. **Priority of a computed item is Not recorded**; "Add All High Priority" adds only items recorded as High and says how many were added.
10. **Send to Requirements is a stub** in the shape of spec 06 5.2 (now read in full): `REQ-001`, `description`, `sources` [{kind rule, id}], `must_have` `proposed_yes`/`proposed_no` (null when the flag is Unsure or absent), the rule's criteria and trigger words kept in `must_have_detail` and still proposed, `fit_gap.disposition` null (the screen says "Not recorded"). A rule is sent once. The id format follows spec 06's own example, so it is no longer provisional, but spec 06 marks the record [P].
11. **Map vs Evidence levels.** Groups are the map's level 2, rows level 3; a unit placed on a level 4 capability counts on its level 3 parent and is named in Details. A node's number is its id. A step count is Not recorded where the steps cite no units (the reference).
12. **Role status wording** is computed: "Named in Frame, Confirmed", "Named in Frame, Not Found in Documents", "Found in Documents" (Frame names matched on exact text).
13. **The live "Extract Roles, Rules and RACI" button** is drawn, disabled, with the reason (the process map is not built yet, or extraction is not built in this version). M6b builds the run.
14. **The version record no longer names Solution Options, and no longer says the three tabs are "not built".** `approve.NOT_BUILT` listed Solution Options (a pointer to it inside Discover) and said of the other three "not built in this version". It now lists Roles and RACI, Map vs Evidence and Gaps and Questions with the words "not frozen in this version" (they are built, and the approved baseline does not freeze them). A part the analysis did not finish still reads "not built in this version". Tests that read the text were changed to match. This changes M5 behaviour that Nethaji's scope decision implies and he did not name; please confirm.
15. **`AccountableBar` is a separate component** (the plan said a fourth part of `CoverageBar`).
16. **The tabs read through their own service** (`FindingsService`) and one lock per initiative; every change goes through the Process Map's `ensure_editable`, so a frozen baseline refuses all of them with the one sentence.
17. **Probe tooling, not committed:** a scratch backend copy of the reference data and a second dev server were used for the browser check, and a temporary `vite.probe.config.ts`, removed afterwards.

## 4. Spec change list (proposed; the specs were not edited)

| Spec | Change | Why |
| --- | --- | --- |
| 05 DIS-17 | The list "Steps Outside the Map" is built in M6 with Map vs Evidence (DIS-31), not M5 | The prototype draws it on that tab (M5 plan section 10) |
| 05 section 4 (5.1) | "No new component is proposed" is wrong: RaciMatrix, RaciLetter, AccountableBar, OpenItemRow, QuestionCard, CoverageList and FilterBar are new library parts | The prototype draws patterns the library lacked |
| 05 DIS-36 and story D7; the Solution Options tab in section 2 and DIS-38 | Move to Design (M7); Discover has five fewer words about it. Spec 06 DSV-03 ("No, Suggest Options shows the suggestions from Solution Options, DIS-36"), spec 02 4.2 (`p09.suggest_targets`) and spec 09 (M6 row, D7) point at DIS-36 and need the same move | Nethaji: target state is chosen in Design |
| 05 DIS-29, DIS-30, DIS-42 and story D4 | A live run does not create Role Conflict items; a Joint A row is a matrix flag only; the live Conflicts section reads "Not evaluated in live runs. Joint accountability is flagged in the matrix." The reference keeps its recorded conflicts | Nethaji, Q1. DIS-42 says code computes Role Conflict and spec 02 says `p07.derive_open_items` finds them; neither exists |
| 05 DIS-21 | Rows are RACI rows (a row names a step only when the source does) | Spec 10 loads 111 rows against 90 steps |
| 05 DIS-37 | The wording of what an approval freezes no longer lists Solution Options | Decision 14 |
| 05 5.2 | State the review rule of decision 4 and the coverage rule as built (the units counted are As-Is, not rejected; Not Evidenced when none) | They were proposals |
| 05 DIS-28, 06 DSV-16 | Send to Requirements makes a stub in the shape of 06 5.2, once per rule; Send All Must-Have is not built | Nethaji |
| 09 (M6 row, 4.1) and README | M6 is three tabs; Solution Options is in M7. M6's verifier list is 20 (see section 6), not 28 | Nethaji |
| 02 4.3 | The verifier table has none of the 20 M6 names yet; M6b adds them | Planned |

## 5. Tests and checks run (measured)

| Check | Result |
| --- | --- |
| `ruff check .`, `ruff format --check .`, `mypy` (strict) | passed after the last edit (255 source files) |
| `pytest tests/backend/test_findings_*.py` | 68 tests, all pass (the first 54, plus 14 review-fix tests; one more is in the verifier file). The full gate ran on the final tree: every step passed, 32 golden tests ran and 0 were skipped; the one ruff line-length failure it showed was fixed after, and ruff, format and mypy pass again |
| Golden, `GOLDEN_REQUIRED=1`, real file | 6 passed: 49 No A, 3 Joint A, 7 No Role; 234 letters (200 stated, 34 inferred; R 142, A 58, C 3, I 31); 24 roles; 23 rules; 15 conflicts; 311 as-is units; 27 differences and 22 documents not supplied; 55 recorded questions |
| Vitest, `src/screens/Discover/findings` and `DiscoverPage.test.tsx` | 90 passed (35 new) |
| Vitest, catalogue | 18 passed |
| ESLint, tsc, Prettier, style check (tokens in sync) | passed after the last edit |
| Full gate `scripts/check.ps1` with goldens | see the report at the stop; a first run found one test that assumed four not-built items (fixed) |
| Fidelity at 1440 x 960 | `docs/checks/M6-prototype-comparison.md` |

## 6. M6b: the verifier list, reconciled

The plan said 28; its list summed to 24; without Solution Options it is **20**, from the prompts' own `meta.json`:
- `p08.extract_roles`: `role_named_in_unit`, `signature_unit_is_field`, `no_silent_merge`.
- `p08.assign_raci` and `p12.refine_roles`: `a_trigger_allowed`, `c_and_i_are_inferred`, `inferred_has_verb`, `verb_is_substring_of_cited_unit`, `every_step_has_a_row`, `role_in_list`.
- `p08.extract_rules` and `p12.refine_roles`: `statement_is_substring_of_cited_unit`, `must_have_has_criteria`, `trigger_words_in_unit`, `condition_in_unit`, `actor_in_list`, `type_in_profile_list`, `verify_externally_follows_unit`.
- `p12.refine_questions`: `duplicate_check`, `unit_ids_exist`.
- `p07.draft_workshop_questions` (not wired in M6): `every_selected_item_covered`, `duplicate_of_resolves`. Not in M6 unless Nethaji says so.
`trigger_words_in_unit` is shared with `p10.*` (M7).

## 8. The two reviews of M6a and what became of each finding

`code-reviewer` and `spec-conformance` ran on the working tree (read only). Both are Claude subagents: a second read, not a human review.

| Finding | What was done |
| --- | --- |
| Not Evidenced was shown for every capability on a live initiative before the linking ran | Fixed: a capability has no status and no count ("Not recorded") until the units are placed; no Not Evidenced item is listed then (`computed` flag). Tests: `test_FND06_before_the_linking_...` (3) |
| A priority was made up ("Medium") for a question made from an item with none, and for one added by hand | Fixed: the priority is stored only when High, Medium or Low is recorded or chosen, else none. Tests: `test_FND06_a_question_...` (2) |
| The version record said the three built tabs were "not built in this version" | Fixed: "not frozen in this version" (decision 14) |
| Accept was offered on a cell a person had rejected and always failed; the refusal read "acceptd" | Fixed: accepting counts the letter again (the review module's rule); the words are right. Tests: `test_FND11_...` (2) |
| A cell's Source showed the row's first source; a manual letter could hide the real source | Fixed: the cell shows its own letter's source and location; the row's source comes from counted, non-manual letters |
| `open in Gaps and Questions` left the item selected on every later visit | Fixed (leaving the tab forgets it). Test added |
| Typed question words were lost when the save was refused | Fixed (the box keeps them). Test added |
| `useLoaded` kept the previous initiative's data while the next loaded | Fixed (the page is keyed) |
| Needs Review fell back to `0` | Fixed: "Not recorded" |
| Empty quote or location printed blank | Fixed: "Not recorded" |
| The new route list was missing from the loopback guard's test; a PUT route added a new method | Fixed: the tick route is a POST; the lists name every new route. (The first gate run failed on this.) |
| Text fields had no length limit | Fixed: 5000 characters |
| The Gaps cards did not wrap beside the open panel; the search box, Roles columns, Role Questions rows, headers and the hatch differed without a listed reason | Fixed or listed with a reason in the comparison (rows 30 to 40), or asked as a Designer question |
| The comparison's header claim (149 px, "five lines") and difference 6 were wrong | Corrected |
| Tests missing: computed open items, the linked coverage branch, Reject, Reset and Comment, criteria and trigger words, the Must-Have filter, Authority, Open in Gaps | Added (backend `test_findings_review_fixes.py`, 15; frontend 8) |
| `frontend/vite.probe.config.ts` still in the tree | Removed before the commit |

Not fixed, and why:
- **A 111 x 24 matrix is about 2,600 tab stops** (one per cell). A roving tabindex is the grid pattern; it is a larger change to `RaciMatrix`. Listed for M9 (accessibility hardening) unless Nethaji wants it now.
- **Unticking an item deletes its question, edits included**, and `WQ-` ids can be reused after removing the highest. Asking for confirmation, or never reusing an id, is a choice for Nethaji.
- **A failed re-read after a successful write** keeps the old data with no message beside the toast.
- **Role Questions do not list the 10 recorded RQ questions** (open item 6 above).
- **Unbounded `GET` cost:** the Roles read rebuilds the gaps; measured at 0.6 s on the real data with the gate running; not optimised.
- **Two files in the working tree are not M6a:** `backend/ai/gateway.py` (connection limits), `backend/discover/stage_read.py` and `tests/backend/test_discover_pipeline_read.py` are Nethaji's other thread's uncommitted work in the same checkout. They are not in the M6a commits.

## 9. Sources used, what is missing, assumptions, open items

**Sources used.** CLAUDE.md and `.claude/rules/`; specs 05, 02, 09, 10 in full and 06 in full; the M5 plan and build record; the prototype README, screen index, the screenshots listed in the comparison and the prototype's markup and CSS for the three tabs; the M5 Discover code (`service.py`, `views.py`, `reference_adapter.py`, `map_context.py`, `edit_steps.py`, the review module, the routes, the schemas) and the loader mapping for roles, rows, rules, conflicts, open items and clarifications; the Process Map tab and its Details code.
**Read by search only, to be read in full before M6b:** specs 00, 01, 04, 07; the M2 to M4 records; `docs/checks/M5-prototype-comparison.md`; the Process Map code beyond what is named above.
**Missing.** A live initiative with a built map and extracted roles (none exists until M6b), so the live-only paths are tested by synthetic copies and not opened in a browser. No prototype screenshot of: the Role Conflicts and Role Questions sections, the two-column Gaps tab with the panel closed (read from markup), any empty, loading, error or frozen state.
**Assumptions.** Section 3. In particular decisions 2, 4, 5, 8, 11 and 14 rest on no sentence of a spec.
**Open items for Nethaji.**
1. Decision 14 (the version record no longer lists Solution Options). 
2. The Designer questions in the comparison (header height with long role names; the matrix window at 1280 x 720 with the panel open).
3. Whether a recorded question may be removed (decision 8).
4. Whether Unsure and an unrecorded Must-Have flag should be stored as null on the requirement stub (decision 10).
5. A Role Gap item is one item for 56 rows (decision 6); the prototype draws it so, but the Gaps list then cannot say which row each question is about except in its Details.
6. The recorded RQ role questions appear in Workshop Questions (55 in all) but not in the Role Questions list of the Rules view, which lists Role Gap and Role Conflict items as the prototype does.
7. M5 test file `test_discover_pages.py` failed `mypy --strict` at the base commit (four untyped PyMuPDF calls added in `d3f20c9`); four `type: ignore` comments were added so the gate runs. No behaviour changed.

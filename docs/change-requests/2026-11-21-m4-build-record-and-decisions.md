# M4 Frame: build record, review findings and what became of each

**Date:** 21 Nov 2026 | **Branch:** `m4a-frame` (M4a and M4b are committed here in separate commits because the two share files: the service, the routes, the schemas, the API module and the map review) | **Status:** Built, gate run, reviewed twice, findings fixed or listed. **Not signed off by a human.** Built while Nethaji was away, on his instruction to decide as his digital twin and to close every finding. Nothing was pushed and no remote exists.

## 1. What was built

| Slice | What | Commits |
|---|---|---|
| 1 | The 11 map verifiers, the workbook reader and writer, the map model and store with the reference adapter, the P-04 pipeline, the service and routes | `0fce1a9` |
| 2 to 4 | New Initiative in both modes, the staged generation page, the map review with the Details panel, direct changes, the baseline, the next version, the Excel download; the library parts they need | `a0c149a`, `42280a1` |
| 5 (M4b) | Refine with AI: the P-12 pipeline, the chat store, the proposal checks, Apply, Discard and Undo; the `RefineDock` library part wired into the map review; "Ask AI to Refine This" | `f72d601`, `36b03e4` |
| 6 (M4b) | The PDF download (ReportLab, DejaVu Sans), the second format of the Download menu | `f72d601`, `36b03e4` |
| Close | The fixes for the first review and the first conformance check; the comparisons, the checklist and decisions 17 to 28 | `35374db`, `f72d601`, `36b03e4` |

Requirement IDs covered: FRM-01 to FRM-23, AIS-05 to AIS-14, AIS-18, AIS-19, FND-03 to FND-05, FND-17, FND-20, FND-21, REF-09; decisions DR-1 to DR-7; stories F1 to F5, A2, A3, A5, R1, R4, S-F3, S-F6, S-F7, S-F8, H4.

## 2. Sources used

CLAUDE.md and its rules; the execution order; specs 00 to 04, 10 and the Frame parts of 09; the M4 plan, its review decisions and the PDF brief; the prototype's screenshots `04-*` and `05-add-step-form.png`, and its stylesheet read for values; the shape of the reference initiative in `reference/seed` and, through the golden tests only, the real reference file in `engagements/basf-ptw/` (counts and structure; no BASF text was copied anywhere).

## 3. The first review: what was found and what became of it

The first code review (`73c7485..42280a1`) and conformance check each found problems. Each is listed with its fix and the test that pins it.

| Finding | Fix | Test |
|---|---|---|
| B1 The comparison was not committed and some forms were never opened | The comparison and the checklist are committed; the Add Below, Add a Group, Edit, Move and Remove forms and the remove dialog were opened and measured | `docs/checks/M4a-prototype-comparison.md` section 5 |
| M1 Import kept a map that failed the structure check, then refused every edit | `FrameService.read_import` runs the structure check; a three-level model is refused with the reason | `test_F3_a_model_with_three_levels_is_refused...`, API test |
| M2 Import work unbounded, on the event loop, parsed up to three times | Single pass over the cells, a 200 000 cell cap, `run_in_threadpool`, one parse per request | `test_F3_a_stray_cell_far_to_the_right...`, `..._more_cells_than_the_cap...`, `..._does_not_parse_the_file_again` |
| M3 A schema-misfit unit was dropped silently | The run fails when any proposed item is dropped; the saving stage never writes over an existing map | `test_F2_a_unit_that_does_not_fit_fails_the_run...`, `..._a_map_that_appeared_while_the_run_was_going...` |
| M4 The top level could not be reached | `Add Group` on a group; the top level has no row, as the prototype draws it; renaming it is not offered (decision 24) | `F4, FRM-17: the top level has no row...` |
| M5 Focus lost after Details-panel actions | Focus enters a form, returns to "Change This Item", goes to the tree after a removal and to the page title after Confirm | five focus tests in `FramePage.test.tsx` |
| M6 No Frame Help copy | `useHelp` and the Frame Help (describe, generating, review) | `FND-04` tests in `AppShell.test.tsx` and `FramePage.test.tsx` |
| Minor 1 `state()` could show "Cancelled" after a success | The run is read before the map | by construction; the read order is documented in the code |
| Minor 2 Stale answers and a missed poll | `refresh` drops old answers, one failed read keeps the state, polling continues, the page is keyed by initiative | `A3, S-F7: one missed read...` |
| Minor 3 Claims that outlive a change | Counts note, basis words and the framework line follow the data | `frameModel.test.ts`, `FND-13` test |
| Minor 4 "marked stale" and "1 evidence units" | "lists as stale", singular and plural (decision 27) | `test_FRM19_one_dependent_unit...` |
| Minor 5 Framework "why" not shown | Shown after the framework line | `frameModel.test.ts` |
| Minor 6 Ids with a slash | Refused at import with the reason | `test_F3_an_id_the_address_of_an_edit_cannot_carry...` |
| Minor 7 Filename decoded twice | Decoded once | `test_F3_a_file_name_with_a_percent_sign...` |
| Minor 8 Write order | The map and its log commit together and restore on failure; a version record is replaced by label | `test_S_F6_...` (three tests) |
| Minor 9 Retry had no busy guard | A second click is ignored | `A4: a second click on Retry...` |
| Minor 10 Pressed pill had no non-colour cue | Heavier lower edge, token `shadow-pressed` | the catalogue's Button states |
| Minor 11 KPI heuristic limits | Stated in Help; both test tables pin the false positives; ASCII digits on both sides | `test_F1_...`, `kpi.test.ts` |
| Minor 12 Synthetic seeds read as supplied | Left as is, listed (decision 26) | none |
| Minor 13 Smaller items | Docstring corrected; no id reuse; the saving guard; `pip-audit` was run by the PDF engineer on the full dependency set and found nothing in the app's packages | `test_FRM17_the_id_of_a_removed_item...` |
| Conformance 3 Nothing is marked stale | Reworded to "lists as stale"; nothing is written to loaded data | wording tests |
| Conformance 4 Run counts not shown | Passed to the card; a count not known says "Not recorded" | `A3, AIS-11` test |
| Conformance 5 No toast for direct changes | A toast per kept change | `F4, FND-05` tests |
| Conformance 6 The confirm-time guard was not tested | A planted fault: a stored map with no level 4 cannot be confirmed | `test_DR3_confirming_a_stored_map_that_breaks...` |
| Conformance 7 Size warnings and flags | Decision 11 stands (warnings are for the reviewer, never shown); the warning is tested; the gateway already lists embedded-instruction flags on the run | `test_AIS06_a_map_outside_the_review_bounds...` |
| Conformance 8 Contract strings | Aligned or listed in the comparison with a reason | the comparison, section 3 |
| Conformance 9 Form placement | The form replaces the body and retitles the header, as the prototype's form does | `F4, FRM-17: a form takes the place of the body...` |
| Conformance 10 Panel label | Kept as M1 built it; spec change note in the comparison | the comparison, section 3 |
| Conformance 11 Removed items not visible | A non-goal; the history holds them | the comparison, section 3 |
| Conformance 12 Home opens the Overview stub | Left as HOM-09 says; an open question for Nethaji (decision 25) | none |
| Conformance 14 and 15 Story IDs, S-F6, actor, event loop | Added; the shared actor constant; the routes run in the thread pool | the tests above |

## 3a. The second review and conformance check (of the M4b code and the first fixes)

Gate on a clean worktree of `9d27b82`: every step passed (1 570 backend tests, 932 front-end tests, 24 golden tests ran and none were skipped). The two reviewers then found more; each is closed as follows.

| Finding | What became of it | Test |
|---|---|---|
| Conformance 1 and code review 1: Live badge missing on live content | The Refine panel carries Live; a supplied map shows Live once Refine has added items; the reference map keeps Reference run (decision 29, change request) | `test_S_F3_a_supplied_map_has_no_badge_until...`, `FND-07, A5: the open Refine panel says Live` |
| Conformance 2: `.env.example` allowed live AI on the reference data | Now false, with the reason; a change request asks Nethaji to record D1 | `docs/change-requests/2026-11-21-live-ai-on-reference-data-and-spec-change-notes.md` |
| Conformance 3: "All states opened" was not true | The failed, cancelled, refused, no-longer-fits, applied-without-Undo and reference-refusal states were opened and measured; the section is retitled and says what was not opened | `M4b-prototype-comparison.md` section 5 |
| Conformance 4: the PDF brief was approved by Claude Code | Left for Nethaji (decision 16); listed below | none |
| Conformance 5 and 6: no toast and no focus after Apply, Discard, Undo | A toast each; focus goes to Undo or the card | `FND-05, A5: %s says what happened in a toast`, `FND-17, A5: after Apply focus moves to Undo` |
| Conformance 7, 10, 11, 12: spec change notes and the stale M4a rows | The change request lists seven notes; the M4a rows are marked superseded | the change request, the comparisons |
| Conformance 8: Retry used the current scope | Retry sends the request as first sent, with its scope | `FRM-16: Retry asks the same of the same part of the map...` |
| Conformance 9: no screen test for "Refined" | A screen test: after Apply the row reads Refined | `F4, FRM-16: after Apply the item reads Refined on the map` |
| Conformance 13: composer differences | The disabled arrow is listed with its rule and left for the Designer; the focus ring is the prototype's (an edge and a ring) | `M4b-prototype-comparison.md` |
| Conformance (M4a closure): size warnings and notes never shown | The generator's notes and an import's warnings are shown; size warnings stay unshown (decision 11, recorded in the comparison) | `FRM-22, AIS-06: the generator's notes...`, `FRM-08: the warnings of an import...` |
| Conformance (M4a closure): generate Help untested, story IDs, threadpool untested | Help test added; 33 Refine and 3 PDF test names carry a story ID; a test proves the check runs off the event loop | `FND-04, A4: Help on a failed generation...`, `test_F3_the_workbook_check_runs_off_the_event_loop` |
| Code review 2: split and merge cards hid deletions | The card says how many existing items below the targets will be removed, counted by code | `test_A5_a_split_or_merge_card_says...` |
| Code review 3 and 4: a failed confirm left a false baseline; a failed restore was silent | The version record is taken back; a failed restore is logged | `test_S_F6_a_confirm_whose_log_cannot_be_written...`, `test_S_F6_a_restore_that_also_fails_is_logged...` |
| Code review 5: a pasted no-break space blocked Refine | Whitespace of any kind is a space | `test_A5_a_request_with_a_pasted_no_break_space...` |
| Code review 6: Retry wiped the draft; double presses | Retry keeps the draft; one press acts once | `FRM-16: Retry does not wipe...`, `A5: a double press on Apply acts once` |
| Code review 7: Escape in the remove dialog closed the form | The dialog's Escape closes only the dialog | `F4, FND-17: Escape in the remove confirmation...` |
| Code review 8: PDF metadata date, scripts needing shaping | The date is a decision (33); Hebrew, Arabic and the like are replaced and counted | `test_F5_FRM21_a_name_in_a_script_that_needs_shaping...` |
| Code review 9: hex written twice | Guards: the PDF colours equal the navy and panel-border tokens; the pressed shadow draws the purple token | `test_FND18_the_pdf_colours...`, `FND-18: the pressed shadow...` |
| Code review 10: heavy state reads | The change log is read once per state and the suggestions are cached | by construction; the existing state tests |
| Code review 11: a PDF failure was a bare 500 | "The PDF could not be made. Nothing was changed..." | `test_A4_a_pdf_that_cannot_be_laid_out...` |
| Code review 12: ids `.` and `..` | Refused at import | `test_F3_an_id_that_is_a_dot_segment...` |
| Code review 13: request text unescaped; the comment about review findings | A closing tag in the request already stops it (the prompt loader; an existing test); the comment now says the finding is recorded on the run | `test_A5_AIS18_a_request_that_carries_a_closing_tag...` |
| Code review 14: the saving guard was not atomic | The guard takes the service lock | by construction; `test_F2_a_map_that_appeared_while_the_run_was_going...` |
| Code review 15: dead code, a detached comment, Help copy | `useFrame.replace` removed, the comment moved, Help names Refine and the PDF | the Help tests |

## 3b. The third review (of the second round of fixes)

| Finding | What became of it | Test |
|---|---|---|
| Major 1: the one-press guard was released before the screen read the new state | Held until the read finishes | `A5: a second press while the screen is still reading the new state...` |
| Major 2: a split or merge card's removal count went stale; duplicate targets undercounted | A waiting card is described from the current map; Apply and Discard store the words decided on; targets are counted once | `test_A5_a_waiting_merge_card_follows_the_map...`, `test_A5_a_merge_that_names_the_same_target_twice...` |
| Major 3: downloads said "Not applicable" and "imported as given" for a map with live items | The badge and the band follow the screen | `test_S_F3_a_download_of_a_supplied_map_that_holds_live_items...` |
| Major 4: the lock test proved nothing; the suggestions cache and the single read were untested | A spy lock shows the run's thread takes the service lock; tests for the cache, a first failure and the single read | `test_F2_the_saving_step_takes_the_service_lock...`, `test_A5_the_suggested_requests_are_read_once...`, `test_S_F6_the_state_reads_the_change_log_once` |
| Minor 5: a live rename or move keeps origin supplied | Listed: the signal is "generated nodes exist"; a rename only is not detected (decision 29 and the change request) | none |
| Minor 6: the PDF notice and the BOM | "cannot be drawn in this PDF"; U+FEFF is not replaced | the PDF notice tests |
| Minor 7: the PDF failure left nothing to debug | The traceback is logged at debug level | none |
| Minor 8: a failed version take-back was reported as a map failure | Its own message | `test_A4_a_failure_to_take_back_the_version_record...` |
| Minor 9: zero-width characters refused a request | Dropped | `test_A5_zero_width_characters_pasted_with_a_request...` |
| Minor 10: the Apply toast named Refined for a removal | "Applied. The change is logged." | the toast test |
| Minor 11: Retry lost its scope | Retry uses the last request made here; after a reload the scope on screen | `FRM-16: Retry asks the same of the same part of the map...` |
| Minor 12: a reply failing the term check has no marker | Decision 40 | none |
| Minor 13: `.env` is true on this machine | Reported plainly in the change request; `.env` untouched (decision 45) | none |
| Minor 14: only `..` was tested | `.` too | `test_F3_a_single_dot_is_refused...` |
| Minor 15: focus pulled back after a decision; Discard untested | Focus moves only when it was on the card; a Discard test | `FND-17, A5: after Discard focus moves to the card...` |

## 4. Open items for Nethaji

1. Confirm or change decisions 1 to 45 in section 9 of the build plan. Each is reversible. Decision 16 (the PDF brief, approved by Claude Code in your place) is the one the plan says you approve before the PDF is merged.
2. Record D1 (live AI on the BASF reference data): see `2026-11-21-live-ai-on-reference-data-and-spec-change-notes.md`, which also lists seven spec change notes.
3. Decision 25: until M8, "Open" on an initiative with a map lands on the Overview stub. Do you want the next-action link to go to its phase until then?
4. The Details panel keeps its M1 name "Details of the selected item"; the specs call it "Evidence panel". One of the two should change.
5. The Designer's review of the two comparison files, the catalogue page and the screens, as the rules ask. Everything here was opened and measured by Claude Code, not by a person.
6. D1 is not recorded, so `LIVE_AI_ON_REFERENCE_DATA` stays false: Refine and Generate refuse on the reference initiative. The live Refine path was tested with recorded replies only.
7. `p12.refine_map` v2 should name its `forbidden_terms` in the prompt's meta; the product's default list applies until it does. Prompts are not changed by Claude Code (rule 5a).
8. `p04` names the verifier `parent_exists_one_level_up` and `p12.refine_map` names `parents_exist_one_level_up`: one check under two names. The registry accepts both; the change request to unify them in a later prompt version is in the plan review decisions.

## 5. Not done, and why

- A person has not looked at any screen. The fidelity check is Claude Code's, with measured values.
- No live Refine reply was seen. One live `p04` run on synthetic input was made earlier, as the plan allows.
- The PDF pages were checked as images by the engineer who built it and by tests, not in the browser pane, which cannot open a local PDF.

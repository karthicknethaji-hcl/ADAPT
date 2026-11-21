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

## 4. Open items for Nethaji

1. Confirm or change decisions 1 to 28 in section 9 of the build plan. Each is reversible.
2. Decision 25: until M8, "Open" on an initiative with a map lands on the Overview stub. Do you want the next-action link to go to its phase until then?
3. The Details panel keeps its M1 name "Details of the selected item"; the specs call it "Evidence panel". One of the two should change.
4. The Designer's review of the two comparison files, the catalogue page and the screens, as the rules ask. Everything here was opened and measured by Claude Code, not by a person.
5. D1 is not recorded, so `LIVE_AI_ON_REFERENCE_DATA` stays false: Refine and Generate refuse on the reference initiative. The live Refine path was tested with recorded replies only.
6. `p12.refine_map` v2 should name its `forbidden_terms` in the prompt's meta; the product's default list applies until it does. Prompts are not changed by Claude Code (rule 5a).
7. `p04` names the verifier `parent_exists_one_level_up` and `p12.refine_map` names `parents_exist_one_level_up`: one check under two names. The registry accepts both; the change request to unify them in a later prompt version is in the plan review decisions.

## 5. Not done, and why

- A person has not looked at any screen. The fidelity check is Claude Code's, with measured values.
- No live Refine reply was seen. One live `p04` run on synthetic input was made earlier, as the plan allows.
- The PDF pages were checked as images by the engineer who built it and by tests, not in the browser pane, which cannot open a local PDF.

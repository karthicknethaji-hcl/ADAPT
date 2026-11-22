# M7 Design and validate: decisions and deviations

**Date:** 22 Nov 2026 | **Branch:** `m7-design-validate` (a git worktree beside the main checkout; see section 1) | **Status:** built unattended on Nethaji's instruction of 22 Nov 2026 ("execute the entire M7 in one unattended run"). Not signed off by a human. Nothing is merged and nothing is pushed.

**Labels:** [F] fact from a named source | [P] proposal, taken by me, not agreed | [U] unknown.

**How a choice was made** (Nethaji's rule 2): (1) his message, (2) the specs, (3) the approved prototype where the specs are silent on layout, (4) the approved plan. Where none settled it, the smallest reversible choice, logged below with how to undo it. Each decision names the requirement it serves.

## 1. Where the work lives, and the other thread

- **A worktree, not the main checkout.** `C:\Karthick Nethaji\Claude\Projects\Blueprint Studio` holds another thread's uncommitted M6 work on `master` (batching of the roles, rules and RACI extraction: `backend/discover/batching.py`, `extract_progress.py`, `stage_batches.py`, changes in `stage_rules.py`, `stage_raci.py`, `extract_*`, `config.py`, `main.py`, `.env.example` and tests). Switching branches in that folder would have carried that work onto my branch or put their commits on mine. So M7 is built in `..\Blueprint Studio M7`, cut from `master` at `46a041e`. `engagements`, `data`, `reference\seed` and `frontend\node_modules` are junctions to the main checkout's folders (the same files, nothing copied).
- **"Account for any additional code changes from the M6 thread".** M7 does not change the extraction. Its only contact with that code is `backend/app/main.py` (the thread edits the `DiscoverService(...)` call; M7 adds the Design wiring lower down) and `tests/backend/helpers.py` (not touched by M7). If that work lands on `master` before you merge, `git merge master` into this branch conflicts only in `main.py`, and the resolution is to keep both. At the end of the run I check `master`'s head, and the final report says whether it moved and what I did.
- **Never merged, never pushed.** Tags `m7a-done`, `m7b-done`, `m7c-done` mark the end of each slice.

## 2. What I read before M7b (sequence step 1)

Read in full: spec 00 (solution document v0.5), spec 07, the M3 build record and the M4 build record. Read in part: the M4 plan and plan-review records (their decision lists), the two M2 records (sections that touch Design, Home progress and stored kinds, by search), and `docs/checks/M5-prototype-comparison.md` (its rules RD-1 to RD-6, its method and the first regions; the tool cut its output at 34 KB, so the lower rows were not read).

What they changed (and what they did not):
- **Nothing in them changes an M7 requirement.** Spec 00's language guard applies: the product says "model-proposed, script-verified, human-approved", never "validated" or "AI generated"; no screen or file of M7 says either. Spec 07 (RDM-02) maps dispositions to Deliver columns: M7 stores the five words exactly as spec 06 writes them, so M8 can map them.
- **M3:** `RunContext.render` refuses a prompt that names an unbuilt verifier before the call, so every verifier a Design prompt names is built (section 6). The Cancel button's look is a known open question (kept).
- **M4:** the Live chip is gone from every screen (decision 49); no Design screen has one. The seven spec change notes and the `LIVE_AI_ON_REFERENCE_DATA` switch stay as they are.
- **M5 comparison:** the recurring reasons RD-1 (controls 44 px), RD-3 (text 12 px), RD-4 (nearest token), RD-5 (badge after the status chip, no Live chip), RD-6 ("Not recorded") are the ones M7's comparison uses, with the same numbering.

## 3. Decisions (each with the reason and how to undo it)

| # | Decision | Serves | Why | How to undo |
|---|---|---|---|---|
| 1 | M7 is built in a sibling worktree | rule 1 | The other thread works in the main checkout | `git worktree remove "..\Blueprint Studio M7"` after merging; the branch stays |
| 2 | The target is saved with `POST`, not `PUT` | DSV-04 | A new HTTP method would change the loopback guard's pinned set and CORS (M6a's note: "a PUT route added a new method") | Change the route and the guard test's list |
| 3 | Target documents are their own collection: `target_sources` (ids T1, T2, ...), `target_pages`, `target_page_text`, `target_state`, units of kind `target_unit` | DSV-05, DSV-06; amendment D | The as-is `sources` records, their fingerprint, the as-is totals (R3 = 311) and every M5 and M6 read stay as they were; adding a target document cannot mark an approved Discover stale or hit "documents cannot change after the map is built" | Merge the collection into `sources` (needs M5 changes: not recommended) |
| 4 | Target documents are read by Discover's own two stages (`read_documents`, `extract_units`) through `design.target_store.TargetStore`, a `DiscoverStore` that renames four record names and one unit kind | DSV-05, AIS-15, AIS-16; amendment D | No reading code is duplicated and no M5 code changes; the prompts already split non-As-Is sources (p03 rule 8) | Replace `TargetStore` with a copy of the stages |
| 5 | A Discover source whose role a person set to Target, and the reference initiative's recorded 1C and SWIFT, also count as target documents, with their stored units (25 for 1C) | REF-07, DSV-06 | Units that already exist are never read again (amendment E) | Drop the two readers in `design.documents` |
| 6 | The line is the requirement's own field `fit_gap`; its id is the requirement's number (REQ-002 has FG-002) | DSV-09, DSV-15, spec 06 5.2 | The record shape the spec shows; deleting a requirement removes its line with it | Split into two kinds |
| 7 | Delete keeps the requirement as a hidden tombstone (`deleted: true`, `sources` emptied, history kept) | DSV-15; G18 | A requirement id is never used again; M6's "a rule is sent once" frees the rule because the tombstone no longer lists it; M6 code is untouched | A real delete needs M6's `next_id` to remember a high-water mark |
| 8 | A fit-gap question is its own unit kind `fitgap_question` (FQ-001 ...), not a clarification unit | DSV-10, DSV-22 | The Gaps tab reads the clarification list and the M6 order record; adding a namespace would change M6 behaviour (rule 3). The question is on the line, in Details and in the version record | Add namespace `F` to `gaps_read` and move the units (spec change list) |
| 9 | A fit with no cited unit is saved "Added by you" with its evidence "Not recorded"; only Unsupported needs a verified quote | DSV-10, DSV-14; G6 | Spec 06 5.4 and DSV-10 name only Unsupported; the p12 prompt says an unsupported-by-evidence change is shown as "Added by you" | Require a quote for every fit (one line in `lines._new_line`) |
| 10 | A person can cite only a target unit; the same checks as the model's run (`trigger_words_in_unit`, negation, gap type) run over the edit | DSV-10, DSV-14 | One rule for both | none needed |
| 11 | The gate (DSV-19) also refuses when no target was chosen, no requirement exists, a run is going, or the fit-gap was never made | DSV-19 | Otherwise a set of requirements with no Must-Have would confirm with nothing evidenced | Remove the last two checks in `confirm.blocker` |
| 12 | Version labels use Discover's rule (0.1, then one more than the highest); the helpers are written in `design.confirm`, not shared with `discover.approve` | DSV-19, FRM-18 | Discover's code stays untouched (rule 3); two uses, not three | Share them when a third use appears |
| 13 | Stale: Discover's version moved since the run, or the target changed after it | spec 06 5.5, FRM-19 | The two upstream changes the spec names | Add reasons in `DesignService._stale` |
| 14 | Home: `target_chosen` = a profile exists; `fit_gap_reviewed` = a version was confirmed | spec 03 chain | `progress.py` already named both facts and said M7 would wire them | Remove the two lines in `InitiativeService._facts` |
| 15 | No "Add Requirement" by hand and no "promote a step"; no change to the step Details | amendment A | Requirements come from rules only (Nethaji's earlier decision) | Deferred spec item, section 9 |
| 16 | "Generated <date>, run <id>" on the Fit-Gap tab where lines were produced live; "no model run" after the deterministic path; run provenance Automated; no Live chip | amendment B; decision 49 | Honest labelling inside a Reference-run initiative | none needed |
| 17 | With no target document, Run Fit-Gap makes no run and no model call: every line without a person's edit is Not Evidenced with a question (Deterministic). The requirement text (`Needed`) is then not written: it needs the model | amendment C | Quoted DSV-19: *"The Design and validate gate ("requirements and fit confirmed") freezes a version with a version record, as in spec 04 (FRM-18). It is blocked while any Must-Have requirement has no recorded disposition."* Not Evidenced is a recorded disposition, so the gate does not block, and no conflict with DSV-19 exists. A conflict does exist with V2 ("every disposition reads Not Evidenced") only in wording: it is what is built | Require documents before confirming |
| 18 | The reading stage is skipped when there is nothing to read of Design's own, or the units already exist | amendment E | The reference has 25 units | none |
| 19 | One rule is one requirement; a draft reply that combines rules is not applied, and its reason becomes a question on each requirement; the `Needed` text of such a requirement stays "Not recorded" | Q2 | Nethaji's answer | Allow the merge: new requirement units replace the stubs (needs a tombstone rule per stub) |
| 20 | A reference rule has recorded quotes, not unit ids. The draft prompt is given each quote as an entry `<rule>.ev-<n>` with the source and place the record gives; `unit_ids` in the reply must be those ids | DSV-21, DSV-08 | The prompt's schema needs at least one unit id and the reference rules carry none | A prompt version that allows an empty list (section 7) |
| 21 | A rule's actors are given to the model by role name, and a name in the statement is traced to the rule's text and the role names | DSV-21 | The ids are not words the sources use | none |
| 22 | A line the verifiers reject becomes Not Evidenced with a question, its `rejected_reason` and the model's `proposed_disposition` kept; a batch that fails all three asks leaves its lines "Not recorded" with the reason and the run ends failed with Retry | amendment F; DSV-10; FND-10 | A false reject can never crash a run or drop a requirement silently | none |
| 23 | Batches: 30 requirements per text call, 20 per classification call; the classification gets every target unit, up to 300,000 characters; beyond that the search is partial and every Not Evidenced line says so | DSV-20 | Operational values, not measured [U] | The constants in `design.fitgap_run` |
| 24 | Stage timeouts: reading 1,800 s, writing the text 600 s, classifying 1,200 s, suggesting 300 s; checked before each call and batch; a call already on its way is not recalled | amendment G | Operational values, not measured [U] | The constants in `design.timing` |
| 25 | A run started after a finished run redoes the classification of every line a person has not edited, and writes text only for requirements that have none; `from_stage` redoes from that stage; Retry after a failure runs only unfinished stages | amendment G | The stages are independent and each can be retried | none |
| 26 | The sample (DSV-23, Q3): every fifth line with a recorded disposition in id order, plus every Unsupported line; chosen by code; the screen says "Selected by code" and "Reviewer agreement: Not recorded" | Q3; amendment H | Minimum, Deterministic; no reviewer controls | none |
| 27 | Suggestions: the model is given the map's levels 2 and 3 and findings built by code (keys in `design.suggest_run`); a category or product that fails a check is left out and listed on the run; a pick is "<category>.<product>"; a category-only entry cannot be the target; a picked product's "Where It Stands" is stored as not recorded, its deployment as Not Decided when the model said Varies or Not known | DSV-03, DSV-04; G1, G16 | DSV-02 needs a vendor and a product; the person has not said where it stands | none |
| 28 | A requirement picked up after the run reads "Not recorded" until the next run; it does not make the fit-gap stale | spec 06 5.5 | Spec lists upstream baseline changes only | none |
| 29 | Migration Blocker is a gap type in the enum, the edit select and the filter; it is listed as a deliberate difference from the prototype | Q1 | Nethaji's decision | Remove it from `design.models.GAP_TYPES` and the two selects |
| 30 | The phase of the units the reading stores stays "discover" (M5's value); a question unit has phase "design" | FND-09 | M5's stage writes it | none |
| 31 | Refine (M7c): seven operations as the prompt names them; a reword changes the Needed text (the drafting rules are the Needed text's rules); a proposal's unused fields must be null and a needed field present (rejected under `schema_valid`); the scope is the lines FG-001 ... or all; a proposal is rejected when it names a line outside the scope | AIS-18, AIS-19; DSV-14, DSV-21 | The M6c rules, applied to the fit-gap | Ship disabled: `design.refine.ENABLED = False` (routes absent, no dock) |
| 32 | A recheck is applied by starting a one-line run of the same stages (reading and text skipped, the generation record left as it was); it is not an edit and is not undone; a line a person edited is not rechecked | G9 | A recheck makes a new classification; a restore would be a second, different change | Undo by restoring the line's earlier unit (needs a snapshot at Apply) |
| 33 | Undo of a Refine apply is allowed only while the requirements (and the questions, when the change touched them) are exactly as the Apply left them | AIS-18 | The M6c rule: a later change ends Undo for the earlier one | none |
| 34 | A failed second run never takes away what the first made: a line that already has a disposition keeps it when its batch fails; only a line with none says why it has none; the generation record stays the first run's until a run finishes | AIS-12; amendment F | Self-review finding F1 | none |
| 35 | A Retry after a failed fresh run carries on with the same redo (`design_state.redo`), so it classifies again; the redo is cleared when the classification finishes | AIS-13 | Self-review finding F1 follow-up | none |
| 36 | The gate's sentence shown in the foot has no "Nothing was changed." tail; the 409 a press gets keeps it | FND-13 | A hint read before pressing is not a refusal | `_shown` in `design.service` |
| 37 | The Refine conversation is read again when the version is confirmed or opened again | FND-13, AIS-18 | Apply must be off the moment the version is frozen | The `watch` argument of `useDesignRefine` |
| 38 | The shared `FilterBar` gained an optional `chips` slot and `FileDrop` draws nothing for an empty description; both are additive and their old states are in the catalogue | FND-20 | The two library parts needed them | Revert the two files; the two Design screens would then draw their own |
| 39 | A stage's timeout is checked before each call and batch. Discover's two reading stages (which M5 owns) are not interrupted inside; Cancel is heard in them at their own checkpoints | amendment G | M5 code is untouched (rule 3) | none |
| 40 | The frontend of M7 was built by a delegated agent from the visual contract, in this branch and (for the Refine dock) in a second worktree merged back (`m7c-dock`); every line of it was run through the gate and the browser pass here | rule 1 | Parallel work | none |
| 41 | **Fit-Gap tab, after Nethaji's review of 22 Nov 2026:** the main panel holds the table and nothing above it. The blue frozen note, the amber note ("Fit-gap for ... Not Evidenced ... Unsupported") and the "Generated <date>, run <id>" line are gone; "Open Version 0.2" is a secondary button in the foot beside "Continue to Decide" (the foot already says the version is frozen); the amber partial-search note stays, and shows only when the search was partial. The filter row is one line down to 1280 px of screen: compact chips (8 px at the sides, 4 px between, the count without brackets), the search box takes what is left (96 to 200 px), the gap type select is at most 168 px, and "n of N lines" and Clear Filters moved to a line under the table | Nethaji's review; DSV-18 (partial note kept), DSV-19, DSV-23; supersedes decisions 15, 16 and the "Open Version" part of 19 in the comparison file | Review | Put the three notes back in `FitGapStep.tsx`; drop `compact` from `FilterBar` and `FilterChips` in `FitGapTab.tsx` |

## 4. Deviations from the approved plan

- **Slices and commits.** One batch of backend work per commit as planned; the Design frontend (screens, API module, two library parts, catalogue entries) was built by a delegated agent in parallel with the M7b backend, then reviewed here.
- **V15 and the step Details change were removed** (amendment A). V7's enabled button with no document stays.
- **Suggest Options is a button, not a radio click** (V5), as planned; with the switch off the plain refusal shows beside it.
- **The Details panel** carries a "Cite target unit" select and a "Words that show it" field so Unsupported can be saved by hand with a quote (V12, DSV-10).

## 5. Blockers (an M7 item that could not be done without changing M5 or M6)

None so far. Items left out by instruction are in section 9.

## 6. The reconciled verifier list (G7)

The prompts name 28 distinct verifier names across the four Design prompts. Of those, 12 existed; 16 are new (in `backend/ai/verifiers/design_fitgap.py` and `design_requirements.py`), and one more (`units_are_target_only_for_dispositions`) is added with M7c.

| Prompt | Names | Built before M7 | New in M7 |
|---|---|---|---|
| `p09.suggest_targets` | schema_valid, id_resolves, forbidden_terms_absent, driven_by_keys_exist, unsure_products_are_category_only, vendor_and_product_together, product_order_is_alphabetical | schema_valid, id_resolves, forbidden_terms_absent | the four others |
| `p10.draft_requirements` | schema_valid, id_resolves, rules_accounted, statement_words_trace_to_rules, scope_scan, no_silent_merge | schema_valid, id_resolves, no_silent_merge (Discover's roles version; the Design one has the same name and its own claim shape) | rules_accounted, statement_words_trace_to_rules, scope_scan |
| `p10.classify_fit_gap` | schema_valid, id_resolves, every_requirement_has_an_item, one_item_per_requirement, units_are_target_only, trigger_words_in_unit, unsupported_has_explicit_quote, unsupported_trigger_is_negative, not_evidenced_cites_nothing, not_evidenced_has_question, gap_type_matches_disposition, search_partial_follows_coverage | schema_valid, id_resolves, trigger_words_in_unit (Discover's rules version; the Design one has the same name) | the other nine |
| `p12.refine_fitgap` | schema_valid, targets_within_scope, id_resolves, units_are_target_only_for_dispositions, trigger_words_in_unit, unsupported_has_explicit_quote, statement_words_trace_to_rules, evidence_unit_exists_if_present, forbidden_terms_absent | all except two | units_are_target_only_for_dispositions (M7c) |

**The definitions are [P] (amendment F)** and are in the modules' headers:
- `unsupported_trigger_is_negative` and the negation list, `statement_words_trace_to_rules` (the form "The process requires that ..." and the capital-letter and number trace) and `product_order_is_alphabetical` are **English only**.
- On text in another language none of the negation words is found, so an Unsupported line cannot pass and becomes Not Evidenced with a question; a statement in another language fails the form and its `Needed` text stays "Not recorded". Both are tested (`test_the_negation_check_is_english_only_and_fails_safe...`, `test_F_a_statement_in_another_language...`): nothing crashes and nothing is dropped silently.
- `gap_type_matches_disposition`: None goes with Standard Fit, Configurable and Not Evidenced and with nothing else.
- `scope_scan`: the excluded-terms list plus the vendor and product words of the chosen target.

## 7. Prompt and schema mismatches, and the prompt changes I would propose (nothing in `prompts/` was edited)

Rule: where a prompt and its schema disagree, I build to the schema and reject non-conforming replies.

1. `p10.draft_requirements` requires `unit_ids` with at least one id for every requirement, and the reference rules carry quotes and no unit ids. Built around it (decision 20). **Proposed v2:** allow an empty list, or say the evidence entries may be recorded quotes named `<rule>.ev-<n>`.
2. `p10.draft_requirements` writes one `statement`; the spec has three columns. The statement is the **Needed** text; **Description** is the requirement's own words (the rule's label) and **Today** is the rule's exact quote. **Proposed:** say so in the prompt.
3. `p09.suggest_targets` forbids the whole words "top", "version", "release", "best", "cost" and others in any text the model writes. A harmless "release" in a fit line fails the whole product. Left as written.
4. `p09` takes `findings_json` "built by code" but defines no keys; the keys are mine (G16).
5. `p10.classify_fit_gap` and `p12.refine_fitgap` name Migration Blocker; Nethaji's Q1 answer makes it a real gap type.
6. `p12.refine_fitgap` has `request_recheck` (see M7c).

## 8. Spec change list (the specs were not edited)

1. **06 DSV-03 and DIS-36/D7 (05), 02 4.2 (`p09`), 09 (M6 row):** Solution Options is in Design; suggestions are chosen at "No, Suggest Options"; the heading is "Suggested solutions", not "Recommended products".
2. **06 §5.1:** components are `RadioCardGroup` and `FilterChips` (new library parts), not `SegmentedControl` for the two choices.
3. **06 DSV-08:** requirements come from rules only; by hand and by promoting a step are deferred (section 9). Q2: one rule is one requirement, nothing is merged.
4. **06 DSV-11 and DSV-14:** Migration Blocker is a gap type (a deliberate difference from the prototype); the Details panel has a Reason field and a Cite target unit field.
5. **06 DSV-16:** the count of requirements and of those with a disposition are shown apart: "10 requirements, 4 with a disposition".
6. **06 DSV-19:** with no target document the fit-gap is made without a model and Not Evidenced counts as recorded; the gate also needs a target, a requirement and a fit-gap that was made.
7. **06 DSV-20 to DSV-23 have no story:** tests are named `V3b` to `V3e` here; spec 06 section 4 should list them.
8. **06 DSV-23 (Q3):** a deterministic sample and the line "Reviewer agreement: Not recorded"; no reviewer controls yet.
9. **06 5.5 and DSV-10:** the question a Not Evidenced line adds is a `fitgap_question`; it should become a namespace of the one clarification entity (05 DIS-35).
10. **02 4.3:** 16 new verifier names (section 6), 17 with M7c; `trigger_words_in_unit` and `no_silent_merge` exist in two modules.
11. **02 (runs):** per-stage timing and timeout are recorded in the design state under the run id, not in the run record (the record's shape is M3's).

## 9. Deferred spec items (amendment A)

- **DSV-08, "A requirement can also be added by hand, or a step can be promoted to a requirement by the user with one click, with no model involved":** not built. Requirements come from rules only. No "Add Requirement" button, no "Send to Requirements" on a step, no change to the Process Map's step Details.

## 10. Self-review log (the loop after each slice; two fix passes at most)

| # | Finding | What was done |
|---|---|---|
| F1 | A failed second run set every line back to "Not recorded" and lost the first run's result | Fixed (decision 34, 35); test `test_F_a_failed_second_run_keeps_what_the_first_made...` |
| F2 | The foot read "... Nothing was changed." before any press | Fixed (decision 36) |
| F3 | The reading stage said "No target document was added in Design" on the reference, which has recorded documents with units | Fixed: "The target units already exist, so nothing was read." |
| F4 | After Confirm the Refine card still offered Apply | Fixed (decision 37) |
| F5 | The recheck card read "pages.. This makes" (two full stops) | Fixed |
| F6 | The table has no minimum width | Not fixed: no token; listed for the Designer (comparison, difference 10) |
| F7 | The "Cite target unit" select lists every target unit | Not fixed: fine for 25 units; a search is needed at scale |
| F8 | History shows which fields changed, not the old and new values | Not fixed: the values are in the unit's history (backend); the panel shows names. Listed |
| F9 | Step 3 cannot be opened before a target exists and the fit-gap ran, so Requirements cannot be viewed early | Not fixed: a step rule of the agent's; listed |
| F10 | A pick of a suggestion saves the target at once, so arrow keys through the cards save one target per press | Not fixed: the brief said a pick saves; listed |

States walked in the browser and by test: see `docs/checks/M7-prototype-comparison.md`.

## 11. Assumptions and open items

Assumptions are the [P] rows of section 3. Open items are in the final report and in section 10 (F6 to F10).

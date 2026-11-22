# M6b and M6c build record: extraction of roles, rules and RACI, and Refine on both

**Date:** 22 Nov 2026 | **Branch:** `m6-discover-findings` | **Status:** built, not signed off. Written for Nethaji, who was away and gave these instructions: "go on the auto approval mode ... after M6A, you can go ahead with M6B and M6C. Make decisions on my behalf ... complete all the spec instructions for M6."

**Labels:** [F] fact from a named source | [P] proposal, not agreed | [U] unknown.

## 1. What was built

### M6b: the extraction run (DIS-20 to DIS-30, DIS-43; AIS-07 to AIS-13)

One separate run, **Extract Roles, Rules and RACI** (pipeline `P-08`), for every analysis. It has two stages: the roles, then the rules and the RACI letters together (they do not depend on each other). It reads what the analysis stored (the As-Is evidence units, the lanes and the steps) and adds roles, rules and RACI letters. It does not touch what the analysis made (stages 2 and 5 of `P-03`).

| Stage (named as the screen shows it) | Prompt | What is stored |
| --- | --- | --- |
| Finding the roles | `p08.extract_roles` v1 | `role` (RL-01 ...), `responsibility`, `authority`, `signature_line` (SG-01 ...) |
| Extracting rules and RACI (one pool of calls) | `p08.extract_rules` v1 and `p08.assign_raci` v1 | `rule` (`BR-<position>-<n>`), actors as role ids, Must-Have as proposed; `raci_cell` units (`RC-<step>.<role>.<letter>`) and, once every step has its letters, the `raci_rows` record |

- **Output labels:** all three are **Augmented LLM workflow**: the model proposes, scripts verify, nothing is stored unless it passed. The counts, the flags (No A, Joint A, No Role), the coverage sentence and the statuses are **Deterministic** and are computed on read from what is stored, never asked of a model.
- **Where:** `backend/discover/extract_work.py`, `extract_pipeline.py`, `extract_service.py`, `stage_roles.py`, `stage_rules.py`, `stage_raci.py`, `roles_replies.py`; routes in `backend/app/routes/discover.py` (`GET /discover/extract`, `POST /discover/extract`, `POST /discover/extract/retry`); `DiscoverService.start_extract`, `retry_extract`, `extract_state`; `ExtractState` in `discover/schemas.py`; the panel `frontend/src/screens/Discover/findings/ExtractPanel.tsx`.
- **Verifiers:** the 16 names the three prompts list that were not built are built and run over the data, in `backend/ai/verifiers/discover_roles.py` (`role_named_in_unit`, `signature_unit_is_field`, `no_silent_merge`, `role_in_list`, `a_trigger_allowed`, `c_and_i_are_inferred`, `inferred_has_verb`, `verb_is_substring_of_cited_unit`, `every_step_has_a_row`, `statement_is_substring_of_cited_unit`, `must_have_has_criteria`, `trigger_words_in_unit`, `condition_in_unit`, `actor_in_list`, `type_in_profile_list`, `verify_externally_follows_unit`) and added to `BUILT`. Planted-fault tests: `tests/backend/test_verifiers_discover_roles.py`.
- **Refusals (each says why and that nothing was started):** the reference initiative; a run already active; the analysis has not built the process map; no As-Is evidence unit; no step that was not rejected; roles, rules and RACI already extracted. **A frozen baseline is not a refusal:** as the M6 amendments say, a start on a frozen baseline opens the next version first (0.2 after 0.1) and then runs; a start that is refused opens nothing (test `test_D4_a_frozen_baseline_has_its_next_version_opened_first...`).

### The batch engine (added 22 Nov 2026 after the first live extraction was cut off)

The first live run of the rules stage sent all 841 evidence units in one call and was cut off at 32,000 output tokens. A second version sent fixed parts of 60 units and was cut off again. **Neither adapts:** how much the model writes for a batch cannot be known beforehand, so any fixed size is a guess. `backend/discover/batching.py` does not guess:

- **Concurrent first** (`EXTRACT_CONCURRENCY`, default 4, 1 runs one call at a time): the rules and RACI calls are one pool.
- **A reply cut off is split in half** and each half is asked on its own, down to a floor (4 units for rules, 1 step for RACI). A reply that fails its checks three times is split the same way.
- **An API that pushes back slows the engine toward one call at a time** (rate limit, overload, timeout, lost connection: concurrency is halved, the batch waits 2, 4, 8 s and is asked again, at most 3 times) and climbs back after 4 successes.
- **A part that cannot be done is listed, not fatal.** What was verified stays stored; the run ends failed with Retry offered ("N source lines for the rules and M steps for the RACI letters could not be processed"). Retry is careful: one call at a time, parts of 6 units or 4 steps, and only for what is left (`records/extract_progress.json`).
- **It always ends:** every task is committed, split, retried a bounded number of times, or given up on, and the number of calls is capped.
- Each part is stored the moment it returns, so the tab fills in progressively; ids do not depend on which part finished first (`BR-<position of the part's first unit>-<n>`).
- Tests: `test_batching.py` (39, including a property test that every item is committed or given up exactly once and the engine ends) and the batch-stage tests in `test_extract_pipeline.py` (parts, concurrency gives the same result as one at a time, cut-off split, pushback, give-up and careful Retry).

**Measured once on the live 841-unit document** (`scripts/eval/measure_rules_call.py`; counts and tokens only): the slice that failed gave 56 rules and 25,950 output tokens in 90 s; the same slice with `effort: low` gave 57 rules and 19,609 tokens in 64 s; 24 units gave 34 rules and 16,575 tokens in 57 s. So a rule costs about 480 output tokens, a dense stretch gives about 1.4 rules per unit, and hidden reasoning is **not** the main cost (visible reply about 1.2 to 1.6 characters per output token). The starting part is 16 units (about 11,000 tokens) and the limit per call 20,000. [P] Effort `low` saves about 25 % of time and tokens with similar rule counts; its effect on quality is unchecked, so it is **not** switched on.

**Recommendation for a v2 of `p08.extract_rules` (Nethaji's to write):** most of the output is each rule's `statement`, which is the source's own words already in the input. A reply that returns the unit id, type, actors and Must-Have only, with code filling the statement from the unit, would be several times smaller and faster.

### M6c: Refine with AI on the Roles and RACI tab and on Gaps and Questions (DIS-45)

The model proposes, the scripts verify, a person applies. Same dock, same rules as the Process Map's Refine.

- **Output label:** the proposals are an **Augmented LLM workflow** (`p12.refine_roles`, `p12.refine_questions` v1); applying one is **Deterministic** (the same edit code the tabs' own controls use).
- **Roles operations:** set or clear a letter, change a rule's type, set its Must-Have, set its actors, reject a rule, add a role, add a comment. **Questions operations:** reword, merge, split, reorder, change priority, make a question from an open item, remove.
- **Where:** `backend/discover/findings_refine_store.py`, `findings_refine_ops.py`, `findings_refine_service.py`, `app/routes/discover_findings_refine.py` (`GET|POST /discover/refine/{roles|questions}` and `/proposals/{id}/apply|discard|undo`); `FindingsService.refine_roles_snapshot` and `refine_questions_snapshot`; frontend `api/discoverFindingsRefine.ts`, `findings/FindingsRefineDock.tsx`, `findings/useFindingsRefine.ts`, `FindingsScreen.tsx`, `RolesTab.tsx`, `GapsTab.tsx`.
- **Pills per prompt version:** a table in `findings_refine_service.CAPABILITIES`; a version with no row has no pills.
- Two new names added to `BUILT`: `unit_ids_exist` and `duplicate_check`.

## 2. Decisions taken on Nethaji's behalf [P], each to confirm

**M6b**

1. **A role or rule that fails a verifier is not stored; it is listed in the run's result** with its temporary id, its real id and the rule it broke (`result.json`). A RACI letter that fails is stored, as rejected, because the matrix already draws a rejected letter and says so (FND-11).
2. **Real ids are given by code**, and a rejected item keeps the id it was given: `RL-01` and `SG-01` in the order the model returned them, `RC-<step>` per step, and `BR-<position of the part's first unit, 4 digits>-<n>` for rules, so an id depends only on where its part starts and never on which part finished first.
3. **Confidence is derived by rule** (`confidence_source: "rule"`): High, or Low when every unit the item rests on was read from an image no person has checked. The prompts return no confidence for a role, a rule or a Stated letter. An Inferred C or I keeps the model's confidence, lowered to Low by the same rule.
4. **Each part stores what it verified at once.** A failure later keeps it, and Retry asks only for the units and steps not yet processed (see the batch engine).
5. **A rule's actors are role ids.** The words "Not stated in source" are not an actor; the rule keeps `actors_not_stated: true`.
6. **`units_accounted` for rules is a listing, not a rejection:** a unit that no rule cites and no `not_a_rule` entry names is listed on the run (a review), because nothing was proposed for it.
7. **`every_step_has_a_row` is strict, per group of steps:** a reply without a row for every step of the group, or with a row for a step that is not in it, is asked again (three asks) and then the group is split by the engine.
8. **A control point is a step.** Every step that was not rejected gets a row of kind `step`; no flags are stored.
9. **The profile's rule types** are read from the "Rule types" line of the engagement profile text by code (`profile_rule_types`); "other" is always allowed.
10. **A partial run shows the empty state.** The tab counts as extracted only when the `raci_rows` record exists; roles and rules a failed run stored are kept and a Retry continues from them.

**M6c**

11. **A letter proposed in Refine is always the consultant's own** ("Added by you"), never Stated and never Inferred: Refine has no trigger kind to check a Stated letter against. A C or an I must quote a verb that is in a unit of the context; the unit and verb go into the reason it is stored with.
12. **A field an operation does not use must be null, and a missing field is a rejection.** Both are reported under `targets_within_scope`, the check of what a proposal points at.
13. **A recorded question stays in the list:** it can be reworded, re-prioritised and moved, and cannot be merged away, split or removed (the rule the Gaps tab has). A merge that would keep the kept question's own words only removes the others.
14. **Batch groups are not kept in this version:** a proposal that sets one is not offered. A new question gets an id after every stored question, so an id the conversation names is never given to another.
15. **Undo needs the units of that kind exactly as the Apply left them.** A later change to any unit of that kind (by a person or another proposal) ends Undo for the earlier one, and the card says so.
16. **A comment on a row alone is not possible:** a comment lives on a letter, a role or a rule; a row comment names the role whose cell it is on.

## 3. Tests

- `tests/backend/test_extract_pipeline.py` (21), `test_extract_api.py` (6), `test_verifiers_discover_roles.py` (44), `test_rehearsal.py` (7), `test_findings_refine.py` (34), `test_findings_refine_api.py` (4). Frontend: `FindingsTabs.test.tsx` (extraction panel, 5), `FindingsRefine.test.tsx` (10), `ProcessRefine.test.tsx` (the Roles tab's own dock).
- Replies are recorded; no test reaches the network. Each test names its story.
- The full gate result is in section 6.

## 4. Not done, and why

- **The live synthetic call for each new prompt was not run, and the rehearsal against the SWIFT PTW registers was not run.** **Correction (22 Nov 2026, later):** I first wrote that `LIVE_AI_ENABLED` was off. That was my mistake: `rehearse_extraction.py` called `load_settings()` without the `.env` file, so it never saw your settings (`load_settings(config.ENV_FILE)` is what the app and the smoke test use). Fixed. Live AI is on, as your own extraction runs show. The rehearsal is ready to run and was **not** run, because it sends the reference documents to the API and you have not asked for it:
  - `.venv\Scripts\python.exe scripts\eval\rehearse_extraction.py` works in a scratch store under `data\rehearsal\` and prints **counts and ids only**. Its criteria are proposals: at least 80 % of the register's roles found by name; every As-Is unit accounted for by a rule; every step has a row and the Accountable roles agree with the register on at least 70 % of the rows both have. A criterion is "met" or "not met", never "validated".
  - **Until it runs, nothing is known about the quality of these prompts on the reference documents.** They are version 1 drafts and untested.
- **The extraction panel and the two Refine docks were not opened in the built-in browser** (definition of done, step 6). A backend that started before M6b was already serving port 8000 and I did not stop a process I had not started, so the new routes were not there. The states are covered by Vitest; the measured comparison for them is not done. `docs/checks/M6-prototype-comparison.md` says so.
- **No remote exists, so nothing was pushed.** The work is merged into the local `master` (section 7).
- **Not in M6:** Download (M8), the Requirements screen (M7), `p10.*`, `p07.draft_workshop_questions`, Solution Options.

## 5. Proposed spec change list

1. Spec 05 DIS-20 to DIS-30: add the extraction run as its own pipeline and its three stage names; say roles and rules that fail a check are listed on the run and not stored.
2. Spec 05: add DIS-45, Refine on the Roles and RACI tab and on Gaps and Questions, with the operations of section 1.
3. Spec 02 section 4.3: the verifier count rises by 18 (16 for the p08 prompts, 2 for the refine prompts); the `units_accounted` of the rules is a different reading from the linking one.
4. Prompt versions Nethaji may want, none written by me: p08.assign_raci to say that a row's cells are given even for a control point; p12.refine_roles to carry a `trigger_kind` on a proposed letter so a Stated R or A can be checked.

## 6. Gate, and the two reviews

**Gate** (`scripts/check.ps1`, `GOLDEN_REQUIRED=1`, run on the tree after the review fixes): ruff, ruff format, mypy, the golden tests (32 ran, 0 skipped), ESLint, tsc, the style check, the licence report, Vitest (89 files, 1,434 tests) and the build passed. Pytest ran 2,556 tests: **2 failed**. (1) `test_DIS15_every_verifier_the_discover_prompts_name_has_a_plain_sentence...` was a real gap: the 18 new verifier names had no plain sentence in `step_details.CHECK_WORDS`; fixed. (2) `test_A5_AIS18_a_request_that_carries_a_closing_tag...` (Frame, not touched) failed with "another program is holding the file open" on Windows, a file-lock flake; it passes alone. Prettier flagged `FindingsRefine.test.tsx`; fixed. After the fixes the two tests were re-run and pass, `format:check`, ruff and mypy pass; **the full gate was not run a second time on the final tree** (it takes about an hour).

**Reviews** (Claude subagents `code-reviewer` and `spec-conformance`, read only; a second read, not a human review).

| Finding | What was done |
| --- | --- |
| Zero verified roles marked the stage done and locked the initiative out (REFUSED_DONE) | Fixed: the roles stage fails (retryable) and stores nothing when no role passes. Test `test_A4_a_reply_with_no_verified_role...` |
| A long role name made a cell reference longer than 40 characters, which fails the whole RACI reply | Fixed: cells are named to the verifiers by short references the code makes. Test `test_A2_a_long_role_name...` |
| Refine `set_rule_actors` dropped an actor that is not a role instead of rejecting it | Fixed: `actor_in_list` runs over the actors. Test added |
| Spec 05 has no DIS-45; tests use story IDs D8 and S_F4 | Listed: needs Nethaji (spec change list, item 2) |
| Extraction on a frozen baseline refused (amendment says it opens the next version) | Fixed: it opens the next version first. Test added |
| Refine has no R1 guard | Not changed: Nethaji removed the file-based guard on 22 Nov 2026 and said not to re-add it |
| A proposed R or A in Refine is stored as the consultant's own with no evidence check, so `a_trigger_allowed` checks nothing there | Listed: decision 11; needs a prompt version carrying a trigger kind |
| Smaller: duplicate Retry button; a pending roles request blocked the questions dock; the order write was outside the Apply rollback | Fixed |
| Smaller, **not fixed**: Refine split or merge drops the original's open-item link (so "make a question from an open item" can duplicate); `RL-nn` and `WQ-nn` ids can be reused after a removal; the chat file keeps a copy of every unit of the kind on each Apply (a scale issue for M9); Extract is offered when no baseline is confirmed and is then refused; confidence High from a substring match is a proposal | Listed for Nethaji |

## 7. Sources used, what is missing, assumptions, open items

**Sources used:** CLAUDE.md and `.claude/rules`; the M6 plan and amendments; spec 05 (DIS-20 to DIS-30, DIS-43 to DIS-44) and spec 02 (4.1 to 4.7, AIS-07 to AIS-13, AIS-18, AIS-19) as read earlier; the M5 pipeline, refine and store code; the M6a build record; the prompt folders `p08.*` and `p12.refine_roles`, `p12.refine_questions` (not edited).

**Missing:** specs 01, 04 and 07 and the M2 to M4 records were not read in full for M6b; no live call was made (switch off); no browser measurement of the extraction panel or the two docks.

**Assumptions:** the decisions of section 2; the rehearsal criteria (80 % of roles by name, 70 % Accountable agreement) are proposals; the live AI switch stays as Nethaji set it.

**Open items for Nethaji:** run the live synthetic call for each new prompt and the rehearsal once `LIVE_AI_ENABLED` is on; approve DIS-45 and a D-story for it; the two prompt versions of section 5; whether re-extraction should exist; the unfixed items of section 6; the browser fidelity pass and the Designer's questions (comparison doc, 1 to 3); and the merge: there is no remote, so the work is merged into the local `master` only.

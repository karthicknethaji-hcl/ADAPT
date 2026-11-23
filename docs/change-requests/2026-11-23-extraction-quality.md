# Extraction quality: permit types, lanes, steps and flows (build record)

**Date:** 23 Nov 2026 | **Branch:** `m9-extraction-quality` | **Instruction:** Nethaji, in chat: fix the prompts and the code behind the Process Map after a live run on the 1A deck and the two 1B forms. Plan approved in chat (permit types derived from the documents; the shared steps repeated for each permit type). | **Status:** built and tested with a scripted model; **not yet run live**; the registry is **not** changed. Counts and ids only: no document text is in this file.

## 1. What was wrong (the run that prompted this)
The run (initiative `ini-4876e157`, run-0004) gave 16 steps, all from one slide, 11 of them rejected; no permit type on any step; 32 lanes (the validated maps have 6, 8 and 8); 15 flows in one straight chain. Causes, each seen in the stored run:
1. One step call over 903 units (65 of kind step) answered for one slide and listed the rest as "not placed" in a free-text note. Nothing checked it.
2. The lane of a swimlane box (its column) was not kept by the transcription, so no step unit had a subject.
3. Eight arrows were transcribed and none became a unit, so every order was Inferred, by unit id.
4. The units sent to the step call had no `mode` or `verification`, so the model could not know a step rests only on unchecked image-read units (must be Low), rated all High, and the verifier rejected 11 of 16.
5. No unit of the two permit forms had a variant; the slides carried 15 different free-text variant labels; the exercise text never reached the extraction prompts.
6. The lane rule was "every named actor", with aliases forbidden, so groups became lanes and one role became two.
7. The unit kind was unreliable for finding steps.

## 2. What was built (slices, each committed)
| Slice | Commit | What |
|---|---|---|
| S1 | `93902eb` | The step stage sends each unit's `mode` and `verification` (this fix is live at once for the active step prompt). The exercise text (`exercise_about`, `extra_context`) is offered as a new input `exercise` to a prompt version that declares it; older versions get exactly what they got. `RunContext.declares_input`. |
| S2 | `859bc83` | `p02.transcribe_page` **v2** (lane on each diagram box, label on each connector; lane headers as headings), `serialise-2` page text (`[Lane] box text`, `A → B (Yes)`), `p03.extract_evidence_units` **v2** (a lane tag gives the unit's subject; every arrow line is a unit; variant only from a title, header or section heading and never for a part or form; sharper kinds). |
| S3 | `1225da4` | `p03.propose_stages_and_lanes` **v3** (a lane is the accountable role; "A / B" is one lane with an alias; groups are not lanes; new output `variants`, the kinds of work). New checks `lane_aliases_are_in_cited_units` and `variant_names_are_unit_variants`. A lane name may also be found in a cited unit's subject. |
| S4 | (this commit) | `p03.extract_steps` **v3**: one call per kind of work; every step or arrow unit is used or listed in `unplaced` with a coded reason (`steps_account_for_units`, asked again up to three times, last kept and listed); question boxes become decision steps; arrows state the order, with their printed label and an `is_return` flag for a loop; lane names and aliases; the worked example. `order_has_no_cycle` now takes the returns. The kind of work is set on each step by code. Handovers sort shared lanes. `scripts/dev/make_candidate_prompts.py`. |

Every new prompt version has a worked example in synthetic words (an equipment-loan swimlane). Each example is a fixture that is checked against its schema, against the text the prompt shows, and against the real script checks (`tests/backend/test_prompt_examples*.py`). Every prompt version on disk is loaded by a test, active or not.

## 3. Decisions taken (each can be reversed)
- **D-1** Permit types are derived from the documents (the stages call proposes them; a script checks each wording is in a unit's variant). No new field on New Initiative (that would change spec 04 FRM-02).
- **D-2** Shared steps are repeated for each permit type (one full map per type), so the existing per-variant views, handovers and flows are reused.
- **D-3** A lane is the accountable role that carries out or signs a step. Groups and people who only take part are not lanes (they are roles, later).
- **D-4** A lane name or alias is accepted if it is exact words in a cited unit's quote **or its subject**. This widens `lane_name_is_substring_of_a_cited_unit` for the active v2 prompt too (it can only accept more).
- **D-5** An alias that fails its check is dropped and listed for review; the lane is kept (it is a second claim). A variant that fails is rejected and left out of the list (its units then apply to every kind).
- **D-6** An arrow drawn back to an earlier step is a **return**: kept, marked, left out of the loop check; a return that closes no loop is flagged for review. Before this, a loop rejected a step.
- **D-7** A flow's printed label is stored as `arrow_label` (the name `label` is the unit's own field). It is stored, not drawn (the prototype draws no flow labels; not checked).
- **D-8** The new versions are **not** active. `scripts/dev/make_candidate_prompts.py --target <folder>` makes a copy with them active; `PROMPT_DIR` in `.env` points the app at it. Rule 5a: the registry changes only after a live comparison and Nethaji's yes.
- **D-9** Lanes stay global (no variant on a lane record). The Process Map layout already draws, for each variant, the lanes its steps use; a test pins the handover numbering per variant with shared lanes.

## 4. Not done, or not known
- **No live run yet.** Nothing here shows that a model follows the new prompts. The checkpoint on slide 24 and the comparison against the validated maps (slice S5 of the plan) wait for the performance work and for Nethaji's test in the app.
- **`.env`:** `ANTHROPIC_MODEL_EXTRACT` is Haiku on this machine (the run used it). The unit, step and page calls will use it unless it is changed. Not opened or edited here.
- **The quote check refuses a quote under 10 letters**, so a short box label ("Start", "Approve") is rejected. Unchanged; a design decision for Nethaji.
- **The picture-slide read rule (R4)**, **the 807 units p06 left unplaced** (Map vs Evidence), **the roles prompts**, and **the Q&A workbook (PDF only)** are not touched.
- Decision steps and labelled exits are stored; the screen draws a decision as an ordinary step card and does not draw the label. Whether the prototype wants more is not checked.
- The full gate (`scripts/check.ps1`) was started once and stopped by instruction to save time; the related test sets were run per slice. The full gate and `GOLDEN_REQUIRED=1` still need one run.
- The performance work runs on another branch and may touch `stage_units.py`, `stage_steps.py` or `stage_read.py`; a merge may need care.
- `/code-review` and the `code-reviewer` and `spec-conformance` subagents have not run.

## 5. How to try the new versions (nothing in the repository changes)
```
.venv\Scripts\python.exe scripts\dev\make_candidate_prompts.py --target C:\path\to\candidate-prompts
```
Set `PROMPT_DIR` in `.env` to that folder, restart the backend, create a new initiative, add the three PDFs, and run the analysis. Set `PROMPT_DIR=./prompts` to go back.

## 6. Requirements covered
DIS-08, DIS-09 (checked extraction), DIS-10 (swimlane, variants), DIS-40 (stages and lanes), DIS-41 (flows), DIS-11 to DIS-13 (review flags), AIS-05 (prompts by id and version), AIS-08 (verifiers; planted faults). Ids to be confirmed against spec 05 when the milestone is reviewed.

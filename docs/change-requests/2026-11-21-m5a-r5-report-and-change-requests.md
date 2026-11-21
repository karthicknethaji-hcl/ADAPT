# M5a close-out: the R5 mismatch report, the R3 and R4 reports, and the change requests this milestone raises

**Date:** 21 Nov 2026 | **Raised by:** Claude Code | **For:** Nethaji | **Status:** Proposals and reports. Nothing here edits a prompt (rule 5a) or a spec. Everything marked [P] is a proposal, not agreed.

## 1. R5 report: prompt output schemas against their verifiers

Read in full: `p02.transcribe_page`, `p03.extract_evidence_units`, `p03.propose_stages_and_lanes`, `p03.extract_steps`, `p06.map_units_to_capabilities`, `p07.derive_open_items`, `p12.refine_process` (prompt, schema, metadata). The mismatches were listed in the M5 plan record (section 6). What became of each:

| Prompt | Mismatch | What was done |
|---|---|---|
| p02 | `status_forced_to_vision_spot_check_pending_by_code` was an action, not a check | Built as a forcing function plus a conformance check (`discover_units.py`) |
| p02 | `readable`, `no_process_content` and `blocks` can disagree; nothing checks | **Not built.** Listed. The pipeline treats `readable: false` as Not Read; other disagreements are not detected |
| p02 | Blocks-to-text was undefined | Defined in the V1 note and built (`serialise.py`); the quote check on a vision page proves only that the quote is in the transcription, shown in Details |
| p03 units | `quote_ok` rejects any part under 10 normalised characters, so short form fields fail | `quote_ok` is unchanged (V5). The synthetic evaluation counts these rejections. Section 3 below gives three options |
| p03 units | No verifier for `subject`, `variant`, `legal_reference` | `subject_appears_in_page_text`, `variant_appears_in_page_heading` built. `legal_reference` has no verifier (a judgement; left to review) |
| p03 units | Schema `kind` collides with the stored `kind` | Stored as `evidence_unit` with `statement_kind` |
| p03 units | `words_ok` not named; call splitting and id mapping undefined | Defined in the V1 note and built |
| p03 stages and lanes | Stage order is only array order; `Stated` need not match "source wording"; `name_as_in_source` redundant | `stated_matches_source_wording` built; stage order is **not** checked (no source field carries it); the redundant field is ignored |
| p03 steps | `cut_keeps_negation` duplicated the existing check | Registered as an alias; no logic copied |
| p03 steps | `lane` may be "Not stated in source", `stage` null | `lane_in_list` and `stage_in_list` allow them; the layout has a trailing lane and column |
| p03 steps | No verifier for `is_control`; "Low if only unchecked image-read" had none; no cycle check | `control_unit_cites_control_word` (review level), `low_if_only_unchecked_vision`, `order_has_no_cycle` built |
| p06 | `l3_id` null with `l4_id` set; a step on several capabilities; `proposed_l4` has no screen | `l4_requires_l3`, `units_accounted` built; every distinct path is shown and a step is Outside the Map only when none of its units is placed; `proposed_l4` is stored with no display in M5 |
| p07 | Issue and precedence rank are asked for but not collected | V6: passed as "Not provided"; every stored Difference is labelled "precedence not provided"; `precedence_inputs_present` built. Section 4 |
| p07 | `two_distinct_units` does not check different sources | Built as specified; the limit is stated in its docstring |
| p07 | Schema allows Needed or Decide; the reference holds four dispositions | The recorded word is kept and shown; an edit offers Needed or Decide |
| p07 | A legitimate difference between variants may be reported as a conflict | **Not built.** For the synthetic evaluation to watch |
| p12 process | No per-op required-field check; left-to-right not checked; flow ends' scope unclear; only a unit's existence checked | `op_fields_consistent`, `flow_runs_left_to_right`, both flow ends in scope, `evidence_unit_exists_if_present` built |
| p12 process | v1 says an added step "carries no quote" | `refine_add_step_is_cited` rejects every model `add_step` under v1 (V2). Section 2 proposes v2 text |

**What the verifiers cannot do** (shown on screen and in the docstrings, never hidden): they match words, not meaning; semantic correctness of a step, a basis or a control flag is not verified by script; vision-read pages need a person.

## 2. Proposed v2 text for `p12.refine_process` [P] (not applied)

Why: under v1 the prompt tells the model that an added step "carries no quote", and the product's rule (V2) rejects any `add_step` that does not cite an existing As-Is evidence unit with a label of exact words from it. So under v1 every model `add_step` fails by design, and the A5 rule hides the pills that need it.

Replace in "What you can propose":
- `add_flow`: add an order between two steps. It needs `evidence_unit_id`, a unit in the context that states the order. If you have none, do not propose it; tell the consultant to connect the steps on the map.
- `add_step`: add a step that the sources give but the map lacks. Put the unit that says it in `evidence_unit_id`, and make `new_step.label` exact words from that unit's quote, cut only with "…" under the evidence rules. If no unit says it, do not propose it; tell the consultant to use Add Step and give the reason.

Schema: no change needed; `evidence_unit_id` already exists. Verifiers named in `meta.json` should add `refine_add_step_is_cited`, `op_fields_consistent` and `flow_runs_left_to_right`. Whether `add_flow` with no unit should be refused the same way is an assumption of this plan (it is refused).

## 3. `quote_ok` and short parts (V5): options, to decide after the synthetic evaluation

The evaluation reports, separately, how many units were rejected only because a quote part was under 10 normalised characters, by statement kind. Options:
1. **Whole-line match for `field` units.** A short quote is accepted only if it equals a whole line or table cell of the page text. No numeric threshold. Needs page structure; works for text pages and for vision pages through the serialised lines.
2. **Fields extracted by code.** Form-field labels come from the page text by code; the model stops extracting them. Removes the problem but loses the `field` unit kind DIS-39 lists.
3. **Keep the rule and show the loss.** Short fields are listed as rejected with "too short to prove". Honest and simple; loses every short field systematically.

## 4. Issue and Precedence fields (V6)

M5 adds none. A change request is needed for: an Issue (date or version) and a Precedence rank per source on the Sources table, the rule for ties, and how `p07` is told. Until then every Difference reads "precedence not provided" and `current_per_precedence` is "none".

## 5. Spec gaps and corrections for Nethaji to record

1. An **eighth provenance wording**, "Proposed by the model, applied by you", is needed in spec 05 5.2. Until then an applied `add_step` reads "Automated, accepted by you" with the history line "Proposed in Refine, applied by you"; a changed lane or stage keeps its provenance and Details says "Lane changed by an applied proposal".
2. DIS-38 says the panel opens "from a tab on the right edge"; the product keeps the top-bar Help and a panel that opens on selection (FND-04, M1 review).
3. DIS-37: the footer says "Select a step marked "To check""; the cards carry "Review". The product says "Review". The version wording follows the R6 decision.
4. The milestone seams: spec 09 gives DIS-38 to 44 to no milestone. M5 owns 37 to 42; M6 owns 43 and 44.
5. The slide-list conflict: specs 02 (4.9) and 09 (M5 row) say 24, 26, 29, 78, 79, 97 to 99; spec 10 (section 4) says 24, 26 to 29, 78, 79, 97 to 102.
6. Spec 05 D2 names `p06.map_steps_to_capabilities`; the registry and spec 02 name `p06.map_units_to_capabilities`.
7. Principle 6 is amended by the stored basis "Added by you" (manual units only); Nethaji records it.

## 6. R3 report (handovers against the recorded 14, 15, 14)

Rule unchanged (plan R3). Differences as found:

| Variant | Recorded | Computed | Matched | Missing | Extra computed |
|---|---|---|---|---|---|
| CW | 14 | 8 | 5 | 0 | 3 |
| HW | 15 | 7 | 5 | 0 | 2 |
| CS | 14 | 10 | 5 | 0 | 5 |

Every recorded handover that names an edge between two steps (5 per variant) matches, and its roles equal the computed lanes. The other recorded entries are not edges: in CW, 7 name a single step (a role-change point, sometimes to a role outside the lane list) and 2 name control paths (HW 8 and 2, CS 7 and 2). Few of the single-step records start or end at a computed handover (2 of 7, 2 of 8, 1 of 7). 6 computed edges end in a lane with no named role; none run backward. The report is `data/reports/m5-r3-handovers.json` (gitignored; ids and counts only). **So "14, 15, 14" is not a count of edges.** Decision for Nethaji: how the single-step records should be treated when the numbers are compared.

## 7. R4 report (no-text rule) and V9

Rule fixed and unchanged: `NO_TEXT_LAYER_MIN_CHARS = 20`. **Not computed for the 1A deck:** the file `engagements/basf-ptw/inputs/1A_Permit_To_Work_Process_Training.pdf` is 68,648 bytes of plain text with no PDF marker; the product correctly refuses it. No other real file is a 103-page deck. `reg.coverage_1a` holds 103 rows (ids s1 to s103) with no column that flags "read from image"; 9 rows mention an image (slides 24, 78, 79, 97 to 102), 3 start "Read" (100 to 102), 91 start "Used", 9 start "No Process Content". The report compares against three sets, none chosen as the truth: those 9 slides, the spec 10 list and the spec 02 / 09 list. V9 figures for the six other real PDFs are in `data/reports/m5-r4-coverage.json` (page numbers and shares only; no cut-off). In the 1C guide 11 of the 38 text-layer pages carry an image covering more than 0.99 of the page. **Decision needed:** the real 1A deck as a PDF, and how a text-layer page that is a full-page image should be read.

## 8. Control points for the reference initiative

The 18 recorded control paths (6 per variant) list text lines with a slide number, not step ids; only 3 lines equal a step's label or quote exactly. Approved in revision 2: list the steps in recorded control paths with the path name in Details. The data does not link them, so the adapter links only on exact text and the rest stay unlinked. Decision for Nethaji: accept exact-text linking only, or supply the link.

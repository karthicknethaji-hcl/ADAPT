# Build record: Roles, rules and RACI speed (P-08), 23 Nov 2026

Branch `m9-p08-speed` (worktree `Blueprint Studio M9 Perf`), from master fc42e17. Plan: `performance-p08-plan.md`. Nethaji approved steps 1, 2, 4 and 5 and said `EXTRACT_CONCURRENCY` is 8 in his own `.env` now (so the ramp test, step 3, was not run). Requirement IDs: DIS-20 to DIS-30, AIS-11 to AIS-13, AIS-12.

## What was built (active now)

1. **Roles parts of 100 units** (`ROLES_BATCH_UNITS` 200 to 100, `backend/discover/extract_work.py`). Measured live with the v1 prompt on seven 100-unit parts (ten calls): 4,600 to 8,200 output tokens a part (about 6,800 on average), against 9,000 to 16,000 for 200-unit parts in the run that was timed. About 18 parts of 100 should cost about 120,000 tokens, against about 160,000 for 13 parts of 200 in the timed run (that figure included two parts that were cut off and asked again; the 18-part estimate is arithmetic from a sample of seven parts, not a full run).
2. **RACI calls first in the pool** (`backend/discover/stage_batches.py`). Ids do not depend on order. Test: `test_AIS_12_the_raci_calls_are_asked_before_the_rules_so_they_are_not_a_tail`.

## What was built but is NOT active

3. **`p08.extract_rules` v3** (`prompts/p08.extract_rules/v3/`, registry still names v2). Drops `other_reason`, `legal_reference`, `verify_externally` and `question_hint` from the reply (no screen, check or prompt reads `other_reason` or a rule's `question_hint`; `split_group` stays because `design/fitgap_run.py` reads it). The code sets the two legal marks from the cited units (`stage_rules.py`) and the check `verify_externally_follows_unit` is left out of v3's list, and runs for a rule only when the model stated the flag (v2). The reply reader keeps the four fields optional, so v2 and v3 both read. The prompt text also asks for a `not_a_rule` reason of at most six words (only the unit id is used; the reason is checked for excluded terms and not stored), asks for `notes` to be empty unless the reviewer must know something, and says to leave a trailing colon off a printed signature line.
   - Live comparison (`scripts/dev/compare_rules_prompt.py --versions 2 3`, 18 evenly spaced batches of 16 units from the 1,762-unit initiative, same batches both times, two runs of the final-shape prompt after the colon fix was added):

     | | v2 | v3 |
     |---|---|---|
     | Output tokens | 71,060 | 59,724 (-16%) |
     | Seconds, summed over calls | 541 | 477 (-12%) |
     | Rules kept / rejected by the checks | 89 / 8 | 100 / 7 |
     | Units not accounted for | 0 | 0 |
     | Heuristic faults among kept rules | 37 | 44 |

     An earlier v3 wording that told the model to leave `notes` empty lost two signature-line rules to the colon check (the model had used a note to tell itself to drop the colon); the instruction on the colon fixed that in the next run.
   - **Why it is not active:** the performance plan's gate asks for at least 20% fewer output tokens for field compaction and a blind side-by-side review of 30 to 50 items. v3 gives 16% on the same units (about 25% per kept rule, because it keeps about 10% more rules), and no blind review has been done. The 11 extra kept rules and the heuristic faults (37 to 44, a crude count) need a person's eye. The full result with the replies is in `data/reports/` of the worktree (gitignored, holds client words). Flipping it is one line in `prompts/registry.json`.
4. **`p08.extract_roles` v2 was measured and dropped (nothing committed).** A draft without `question_hint` and with `notes` asked to stay empty gave 44,319 output tokens against 47,414 for v1 on the same seven 100-unit parts (-7%), and the roles and cited units differed in both directions at about the size of the run-to-run noise. Below the gate, so the folder was removed. Where a roles reply spends its characters (three parts measured): roles 50 to 67%, notes 12 to 23%, signature lines 0 to 26%, possible duplicates 6 to 8%, `question_hint` 3 to 8%.

## Tests

- New: `tests/backend/test_rules_prompt_v3.py` (reader takes v2 and v3, the v3 schema is the v2 schema minus four fields, code sets the legal marks from a cited legal unit, a v3 reply with a dropped field is refused, no rule is left unverified for want of the dropped check). Two tests in `test_extract_pipeline.py` (RACI first; part size).
- Test rigs got an optional `prompt_dir`.

## Gate and review

- `scripts/check.ps1` on the final code: ruff, ruff format, mypy strict, golden tests (41 ran, 0 skipped), ESLint, tsc, Prettier, style check, licences, Vitest and the build all pass. Pytest: 3,018 passed, 1 failed. The failure is `test_eval_discover_synthetic.py::test_V4_a_dry_run_completes_and_writes_a_report_with_every_section` (the Discover dry run ends "failed" in the step stage). **It fails the same way on master (fc42e17)**, so it is not from this change; it is probably a scripted reply that no longer fits the steps-per-permit-type change (d3a9176). Not investigated here.
- `code-reviewer` and `spec-conformance` ran. They found one real defect, fixed: with v2 active, a part whose reply had no rule left `verify_externally_follows_unit` unrecorded, and `ctx.account` would have failed the call (`verifier_missing`). The check is now always called, over an empty list when nothing was stated; test `test_A2_a_call_that_proposes_no_rule_still_passes_its_checks_in_v2_and_v3`. Also fixed: the v3 changelog now logs the signature-colon instruction; requirement IDs in the new tests (DIS-27, AIS-12); the "refused" test now shows the reply was refused and asked again; stale docstring in `extract_pipeline.py`, the old part-size comment, the plan's status line and field list, the compare script's default versions.
- Not fixed on purpose: the part-size test pins the constant only (the synthetic documents have too few units to show the cutting).

## Not done, and why

- Step 3 (ramp 4, 6, 8): Nethaji set 8 himself. No measurement of 8 workers was made by me; the estimate of about 7 minutes for the rules at 8 workers is arithmetic.
- No full run of the whole pipeline on the new settings, so the end-to-end time is not measured.
- No UI change, so no prototype comparison is needed.

## Open items for Nethaji

1. Review v3 (blind sample) and decide whether to flip `p08.extract_rules` to 3, or leave v2.
2. The Retry after a failed run still uses one call at a time and 6 units a call (not changed).
3. RACI calls each re-send all units (about 294,000 characters here): caching or a different layout is a later step.
4. `question_hint` on stored rules and roles has no reader today; v3 stops asking for it on rules only.

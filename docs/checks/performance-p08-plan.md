# Plan: make Roles, rules and RACI (P-08) faster

23 Nov 2026. **Status: approved 23 Nov 2026 for steps 1, 2, 4 and 5 (Nethaji set `EXTRACT_CONCURRENCY` to 8 himself, so step 3 was not run). What was built and measured is in `performance-p08-build-record.md`; where the two differ, the record wins.**
Requirement IDs touched: DIS-20 to DIS-30, AIS-12, AIS-13.

## 1. What was measured (call log, run `ini-3b9b8a1d/run-0005`, 1,762 evidence units, 58 steps)

| Phase | Calls | Time | Output tokens | Notes |
|---|---|---|---|---|
| Finding the roles (`p08.extract_roles` v1) | 13 | 305 s | 160,500 | 2 parts cut off at 16,000 tokens after 92 s and 103 s, re-asked as halves |
| Extracting rules (`p08.extract_rules` v2) | 106 | about 14 min | about 405,000 | mean 3,800 output tokens and 29.5 s per call; sum of call time 3,128 s |
| RACI (`p08.assign_raci` v1) | about 5 | not measured in this run | | every call re-sends all units (about 294,000 characters) |

- Peak parallel calls: 4 in both phases (`EXTRACT_CONCURRENCY` default; I could not read `.env`, so 4 is read from the log). The engine never slowed down: no pushback.
- Speed of one call: 130 to 145 output tokens a second. Time is output tokens divided by workers.
- The key allows 2,000,000 output tokens a minute; this run uses about 35,000. The API is not the limit.
- Estimated total for this run: about 21 min (RACI time is an estimate).

## 2. Why the earlier work did not help

1. The performance phases covered Discover (units, pages, steps, link, open items) and the fit-gap. P-08 was not in them, and it keeps the old `EXTRACT_CONCURRENCY=4`. The new `DISCOVER_CONCURRENCY` and `DESIGN_CONCURRENCY` do not apply here.
2. The prompt shortening planned for `p08.extract_rules` (v3) was never built. Roles is still v1.
3. Commit `f275681` (roles in parts of 200 units) fixed the blocked Retry, but assumed about 8,000 tokens a part. Real parts are 9,000 to 16,000, so two were cut off and about 195 s of worker time was wasted.
4. The phases queue behind each other: rules wait for all roles; RACI calls are queued behind all 106 rules calls.
5. This initiative is twice the size of the one the earlier timings came from.

## 3. Proposed changes, in the order to do them

Estimates are arithmetic from the numbers above, not measurements. Targets, not promises.

| Step | Change | Kind | Expected effect at 4 workers | Risk |
|---|---|---|---|---|
| 1 | Roles parts of about 100 units instead of 200 (`ROLES_BATCH_UNITS`), so replies are 5,000 to 8,000 tokens and are not cut off | constant, tests | saves about 1 min and the wasted cut-off calls | more parts to merge; role ids can change order on a new run (no stored data is migrated: a second extraction is refused) |
| 2 | RACI calls go to the front of the pool, so they run beside the rules and not after them | order of tasks, tests | saves about 1 to 2 min of tail, and shows a RACI problem early | none known; ids do not depend on order (`BR-<start>-<n>`) |
| 3 | Ramp test of `EXTRACT_CONCURRENCY` 4, 6, 8 on a copy of the data (`DATA_DIR_OVERRIDE`), recording wall clock, tokens a minute, 429 count, and equal counts of roles, rules and letters | live test, no code | about 14 min of rules becomes about 7 min at 8 | needs your OK to change `.env`; engine already halves on pushback |
| 4 | `p08.extract_rules` v3: drop fields the code can derive or no screen reads (`other_reason`, rule-level `legal_reference` and `verify_externally`, `question_hint`; `split_group` stays because the fit-gap reads it) | new prompt version, live comparison, old version stays active until it passes (rule 5a) | stored rules show these fields are about 19% of the reply characters; the output could fall by up to that share | must first check what screens and verifiers read; `must_have` (40% of characters) stays because the spec needs it |
| 5 | `p08.extract_roles` v2 after a short analysis of what the screens read from each role | new prompt version, same gate | unknown until analysed; citations are the cost (about 94 output tokens per unit) | quality; must pass the comparison |

Combined target for this initiative: about 8 to 10 min with steps 1 to 3, lower with steps 4 and 5. The earlier plan's target for P-08 was about 4 to 6 min.

## 4. Things I noticed and am not proposing yet

- **Retry is slow by design.** A Retry after a failed or cancelled run uses "careful" mode: one call at a time, 6 units a call. On a run this size that could take an hour or more. Option: let Retry use 2 to 4 workers and normal sizes. Needs your decision.
- **RACI re-sends all units in each call** (about 75,000 to 100,000 input tokens each, five times). Prompt caching could cut that, but it needs a new RACI prompt layout. Later.
- **Rules need the role names** (the `actor_in_list` check and the actor ids), so rules cannot simply start while roles are still running. Starting them early would change that check and needs a spec decision. Not recommended now.
- **The screen shows no call count** ("batch 87 of 107"), only proposed, verified and rejected. A UI change would need the prototype comparison. Optional.

## 5. How it will be checked

- Tests: scripted replies at concurrency 1 and 4 and 8 give identical stored output; a cut-off part splits; cancel mid-run; the RACI-first order; each test names its requirement ID.
- `scripts/check.ps1` green, with the golden tests run once under `GOLDEN_REQUIRED=1`.
- Before and after with `scripts/eval/perf_report.py` on the same initiative.
- Prompt versions: new folder `prompts/<id>/v<N>/`, a live comparison, the change logged in the prompt's `meta.json` and the build record; the registry flips only after it passes.
- `/code-review` and the `code-reviewer` and `spec-conformance` subagents before commit.

## 6. Decisions needed from Nethaji

1. Approve steps 1 and 2 (code, no setting change).
2. Approve the ramp test and raising `EXTRACT_CONCURRENCY` in your `.env` if it passes (steps 3).
3. Approve prompt work on rules v3 and roles v2 (steps 4 and 5).
4. Retry speed: leave as is, or let Retry use more workers.

## 7. Open items

- The RACI phase of the current run had not finished when this was written; its time is an estimate.
- I could not read `.env`, so the value of `EXTRACT_CONCURRENCY` there is inferred from the log.
- Which screens read `question_hint` and `split_group` of a rule is not yet checked (step 4 starts with it).

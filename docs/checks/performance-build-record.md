# Performance work: build record (branch `m9-performance`)

Started 23 Nov 2026 from master 714b28f (the other thread's extraction-quality merge); master 7ca7c1b (the new extraction prompts switched on) was merged in before this record was closed. Plan:
`performance-implementation-plan.md` (revision 4 note at its top). Measured findings:
`performance-phase0-findings.md`. Nothing is merged and nothing is pushed.

## What is built so far

| Commit | What | IDs |
|---|---|---|
| 8ae5e55 | Call log lines carry `latency_ms`, cache token counts and the `anthropic-ratelimit-*` headers (all left out when unknown). Gateway reads replies through a raw response. Fit-gap stage limits raised (drafting 1,200 s, classifying 1,800 s). `scripts/eval/perf_report.py`. | AIS-03, AIS-20, AIS-22; DSV-08 to DSV-10 |
| 0892cf2 | `scripts/contract-check.ps1` (`ai/contract_check.py`): live synthetic calls for headers, schema compile time, effort, speed. Findings recorded. | AIS-03, AIS-20, AIS-22 |
| 42c6ec2 | `ai/admission.py`: one gate for new requests across all stages (pause on 429 or overload, header-driven slow-down, jitter, Cancel heard while waiting). Batch engine: shared pause for all new starts, jitter, recovery by quiet time, `unexpected` no longer treated as pushback. | AIS-03, AIS-12, AIS-13 |
| 00758e2 | Discover stage 1 (one vision call per page) and stage 2a (evidence units) run through the batch engine. New setting `DISCOVER_CONCURRENCY` (default 1). Closed-run guard in `RunContext`. Hard-gate tests (`test_discover_concurrency.py`). | DIS-04, DIS-05, DIS-08, DIS-39; AIS-12, AIS-13 |

## Hard gate (plan: no stage above concurrency 1 until these pass)

| Item | Result |
|---|---|
| Stable task identity | A call is identified by its source and page range; halves get their own ids as before. |
| Id allocation | Ids are per (source, page); no page is in two calls (`plan_calls`, `calls_to_run`, `_halves`), so ids cannot depend on finishing order. Allocation happens only on the coordinator. |
| Split ordering | A cut-off call is split by the engine into two halves; the halves are recorded under their own ids, and the whole call is `done` only when both are (`_Join`). |
| Equivalence at 1, 2 and 4 workers | Same units (ids, text, call, page set), page states and call records; the run's call list stays in plan order. Tests: `test_P1_the_same_units_...`, `..._cut_off_...`, `..._one_call_that_fails_...`, `..._the_same_pages_and_counts_...`. |
| Real overlap | `test_P1_calls_really_overlap_with_several_workers` (so the equivalence is not trivial). |
| Cancel and a late reply | `test_P1_cancel_with_a_call_on_its_way_...`: the run ends `partial` with what was verified; a reply that arrives afterwards changes neither the units, nor the call records, nor the closed run record; Retry finishes the rest. |

## Decisions taken while building (each [P], for review)

1. **Separate setting.** `DISCOVER_CONCURRENCY` (default 1) rather than reusing `EXTRACT_CONCURRENCY` (default 4, for rules), as the plan
   says new stages stay at 1 until the ramp test. The default of `Environment.concurrency` is now 1 too: an environment built by hand
   makes calls one at a time. The first run of the tests at the old default 4 failed because the scripted gateway hands out replies in
   call order, which is the point of the gate.
2. **Pushback now has more tries before a call fails.** A call whose API pushback outlasts the gateway's two retries used to fail at once
   and list its pages Not Read. It is now asked again up to three times by the engine, with a shared pause, before it is given up on.
   A persistent outage therefore takes longer to show as failed. Non-pressure failures (a reply that fails its checks three times, a
   reply cut off on one page) behave as before.
3. **Order of units.** Units stored before the run stay first; the run's own units follow in source, page and id order. This is what a
   one-at-a-time run stored, and the existing Retry test pins it.
4. **`unexpected` is not pushback in the engine** (the review's point): it ends the run. Gateway-level retries of `connection` and `timeout`
   are unchanged.
5. **Prompt comparison script** is not generalised. `compare_rules_prompt.py` is tied to the rules verifiers, so each Phase 3 prompt
   gets its own comparison script, following that pattern, when its new version is written.
6. **`ai/contract_check.py` is a fourth entry point that reads the real `.env`** (like `ai/smoke.py`); `test_structure.py` lists it.

## Corrections to what was said earlier

- Rate limits are known now: 2,000,000 output tokens a minute for this key, so the limit does not bound the number of workers.
- The first analysis's re-ask waste figure (25 calls, 154k tokens) was wrong; the true figure is unknown. Cut-off waste (20 replies,
  344k tokens) stands.
- The extract task kind in the `.env` copied from the main folder names Sonnet, not Haiku (see `performance-phase0-findings.md`, section 4).

## Test results (23 Nov 2026, on the branch merged with master 7ca7c1b)

- Backend: 2,967 tests (ruff, ruff format, mypy strict clean). The first full run on the merged tree had one failure, in
  `test_A4_a_stop_that_is_already_set_makes_no_wait_and_no_second_call`: the admission gate cancelled before the first call when a stop
  was already set, which the existing contract does not do. Fixed (the gate asks for a stop only while it waits); gateway, retry and
  admission tests re-run green (119). The other 2,966 passed in the full run; the whole suite was not run a second time after that
  one-line change.
- Scaling of the product's own stage 1 (24 image pages, scripted gateway, 0.5 s a call): 15.7 s with 1 worker, 8.0 s with 2, 4.6 s with 4,
  3.5 s with 8, 3.0 s with 16. The 2.5 to 3 s that does not shrink is drawing pages and writing the store; a real call takes 20 to 60 s,
  so it is small next to it. This measures our code, not the API.
- Not run: the frontend gate (nothing in `frontend/` changed), the golden tests with `GOLDEN_REQUIRED=1`, a live ramp test.

## Fixes after the first live Discover run (23 Nov 2026, same day)

The first live run (107 pages, 1,556 units, Sonnet) failed on one dense page: S3 page 1 needed more than 99 units and more than 16,000
output tokens, so both limits failed it, and a Retry failed the same way. Changes, approved by Nethaji:

1. A single-page extraction call whose reply is cut off is asked again with twice the room (up to 32,000 tokens; the 300 s timeout holds).
   A call of several pages is still split in two.
2. A page can hold up to 999 units. The sequence in an id is two digits up to 99 and three from 100 (`EU-S3-001-100`), so no existing id
   changes. Sorting of the run's own units uses the number, so 100 follows 99. Spec 05 DIS-39 wording of the id form to be updated.
3. An extraction call asks about 3 pages (was 5). Many older tests keep the 5-page shape through an autouse fixture in `conftest.py`;
   `test_discover_dense_page.py` pins the real value 3.
4. A Retry carries on from the failed run: `PipelineDef.carries_on` (set for the Discover analysis) seeds the new run's counts and kept
   total from the run before it, with a line saying so; `Work.kept_before` keeps the total a total. The old frontend test that
   a Retry does not show the earlier run's counts describes the old behaviour of the screen with fixed data; the screen itself is unchanged.

Sanity run: 1,388 tests of the Discover, Design, run, extraction, verifier, prompt, batching, admission and config files passed. The full
suite and the frontend gate were not re-run for these four changes.

## Streaming (23 Nov 2026, approved by Nethaji)

Why: in `run-0004` the steps call failed twice with a server error after about 183 seconds each, then succeeded in 163 s. The calls in
`run-0005` reached 140 s and 178 s (21,800 and 27,900 output tokens). That fits the path to the API ending a long silent call at about
3 minutes (a hypothesis; not proven). A stream keeps data moving and the read timeout then applies between events.

What: `Gateway._send` uses `client.messages.stream(...)`; the reply is used only once it is complete and has passed every check. The
request id and the rate-limit headers come from the stream. A Cancel is heard between events and closes the stream (the model stops
writing; the partial reply is never used). An error event inside an open stream (overloaded, rate limit, api error) arrives with status
200 and is now mapped to its retryable kind. `tests/backend/sse_support.py` turns the JSON replies of the gateway tests into events.

Checked: 7 new tests (`test_gateway_stream.py`), the gateway, smoke, run, admission, structure and engine tests (284 passed), and a live
run of the contract check through the streaming path with structured output (6 calls, headers, usage fields and speed as before).
NOT checked: a live call that really lasts longer than 3 minutes (that is the case streaming is for); the full suite.

## Steps asked for every permit type at the same time (23 Nov 2026, approved by Nethaji)

The steps stage makes one call per kind of work (Cold Work, Hot Work, Confined Space Entry ...), each 140 to 180 s on a large document, one after
another. Now `_ask_all` asks them with the batch engine, `DISCOVER_CONCURRENCY` at a time. Each call is split in two parts: a worker builds
the prompt, asks and checks the reply as a whole (`_ask_kind`, it only reads `work`); then, in the order of the kinds, this thread numbers the
steps (ST-01 runs on from kind to kind), verifies, counts and builds the units (`_build_batch`). So the ids and the result do not depend on which
call finishes first (tests: same steps, ids and flows at 1, 2 and 4 workers; the two kinds really overlap; a kind whose reply keeps failing its
checks fails the run with the same error and Retry, named for the first failing kind in the order of the kinds). Pushback is waited out by the engine.
Expected: the stage takes about as long as its longest call (about 3 minutes) instead of the sum (about 9 for three kinds); not yet measured live.

Not changed: the link and open-items stages (4 and 5) still run after the steps, one call each; prompt caching (Phase 2) is not built.

## Early link and open-items calls; fit-gap batches at the same time (23 Nov 2026, approved by Nethaji)

1. **Stages 4 and 5 ask early** (`discover/prefetch.py`). The link (p06) and open-items (p07) calls read only the evidence units, which are
   final when stage 2a ends, so with `DISCOVER_CONCURRENCY` above 1 they start then, beside the stages-and-lanes call and the steps calls;
   stages 4 and 5 take the replies and check and store them exactly as before. The five stages and their checks are unchanged, but the model
   calls of stages 4 and 5 are made during stage 2 (the call log and `request.json` name stage 2 for them). Stages-and-lanes itself is one
   call and still precedes the steps, which need its result. Expected saving: the link and open-items calls (about 2 minutes) leave the
   critical path.
2. **Fit-gap batches** (`design/fitgap_run.py`, `DESIGN_CONCURRENCY`, default 1). The batches of 30 rules (text) and 20 requirements
   (classification) are asked by workers and applied one after another in the order of the batches (`_run_batches`), so the question ids
   (FQ-001 ...) and what is stored do not depend on which batch finishes first. The stage limit is checked before each batch is asked and
   before each is applied. A batch the engine gives up on after the API's pushback counts as a failed batch (the line says why, Retry
   asks again); a reply cut off at the ceiling is now a failed batch and not a failed run. The target documents read by the fit-gap use the
   same number of calls at once. The target text and sources table of the classification are built once, not per batch (the same text in
   every batch: this also prepares prompt caching).

Checked: new tests (`test_discover_steps_concurrency.py` early-call test, `test_design_concurrency.py`): same result at 1, 2 and 4 workers and
real overlap; 243 tests of the fit-gap, Discover pipeline, steps, config and run files pass. NOT run: the full suite, the frontend gate, a live run.

## Not done yet

- Phase 1b: fit-gap drafting and classification on the engine (waits for the other thread's fit-gap work; `design/` is unchanged on master).
- Ramp test with real calls (DISCOVER_CONCURRENCY 2, 4, 8, 16) and the measured before/after on the reference initiative.
- Phases 2 to 5 of the plan.
- Frontend gate (`scripts/check.ps1`): nothing in `frontend/` changed.

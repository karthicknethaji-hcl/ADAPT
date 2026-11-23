# Performance work, Phase 0 findings (23 Nov 2026)

Branch `m9-performance`, built on master 714b28f. Plan: `performance-implementation-plan.md`. Everything below was
measured; nothing is assumed. Live calls used synthetic text only (`scripts/contract-check.ps1`, `backend/ai/contract_check.py`).

## 1. Rate limits for this key (read from the `anthropic-ratelimit-*` headers, now in the call log)

| Limit | Value |
|---|---|
| Requests per minute | 45,000 |
| Input tokens per minute | 10,000,000 |
| Output tokens per minute | 2,000,000 |
| Tokens per minute (combined) | 12,000,000 |

Identical for `claude-haiku-5-5` and `claude-sonnet-5-5` (two runs). One worker writes about 14,000 output tokens a minute,
so the output limit allows over 100 workers. **The rate limit is not the constraint on concurrency**; the cost, the
`EXTRACT_CONCURRENCY` setting (maximum 16 in `app/config.py`), local memory and the other thread's runs are. The plan's capacity
formula still holds, but its answer is far above any number worth using. The first ramp will go 2, 4, 8, 16 and watch latency
per call (it can rise with load), not 429s. The other thread shares this key, so the figures above are shared.

## 2. API behaviour confirmed with SDK 2.12.0 and the gateway

- The raw-response path (`messages.with_raw_response.create(...).parse()`) works with structured output: the headers are read
  and the usage cache fields (`cache_creation_input_tokens`, `cache_read_input_tokens`) come back (0 and 0 with no cache use).
- `effort` is accepted on Haiku 5.5 (no error) but did not change the time (5.4 s low, 5.6 s high on one task). It is not a
  speed lever for this work.
- Schema compile on first use: Sonnet 8.6 s first call against 6.4 s for later calls (about 2 s); Haiku 5.7 s against 5.4 s
  (about 0.3 s); a second, different schema cost about 1 s on Sonnet and nothing measurable on Haiku. Small; each new schema
  version pays it once per 24 hours.
- Not yet tested (they need gateway features built in Phases 2 and 4): cache write and read, the Haiku 5.5 minimum cacheable
  size, streaming with structured output, and whether `ParsedMessage` passes the gateway's `isinstance(..., Message)` check.

## 3. Speed for short outputs

About 550 output tokens took 5.1 to 5.7 s on Haiku (about 107 tokens a second end to end) and 6.1 to 8.6 s on Sonnet (about
80). That includes fixed overhead, so it understates the speed of a long reply. The long-reply figures from the stored run
records stand: about 190 to 260 tokens a second on Haiku for 8,000 to 16,000 token replies.

## 4. Which model the extract kind uses (needs your attention)

The `.env` copy in this worktree maps the extract task kind (`ANTHROPIC_MODEL_EXTRACT`) to **claude-sonnet-5-5**, copied from the
main folder's `.env`. The earlier runs in the log show Haiku on the extract prompts. If the main `.env` now names Sonnet for
extract, then runs started from it are on Sonnet, which is roughly 1.3 to 1.5 times slower per output token (about 80 against
107 tokens a second here), and about 4 to 5 times the price. The contract check was re-run with the worktree copy set to Haiku
for the second measurement above; the copy is otherwise unchanged.

## 5. Corrections to the first analysis

- The "154k tokens and 25 extra calls from re-asks" figure used (run, prompt, unit) as a key. Calls of one stage share a unit
  label (all 15 drafting batches are "requirement text"), so it counted normal batches as re-asks. The run records hold no
  `failed_asks` entries for the stored runs, so the true re-ask cost is **unknown**, not 11 minutes. The cut-off figure is
  solid: 20 replies, 344,000 output tokens (about 24 minutes of generation at 240 tokens a second). `perf_report.py` now reports
  the re-asks only from the run records, and says so.
- Baseline report: `data/reports/baseline-before-performance-work.md` (this worktree, gitignored), made by
  `scripts/eval/perf_report.py` from the main folder's data. Reconciled with the run records: P-03 run-0004 is 18.1 minutes
  wall, 16.4 minutes in model calls (91%), 21 calls; P-08 run-0008 is 15.4 minutes wall with 42.8 minutes of summed call time on
  4 workers. No 429 in the whole log.

## 6. Evidence-unit ids do not depend on the order calls finish (hard-gate item 1, read from the code)

`UnitIdAllocator` counts per (source, page) (`discover/ids.py:80`). `plan_calls` gives each page to exactly one call and a split
call's halves cover disjoint pages (`stage_units._halves`), and `calls_to_run` never plans a page that already has units. Two calls
can therefore never allocate on the same (source, page), so the id of a unit depends only on its position in its own call's reply.
What does depend on finish order is the order of `work.units` and of the call records; Phase 1a sorts the stored list by id and
the equivalence test compares canonical output. The remaining hard-gate items (split ordering, equivalence at concurrency 1 and 4,
cancel and restart) are tests that come with Phase 1a.

# Plan (revision 3): make the Discover, Roles/Rules and Design fit-gap runs much faster

Revision 3 (23 Nov 2026) folds in two independent reviews (ChatGPT), a check of Anthropic's docs, and the rule that this
work must not disturb the other thread working on process-map and fit-gap improvements. Changes are listed in "What
changed" at the end. Nothing is built or branched yet; this plan needs your explicit approval before any step starts.

## Revision 4 (23 Nov 2026, later): picked up the latest master

The other thread's extraction-quality work is merged to `master` (714b28f). This work now runs on branch `m9-performance`, created from
that master, in the worktree `Blueprint Studio M9 Perf` (junctions to `.venv`, `engagements`, `frontend/node_modules`; own `data/`,
own call log; `.env` copy with live AI off, ports 8001 and 5174, `EXTRACT_CONCURRENCY=1`). What this changes in the plan:

- No waiting for the sync points on Phase 1a. The earlier overlap table is now resolved for `stage_units.py`, `stage_read.py`,
  `pipeline.py`, `work.py` and `ai/runs/context.py`: their small edits are in master, and my branch is built on them.
- Merged but still INACTIVE on master (registry unchanged there): `p02.transcribe_page` v2, `p03.extract_evidence_units` v2,
  `p03.propose_stages_and_lanes` v3, `p03.extract_steps` v3. In the main folder the other thread has an uncommitted registry change
  that activates them; it is not part of my branch. Consequences: (1) Phase 0 baselines record the prompt versions active at the
  time; the new versions change token counts and call counts, so the old numbers in the analysis are for the old versions;
  (2) Phase 3 starts from whichever version is active in master when I get there, and uses the next free version number;
  (3) `p03.extract_steps` v3 and the new step verifiers (`discover_steps.py`, `discover_variants.py`) are in `stage_steps.py`, which
  is now about 270 lines bigger; Phase 3 re-reads it before any change.
- Still unchanged on master: `ai/gateway.py`, `ai/call_log.py`, `discover/batching.py`, everything under `backend/design/`, and the p10
  prompts. So the fit-gap work is not in master yet. Phase 0 and Phase 1a go ahead now. Phase 1b (fit-gap concurrency) still
  waits: I will ask you whether any fit-gap changes are still coming before I touch `design/fitgap_run.py`, and merge master first.
- Order of work from here: Phase 0 (call log and gateway fields, contract script, perf report, compare script, stage time limits,
  engine tests), then the hard-gate determinism tests, then Phase 1a. Nothing is merged into master by me.

## Context

Discover (P-03), Roles and rules (P-08) and Design fit-gap (P-10) are far slower than the same work in Claude Chat.
Measured from stored run records and the call log (analysis: `docs/checks/performance-analysis-for-external-review.md`):

- Model-call latency is about 90% of wall clock in P-03 run-0004 (16.4 of 18.1 min). Verifiers and storage are not the problem.
  Whether that time is generation, first-token delay or input processing is not yet separated; Phase 0 measures it.
- Most stages run their calls one after another: P-03 stage 2a (11.9 of 18 min), page transcription (about 20 s a page),
  fit-gap drafting (15 batches, on Sonnet) and classification (22 batches). Only the rules stage is concurrent.
- Each item is re-written by the model at every stage and costs many tokens: about 150 to 220 per evidence unit, about
  1,000 per rule, about 600 per classified requirement.
- About 35 min of generation across the logged runs was thrown away (344k tokens in cut-off replies, 154k in re-asks).
- No prompt caching, no streaming, and the call log has no latency field.
- The fit-gap stage limits (drafting 600 s, classifying 1,200 s) are too small even for the reference size.

Decisions already given: schema and other changes are part of the plan with no separate wait; Haiku is acceptable if quality
is proven; use prompt caching; API rate limits are unknown.

Targets (a target, not a commitment): P-03 about 18 to 5 min, P-08 about 11 to 4 min, P-10 about 40 to 5 min for the
reference size. These are estimates from measured latencies and depend on the real rate limits.

## Ground rules kept

The model proposes, scripts verify, a failed unit is rejected not repaired. Every new prompt is a new version in
`prompts/<id>/v<N>/`; the active version in `prompts/registry.json` flips only after tests and the quality gate below pass
(rule 5a). Only the gateway calls the API, and only the Anthropic API. No new service or dependency. Tests use scripted
replies; live calls only in the comparison and contract scripts. Logs and reports hold metadata only, never document text.

## Quality gate (applies to every behaviour change)

The current output is a baseline, not the truth. Counts, reject rates and agreement with the old output are reported but
do not pass a change on their own.

- Ground truth, with a prerequisite: the recorded reference initiative (spec 10, the v0.8 file) is used for recall and
  precision of units, rules and dispositions, with missing units reported separately from rejected units, and per-page
  coverage. But it counts as ground truth only if it was checked against the original documents by a person. If it came from
  model output (the spec marks its basis "fixed in chat"), it is only a regression baseline, because a pipeline's omissions
  cannot be found by comparing it with its own earlier output. Until you confirm how it was validated, treat it as a baseline
  and build a small source-checked sample: about 10 sampled pages across the document types, where a reviewer lists the facts
  that must be extracted and marks omissions in the pooled outputs of the old and new versions (the pool plus the reviewer's
  additions is the reference for that sample).
- Critical error = a wrong source citation, an invented fact, a lost qualification or a requirement drafted to fit the target.
  Zero allowed. Any other material-field error rate must not be worse than the current version.
- Blind side-by-side review of a sample (about 30 to 50 items per experiment, stratified by document type and disposition,
  including hard cases), the version hidden by the compare script, for you to review. Freeze the sample before tuning
  prompts; keep a held-out part for the final decision. Repeat 3 times on a small subset to see run-to-run variance.
- A change is adopted only if it earns its risk: output-token saving of at least 20% for field compaction and at least 10%
  for short keys, otherwise it is dropped.

## Branch and workspace (keeps the other thread safe)

The main folder is on `m9-extraction-quality`, where another thread has uncommitted work (verifiers, `stage_steps.py`,
`prompt_inputs.py`, `replies.py`, `assemble.py`, `step_details.py`, a new `p03.extract_steps` v3) and three unmerged commits (new
prompt versions p02 v2, p03 evidence units v2, stages v3). It will also do fit-gap improvements. This work therefore does not use the main
folder at all.

- Branch `m9-performance`, created from `master` (b9f79da, the last merged state), not from `m9-extraction-quality`. One branch, small
  commits, message format `type(scope): summary` plus requirement IDs. No remote, no push.
- Its own git worktree: `C:\Karthick Nethaji\Claude\Projects\Blueprint Studio M9 Perf`, as was done for earlier milestones. It
  gets junctions to `.venv`, `engagements` and `frontend/node_modules` only. It does NOT share `data/`: it has its own `data/`
  folder and its own call log, so this work and the other thread's live runs never mix their run records or logs. Reading the main
  folder's `data/` (run records, call log) for the baseline is read-only.
- `.env`: a local copy is needed for the live scripts and holds the API key. I would copy it as a file (never print it), set
  `LIVE_AI_ENABLED=false` by default, point the call log to the worktree's own `data/logs`, and use ports 8001 and 5174 so the two
  threads can run side by side. The `.env` copy is deleted at the end.
- Removing the worktree later: never `git worktree remove --force`; unlink each junction first with `cmd //c rmdir`, then remove
  the worktree (a forced removal once deleted part of the shared venv).
- The two threads share one API key, so they share rate limits. Ramp tests are not run while the other thread has a live run going.

File overlap with the other thread, and what that means for the order of work:

| Area | Other thread touches | This plan touches | Handling |
|---|---|---|---|
| Gateway, call log, timing, scripts, batching | no | Phase 0, Phase 1 engine | go first, independent |
| `ai/runs/context.py` (small change) | yes (11 lines) | Phase 1 run-closed guard | small merge at the sync point |
| `stage_units.py`, `stage_read.py` | small edits | Phase 1a | do after Phase 0, merge master first if theirs landed |
| `stage_stages.py`, `stage_steps.py`, `prompt_inputs.py`, `replies.py` | heavy | none in Phases 0 to 2 | not touched |
| `design/fitgap_run.py`, p10 prompts | fit-gap work coming | Phase 1b, Phases 2 and 3 | wait for their work to land first |
| Prompt versions for p02, p03 units, stages, steps | yes (v2, v3 not yet active) | Phase 3 | compaction starts from the version they activate; my version numbers are chosen after theirs merge, so `registry.json` does not collide |

Sync points: before Phase 1a and again before Phase 1b I ask you whether their work has been merged to `master`, then merge
`master` into `m9-performance` and re-run the gate. I do not merge into `master` myself; that is your decision at the end.

## Before starting (needs your decision)

1. Approve the branch and workspace above (creating the worktree, the junctions and the `.env` copy are the first actions).
2. Spec text (02 section 4.5 call-log fields, the schemas in 05 and 06, the fit-gap stage names if E1 is adopted) changes with
   this work. Each change is recorded in `docs/change-requests/2026-11-23-performance.md` and applied in the same change.
   Approving this plan approves those spec edits.
3. Live comparison runs send document text to the Anthropic API, only on initiatives the live-AI switch already allows.
4. Rate limits: please look up the organisation limits for the key (requests, input tokens and output tokens per minute, per
   model, on the limits page of the Anthropic Console, or ask whoever owns the key). Phase 1 chooses its starting concurrency
   from them.
5. Your time for the blind quality reviews in Phases 3 and 5 (a few hours in total).
6. How the v0.8 reference file was validated: checked against the source documents by a person, or produced by a model (for
   example in Claude Chat)? Until you say, it is a regression baseline only (see the quality gate).

## Phase 0: measure, reconcile, set the baseline (first, no behaviour change)

- `backend/ai/call_log.py`, `backend/ai/gateway.py`: add optional `latency_ms`, `cache_creation_input_tokens`,
  `cache_read_input_tokens` and a `rate_limit` snapshot from the `anthropic-ratelimit-*` headers (kept only if short plain
  values, as `request_id` is today). `_attempt` already measures latency (`gateway.py:463`). Fields default to None and are left
  out of the JSON when None, so old lines and the token assertions in `test_gateway.py` still hold. Update `test_call_log.py:67`.
  Headers: `client.messages.with_raw_response.create(...).parse()`; error paths read `exc.response.headers`.
- `scripts/dev/api_contract_check.py` (live, synthetic text, a few calls, outside the gate like `smoke-api.ps1`): proves with the
  installed SDK 2.12.0 that raw responses, `messages.stream().get_final_message()` (and that its type passes `_read`'s
  `isinstance(..., Message)`), `cache_control` on a text block, the usage cache fields, and the rate-limit headers all work
  with structured output; and measures cold versus warm schema latency and first-token delay.
- `scripts/eval/perf_report.py`: per stage wall clock, calls, tokens, tokens per second, retries, discarded output, from the call
  log and `response.json`. Reconcile its totals with the run records (including split attempts and re-asks) before any forecast.
- `scripts/dev/compare_prompt_versions.py` (generalise `compare_rules_prompt.py`): two prompt versions on the same stored inputs,
  writing the quality-gate measures and a blind side-by-side sheet to `data/reports/`. Take the baseline snapshot with it now.
- Rank the stored `parse_failures` and failed asks to find which reply checks cause re-asks (feeds Phase 1 and Phase 3).
- `backend/design/timing.py`: raise `STAGE_TIMEOUT_SECONDS` (reading 1,800, drafting 1,200, classifying 1,800); later derive them
  from batch count and concurrency.
- Test the existing batch engine's cancel and split behaviour (`test_batching.py`) before changing it.

## Phase 1: concurrency and batch sizing (A, F1)

Split in two: 1a (engine, gateway admission, Discover stage 2a and page transcription) and 1b (fit-gap), because the other
thread is about to change the fit-gap code. Each starts at a sync point (see the branch section).

Pattern already in the repo: `discover/batching.py` `BatchEngine` + `Task(run, commit, split, give_up)` used by `stage_rules.py`.
Workers only ask and check the reply, with no store writes; the coordinator commits.

- HARD GATE: no stage runs above concurrency 1 until these pass as deterministic tests: stable task identity, id allocation,
  split ordering, and identical canonical output at concurrency 1 and 4 on scripted replies (including splits, give-ups, retries
  and Cancel). Until then the default stays 1 in code and the setting cannot raise it for that stage. This is an approval
  condition, not just a test to run.
- Determinism by construction, not by commit order. Rules already use positional ids and re-sort on write. For evidence units
  the allocator counts per source and page and a call covers its own pages, so completion order should not change ids; the
  first step confirms that in code, and an id already given cannot be repaired by sorting afterwards, so the id must be
  derived from the task's identity before commit. Where a counter is global, key it by a stable task identity (stage, source,
  batch, split path). Stored lists are sorted by id on write. Add an ordered-commit option only for a stage that still needs it,
  with a bounded buffer.
- Admission control, process-wide and in the gateway layer, not only inside one batch engine: every API request from any
  concurrent stage asks the controller before it starts. After a 429 or overload the controller stops admitting new requests for
  all stages until the reset or `Retry-After` time (with jitter), so already-queued workers do not all retry at once; gateway
  retries re-enter admission instead of sleeping on their own. It also slows admission when the rate-limit headers show the
  remaining budget is low. Only real pressure (429, 5xx, timeout, lost connection) counts as pressure, not `unexpected`, which may be
  a code defect. Concurrency recovers slowly (by elapsed time and recent failures, not after 4 successes). The capacity formula
  below is a starting estimate, not a guaranteed worker count. The controller cannot see the other thread's calls, but the
  headers show the shared remaining budget.
- Cancellation, three separate outcomes, each tested:
  1. No late result is committed to a closed run: a run-closed guard so a worker that finishes after Cancel or after the run ended
     cannot update the run record or store (`ctx.account`, `ctx.keep_result` stay coordinator-only).
  2. No new API request starts once Cancel is seen: the admission controller and `ctx.checkpoint` refuse it.
  3. A request already on its way cannot be stopped without streaming (`ThreadPoolExecutor.shutdown(wait=False, cancel_futures=True)`
     does not stop running threads): it is allowed to finish without committing, and its tokens are still counted in the call log.
     With streaming (Phase 4) the stream is closed so generation stops.
  Kill-and-restart tests: no duplicate units, no half-written files, no run marked complete with unresolved work.
- `discover/stage_units.py` (`extract_units`, `_run_call`): worker = read pages, render, `ask` with `_reply_checks`, cut-off
  halving; coordinator = `allocator.assign`, `_unit_findings`, `ctx.account`, build units, `replace_units`, `_mark_pages`,
  `record_calls`, `work.keep`. The racy `taken` capacity check in the worker is done against a snapshot and again in commit.
- `discover/stage_read.py` (`_transcribe`): one Task per page that needs vision.
- Phase 1b, after the other thread's fit-gap work has landed: `design/fitgap_run.py` drafting and classification batches become Tasks. The read-modify-write of questions and
  `_write_requirements` move into commit; the `AskFailed` write in `_classify_batch` moves to `give_up`; `handle.check()` runs
  in the coordinator loop.
- Concurrency plumbing: `FitGapEnv` and the P-03 `Environment` get `concurrency` from `EXTRACT_CONCURRENCY`. For the stages
  added here the default is 1 (today's behaviour) until the ramp test passes. Reference (replay) runs always use 1, because
  replay pairs replies by call number.
- Capacity model for choosing the number: one worker generates about 14k output tokens a minute (about 240 tokens a second).
  Useful workers = your output-tokens-per-minute limit divided by about 14k, and also within the input-token and request limits.
  The 4-worker rules run averaged about 39k output tokens a minute with no 429. Ramp 2, 4, 6, 8 on the same workload, recording
  sustained tokens per minute, 429 count and wall clock, and keep an operating margin.
- F1 batch sizing: choose batch sizes from measured tokens per item so replies stop being cut off (smaller batches also give
  more parallelism); keep halving as the safety net.
- Tests: scripted replies at concurrency 1 and 4 give identical canonical output; one failing call does not stop the others;
  Cancel mid-run; (`test_discover_pipeline_units.py`, `test_discover_pipeline_read.py`, `test_design_b.py`, `test_batching.py`).

## Phase 2: caching mechanism and a cache-only classification prompt (C)

Facts checked in the docs: the minimum cacheable prompt for Haiku 5.5 appears to be 512 tokens (confirm on the model page),
cache reads cost far less than normal input and are described as not counting like normal input against rate limits, a
change of the output schema invalidates the prompt cache for that request, and a new schema pays a one-time compile delay
(kept 24 h). So caching works within one prompt and one schema; sharing one cached unit list across different Discover prompts
is dropped.

- `ai/prompt_loader.py`: a marker line in the template and `cached_inputs` in `meta.json`. `RenderedPrompt` gains `static_text`
  (shared fragments, instructions and the constant inputs) and `variable_text`; `text` stays the join, so `input_hash` and
  `template_hash` do not change for old prompts. The loader checks that only cached inputs appear before the marker.
- `ai/gateway.py`: `GatewayRequest` gets an optional `cache_prefix`, sent as its own text block with `cache_control`; images go after
  it. The logged `input_hash` still hashes the joined text.
- `p10.classify_fit_gap` v2 = reorder only (same schema): instructions, then the constant target units (cached), then the batch's
  requirements. Measure cache read tokens, input latency and cost against v1 with `perf_report.py`. Because the fixed
  instruction prefix of any prompt may now exceed 512 tokens, the measurement also shows whether the other prompts gain.
- Fan-out: run the first batch alone until its response has started, then release the rest (with streaming, at the first
  token; without it, when the first reply arrives).

## Phase 3: compact output, one prompt at a time (D, F2)

Coordination: p02, p03 evidence units, stages and steps prompts are being changed by the other thread (v2 and v3 exist but are not
active). I do not touch those prompts until their work is merged; my compaction then starts from whichever version they activate, with
the next free version number. The same applies to the p10 prompts once their fit-gap changes land.

Each prompt: new version, its reader (`extra="forbid"` classes in `discover/replies.py`, `design/replies.py`, `roles_replies.py`),
schema, `meta.json` changelog, `tests/cases.json`, `planted_faults.json`, `example_reply.json`, and the test helpers that build
full replies (`extract_support.rule_item`, `discover_support.unit`, `design_runs_support.classify_item`). Old version stays active
until the quality gate passes; then one registry line flips. Cache attribution stays clean because only classify v2 changed the
layout.

- `p03.extract_evidence_units` v3: drop `source_id`, `mode` (code knows both) and `temp_id` (positional, stable across splits
  and retries); omit null `variant`; default `legal_reference`. Remove `mode_matches_page` and `id_resolves(source)` from the
  prompt's verifier list: with the model no longer writing them they would verify nothing, and the record must not claim them.
  Page mode becomes a code-set fact. `location` stays and is still checked by `location_ok` and `quote_ok`.
- `p08.extract_rules` v3: drop `verify_externally`, rule-level `legal_reference`, `split_group`, `other_reason`, `question_hint`
  (code derives them from the units or no screen or verifier reads them; the draft prompt input stops reading them). Must-have
  `criteria`, `trigger_words` and `reason` only when the value needs them.
- `p10.classify_fit_gap` v3: drop `search_partial` (code recomputes it) and `gap_reason` (no screen reads it); `local_change` only
  for Local Process Change; `question_to_ask` only for Not Evidenced; `target_unit_ids` and `trigger_words` only when a unit is
  cited; `gap_type` defaults to None. Test removing `reading` (shown in line details) with blind reviewers who must justify
  the disposition from what remains.
- Short JSON keys: only as a later ablation, kept only if it passes the 10% rule.
- Later Discover prompts (`p03.propose_stages_and_lanes`, `p03.extract_steps`, `p06.map_units_to_capabilities` which writes up to
  23k tokens, `p07.derive_open_items`): first a short analysis of what screens and verifiers read, then new versions where
  fields are unused.
- Haiku routing: compare drafting, stage proposal and open items on Haiku against Sonnet with the quality gate (a copy of `.env`
  with `ANTHROPIC_MODEL_GENERATE` on Haiku, no code), then decide per prompt.
- F2 targeted re-ask: a failing item is rejected on its own; for a coverage failure only the uncovered pages are asked again.
  Which checks get this comes from the Phase 0 ranking.
- Prompt-injection regression: the planted-instruction cases stay in `planted_faults.json` for every new version.

## Phase 4: streaming and progress (G)

- `ai/gateway.py` `_send`: `messages.stream(...)` with `get_final_message()`; the final assembled reply must still pass the full
  schema and verifiers (fragments are never used on their own). Keep retry, cancel and logging behaviour; record time to first
  token. A progress callback shows tokens so far per active call in the run record; the stage screen shows pending, active
  and committed batches. Test transport fakes need server-sent events.

## Phase 5: decisions and spikes

- E1 (merge requirement drafting into classification): not built by default. After Phases 1 to 3, drafting should cost about
  1.5 to 2 min; build E1 only if that is still worth saving. If built: new prompt `p10.draft_and_classify_fit_gap` v1 with the
  rule id and source references fixed as inputs, per-line fallback as today (a failed statement means no classification, with the
  reason), Q2 kept, one stage on screen "Writing and classifying each requirement", and the extra gate: zero requirements drafted
  to fit the target (test on about 40 cases with partial, missing or contradictory target evidence, statements compared with the
  independently drafted ones). It also needs the prototype-comparison note and Fidelity check for the stage text.
- E2 (rules straight from pages together with the units): a time-boxed spike and a written go or no-go. It needs the roles list
  for `actor_in_list`, rules are cut from 16-unit cross-source batches while page calls are 5 pages of one source, and rules cite
  unit ids that do not exist inside a page call. Go only if rule coverage, actor validity, cross-page rules and traceability
  match on the reference data.
- Optional: run the P-03 stages link and open items beside steps (they read the unit list, not each other's output, to be
  confirmed in code); it changes the five-stage screen, so only if the measured gain still matters.
- Deferred, not planned: local keyword retrieval to shortlist target units (changes what "search coverage complete" means),
  the Message Batches API (no interactive latency gain), keeping the complete units of a cut-off reply (conflicts with "not repaired").

## Verification

- `scripts/check.ps1` green (ruff, mypy, pytest, golden tests with `GOLDEN_REQUIRED=1` once, ESLint, tsc, Vitest).
- Equivalence: same units, rules and dispositions at concurrency 1 and 4 on scripted replies; kill-and-restart tests.
- Before and after with `perf_report.py` on the reference initiative: wall clock per stage, calls, tokens, cache read tokens, 429 count,
  first-token delay.
- The quality gate per changed prompt before each registry flip.
- UI changes (progress, any stage name) checked in the built-in browser at 1440 x 960, with the comparison note in `docs/checks/`.
- `/code-review` and the `code-reviewer` and `spec-conformance` subagents before commit; commits reference requirement IDs.

## Risks

- Unknown rate limits: output tokens per minute is the likely ceiling; mitigated by the capacity model, the ramp, shared pause and logging.
- Quality loss from Haiku or shorter output: mitigated by the gate; the registry never flips on a failed comparison.
- Non-deterministic ids: ids keyed by stable identity, sorted writes, equivalence test.
- Late writes, duplicates after a crash, falsely complete runs: run-closed guard, idempotent task identity, atomic file writes, tests.
- Cache needs a byte-identical prefix and a changed schema invalidates it: measured in Phase 2; no cross-prompt sharing assumed.
- Streaming type and fake-transport work in the gateway tests: proven first in the contract script.
- Stored state compatibility (`drafting` stage key if E1 is built, old run records): read old, write new.
- Whole-file rewrites on each commit stay serial on the coordinator; checked in the benchmark.
- Logs and reports: metadata only, never document text.

## Expected effect (estimates, target not commitment)

| Run | Today | After Phase 1 | After Phase 3 |
|---|---|---|---|
| Discover P-03 | 18 min | about 8 | about 5 |
| Roles and rules P-08 | 11 min | about 6 | about 4 |
| Fit-gap P-10 | about 40 min | about 7.5 | about 5 (about 4 if E1 is built) |

If the real limit allows only 4 parallel calls, the Phase 1 numbers are about 1.5 times higher.

## What changed from revision 2

- Work happens on a new branch `m9-performance` from `master`, in its own worktree with its own `data/`, call log, ports and `.env`
  copy, so the other thread's uncommitted work and live runs are not touched. A file-overlap table and two sync points (before
  Phases 1a and 1b) decide when to merge `master` in. Phase 3 prompt work waits for the other thread's prompt versions.
- Reference data is a regression baseline until you confirm it was checked against the sources; a small source-checked sample
  is added to the gate.
- Concurrency above 1 is an explicit hard gate: stable identity, id allocation, split ordering and canonical-output equivalence
  must pass first, and the default stays 1 until then.
- Rate control is process-wide admission control in the gateway layer (honours reset and `Retry-After`, jitter, header-driven
  slowdown), not only a pause inside one batch engine.
- Cancellation is three separate outcomes: no late commit, no new request after Cancel, running requests finish uncommitted
  with tokens counted (stopped for real only with streaming).
- Phase 1 is split into 1a and 1b; Phase 0 is the only phase that may start without a sync point.
- The Haiku 5.5 caching minimum (512 tokens, from a docs search summary) stays "to be confirmed by the contract script", not assumed.

## What changed from revision 1

- Added the quality gate built on the reference data, with a zero-critical-error rule and blind review.
- Added a capacity model for concurrency and a shared rate controller; `unexpected` no longer counts as pressure.
- Replaced "ordered commit" with determinism by construction (stable ids, sorted writes); ordered commit only where needed.
- Cache layout and schema compaction are separate versions (classify v2 reorder-only, then v3 compact); cross-prompt cache sharing dropped.
- Streaming moved to its own later phase; an API contract script now comes first.
- Added cancellation, recovery and restart tests and a run-closed guard.
- E1 is gated and not built by default; E2 stays a spike.
- Redundant verifiers removed from prompt lists when code supplies the value.
- Adoption thresholds for compaction (20%) and short keys (10%).

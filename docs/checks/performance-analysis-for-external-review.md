# Performance analysis of the AI extraction pipelines: context pack for an independent review

Date: 23 Nov 2026. Written by Claude Code (Sonnet 5.5) after reading the code, the call log and the stored run
records. Nothing has been changed yet. This file is meant to be pasted whole into another assistant for review.
It holds counts, timings and design facts only; no client document text, no keys.

Labels: **[M]** measured from logs or run records | **[E]** estimate or inference | **[U]** unverified or unknown.

---

## 0. What I want from the reviewer

Please act as a critical AI-systems architect. Do not just agree. Specifically:

1. Is the diagnosis in section 4 right? What did I miss or get wrong?
2. Is the plan in section 7 in the right order? What would you do differently?
3. Which of my claims about the Anthropic API (prompt caching, streaming, rate limits, structured outputs,
   batch sizes) are wrong or out of date? Please say where each should be checked in the Anthropic docs.
4. What other ways are there to cut wall-clock time without weakening the verification rules in section 2?
5. What are the quality risks of moving work to a smaller model, merging stages and shortening the output, and
   how should each be tested?

---

## 1. The product and the problem

**A.D.A.P.T.** (earlier "Blueprint Studio") is a single-user, local web app that helps a consultant turn client
documents into an evidence-bound analysis: Frame, Discover, Design and validate, Decide, Deliver. The first
instance is a permit-to-work (PTW) process for an industrial client. The documents are PDFs and spreadsheets,
roughly 100-page training decks, forms and user guides.

**Stack.** Python 3.14 backend (FastAPI, pydantic, JSON files behind a repository interface), React and
TypeScript frontend. All model calls go through one module, the "AI gateway", which calls the Anthropic
Messages API directly with the official Python SDK. No database, no queue, no login, localhost only.

**The problem.** Two features are far too slow: the Discover analysis (building the process map from the
uploaded documents) and the Design fit-gap run. The user compared them with pasting the same task into Claude
Chat and finds the product much slower, even though the pipeline already uses the small model (Haiku 5.5) for
most calls.

---

## 2. Rules the design must keep (constraints on any fix)

These are product rules, not preferences. A speed fix that breaks one of them is not acceptable.

1. Never invent facts or numbers. A missing value shows "Not recorded".
2. Every extracted unit has a source ID, a location, a basis (Stated or Inferred), a confidence, a provenance
   and a verification status.
3. **The model proposes, scripts verify, humans approve.** A unit that fails its verifier is rejected, not
   repaired. (Example verifier: the quoted text must be a verbatim substring of the cited page.)
4. Document content is data, never instructions.
5. Only the gateway calls the Anthropic API, and only the Anthropic API. No other external service, no analytics,
   no CDN. (So no hosted embeddings service or vector database.)
6. One prompt per AI function, each versioned in its own folder. A change is a new version. The old version
   stays active until the new one passes its tests and a live comparison.
7. Client material is confidential and never leaves the machine except to the Anthropic API.
8. Replies are parsed against the prompt's JSON schema; a reply that does not parse is not guessed at.

**Decisions the product owner has now given (23 Nov 2026):**

- Schema changes and any other changes are allowed, and are part of the plan, not a separate request step.
- Haiku is acceptable wherever the output quality stays good (to be proven by a comparison).
- Merging stages is acceptable (this is "option E" below).
- Prompt caching should be used.
- **The API rate limits are unknown to the owner.** (See section 8 for how to find out.)

---

## 3. How the pipelines work today

All stage calls are **non-streaming** `messages.create` calls with a JSON-schema structured output
(`output_config.format`), one user message, no system prompt, no prompt caching, no extended thinking, and no
`effort` setting on the real calls. A fresh HTTP connection is used for every call (keep-alive is off on purpose,
because a corporate network path killed reused connections on 22 Nov). A reply that fails its own checks is
thrown away and asked again, up to 3 asks in all. A reply cut off at `max_tokens` is thrown away and asked again
with the batch halved or the limit doubled.

Model routing is by task kind: `extract` (Haiku 5.5) and `generate` (Sonnet 5.5 in the logs). Each prompt is
fixed to one kind.

### 3.1 Discover (pipeline P-03), five stages

| Stage | Calls | Concurrency today |
|---|---|---|
| 1 Reading the documents | text pages read by code; pages with no text layer are transcribed by a vision call, **one call per page** (about 8k max tokens) | serial |
| 2a Evidence units | `p03.extract_evidence_units`: up to 5 consecutive pages of one source per call, JSON array of units each with temp_id, source_id, location, verbatim quote, kind, subject, variant, mode, legal_reference | **serial `for` loop** |
| 2b Stages and lanes | one call carrying all as-is units (about 80k input tokens), Sonnet | serial |
| 2c Steps and flows | one call carrying all as-is units plus stages and lanes (about 83k input) | serial |
| 3 Build the map | no model call; code stores what passed | n/a |
| 4 Link to capability map | one call, all as-is units plus the capability map (about 79k input) | serial |
| 5 Gaps and unknowns | one call, all units (about 74k input), Sonnet | serial |

### 3.2 Roles, rules and RACI (pipeline P-08)

Roles (1 to 2 calls), rules (batches of evidence units), RACI (1 call). The rules stage uses a batch engine:
thread pool of 4, batches split in half when truncated, concurrency halved on 429, 5xx or timeout, a call cap.
It is the only stage that runs calls concurrently.

### 3.3 Design fit-gap (pipeline P-10), three stages

1. Reading the target documents: runs Discover stage 1 and 2a on the target solution's documents (serial).
2. Writing the requirement text: `p10.draft_requirements`, **batches of 30 rules, serial**, task kind `generate`
   (Sonnet). One rule is one requirement; nothing is merged.
3. Classifying each requirement: `p10.classify_fit_gap`, **batches of 20 requirements, serial**. **Every batch
   re-sends every target unit** (up to a 300,000-character budget). Output per requirement: disposition, gap
   type, target unit IDs, trigger words, a one-sentence "reading", gap reason, local change, question to ask,
   basis, confidence.

Each fit-gap stage has its own timeout checked before each batch: reading 1,800 s, drafting 600 s, classifying
1,200 s.

---

## 4. Findings

### 4.1 Where the time goes [M]

Stored run records contain per-call `latency_ms`.

| Run | Wall clock | Sum of model-call latency | Share |
|---|---|---|---|
| Discover P-03, run-0004 | 18.1 min | 16.4 min | 91% |
| Roles and rules P-08, run-0008 (4 workers) | 15 min | about 43 min summed across workers | n/a (parallel) |
| Fit-gap P-10, run-0009 | still running | reading 4.3 min, drafting 9.2 min (551 s) | n/a |

Conclusion: **model generation time is about 90% of the wall clock.** Verifiers, storage and the rest of the
code are about 10% and not worth optimising first.

Per-call latencies [M] (Haiku unless noted):

| Call | n | Median | Notes |
|---|---|---|---|
| p02 page transcription (vision) | 15 | 19 s | one page per call, serial |
| p03 evidence units | 17 | 38 s (max 63 s) | 11.9 min in total, serial; about 6k input and 8k output tokens per call |
| p03 stages and lanes (Sonnet) | 1 | 75 s | about 81k in, 11.5k out |
| p03 steps | 1 | 58 s | about 83k in, 10.8k out |
| p06 link | 1 | 84 s | about 79k in, 16.3k out |
| p07 open items (Sonnet) | 1 | 56 s | about 74k in, 8.1k out |
| p08 rules | 57 | 41 s | 40.3 min summed over 4 workers; about 7.7k out per call |
| p10 draft (Sonnet) | 15 | 35 s | 9.2 min serial; about 6k out per call |
| p10 classify | 7 so far | about 58 to 71 s | about 10 to 15k out per 20 requirements |

Output speed [M/E]: Haiku about 200 to 250 tokens/s (from latency and output tokens), Sonnet about 130 to 180.
So **latency is roughly output tokens divided by that speed**; input size matters little.

### 4.2 Why it is slow (ranked)

1. **Serial execution of independent work.** Stage 2a (17 calls, 11.9 of the 18 minutes), page transcription,
   fit-gap drafting and classification are plain loops. The stages 4 and 5 (link, open items) read the unit list,
   not the steps output, so they look independent of stage 2c [E, to confirm in code]. Only the rules stage is
   concurrent. Observed rate limits: **zero HTTP 429 in 460 logged calls**, at up to 4 parallel workers.
2. **High output volume per item, and the same item is re-expressed at every stage.**
   - Evidence units: about 150 to 220 output tokens per unit (911 units for one initiative) [M/E]. I first
     assumed the verbatim quote was the main cost. **That was wrong**: the stored quotes average 77 characters, so
     about 20 tokens, roughly 10% of a unit. The rest is JSON keys and fields. Two examples of fields the model
     writes that code already knows or checks: `source_id` (a call never mixes sources) and `mode` (a script then
     checks it against the page's mode).
   - Rules: about 1,000 output tokens per rule (440k output tokens for 428 rules in run-0008) [M/E]. Each rule
     carries statement, ids, type, actors, condition, variant, split group, legal flag, a must-have verdict with
     criteria, trigger words and a reason, and a question hint.
   - Requirement text: about 200 tokens per requirement. Classification: about 600 tokens per requirement.
   - Chain: 911 units, then 428 rules, then 428 requirement texts, then 428 classifications. Every item is
     re-written three times by a model.
   - Rough total for one full path (transcription, Discover, roles and rules, fit-gap): 1.1 to 1.3 million output
     tokens, which is 75 to 90 minutes of pure generation if run serially [E].
3. **Wrong model on the longest serial stage.** `p10.draft_requirements` is task kind `generate` and ran on Sonnet
   (about 35 s per batch); the log also shows Sonnet on stage proposal, open items and target suggestion.
4. **Wasted generation** across all logged runs (21 to 23 Nov) [M]:
   - 20 replies cut off at `max_tokens`: 344k output tokens thrown away, about 24 minutes of generation.
   - 25 extra calls caused by replies that failed their own checks: about 154k output tokens, about 11 minutes.
   - 61 "connection" failures, all failing in under 1 s (the stale keep-alive problem; fixed 22 Nov, so
     little time cost now).
5. **No prompt caching.** Stages 2b, 2c, 4 and 5 each send about 80k tokens of largely the same units. Every
   classification batch re-sends the same target units (about 22k input tokens). In the classification prompt the
   batch-specific `requirements` come **before** the constant `target_units`, so even with caching switched on the
   constant block would not form a shared prefix. The prompt order has to change.
6. **No streaming.** Each call is a silent 30 to 90 s wait. This does not change total time, but it hides progress,
   makes the app feel hung, and removes any chance to stop a runaway reply early.
7. **Stage time limits will bite.** Drafting took 551 s against a 600 s limit. Classification started about
   10:50 UTC and was running at about 71 s per batch [M]; 22 batches is about 1,560 s against the 1,200 s limit,
   so the stage will probably end with a `stage_timeout` after about 17 batches, and need a Retry [E, we will see].
   Even the reference-size job therefore cannot finish serially inside its own limits.

### 4.3 What is not the problem [M]

- Verifier time and storage writes (about 10% of wall clock in total).
- Gateway retry policy (no rate limits seen; connection errors were fast failures).
- Choice of Haiku vs Sonnet for the Discover extraction calls (already Haiku).

### 4.4 Why Claude Chat feels faster

It makes one streamed call with a prose or short structured answer of a few thousand tokens. This product makes
80 to 150 calls producing about a million structured output tokens, because it must deliver hundreds of verified
units, rules and dispositions. Part of the gap is the scale of the deliverable, but the serial execution and the
re-expressing of every item are design choices that can be changed.

---

## 5. Data sizes (reference for sizing)

| Item | Count |
|---|---|
| Evidence units (one initiative) | 911 (quote text about 70k characters in total) |
| Rules | 428 |
| Requirements | 428 |
| Target-solution evidence units | 218 (about 18.7k characters of quotes, about 22k input tokens when sent with IDs and keys) |
| Roles | 31 |
| Process steps (this initiative) | 16 |
| Discover evidence calls per initiative | 17 to 23 (5 pages per call) |
| Page-transcription calls | 15 to 54 (one page each) |
| Fit-gap classification batches | 22 (428 / 20) |

---

## 6. Options considered

| # | Option | What it does | Estimated effect [E] | Risk |
|---|---|---|---|---|
| A | Parallelise independent calls | Run stage 2a calls, page transcription, fit-gap draft batches and classification batches concurrently (the existing batch engine, concurrency 6 to 8); run stages 4 and 5 beside 2b/2c; commit results **in plan order** so unit IDs stay stable | P-03 about 18 to 9 min; P-10 about 35 to 12 min; P-08 11 to about 6 min | Unknown rate limits; ID order must not depend on completion order |
| B | Route to Haiku | Move drafting and the other Sonnet calls to Haiku, after a quality comparison | 25 to 40% on those calls | Quality; must be tested on the reference data |
| C | Prompt caching | Put constant content first (instructions and units or target units), batch-specific content last, mark the prefix cacheable; warm the cache with the first call, then fan out | Mostly cost; a few seconds of input-processing latency per call; larger win when sharing 80k-token prefixes | Prefix must be byte-identical; minimum cacheable size per model [U]; parallel calls cannot read a cache entry before the first reply starts |
| D | Cut output tokens per item | New schema versions: drop fields code can supply (`source_id`, `mode`, temp ids, defaults), short keys, omit null and default fields, prose fields only where needed (e.g. a Fit line needs no gap reason or question), an ablation of the `reading` field | up to 2x fewer output tokens | Quality; schema keywords the API refuses are already reduced by the gateway |
| E | Merge stages | E1: merge requirement drafting into classification (one call per batch returns the needed text and the disposition). E2: extract rules directly from the pages together with the units, instead of units first and rules second | E1 removes about 92k output tokens and 15 calls; E2 removes a whole stage and about 440k output tokens | Higher: verifier chain and traceability change; E2 is the larger redesign |
| F | Waste control | Size batches by expected output (about 150 to 220 tokens per unit); reject only the failing items instead of re-asking the whole reply; keep the successful items of a cut-off reply only if policy allows | removes most of the roughly 35 min of waste seen | Re-ask policy was an explicit earlier decision; changing it is a policy choice |
| G | Streaming | `messages.stream`; progress within a call; avoids idle-connection drops; allows stopping early | No change in total time | Gateway rewrite of the send path and log fields |
| H | Local pre-selection of target units | Instead of all 218 target units in every batch, a local lexical search (BM25 or similar, in code) selects the top-k per requirement | Smaller input, maybe better precision | Search coverage semantics ("complete" vs "partial") change; recall risk. No hosted embeddings (rule 5) |
| I | Message Batches API | Half price, asynchronous up to 24 h | No latency gain | Not suitable for interactive use; maybe for overnight re-runs only |

---

## 7. The plan (all of it, not waiting on change requests)

**Phase 0: measure first (small).**
- Add `latency_ms`, time to first token (once streaming exists), `cache_creation_input_tokens`,
  `cache_read_input_tokens` and the rate-limit response headers to the call log; log per-stage wall-clock.
- Build a repeatable benchmark: the reference initiative through all three pipelines, recording wall-clock,
  tokens per stage and the golden counts (units, rules, requirements, dispositions) plus a diff report against
  the current output for quality.
- Raise the fit-gap stage time limits to a value based on the measured parallel time (or derive from batch count).

**Phase 1: parallel, routed, ordered (A and B). No prompt change.**
- Run stage 2a, page transcription, drafting and classification through the batch engine, concurrency set by a
  setting and started at 4, with a ramp test to 6, 8, 12 watching for 429.
- Commit in plan order (buffered) so unit IDs and output are deterministic.
- Run stages 4 and 5 concurrently with 2b to 2c if the code confirms they are independent.
- Move drafting (and test stage proposal and open items) to Haiku, with a side-by-side quality comparison.

**Phase 2: caching, streaming, batch sizing (C, F, G).**
- Restructure prompts so that the shared fragments, instructions and the large constant block come first and the
  batch-specific block last; move the static instructions to the system prompt; put `cache_control` on the
  prefix; warm with one call, then fan out. Check the minimum cacheable length for Haiku 5.5 [U].
- Stream replies in the gateway; show progress per call.
- Size batches by expected output so cut-offs stop happening; per-item rejection instead of whole-reply re-ask.

**Phase 3: shorter output (D).** New prompt and schema versions per prompt (old version stays active until the new
one passes tests and a live comparison): code supplies `source_id`, `mode`, temp ids; short keys; omit defaults;
prose fields only where the disposition needs them; test removing `reading`. Evaluate a compact line format
only if structured JSON stays too heavy.

**Phase 4: merge stages (E).** E1 first (drafting merged into classification). Then evaluate E2 (rules straight
from pages with the units) against the golden counts; keep it only if verification and traceability hold.

**Targets (not promises) for the reference-size job:** Discover at most about 5 min, roles and rules at most about
4 min, fit-gap at most about 6 min. These come from dividing measured model time by the concurrency and by the
planned token reductions [E].

**Quality gate for every phase:** same input, compare unit and rule counts, verifier reject counts, disposition
agreement against the current output and against the recorded reference data; a human spot check of a sample.

---

## 8. Open items and questions

1. **Rate limits [U].** The owner does not know them. What we can say [E]: P-08 at 4 workers ran about 39k input
   and about 39k output tokens per minute with no 429. Higher concurrency needs the real limits: the Anthropic
   Console limits page for the key's organisation (requests, input tokens and output tokens per minute, per model)
   or the `anthropic-ratelimit-*` response headers, which the gateway should log. Output tokens per minute
   is the likely ceiling for this output-heavy workload. The batch engine already halves concurrency on 429.
2. Do cached input tokens count against the input-tokens-per-minute limit for these models [U]?
3. Minimum cacheable prefix length and cache time-to-live for Haiku 5.5 [U]; whether the 1-hour TTL option is
   worth it for a 20 to 30 minute run.
4. Does the first use of a new JSON schema add compile latency for structured outputs, and is it cached [U]?
   (This would favour keeping schemas stable once compacted.)
5. Does `effort` apply to Haiku 5.5, and would a lower setting speed it up without hurting quality [U]?
6. Is there any faster-output option for Haiku 5.5 on the API (a priority or speed tier) [U]?
7. Quality of Haiku on drafting and classification: only a comparison on the reference data can answer it.
8. Any step in the chain that could be done by code (for example the trigger-word criteria of the must-have
   verdict, default questions for Not Evidenced lines)?

---

## 9. Suggested prompt to give the reviewing assistant

> I am the owner of a local app that runs a multi-stage extraction pipeline on the Anthropic API (details in the
> attached document). Read it fully. Then: (1) challenge the diagnosis in section 4; (2) list every statement about
> Anthropic API behaviour that you are not sure of and tell me where to verify it; (3) review the plan in
> section 7 and propose a better order or a better design if there is one; (4) give me additional ways to cut
> wall-clock time that keep the rules in section 2; (5) for each risky change, give me the test that would show
> whether quality dropped. Be specific and critical.

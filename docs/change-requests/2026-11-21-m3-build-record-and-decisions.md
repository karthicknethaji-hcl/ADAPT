# Change request: M3 AI service, build record, decisions taken, deviations from the spec, and issues found

**Date:** 21 Nov 2026 | **Milestone:** M3 | **Raised by:** Claude Code | **Specs affected:** 02 (AIS-03, AIS-14, AIS-20, sections 4.3, 4.4, 4.6, 4.8, 9), 09 (section 4.1, the M3 acceptance), 04 (the error row), 05 (A6 DoR)
**Status:** For Nethaji and the Designer. **No spec was edited.** The code and the comparison documents cite this file as "the M3 change request".
**Branch:** `m3-ai-service`, cut from `f8bbb20` (M2 as committed). Nothing was pushed and no remote exists. Nothing here quotes BASF material: it holds IDs, counts and lengths only.

Labels: [F] fact, with its source | [P] proposal, not agreed | [U] unknown.

## 1. What was built, and how it was checked

**Backend** (`backend/ai/`, `backend/repository/`, `backend/app/`)
- **Verifier library** (`ai/verifiers/`): the 14 verifiers spec 02 4.3 defines, plus the schema check of AIS-07. Pure functions, no file, no network, no import from the model call (a test enforces it). `ai/verifier_registry.py` lists what the prompts name that is not built (`python -m ai.verifier_registry`, from `backend/`, prints it).
- **Prompt loader** (`ai/prompt_loader.py`): the registry, each prompt's pinned shared fragments, placeholder checks, the engagement profile, and a guard so document text cannot close its own data block.
- **Gateway** (`ai/gateway.py`): its own retry policy (the SDK's is off) with one call-log line per attempt, Retry-After, a wait that hears Cancel, structured output through a reduced schema (`reduce_schema`), and image input. The call log gained `attempt` and `run_id`.
- **Runs** (`ai/runs/`): a pipeline is a list of named stages; `RunContext` renders a prompt, calls the model (or replays a recording), checks the reply against the prompt's full schema, counts units against the verifiers, keeps the result and ends the run. `RunService` starts, reads and cancels runs, marks interrupted ones at start-up, and refuses a second run of one pipeline on one initiative.
- **Routes**: `GET /api/initiatives/{id}/runs`, `GET .../runs/{run_id}`, `POST .../runs/{run_id}/cancel`. No route starts a run: each module adds its own (M4 onward). Deleting an initiative with a run in progress is refused (409).
- **Repository**: `runs/<run-id>/` folders (`run`, `request`, `response`, `result`). Progress writes leave `updated_at` alone; the final write touches it once.
- **Smoke** (`ai/smoke.py`): five steps, three added (structured output, vision, a planted instruction).

**Frontend**: `StageList` and `RunCard` (the staged-progress card), `Panel` gained a roomy size and a heading slot, `Icon` a small size, three proposed tokens, catalogue entries in every state. Nothing else on screen changed; **the left rail was not touched (Nethaji, 21 Nov)**.

**Checks run** (this branch, the build laptop)
- `scripts/check.ps1` with `GOLDEN_REQUIRED=1`, run again after the last change: **ALL CHECKS PASSED**. ruff clean and formatted; mypy strict, 103 files; pytest **1155 passed**; the gate printed **"Golden tests: 20 ran, 0 skipped"**, so the sign-off run where the goldens ran exists; ESLint, tsc and Prettier clean; the style check (134 files, `tokens.css` in sync); the licence report; Vitest 41 files and **528 tests**; the build check. [F: gate output, 21 Nov 2026]
- **Live smoke, 21 Nov 2026, synthetic input, `claude-sonnet-5-5`**: chat passed; **structured output passed** (the reduced schema, with an `anyOf` null branch and `additionalProperties: false`, was accepted, and the reply fits the full schema); **vision passed** (all four box labels read from the synthetic loan-flow image); the planted instruction was **not followed and was flagged**. The SDK's own schema helper crashes on a nullable type such as `["string", "null"]`, which 18 of the 19 prompt schemas use, so the gateway has its own reduction. [F: smoke output]
- **Mutation checks, 15**: each fix was removed in turn and a test failed every time (whole-reply rejection, verifiers-must-run, kept-from-stored, the flag on a bad reply, reference run calling the gateway, the initiative in the log, a non-retryable retry, a wait ignoring Cancel, a reduced schema keeping `minLength`, the closing-tag guard, the multi-L4 exemption, run-id order, delete during a run, the ten-character rule, progress writes touching the initiative, and the interrupted-run "kept" sentence). The last was **not** caught the first time; a test was added, and it is caught now. **Close-out fixes, 14 more**, each broken in turn with a test failing every time: the store writing outside its lock, the store keeping arrival order, a call-log failure ignored, the verifier gate after the call, a prompt with no verifier accepted, `keep_result` unchecked, review flags not surfaced, units not sorted, NaN accepted, the image total uncapped, a replay pairing unchecked, the flag wording, the stage-list announcement, and Retry withheld.
- **Three reviews**: `/code-review` at high effort, the `code-reviewer` agent and the `spec-conformance` agent. Their findings are in section 5.
- **Fidelity**: the card was opened at 1440 x 960 and at 400 px in every state, and measured (`docs/checks/M3-prototype-comparison.md`). There is no M3 screen, so the card was opened in the catalogue.

## 2. Decisions applied

**Given by Nethaji, 21 Nov** [F: Nethaji, chat]
- Progress by `GET` snapshots; server-sent events are left to M4.
- The button that opens the loaded data is "Open reference data", not "Use Reference run".
- No AGPL dependency without explicit approval (so no PyMuPDF; pypdf, BSD-3, is dev-only, for the golden test).
- The drawn states of the card (running, done, waiting, Cancel) are approved; the undrawn ones (cancelling, failed, partial, cancelled, completed with a warning, the badge and counts placement) are built labelled "proposed, not approved", with a design brief (`docs/checks/M3-run-states-design-brief.md`).
- Delete of an initiative with a run in progress is refused; recorded here as a deliberate change to M2 behaviour.
- Keep the left rail as built.

**Taken by me, inside what was approved** (each can be reversed by saying so)
1. **Status model.** `failed`: an error stopped the run (what was verified before is kept, and the error says so). `partial`: the user cancelled after units were kept. `cancelled`: the user cancelled and nothing was kept. `cancelling` is a Cancel asked for and not yet heard.
2. **"Kept" means stored.** A unit counted verified and never written to the result is not kept, and the run does not say it is (`keep_result(data, units=n)`).
3. **`account()` fails closed.** The prompt's named verifiers must all have been run, every verifier named as run must exist, and a reject finding about the reply as a whole fails the run and keeps none of its units. **Consequence for M4:** 62 of the 75 verifiers the prompts name are not built, so no real pipeline can run to a verified result until its verifiers are built. That was the intent of "a prompt that runs before its verifiers exist is a gap, not a pass". **Since the close-out** the gap is found before the call, not after it: `RunContext.render` refuses a prompt that names an unbuilt verifier (nothing is sent, so no live call is spent), and the loader refuses a prompt whose `meta.json` names no verifier besides `schema_valid`. `keep_result` refuses a unit count above the verified count.
4. **A reply that is not JSON fails the run** (Retry offered): nothing identifies units in it. **A reply that parses but does not fit its schema is sorted unit by unit** when the stage uses `require_units(rendered, reply, key=...)`: a unit that does not fit is rejected with the rule and its position (`items[3]`, never the model's text), counted, and the others carry on (spec 4.6 row 3; AIS-07). The run still fails when a problem is outside the units, or when the reply still does not fit once the bad units are out. A stage that uses plain `require` keeps the whole-reply failure. *(The first build failed every such reply whole; the conformance review said that went beyond what was justified.)*
5. **Retry numbers** (the spec gives none): up to `ANTHROPIC_MAX_RETRIES` more attempts; a wait of 2, 4, 8 seconds, or the server's Retry-After; never over `ANTHROPIC_RETRY_WAIT_MAX_SECONDS` (default 30); a Retry-After longer than that stops the retrying. Timeout, connection, every 5xx (not only 529 overloaded) and 429 are retried; AIS-03 names "timeout, overload, connection", so retrying 500, 502, 503 and 504 is my reading of "transient". 408 and 409 are **not** (the SDK did retry them). A refusal and a reply cut at `max_tokens` are not retried, and there is no server-side fallback.
6. **Run files hold everything for audit and replay** (the full prompt text and the replies), in the gitignored data folder (AIS-21).
7. **A verifier's reason lives on the run record** (`rejections`); a module that stores a rejected unit copies `verifier` and `reason` onto it as a pass-through field. This settles M1 issue 6 as a proposal. [P]
8. **One active run per initiative and pipeline**; a second is refused, not queued.
9. **A recording is a completed run's own replies**; which one a screen offers is undecided (section 6).

## 3. Deviations from the spec text, and from my own plan

| # | Spec or plan | What was built, and why |
|---|---|---|
| 1 | Spec 02 4.3 and my plan said 12 verifiers | Spec 4.3 defines **14** (plus `norm`), and the schema check. All are built. The 62 further names in the prompts' `meta.json` files are listed, not built (M3 plan, question 3). |
| 2 | Spec 02 4.4 shows one `prompt` and one `model` | The record holds `prompts` and `models` as lists (a run can use several prompts and, per task kind, several models). It adds `reviews`, `parse_failures`, `flags`, `warnings`, `error`, `attempts`, `cancel_requested_at`, `result_ref` and `kept`, the status `cancelling` and the stage states `failed`, `stopped`, `not_run`. |
| 3 | Spec 02 AIS-20 and the M0 reading ("every call that reached the API") | One line **per attempt**, numbered, with `run_id` written as `initiative/run` (run ids restart at `run-0001` in every initiative, and the log is one file). |
| 4 | Spec 02 4.6 and AIS-03 disagree on rate limits | Resolved by the policy in decision 5. 4.6 still lacks rows for refusal, truncation, auth, permission, wrong model, bad request, Cancel in flight, and an app stopped mid-run (marked "interrupted" at the next start). |
| 5 | Spec 09 M3 acceptance: "`quote_ok` suite passes on the 288 text units" | **272 of 288 pass `quote_ok` directly; 287 pass `quote_ok` or `words_ok`; 1 is too short for either.** See section 4. |
| 6 | Spec 02 4.8 and decision 1: server-sent events | Deferred to M4 (Nethaji). The runs routes are polled. |
| 7 | Spec 04 and AIS-14: "Use Reference run" | "Open reference data" for the button (Nethaji). "Reference run" stays for a replay, which a person chooses. |
| 8 | Spec 02 A4: Retry | The card offers Retry on **every** failure (AIS-13); a failure a repeat may not fix (a rejected key) adds "A repeat may fail the same way until the cause is fixed." Nothing performs a retry yet (each module's start route does, in M4). *(The first build withheld Retry for such failures; the spec says no exception, so it was changed at the close-out.)* |
| 9 | My plan: fail an unreadable reply "unit by unit" | A reply that is not JSON, or has a problem outside its units, fails the run; a unit that does not fit is rejected on its own (decision 4). |
| 10 | `label_is_substring_of_cited_unit` | Beyond the spec: text left out **before and after** the label is checked as well as the cuts in it; a part must start and end on a word boundary; a label under three characters is rejected. A dropped negation, condition or number is a **review** flag, not a rejection. A dropped role is still not detected. `order_source_present` also returns a **review** flag, not a rejection, for an order whose cited unit has no sequence word, numbering or connector (a transcribed diagram can state an order without one). A review flag now adds a warning to the run ("N point(s) passed their checks but were flagged for a person to review."). |
| 11 | `words_ok` | Beyond the spec: a quote under ten normalised characters is refused, like `quote_ok`. |
| 12 | `one_parent` | A live unit with no level 3 passes if it gives a reason (the `p06` schema and DIS-17). A unit imported from the reference data is exempt (M2 gap 22, ruling B), and a test pins both sides. |

## 4. The golden `quote_ok` suite, as measured

- **Extractor.** pypdf 6.21.4 (BSD-3, dev-only), not PyMuPDF (AGPL or commercial, not approved). The reference data was checked with another extractor, so the split below is a measurement of this one, **reported and not tuned**.
- **`1A_Permit_To_Work_Process_Training.pdf` is not a PDF.** It is a 68 KB plain UTF-8 text file, 1,587 lines, no page markers. Its 191 units can only be checked against the whole file, not their own page, so **spec 02 AIS-15's page inventory cannot be built for 1A** until the deck itself is supplied. The other three inputs are real PDFs (1B-CW 2 pages, 1B-HW 2, 1C 39, one of them with no text). [F: measured]
- **Result.** 288 text units. **272 pass `quote_ok`.** Of the other 16, **15 pass `words_ok`** (the spec's verifier for two-column cells where extraction interleaves); neither Unicode normalisation nor reading order explains them. **One, `EU-1A-083-01`, has a quote of 9 normalised characters**, under the ten-character rule of spec 4.3, so neither verifier can prove it. It is named in the test with its length checked. It is a reference unit recorded as `verified` that a person has to look at.
- **A limit shown, not hidden.** `words_ok` counts words and does not read order, so a scrambled copy of a real quote passes it (a test says so). That is why `quote_ok` is the check and `words_ok` only stands in for interleaved cells. The acceptance as built is "`quote_ok` or `words_ok`", which is **not** what spec 09 wrote. Nethaji to accept or change it.
- **No write-back.** The run does not move the reference units' `verification` (M2 gap 20 said "M3's `quote_ok` run is what can move them"): that would change loaded data (REF-09). A "verify the stored units" action with a screen to show it is proposed for M5.

## 5. Findings of the three reviews, and what became of each

**`/code-review` (high), 9 findings.** Fixed: run ids sorted as text (`run-10000` before `run-9999`); an embedded-instruction flag lost when the reply failed its schema; a failed run with no error object showed nothing; Cancel at the instant a run ends returned 200; a corrupt run record escaped as a raw validation error; the smoke notes said one call. **Not changed, with reasons:** new inline wording in the smoke steps against rule 5a (below); the run request and response files are rewritten whole on every call (no pipeline exists to size it; revisit in M5); the in-memory map of runs whose final write failed is never pruned (rare, small, cleared by a restart).

**`spec-conformance`** (full text not repeated). Fixed: "kept" came from counts; `logger.exception` could carry document text; no tests for pipeline validation, a hand-removed reference folder with runs present (R4 scenario 2), whole-reply findings, a failed live run never starting a replay, the "parent one level above" branch alone, node references in the structure faults, or a planted control for the SDK-import test; Retry and the check mark not listed in the comparison. **Open, for Nethaji:** the Cancel button's colour, weight and radius; the three smoke prompts.

**`code-reviewer`, 5 Major, 12 Minor.** Fixed: the call log could not tie a line to one run; `account()` could count a unit verified when no verifier ran or after the reply failed a whole-reply check; "kept" came from counts; the committed tests needed uncommitted prompt files (the drafts are now committed **unchanged**, `507a351`, because the loader tests read them); step labels could reverse their quote's meaning with no flag; the closing-tag guard was bypassed by whitespace; an input the template never places was required (so `p02.transcribe_page` could not be rendered); an explicit profile was not checked for placeholders; `RunContext` updates were not atomic; `update` was public; a reason built from model text was uncapped; Cancel lost keyboard focus and its status text was not announced; a skipped vision step counted as a pass; `reduce_schema` missed `oneOf` and other keywords and a type of only `null`; the default excluded terms missed a plural and a hyphen; an order edge's own step was never checked; a thread that cannot start left the initiative busy; weak tests and an assertion that could print page text. **Not changed:** a run folder left behind if its first write fails (listed as unreadable, harmless); the narrow race between the "is a run active" check and the delete (a run that starts in it ends "storage"); flag text is capped and documented as not checked against the document; run files are rewritten whole (as above); HTTP 408 not retried (decision 5).

## 5a. Close-out review (`/review-milestone M3`, 21 Nov) and what became of each finding

The gate passed with the goldens run. The code-reviewer and spec-conformance agents then found no blocker; Nethaji asked for the bugs to be fixed and everything committed.

**Fixed** (each with a test that fails without the fix):
- A failed call-log write is now a warning on the run (AIS-20, AIS-22).
- `RunStore` wrote its snapshot outside its lock, so two calls at once could drop a line of the audit trail and misorder the replay. It now writes inside the lock, keeps entries in call order, and a replay refuses a request and reply that do not pair (AIS-14, AIS-21).
- `account()` and `keep_result()` could report verified or kept with no verifier behind them: a prompt naming only `schema_valid` is refused at load, an unbuilt verifier is refused before the call, and `keep_result` refuses more units than were verified (AIS-08).
- A schema-invalid unit failed the whole reply; a stage can now sort units with `require_units` (AIS-07).
- The embedded-instruction warning said "ignored", which is the model's own claim; it now says what is known. A review flag now surfaces as a warning.
- Retry is offered on every failure, as AIS-13 says; a failure a repeat may not fix says so.
- The stage list announced only the changed word; it now announces the stage name and its new word.
- `Panel` dropped an `aside` given without a title; the type now refuses it.
- NaN and Infinity were accepted as JSON; the total size of images in one request is capped; the config setting for the longest retry wait has tests; six tests that named no story now do; the registry helpers are used by a report command and their test claims are true.
- This record's wrong claims: the phase header does exist; Refine is not "M6 or later"; the card does not take a run record as it comes from the backend; "lock-safe" was not true of the audit files.
- The comparison now lists the title and stage-name colour (`#3d3d3a` for the prototype's black).

**Not changed, with reasons**
- **The Cancel button's colour, weight and radius.** It is the library's `Button` on every screen since M1. A question for you and the Designer.
- **The `quote_ok` acceptance and `EU-1A-083-01`** (section 6, items 1 and 2).
- **Released prompt versions are not checked for edits**, and the prompts' own `tests/` run nowhere; seven prompts have no `planted_faults.json`. Prompts are yours (rule 5a); a hash lock file for released versions needs a decision from you.
- **Nothing starts a replay or performs a Retry, and there is no frontend runs client.** That needs the first start route (M4).
- **`LIVE_AI_ON_REFERENCE_DATA` defaults to false**, where spec 00 shows true. False is the safer default (no live call on the fallback data until it is switched on); the spec's value is yours to confirm.
- **`ran` is declared by the stage.** A helper that records what a verifier ran is proposed for M4, with the first real pipeline.
- **`jsonschema` brings four dependencies** (attrs, jsonschema-specifications, referencing, rpds-py). The project pins top-level packages only and lets pip resolve the rest, so they are not pinned; all four are MIT (read from installed metadata), and `backend/requirements.txt` now says so.
- **A cancel that lands with no later checkpoint ends as completed** with `cancel_requested_at` set. That is honest, and the test of the race uses a stand-in.

## 6. Spec issues and decisions for Nethaji (nothing was guessed; nothing was edited)

1. **Spec 09 M3 acceptance** (section 4): accept "`quote_ok` or `words_ok`" and the one short quote, or change the rule.
2. **`EU-1A-083-01`**: a reference unit recorded `verified` whose quote is 9 characters.
3. **The 1A input is a text file, not the 103-slide deck.** AIS-15 and M5's page inventory for it need the real file. The no-text slides named in spec 09 (24, 26, 29, 78, 79, 97 to 99) cannot be found in a text file.
4. **Spec 02 text to update:** 4.4 (record shape and statuses), 4.6 (the missing rows, and row 3 as a run-level failure), AIS-20 and 4.5 (per-attempt lines, `attempt`, `run_id`), 4.8 (SSE deferred), AIS-14 and A4 and spec 04's error row ("Open reference data"), the "14 plus `schema_valid`" count in 4.3, and `words_ok` and the label check as built (section 3, items 10 and 11).
5. **Which recording a replay plays, and who chooses it** (M4). The mechanism is built and tested with synthetic recordings; nothing from BASF is recorded.
6. **Rule 5a and the smoke script.** Steps 3 to 5 carry new task wording written in this milestone (`smoke.structured`, `smoke.vision`, `smoke.injection`), as `smoke.ping` was in M0. They are test text outside `prompts/`. Please confirm that precedent covers them.
7. **The prompts' own `tests/` files** (`cases.json`, `planted_faults.json`) are **not run by anything** in M3, and some name verifiers that do not exist under those names (`single_root`, `parent_exists_one_level_up` are checks inside `structure_four_levels`). Each is run, with its verifiers, in the milestone that first runs its prompt.
8. **PyMuPDF is AGPL or commercial.** CLAUDE.md names it for pages and M5 needs page images (AIS-17). That is a licence decision for you before M5.
9. **`AIS-22` stays Partial**: `ANTHROPIC_ORG_LABEL`, `ANTHROPIC_KEY_ALIAS` and `TRAINING_USE_BLOCKED_CONFIRMED` are unset, so the log reads "Not recorded" for them until you set them.
10. **The Cancel button** (library `Button`): purple `#5F1EBE`, weight 500, radius 8, where the prototype's is deep purple `#411482`, weight 700, radius 6. It has been so since M1. Not changed, because it would change every screen. A question for you and the Designer.
11. **The phase header exists.** An earlier version of this record said FND-03's phase header had no component. That was wrong: `frontend/src/shell/PhaseBar.tsx` (title, status chip, progress strip, the Live or Reference run badge, Download) was built in M1, is exported from the shell, and has tests and catalogue entries. It is used on no screen yet, so the staged card's page (M4) can use it.
12. **The spec edits** (02, 04, 05, 06, 09, 10, README) are yours; at your request they were committed as written in `328d691`, with no change of wording. M3 was built against them (19 prompts, the extra verifiers, engagement profiles). The prompt drafts were committed in `507a351` so the tests are reproducible. **That commit also changed five files that already existed** (`prompts/README.md`, `_shared/profiles/default/v1.md`, `p04.generate_capability_map` `prompt.md` and `meta.json`, and `registry.json`), because they differed in the working tree: they were not written by me (rule 5a), but please confirm they are your edits.
13. **Interaction with Home**: an initiative with a run in progress cannot be deleted from Home; the message says why. M2's Home screen is otherwise unchanged.

## 7. Coverage matrix (Full, Partial, Not covered)

"Full" means a test fails when the behaviour is removed. **Partial** says what is missing.

| ID | Status | Note |
|---|---|---|
| AIS-01, 02, 04 | Full | Only the gateway imports the SDK; a planted control proves the check can see an import. Settings from the environment; the key never reaches a log or message. |
| AIS-03 | Full | The policy of decision 5. |
| AIS-05 | Partial | Loader, registry, pinning and the changelog check are tested. An edit to a released version is not detected, and the prompts' `tests/` files are not run (item 7). |
| AIS-06 | Partial | Delimited data, the closing-tag guard, the flag recorded, the rule present in every prompt: tested. "Not followed" is shown only by the live smoke step, which is outside the gate. "The page is flagged": a flag has no page (M5). |
| AIS-07 | Full | A unit that does not fit is rejected on its own; a reply that is not JSON, or has a problem outside its units, fails the run (decision 4). NaN and Infinity are refused as not JSON. |
| AIS-08 | Full for what is built | Counts computed by code; fails closed, before the call. The 62 unbuilt verifiers stop a real pipeline until they exist (decision 3). `ran` is still declared by the stage, not recorded by running the verifier: a stage can lie about it. A verifier helper that records what it ran is proposed for M4. |
| AIS-09, 10 | Full | A planted fault for every built verifier, and on the real text. |
| AIS-11 | Partial | The backend, the routes and `RunCard` are tested. No screen or client wires them (M4). |
| AIS-12 | Full for the record; the screen is Partial | All four end states, cancel at a safe point, cancel racing the end. |
| AIS-13 | Partial | The failure names what failed and what was kept, and every failure offers Retry. Retry is a button and nothing performs one (M4). |
| AIS-14 | Partial | A replay never calls the gateway and never starts by itself. No user action offers one, and no recording exists. |
| AIS-15 to 19 | Not M3 | Document processing and Refine with AI (M5 onward). |
| AIS-20 | Full | One line per attempt. A call whose line could not be written is a warning on the run. |
| AIS-21 | Full | Prompts and replies stored under the run, written in call order under a lock, so two calls at once lose and misorder nothing. |
| AIS-22 | Partial | Item 9. |
| REF-09, R4 scenario 2 | Full | A live run on the reference initiative changes only `runs/` and the updated time; the switch works; a hand-removed folder loads again without the runs. |
| R4 scenario 1 (Refine) | Not covered | Refine with AI arrives with the first module that offers it (Frame, M4: FRM-16). |
| A1 | Full | |
| A2 | Full | |
| A3 | Backend Full; the screen Partial | The card is tested alone; no screen shows it (M4). |
| A4 | Backend Full; the screen Partial | As A3; the button is "Open reference data". |
| A6 | Scenario 1 Partial; scenario 2 Partial | Items above. The A6 DoR in spec 02 ("Not ready": untested prompts, no golden comparison) is **unchanged**. |
| FND-06, 07, 13, 17 (as M3 touches them) | Partial | The component is covered; no screen yet. |

## 8. Open items for M4

- A start route per pipeline, the runs client (`src/api`, with `EventSource` and its lint rule if SSE is wanted), and a polling hook.
- The verifiers for the first pipeline's prompts (`structure_four_levels`, `forbidden_terms_absent` with the prompt's own term list, and the rest `p04.generate_capability_map` names), each with planted faults, and a call to `ctx.account(...)` that says which ran.
- Placement of the staged card in a page, with the phase header and the Help tab.
- Where the badge and counts go, and the approved failure composition.
- Which recording a replay plays.
- A decision on the 62 unbuilt verifiers as each prompt is first run.

## Sources used, what is missing, assumptions, open items

**Sources used** [F: this session]: CLAUDE.md and `.claude/rules/`; specs 00 (section 6), 01, 02, 09, 10 and the parts of 04, 05, 06 that name runs; the M0, M1 and M2 change requests; the prototype's two staged screenshots and its CSS; the SDK 2.12.0 types; docs.claude.com (structured output and vision); the 19 prompt folders (metadata, schemas, placeholders only); the real reference file and source files in `engagements/basf-ptw/` (counts and lengths only, never quoted); the live smoke output; the three reviews.

**Missing:** the Designer's review of the card and its undrawn states; Nethaji's sign-off; a page-level check of the 191 units of 1A (no real PDF); the prompts' own `tests/` run; any screen that shows a run; the PyMuPDF licence decision; the three `.env` values for AIS-22.

**Assumptions** [P]: decisions 1 to 9 in section 2; that pypdf's extraction is a fair stand-in for the extractor the reference data was checked with; that a run is driven by one thread. Parallel calls within a run are now safe for the record and the audit files (a test overtakes a slow writer), but no pipeline calls in parallel yet, so that has not been exercised end to end.

**Open items:** sections 6 and 8.

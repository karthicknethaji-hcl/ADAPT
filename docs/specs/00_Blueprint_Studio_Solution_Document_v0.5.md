# Blueprint Studio: Solution Document

**Version:** 0.5 draft for review | **Date:** 20 Nov 2026 | **Owner:** Nethaji | **Status:** Not approved. Nothing below is agreed unless it is in the Decision record (section 12).

**Labels:** [F] fact from a named source | [P] proposal, not agreed | [U] unknown

**Numbering:** the file number is an ID, not the build order. The order to read and build in is in `README_Execution_Order.md` (and 09, section 4.1).

**Changes from v0.4:** Roles and RACI design received and approved; no permit-type switcher; rules link to requirements; count basis settled; prototype approval secured; spec 01 (Foundation) started (sections 5, 8, 11, 12, 13).

**Changes from v0.3:** live AI is allowed on the SWIFT PTW reference data (no gate), and the demo is a live walkthrough with the reference initiative as the fallback only (sections 6-9, 12).

**Changes from v0.2**
1. The standalone v0.8 Explorer file was received. Its size and sha256 match the seed record, and it embeds the full process-map, capability and roles data (section 0, section 8).
2. Monday audience is BASF, and BASF data on screen is accepted (D4 resolved, section 12).
3. Roles and RACI are in scope: a new Discover tab, plus a Roles and Responsibilities Matrix entry in Deliverables. The prototype has no such screen, so it needs a design brief before a spec (section 5).
4. Data basis for the SWIFT PTW reference initiative now comes from the v0.8 file, with the deck as a conflicting source (section 8).

## 0. Sources and gaps

**Sources used**
- The approved prototype, `Blueprint Studio happy-path design prototype.html` [F]
- `discovery-platform-seed.zip`: docs 00-12, specs, reference records, BASF-derived data modules and the eight BASF input files [F]
- `BASF_WS1_PTW_Capability_Model_and_Clarifications_Client_v0_3.pptx`, slides 13-21 read in full, other slides skimmed [F]
- `WS1_AsIsProcessMap_RoleMatrix.html`, uploaded as the v0.8 Explorer. Size 9,631,373 bytes and sha256 dbd69db9c995ca27... match the seed record for v0.8 [F]
- Your statements in this chat and your PowerShell outputs, 20 Nov 2026 [F: chat]

**Handling [F: BASF answer no. 28, per seed doc 02]**
- BASF material is confidential. This document uses IDs and counts only and quotes no BASF text.
- Use of the uploaded BASF files for this design work is pending your confirmation (section 13).

**Not available**
- The v0.4 and v0.7 HTML builds and `register_v04.py`. They are not needed to replay the reference run, because the v0.8 file embeds the data, but they are needed to rebuild it [F: seed docs 01, 10 R6].
- Vijay Mohan's workbook and method notes [F: seed doc 00 C2, D8].
- Extraction and authoring prompts. None survive. They are "to be specified" [F: seed doc 00 C1].
- Whether a local app can load chat-side skills [U].
- KPI values, baselines, effort and acceptance figures. None are recorded [F: seed docs 00, 02, 10].

## 1. Problem, users, outcomes

**Problem statement [P, to confirm]**
Discovery work (understanding a business area from documents and turning it into a capability map, an as-is process, gaps and a requirements set) is evidence-heavy. Its outputs are only trustworthy if every finding traces to a source and a person has reviewed it. Blueprint Studio carries that work end to end on a guided path.

**User [F: chat]**
- An HCLTech consultant on a guided path. Today that user is Nethaji.
- Single-user, local.
- A container per discovery initiative. Industry-agnostic. BASF permit to work is the first instance.

**Outcomes and leading indicators [P]**
All baselines are [U]. The app records these itself from day one. None is to be invented.

| Outcome | Leading indicator the app can record |
|---|---|
| Findings are trustworthy | Share of units with source ID, location, basis and verification status |
| Model output is checked | Count of units rejected by a verifier, shown in the UI |
| Reviewer stays in control | Count of accepted, edited and rejected units, with reasons |
| Work is faster | Not measurable until a baseline is recorded [U] |

## 2. Scope and non-goals

**In scope for v1 [P]:** every screen and behaviour in the prototype, turned into a working product, subject to the real, replay or drop ruling in section 5. **Added 20 Nov [F: chat]:** a Roles and RACI view and a Roles and Responsibilities Matrix deliverable.

**Non-goals [P]**
- Authentication and user management. Skeleton spec only, not implemented [F: chat].
- A database. JSON files on local disk instead [F: chat].
- Multi-user, hosting or any non-local deployment.
- Decide and Deliver logic. They stay "Upcoming" pages [F: prototype, chat].
- Researched vendor or COTS options. The prototype labels suggestions "Basis: General Knowledge" and "Verify Externally" [F]. v1 keeps that honesty.
- Screens that appear in the seed but not in the prototype (review pack, audit loop, gate and version record, impact map, clarification log, ledger, call log; seed doc 09 S7-S13, S15). See risk 8 in section 10.
- BASF text in any spec or test document.

## 3. Pipeline and outputs

| Phase | Descriptor [F: chat] | Outputs in the prototype [F] |
|---|---|---|
| Frame | Capability map creation | Capability Map, Capability Hierarchy |
| Discover | As-is assessment | As-Is Sources, Process Steps and Evidence, As-Is Process Map, Map Against Evidence, Open Items, Workshop Questions, **Roles and Responsibilities Matrix (added, not in the prototype)** |
| Design and validate | Future-state assessment | Target Solution Profile, Fit-Gap Analysis, Requirements |
| Decide | Business case establishment | Business Case (Upcoming, blank) |
| Deliver | Roadmap and features | Roadmap and Features (Upcoming, illustrative) |

**Pattern definitions [P: seed doc 06]**
- Deterministic: no model call.
- Gen AI: one generation call, output reviewed by a person.
- Augmented LLM workflow: a fixed sequence in which the model call is wrapped by retrieval, tools or a verifier. The path does not depend on the model.
- Agentic: the model chooses the next step within bounds. Used only where the path genuinely varies.

**Output labels [P]**

| Output | Label | Note |
|---|---|---|
| Imported capability model | Deterministic | Counts checked against the totals declared in the file |
| Generated capability map | Gen AI, with deterministic structure checks | **Conflict:** v0.1 said Augmented; seed doc 06 row 6 says Gen AI because nothing verifies the content. I recommend the seed's label |
| **Refine with AI, on every screen that has it** (map, questions, process, fit-gap) | **Augmented LLM workflow** [F: your decision 20 Nov] | Holds only if the fixed sequence is: scoped context retrieval, schema-bound proposal, verifier, then human Apply, Discard or Undo [P]. A panel that skips the verifier would be Gen AI |
| Upload, page inventory, readiness check | Deterministic | |
| Image-page transcription | Augmented LLM workflow (vision) | Enters as "spot-check pending" |
| Process steps and evidence | Augmented LLM workflow | Quote verifier |
| Roles, RACI and rules | Augmented LLM workflow | R and A are Stated; C and I are Inferred with High, Medium or Low confidence [F: seed doc 06 row 12]. Semantic RACI assignment was read by hand on 13 of 111 rows only [F: seed doc 02] |
| Open items and workshop questions | Gen AI, structured | Identifiers must resolve |
| Target solution suggestions | Gen AI | Basis General Knowledge, Verify Externally |
| Fit-gap and requirements | Augmented LLM workflow | "Unsupported" only with a verified quote. Seed doc 06 row 19 proposes a bounded agentic search of the target documents. I propose a fixed retrieval for v1 and no agentic label |
| Downloads | Deterministic | |

## 4. Product principles [F: project instructions]

1. Every unit has source ID and location, basis (Stated or Inferred), confidence, provenance (Automated, Edited or Manual) and verification status.
2. The model proposes, scripts verify, humans approve, builds are deterministic.
3. A unit that fails its verifier is rejected, not repaired.
4. Never invent facts, hours, percentages, baselines or KPI values. Blank renders "not recorded".
5. Replayed output is always badged **Reference run**.
6. Two layers exist: a client-safe deliverable layer and a Method layer. The prototype dropped the Method view switch [F: chat]. Whether it returns is open (D3).

## 5. Prototype-to-product mapping

| Prototype element [F] | v1 proposal [P] | Decision |
|---|---|---|
| Initiative create, rename, search, sort, filter | Real, persisted as JSON | None |
| Initiative delete | Real for user-created initiatives. The SWIFT PTW reference initiative cannot be deleted | Confirm |
| Three invented sample initiatives with a "Sample" chip | Replaced by the single SWIFT PTW reference initiative (section 8) | Confirm |
| Empty first-login state | Kept for when no initiative exists. Home no longer opens empty, because it opens with the reference initiative [F: your decision, supersedes the earlier empty-start decision] | None |
| Frame: generate from form | Real LLM call with real staged progress. The prototype's progress is timer-driven ("Replaying a recorded run") | None |
| Frame: import supplied model | Real spreadsheet parse, counts checked against the totals declared in the file | None |
| Map review, baseline confirm (v0.1 frozen, change creates v0.2 and marks dependents stale) | Real, including versioning and stale marking | None |
| Document upload and roles (As-is, Reference, Target, Brief) | Real upload to the local uploads folder | None |
| Reading coverage (text, from images, can't be read, mentioned not supplied) | Real page classification, computed by the product from the real files | None |
| As-is analysis | Real LLM extraction plus deterministic quote verifier | Prompts to be specified |
| Process map (swimlane, variants) | Rendered from data. **The prototype hard-codes lanes and stages for one worked example. The product is industry-agnostic, so lanes and stages must come from the data.** The BASF reference has 6 stages, 24 roles and 3 variants (CW, HW, CS) [F: seed doc 02] | Confirm |
| Evidence panel page image ("placeholder") | Real page render with PyMuPDF | None |
| Accept, edit (reason required, original kept), reject, add step, comments | Real | None |
| Open items and workshop questions | Real. BASF reference carries three logs (Q, OQ, RQ). I propose one log with a namespace field [F: seed doc 00 D7; you left D7 unchanged] | Confirm |
| **Roles and RACI** | **Now in the updated prototype [F: artifact link, 20 Nov]:** second tab in Discover findings, with three views (Matrix, Roles, and Rules and Conflicts, which holds rules, role conflicts and role questions), a Stated Only toggle, Needs Review with Review Next, flags No A, Joint A and No Role, evidence panel, accept, edit (reason required), reject, comments, and links to the Process Map and to Gaps and Questions. Roles and RACI Matrix appears in Deliverables. Prototype data is synthetic and hard-coded (7 roles); the product loads roles, rules and conflicts from data | No permit-type switcher [F: chat]. The v0.8 rows are per permit type (CW 36, HW 38, CS 37), so each row carries its permit type as a plain column and the existing search handles it [P] |
| **Rules to requirements** | From the Rules view, a link sends a rule to Design and validate as a requirement seeded from its rule ID, with source and location kept, Must-Have shown as "proposed", and disposition "not recorded" until fit-gap runs [F: chat decision; P: mechanics]. The updated prototype does not show this link yet [U], so the prototype needs a small change | Update prototype |
| Target solution: describe, or suggest | Real. Suggestions badged General Knowledge, Verify Externally | None |
| Fit-gap: dispositions (Standard Fit, Configurable, Local Process Change, Unsupported, Not Evidenced), gap types | Real LLM plus verifier. Must-have stays "proposed" until the client defines it [F: seed doc 04 2.8] | Prompts to be specified |
| Refine with AI (scoped, apply, discard, undo) | Real LLM, proposal only, nothing changes until applied | None |
| Downloads (xlsx, docx, pdf) | xlsx via openpyxl, docx via python-docx. **PDF export library untested [U]** | Library choice |
| Decide, Deliver | Static, labelled Upcoming and Illustrative. Costs, dates and owners render "Not recorded" | None |
| **Profile, Preferences, Sign Out** | **Visible, not actionable** [F: your decision]. Rendered as disabled controls that explain "Not available in this version". No Sign Out screen | None |
| **Restart Prototype** | **Removed** [F: your decision] | None |
| "Prototype only" sample-data buttons | Removed. The demo path is the reference initiative | Confirm |

## 6. Architecture and stack

**Shape [P]:** a single-user local app.
- React (Vite) frontend.
- Python (FastAPI) backend, bound to 127.0.0.1 only.
- JSON files plus an uploads folder under a local data directory.
- A repository interface so a database can replace the file store later without touching screens.
- The Anthropic API called only from the backend. The key never reaches the browser.

**Persistence is JSON files on disk, not browser localStorage [F: chat].**

**Environment evidence [F: your PowerShell outputs, 20 Nov 2026]**

| Check | Result |
|---|---|
| Python | 3.14.2 |
| Node | v26.12.1. Vite requires `^20.19.0 \|\| >=22.12.0`, so it satisfies it |
| Git | 2.50.0 |
| Virtual environment | Created, pip 25.3, no admin needed |
| PyPI and npm | Reachable |
| api.anthropic.com from Python | Reachable (HTTP 404 on root, as expected) |
| api.anthropic.com from curl | Fails on certificate revocation check. Works with `--ssl-no-revoke`. Use Python for connectivity tests |
| Dry run of fastapi, uvicorn, pydantic, anthropic, pymupdf, python-multipart, openpyxl, python-docx | All resolved to prebuilt or pure-Python packages. It ran against the global Python, so the backend must use its own venv. It proves install only |
| Ports 8000 and 5173 | Free |

**PyMuPDF accepted for the demo [F: your decision].** Its licence terms still need verifying externally before anything is shared outside HCLTech [U].

**Models [P].** Sonnet for all three tasks, per your direction. The model string recommended from the model list available to me is `claude-sonnet-5-5`. Confirm it at docs.claude.com before the first run [U: seed doc 10 D10 also requires this check]. Do not depend on the `context_management` capability [F: seed doc 10 R5, an org flag blocked it].

**Environment file placeholder [P].** All values below are recommendations to tune after the smoke test. Your key is supplied by you and never committed.

```
# --- Anthropic API ---
ANTHROPIC_API_KEY=                      # you supply; never committed
ANTHROPIC_MODEL_GENERATE=claude-sonnet-5-5
ANTHROPIC_MODEL_EXTRACT=claude-sonnet-5-5
ANTHROPIC_MODEL_CHAT=claude-sonnet-5-5
ANTHROPIC_TIMEOUT_SECONDS_GENERATE=120
ANTHROPIC_TIMEOUT_SECONDS_EXTRACT=180   # vision pages are slower
ANTHROPIC_TIMEOUT_SECONDS_CHAT=60
ANTHROPIC_MAX_RETRIES=2

# --- App ---
APP_HOST=127.0.0.1                      # local only; never 0.0.0.0
APP_PORT=8000
FRONTEND_ORIGIN=http://localhost:5173
DATA_DIR=./data
PROMPT_DIR=./prompts
LLM_CALL_LOG=./data/logs/llm_calls.jsonl   # every call logged: prompt id, version, hashes

# --- Demo and data handling ---
DEMO_DATA_DIR=./engagements/basf-ptw    # gitignored
LIVE_AI_ENABLED=true
LIVE_AI_ON_REFERENCE_DATA=true          # live AI on the SWIFT PTW data is allowed [F: chat]; kept as a switch, not a gate
```

`.env` goes in `.gitignore`. Only `.env.example` is committed. `engagements/` is gitignored [F: seed README].

## 7. AI approach

- Anthropic API by default for every AI feature [F: chat].
- Prompts: none exist. Each is "to be specified", versioned as a file with a JSON schema, and tested against golden references [F: seed docs 00 C1, 01 section 3.4].
- Golden references are the approved registers in the seed (336 evidence units, 119 capability nodes). Report the overlap between regenerated and approved units honestly, whatever it is [P: seed doc 01].
- Skills: not assumed callable [U]. The design uses prompt files and schemas.
- Every model-produced unit passes a verifier before it can count as accepted. A failed unit is rejected and listed.
- Live calls on BASF content are allowed [F: chat]. Every call is still logged (prompt id, version, hashes) so the walkthrough can show what ran.

## 8. Reference initiative: SWIFT PTW

Home opens with one pre-created initiative, **SWIFT PTW** (I read your "Swift PTM" as PTW), badged **Reference run** [F: chat]. Its source data comes from the seed and the client deck.

**Data basis**

| Prototype entity | Source | Count [F] | Status |
|---|---|---|---|
| Capability map, 4 levels | Deck slides 13-21 and seed `capability_register_v0_6.json` | 1 L1, 7 L2, 24 L3, 86 L4 | **Hierarchy matches exactly:** all 24 L3 and 86 L4 IDs and names are identical in both. The seed also holds an L0 node outside this model (119 nodes in all) |
| Evidence units | Seed register v0.6 | 336 (311 as-is, 25 from the target guide). 288 text, 48 vision | Seed only. See conflict below |
| Differences | Seed register v0.6 | 27 (DF-01..DF-27) | Conflict below |
| Open questions | Seed register v0.6, process-map register v0.3, roles register | 21 OQ, 24 Q, 10 RQ | Three logs |
| Sources | Seed `inputs/` | 8 files: 1A, 1B-CW, 1B-HW, 1C, brief, 2 SWIFT permit prints, Q&A workbook | Roles to assign: As-is, Target, Brief, Reference |
| Process steps | `reg` block of the v0.8 file (the v0.4 register) | 90 steps (CW 29, HW 31, CS 30), 6 stages, 29 summary cards, 24 questions, 103 coverage pages | Full data in hand. The earlier seed JSON was v0.3 only |
| Roles and RACI (v0.8 data) | `rm` block of the v0.8 file | 24 roles, 63 responsibility items, 56 duties, 111 RACI rows, 234 cells (200 Stated, 34 Inferred), 23 rules, 15 anomalies, 10 RQ | **In scope. New tab, section 5** |
| Fit-gap | none | n/a | **Does not exist in the reference run** [F: seed docs 02 section 2.5, 05] |

**Conflicts, cited both ways. Which stands?**

| Item | Client deck v0.3 | Seed records (v0.7/v0.8) |
|---|---|---|
| Evidence units | 387 | 336 |
| Differences | 31 (15 high, 7 answered) | 27 (13 high) |
| Open questions | 25 | 21 |
| Per-L3 unit counts | 13 of 24 L3 counts differ | |
| Footer on the deck | "draft v0.2" although the file is v0_3 | |

The deck reports aggregates only. It has no unit-level quotes or page locations, and the product cannot show a unit it cannot trace. The seed is the only source of unit-level records. **I recommend: hierarchy from the deck (identical to the seed), all unit-level data from the seed, and no deck-only count shown on screen unless a matching unit-level source is supplied.** Vijay Mohan's current workbook would settle this [U].

**What the Reference run can and cannot show**
- Frame and Discover: populated from the registers above, replayed locally, no API call.
- Roles: the Roles and RACI tab shows the v0.8 roles data, and the process swimlane lanes come from the roles too. 71 slide images plus 4 role-matrix images are embedded in the file [F]; the remaining pages render from the PDFs.
- Design and validate: no fit-gap exists. I propose requirements seeded from the 23 roles-matrix rules (8 segregation of duty, 15 further) with dispositions shown as "not recorded", and fit-gap runnable live. Inventing dispositions would break the no-invention rule.
- Decide and Deliver: stubs.
- Scale: 336 units, 90 steps, 119 nodes and 111 RACI rows are an order of magnitude beyond the prototype's sample. Filtering, virtual scrolling and swimlane readability at that size are untested [U].

**Handling [F: seed doc 10 R1, R3, doc 11 section 6]**
- Banner on screen: "BASF-confidential working data; not hosted; model use limited per BASF answer 28" [P]. **Superseded 23 Nov 2026:** no such line is shown on screen; the marking stays in the downloads (spec 10 REF-10).
- Live AI on the reference initiative is allowed [F: chat]. D1 stays recorded as your statement. The API key is managed and governed by the HCLTech network and security team, and is not used for training [F: chat statement; no written evidence in the files].
- Language guard: "model-proposed, script-verified, human-approved", not "AI generated" and not "validated" [F: seed doc 11].

## 9. Monday 23 Nov demo plan

You said the main idea is a live walkthrough: run each step in front of the BASF team and show how it works, using BASF data where it helps. The pre-created SWIFT PTW initiative is only the fallback [F: chat]. Earlier you also said Monday should show a live product

**Path A, live walkthrough (primary) [P]**, on real inputs including the BASF reference data. Priority:
1. Create initiative and Frame generation, with map review and baseline.
2. Document upload and as-is analysis, on BASF documents or a small synthetic set.
3. Fit-gap.
4. Refine with AI.

**Path B, Reference run (fallback only) [P].**

**Conflict with the seed.** Seed doc 11 cuts "live generation of anything else", fit-gap and auth, and ranks the deliverables ahead of the product. Your stated intent is a live product. Yours stands. The seed's message order (deliverables, then method, then product) is worth deciding on before Monday [P].

**Readiness gates [P]**
1. An authenticated API call succeeds from the backend.
2. The venue network passes the Python test.
3. Two rehearsals of each path.

## 10. Risks

| # | Risk | Note |
|---|---|---|
| 1 | Overclaiming | No "validated", effort or acceptance figures without recorded evidence |
| 2 | Live model use on BASF data | Allowed by you. Key governed by HCLTech network and security, not used for training [F: chat statement] |
| 3 | Audience | **Resolved:** Monday audience is BASF, and BASF data on screen is accepted [F: chat] |
| 4 | Prompts unspecified | The LLM front half is not written |
| 5 | Hard-coded domain content in the prototype | Lanes and stages are specific to one example |
| 6 | Scale | See section 8 |
| 7 | Missing assets | Vijay's workbook. The v0.8 file is now in hand |
| 8 | Prototype omits seed screens | Gate and version record, impact map, ledger, audit loop, review pack are not in the prototype. BASF's "controlled change" and "reproducibility" criteria [F: seed doc 02 section 3] are not demonstrable without them |
| 9 | Licence | PyMuPDF terms need external verification |
| 10 | Network at venue | Only this laptop's network is proven |

## 11. Spec set (approved by you)

| # | Spec | Contents |
|---|---|---|
| 01 | Foundation | Shell and navigation, design tokens, shared states, provenance data model, "not recorded" and Reference run rules |
| 02 | AI service | API gateway, prompt files and schemas, verifiers, streaming, failure handling, environment file, call log |
| 03 | Home and initiatives | |
| 04 | Frame | Includes its stage contract |
| 05 | Discover | Includes its stage contract |
| 06 | Design and validate | Includes its stage contract |
| 07 | Deliverables, Decide and Deliver | One spec, stubs |
| 08 | User management skeleton | Not implemented. Profile, Preferences, Sign Out are visible but not actionable |
| 09 | Traceability matrix and build plan | Input to the Claude Code planning session |
| **10** | **Reference run data: SWIFT PTW [P, new]** | Mapping from the seed registers to the product's data model, counts to reproduce, gaps and conflicts, data-handling rules |

Each module spec uses Gherkin (max 5 scenarios per story), Definition-of-Ready flags, state coverage (empty, loading, partial, error, rejected, stale, approved, reference-run vs live), UX laws applied, non-goals, and fixed vs open vs who decides.

## 12. Decision record

**Decisions stated in chat**
1. The prototype was approved in an internal review. No written record of the review or its conditions [U].
2. The product is named Blueprint Studio.
3. AI features use the Anthropic API by default. The key is supplied through an environment file.
4. v1 is single-user, local, with no authentication and no database.
5. Persistence is JSON files and uploads on local disk. A repository interface allows a later database.
6. Stack is Python plus React, confirmed against the environment checks.
7. Specs are organised by module with a shared foundation. Decide and Deliver are specced together as stubs. User management is a skeleton only.
8. Fallback: a pre-created SWIFT PTW initiative on Home, built from the seed and the client deck.
9. D5 (stack) is resolved. D4 (audience) is resolved: BASF. D6 (live scope) is deferred by you to the Claude Code session.
10. **New, 20 Nov:** Profile, Preferences and Sign Out stay visible but not actionable. "Restart Prototype" is removed.
11. **New:** PyMuPDF is accepted for the demo.
12. **New:** The spec set in section 11 (items 01-09) is approved.
13. **New:** "Refine with AI" is an Augmented LLM workflow on every screen that has it.
14. **New:** Sonnet is the model for generate, extract and chat.
15. **New, 20 Nov:** the Monday meeting is with the BASF team, who want to see BASF data on screen and want us to explain how we fast-track the evaluation process.
16. **New:** Roles and RACI must be included in the product, and the roles matrix is to be a deliverable.
17. **New, 20 Nov:** live AI on the SWIFT PTW reference data is allowed and must not be blocked. The demo is a live walkthrough; the reference initiative is a fallback only.
18. **New, 20 Nov:** the Anthropic API key is managed and governed by the HCLTech network and security team and is not used for training [F: your statement].
19. **New, 20 Nov:** the prototype was updated with Roles and RACI inside Discover (artifact "Blueprint Studio: happy-path design prototype"). Approval of this version is secured [F: chat].
20. **New, 20 Nov:** no permit-type switcher on the Roles and RACI matrix; it is specific to this customer.
21. **New:** "Who it is for" stays optional, and the product does not depend on it to seed roles. Discover extracts roles from documents. [P reading of "keep it as optional, we don't need it"; confirm]
22. **New:** rules link to requirements (see section 5).
23. **New:** count basis settled as proposed: v0.8 unit-level data, the deck's hierarchy, and no deck-only counts on screen.
24. **New:** spec 01 (Foundation) is started; see `01_Foundation_Spec.md`.

**Rationale:** the prototype defines the scope. The environment checks show the stack and API are usable on this machine. A local single-user shape removes authentication and database work from Monday. Real BASF reference data makes the fallback credible.

**Rejected options:** one spec per screen, one monolithic spec, TypeScript end to end, Python-only UI, browser localStorage, in-memory-only persistence.

**Impact on seed documents**
- Seed D5 (static HTML UI) is replaced by React plus FastAPI.
- Seed doc 09 screens S7-S13 and S15 are not in the prototype (risk 8).
- Seed doc 11's cut line conflicts with your demo intent (section 9).
- Seed doc 06 row 6 conflicts with the v0.1 label for the generated map (section 3).

**Files for you to update**
- Add this document to project knowledge.
- In the project instructions, section 10: D5 resolved; D4 and D6 deferred; name; stack; persistence; models; reference initiative.

## 13. Assumptions and open items

**Assumptions**
- Specs and this document live as Markdown in the repo.
- Live demo steps may use BASF reference data [F: chat].
- "Swift PTM" means SWIFT PTW.

**Open items**

| Item | Owner |
|---|---|
| Confirm that using the uploaded BASF files for this design work is appropriate | Nethaji |
| Vijay's workbook and method notes | Nethaji |
| Which count basis stands: deck v0.3 or seed v0.7/v0.8 | Nethaji, Vijay |
| Roles and RACI: design approved. Open: roles matrix download formats; confirm reading of decision 21 | Nethaji |
| D2 Vijay alignment, D3 Method layer, D7 clarification log | Nethaji |
| ~~Written D1 clearance~~ not required by you | none |
| Audience for Monday (D4): resolved, BASF | none |
| Prompt specification for Frame, Discover, Design | Nethaji and me, in the module specs |
| PDF export library | Decision needed |
| Model string and vision support, verified at docs.claude.com | Nethaji |
| Authenticated API smoke test | Build step 1 |
| Scale handling for 336 units and 90 steps | Foundation and Discover specs |
| Delete protection and the other three sample initiatives | Confirm |

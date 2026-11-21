# Change request: M4 Frame, plan review: decisions, plan changes, spec change notes, prompt change request

**Date:** 21 Nov 2026 | **Milestone:** M4 (split into M4a and M4b, DR-5) | **Raised by:** Claude Code, from Nethaji's M4 plan review (pasted into the M4 planning session, 21 Nov)
**Specs affected:** 04 (FRM-03, 04, 11, 20, 21, 5.2, 5.3, 5.6), 07 (5.3, DLV-05), 09 (the M4 row of 4.1)
**Status:** **Draft, for Nethaji to confirm. No spec was edited and no prompt was changed.** Each "spec change note" in section 4 is a proposal of wording for Nethaji to apply.
**Nothing here quotes BASF material.**

Labels: [F] fact, with its source | [P] proposal, not agreed | [U] unknown.

## 1. Verdict and answers

Verdict: **approve with changes.** The three questions of the plan were answered as follows.

| Question | Answer [F: M4 plan review] |
|---|---|
| Q1 status values, import layout, KPI refusal, reference label | Status values plus `supplied`: accepted, with the chip derived from origin or status and never from basis (DR-6). Import layout: accepted as the product's own template, not as the BASF format; add a downloadable template. KPI refusal on any digit: **rejected**, replaced by DR-4. Reference baseline "Supplied" until confirmed, then v0.1: accepted. |
| Q2 nodes as structural records | Accepted, recorded as a scoped exception (DR-2). |
| Q3 download | Excel and PDF (DR-1); the plan's default is overridden. **Excel ships in M4a and PDF in M4b** (Nethaji, 21 Nov, answering the question that followed the review). |

Accepted as proposed: polling at 1 second, copy-on-write for the reference map, showing stored ids, the five real stage names, "Counts checked by a script", the non-goals list, fidelity checks at 1440 x 960.

## 2. Decision records (draft)

**DR-1 Download formats.** The Capability Map download offers Excel (.xlsx) and PDF. Rationale: Excel is the working file; the PDF is the one-view overview that does not sprawl across rows and columns. Rejected: xlsx only; a disabled placeholder (a stand-in). Impact: spec 07 5.3 and DLV-05, and spec 04 FRM-21; the M8 builders reuse both; a PDF design brief is added (section 3.5); the Excel layout is flat (section 3.4).

**DR-2 Map nodes are structural records.** Nodes carry id, level, name, parent, why, status, origin, basis, provenance, source (the run, or the file and row), verification, and confidence "Not recorded". They are not `Unit`s. Rationale: `p04` returns no confidence, and the `Unit` rule allows "Not recorded" only on a reference import, so a `Unit` would force an invented value. This is a scoped exception to non-negotiable 2; evidence links created in Discover stay full Units. Revisit if the `p04` schema ever returns confidence. Impact: spec 04 5.2 is annotated.

**DR-3 Fail closed on a map structure failure.** A map that fails the structure check is not stored or shown. The failure is named with node references and Retry is offered. The raw reply stays in the run record (`request.json`, `response.json`) for debugging and is never shown in the UI. The same checks run on every direct edit and every Apply, which refuses a change that would break the structure. Impact: spec 04 FRM-11, FRM-20 and 5.6.

**DR-4 KPI refusal rule.** Refuse a `%`, a currency symbol or code beside a number, a comparator beside a number, and a number attached to a unit. Accept alphanumeric identifiers. The rule is a heuristic [P], and the Help text says so; the real control is the label "Names only, no figures" and the fact that no KPI value is stored as a figure. Impact: spec 04 FRM-04 and the Help copy. The rule and its test table are in section 3.3.

**DR-5 M4 is split.** M4a is slices 1 to 4, which include the flat Excel export and the Download control (Nethaji, 21 Nov, so that no drawn element is missing from the confirmed screen). M4b is Refine, the PDF, and the fidelity pass for what M4b adds. One branch each: `m4a-frame`, cut from the `m3-ai-service` tip, then the M4b branch. Each milestone has its own prototype comparison and its own review. Impact: spec 09 4.1, the M4 row.

**DR-6 Node chips come from origin and status.** [P: my reading of the review's correction, for confirmation] A node has an `origin` of generated, supplied or added. The first chip is "Hypothesis" for generated and "Supplied" for supplied; an added node has no origin chip. A second purple chip shows "Refined", "Edited" or "Stale" when the status is that. A confirmed node shows no extra chip, because the banner and the phase header carry that. Basis (Stated or Inferred) and provenance (Automated, Edited, Manual) are separate fields and never drive a chip. Imported and reference nodes are basis Stated, provenance Manual, status `supplied`. Impact: spec 04 5.2 gains `supplied` and `origin`.

**DR-7 Button style.** [F: Nethaji, 21 Nov] The library `Button` matches the prototype: weight 700, and deep-purple (`#411482`) text on the secondary variant. The radius stays 8, the nearest step to the prototype's 6 on the 4, 8, 12 scale (spec 01 5.7), and the value the library already uses. This changes every button in the app, Home included, and the catalogue. It is the first commit of slice 2, before any M4a screen, and the Home and catalogue buttons are re-measured and the M2 and M3 comparison rows that listed the difference are updated. This closes the question left open in the M3 change request (section 6, item 10).

## 3. Plan changes

### 3.1 Slices

| Milestone | Slice | Content |
|---|---|---|
| M4a | 1 | The 6 `p04` verifiers, the map model, store and reference adapter, the progress facts |
| M4a | 2 | First the Button style of DR-7. Then the form parts (`PickOrType`, `TextArea`, `TagInput`, `FileDrop`, joined `SegmentedControl`, `ActionRow`), `StepNav` and the rebuilt `PhaseBar`, `Centered` |
| M4a | 3 | Describe, Import (with the template), Generate, ending at a read-only map with Confirm as Baseline: the shortest path from inputs to a confirmed baseline |
| M4a | 4 | The Details panel, direct edit, add, move and remove with a reason, version 0.2 and the stale list, and the flat Excel export behind the Download control (one format; `Menu` with a title line) |
| M4b | 5 | Refine with AI: the 5 more `p12` verifiers, `RefineDock`, Apply and Undo, the conversation store |
| M4b | 6 | The PDF, added to the Download menu, after the PDF design brief is approved |

M4a ends at slice 4. Slice 3 is the first point at which a demo works end to end.

### 3.2 Live AI and BASF data

- Refine on the reference map stays refused while `LIVE_AI_ON_REFERENCE_DATA` is false, which is the default and is enforced in `ai/runs/service.py`. No live run on BASF data until D1 is recorded. Tests of Refine on the reference map use recorded replies.
- Generate mode is demonstrated on synthetic input only. The one live check of `p04` uses synthetic input and sits outside the gate.
- **Overclaim guard.** For SWIFT PTW the 118 nodes are supplied (spec 10 5.4). Its chips and copy say "Supplied". No copy anywhere says "generated" or "hypothesis" about it. A test fails if the reference Frame screen contains the generated-map banner text.

### 3.3 KPI refusal (DR-4)

Refused:
- `%`, "percent", "per cent".
- A currency symbol ($, €, £, ¥, ₹) or a code (USD, EUR, GBP, INR, MYR) next to a number.
- A comparator (<, >, ≤, ≥, =, ~) next to a number.
- A number followed by a time unit (second, sec, minute, min, hour, hr, h, day, d, week, wk, month, year, yr) or a magnitude suffix (k, m, bn, million, billion), with or without a space.

Accepted: a bare number inside a name ("Tier 1 supplier lead time") and any alphanumeric identifier.

| Input | Result |
|---|---|
| Cost down 12% | refused |
| 4 days | refused |
| < 2h | refused |
| $5k | refused |
| ISO 45001 compliance | accepted |
| Tier 1 supplier lead time | accepted |
| 24/7 coverage | accepted |
| 5S audit | accepted |
| Permit turnaround | accepted |

Known limit, stated in Help: "Cost down 12" (a bare number with no unit) is accepted because it cannot be told from "Tier 1". The unit words above are a first list for Nethaji to review.

### 3.4 Import template and the Excel layout

- The import template is a downloadable workbook with the layout of spec 04 5.3 (sheet `Model`: ID, Level, Name, Parent ID; sheet `Totals`: the declared count per level) and a few synthetic rows. It lands in M4a, because Import needs it. It is the product's own template, not the BASF format; mapping the BASF workbook is D2 and D8.
- A mismatch message names what is missing ("The sheet Model has no column Parent ID") and what differs ("The file says 33 sub-capabilities and holds 31. Nothing was kept."). Extra columns and extra sheets are listed as "not imported".
- The Excel export is **flat**: one row per node, so the same sheet can be read back as a template. [P: the pasted review starts this point mid-discussion; I took "flat" to mean one row per node with the import columns first, not levels spread across columns. Nethaji to confirm.] `Model` holds the four import columns first, then the export-only columns Why, Status, Origin, Basis and Provenance. `Totals` holds the declared counts. A separate `About` sheet states the initiative, deliverable, version, state (Hypothesis, Supplied or Baseline), Reference run or Live, the counts, the date, and the confidentiality marking for the reference initiative (DLV-06). The header information is not placed on `Model`, so the layout stays a template.
- Test: export, then import the result, and the ids, levels, names, parents and counts come back identical.

### 3.5 PDF

- **A design brief comes first.** The PDF is the only format that carries visual design decisions: page size and orientation, the hierarchy treatment, and the state banner. Nethaji drafts the brief (user, task, layout, states, what is faked) and approves it before slice 6. Until then slice 6 does not start.
- **Acceptance criteria** (to be added to the spec):
  1. It renders the same nodes and per-level counts as the screen and the `.xlsx`. Tested.
  2. The first page shows the state (Hypothesis, Supplied or Baseline), the version, and the confidentiality marking for the reference initiative. It must not read as validated.
  3. Text is legible at a minimum size. [P: 9 pt, which is the 12 px screen minimum, tested by reading the font sizes out of the file.]
  4. The output is deterministic: a fixed creation date and document ID, so the same map gives the same bytes. Tested.
  5. No network call and no hosted font or service. Non-Latin characters and long names are tested, because font embedding is a common failure.
  6. Text is escaped.
- **How we would know it works:** a reviewer who has not seen the map can say what it covers within a set time. The target is set in the first test round. No figure is invented.
- **Library:** the engineer's call, tested before adoption. A candidate is ReportLab; I have not verified its current version, its licence, or whether it supports deterministic output [U], and I will check in slice 6. PyMuPDF is not an option (AGPL). The dependency rule applies: licence, age (not under about two weeks), `pip-audit`, peers, exact pin. `openpyxl` and `python-multipart` also arrive in M4a under the same rule.

### 3.6 Export safety

- Excel: cell values that start with `=`, `+`, `-` or `@` are neutralised. The method (storing the cell as a string with a quote prefix, or a leading apostrophe that the importer strips exactly once) is chosen and tested, and the export-then-import round trip keeps names identical. Planted-fault tests for both.
- PDF: text is escaped, with a planted-fault test.

### 3.7 Tests added

- A test that the roles typed in "Who It Is For" reach the `p04` prompt, and that an empty field renders "Not provided" (so the hint does not over-promise).
- The KPI table of 3.3.
- The overclaim-guard test of 3.2.
- Export-then-import, determinism, parity and the two planted-fault suites.

### 3.8 Screens that are composed, not drawn

The prototype has no picture of these. Each is listed as "not drawn" in `docs/checks/M4a-prototype-comparison.md`, and **Nethaji reviews a screenshot of each before M4a is signed off**:
- the KPI refusal;
- the import error and the template link inside the drop zone;
- the create-failed banner;
- the generation failure states (the M3 ones, in the page);
- the rename, add below, move and remove forms and the remove dialog;
- version 0.2: the dialog, the banner, the chip, the stale list;
- the Download menu with its title line and one format.

Undrawn Refine states are the same kind of item and belong to M4b.

## 4. Spec change notes (for Nethaji to apply; nothing was edited)

| Spec and ID | Says now (as I read it) | Proposed change |
|---|---|---|
| 04 FRM-03 | "Who It Is For" is optional | Add that the Help text says the tags are given to the generator as context and that Discover does not depend on them. |
| 04 FRM-04 | A figure typed as a KPI is refused | Replace with the rule of DR-4. |
| 04 FRM-11, FRM-20, 5.6 "Partial" | A failing map is shown as incomplete; Confirm is disabled while structure failures are unresolved | A map that fails is not stored or shown; Retry is offered; FRM-20 cannot arise because every edit and Apply is checked (DR-3). |
| 04 FRM-21 | Excel or PDF | Excel and PDF, both offered (DR-1). |
| 04 5.2 | Node record, five statuses | Add `supplied`, add `origin`, and annotate that nodes are structural records with confidence "Not recorded" (DR-2, DR-6). |
| 04 5.3 | The import layout | Make it the product's own template; add the downloadable template and the "extra sheets and columns are listed" rule. |
| 07 5.3, DLV-05 | Option A: Excel, CSV and Word; PDF only after a library check | The Capability Map has Excel and PDF in M4b; the PDF acceptance criteria of 3.5. |
| 09 4.1 | M4 is one row | Two rows, M4a and M4b (DR-5). |
| none (code) | The library `Button` is weight 500 with purple secondary text | Matches the prototype (DR-7). The M1 checklist and the M2 and M3 comparison rows that named the difference are updated when it is built. |

## 5. Prompt change request (not applied; the prompts are Nethaji's, rule 5a)

1. `p04.generate_capability_map` names `parent_exists_one_level_up`; `p12.refine_map` names `parents_exist_one_level_up`. They are one idea under two names. M4 builds both exactly as named so no prompt change blocks the build. Nethaji aligns the names in a new version when convenient.
2. `p04` names `single_root`, `parent_exists_one_level_up`, `unique_ids` and `no_duplicate_names_under_one_parent`, which are checks that already live inside `structure_four_levels` (M3 change request, section 6 item 7). M4 factors them so each has one definition and is also available under its own name.
3. **Where `p04` and `p12.refine_map` came from, as the repository shows.** They entered in `b1d50c0` ("add specs, prototype reference, prompts and Claude Code setup") and were committed unchanged in `507a351` ("as supplied by Nethaji, untested and unchanged"). Their `meta.json` says "draft, untested", and `golden_reference` says "none" for both. Their own `tests/` cases are not run by anything yet. They have not run in the product. They are treated as [P] until a run is compared with expected results. Hand-made cases exist; no approved register exists for a generated map.

## 6. Open items

| Item | Owner |
|---|---|
| The PDF design brief (blocks slice 6 only) | Nethaji |
| Which slices must be demoable by Monday 23 Nov | Nethaji |
| Record D1 before any live run on BASF data | Nethaji |
| Confirm the flat Excel layout (3.4) and the unit words (3.3) | Nethaji |
| Industry list contents (the prototype's 15 are used meanwhile) | Nethaji |
| PDF library choice and the dependency checks | Engineer (me), in slice 6 |

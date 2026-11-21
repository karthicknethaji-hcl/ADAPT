# M4 Frame: the approved build plan and visual contract (M4a and M4b)

**Date:** 21 Nov 2026 | **Approved by:** Nethaji, 21 Nov (the plan, with the changes in `2026-11-21-m4-plan-review-decisions-and-spec-changes.md`, which this file follows: DR-1 to DR-7). Nethaji then asked Claude Code to build M4 and to act as his digital twin for any later decision (section 9 is the log of those).
**Branches:** `m4a-frame` (cut from the `m3-ai-service` tip), later the M4b branch. Local only; nothing is pushed.

This file is the working copy of the plan for the build and the reviewers. The spec numbers are IDs; the prototype is the design (`docs/prototype/screens/04-*.png`, CSS and strings in `docs/prototype/Blueprint_Studio_prototype.dc.html`). Everything in "Differs" is a difference listed in `docs/checks/M4a-prototype-comparison.md` (and the M4b one) with its reason.

## 1. Slices

| Milestone | Slice | Content |
|---|---|---|
| M4a | 1 | The 6 `p04` verifiers; the map model, store and reference adapter; the progress facts |
| M4a | 2 | The Button style (DR-7) first; then the form parts, `StepNav` and the rebuilt `PhaseBar`, `Centered` |
| M4a | 3 | Describe, Import (with the template), Generate, ending at a read-only map with Confirm as Baseline |
| M4a | 4 | Details panel, direct edit/add/move/remove with a reason, version 0.2 and the stale list, the flat Excel export behind the Download control |
| M4b | 5 | Refine with AI: 5 more `p12` verifiers, `RefineDock`, Apply and Undo, the conversation store |
| M4b | 6 | The PDF, after its design brief |

## 2. Stories and tests

F1 to F5, S-F2, S-F3, S-F6, S-F7, S-F8, A1 to A6, H4, R1, R2, R4. Every test names its story ID. No test calls the live API (recorded replies and a fake gateway). One live `p04` check on synthetic input, outside the gate.

## 3. Visual contract

Prototype values are from its CSS. Product values use tokens; nearest-step values are measured and listed in the comparison. "New" is a new library part with a catalogue entry in every state.

### 3.0 Shell and shared parts

| Region | Prototype | Drawn by | Differs and why |
|---|---|---|---|
| Left rail | as drawn | existing Rail | Kept as built (Nethaji, 21 Nov) |
| Top bar, breadcrumb | 48 px navy, "Blueprint Studio / New Initiative" on the form | existing TopBar | Help is a top-bar button, user "LU" (M1 review, FND-01, FND-04). On `/initiatives/new` the breadcrumb adds "New Initiative" (matches the prototype; small TopBar change) |
| Phase header | one row ~52 px: title "Frame" 22 px navy bold, status chip, three steps (18 px dot: done teal ring + check, current filled purple, upcoming grey ring; 14 px label; current bold with a 3 px purple underline), white with hairline bottom, Download on the right once confirmed | New `StepNav`, `PhaseBar` rebuilt on it (M1's PhaseBar, with a segmented strip under the title, is not this and is used by no screen) | (a) Live or Reference run badge after the chip (FND-07, S-F3); none on an imported map, so the badge prop is optional. (b) chip words as the prototype: In Progress, Map to Confirm, Baseline Version 0.1. (c) Download has no icon |
| Right panel | 380 px; tinted 56 px header with navy id chip, 15 px bold title, close; body 14/20 px | existing SidePanel + Details mode, New `IdChip`, `DetailList`, `SectionLabel` | No vertical "Details" edge tab; opens on selecting a node; top-bar Help stays (FND-04, M1 review) |
| Buttons | bold 700, secondary deep purple text | library `Button` restyled (DR-7) | Radius stays 8 (nearest to 6) |
| Reference initiative | n/a | `Banner` info | REF-10 note on every Frame screen of SWIFT PTW |
| Help | a tab per screen | existing `help` prop | New Help copy per screen (mine, for review) |

### 3.1 New Initiative, Generate mode

| Region | Drawn by | Differs and why |
|---|---|---|
| Title (28 px inline) + 14 px line left, mode switch right bottom-aligned | `PageHeader large` + actions | Title 26 px, nearest on the scale |
| Switch "Generate It for Me / I Already Have One": joined, 44 px, outer radius 8, selected filled purple bold white | New joined `SegmentedControl` variant | none |
| Panel white, 1 px edge, radius 16, padding 28/36, two equal columns, 48 px gap | `Panel` roomy + `Columns` | radius 12, edge = panel border token, nearest spacing; stacks at 800 px (FND-17) |
| Left: Initiative Name; Industry (pick or type); Who It Is For (tags) | `Field`, `TextInput`, New `PickOrType`, New `TagInput` | Who It Is For "(optional)" and a new hint (FRM-03): "Roles or functions, if you know them. They are given to the map generator as context. Press Enter to add each one." |
| Right: What the Exercise Is About (4 rows), Current KPIs (tags), Anything Else We Should Know? (2 rows) | `Field`, New `TextArea`, `TagInput` | tag remove hit area 44 px (44 px rule) |
| KPI refusal | `Field` error | Not drawn; FRM-04 + DR-4 |
| Actions row: hint + primary "Generate Capability Map", disabled until valid | New `ActionRow` | hints: "Add a name and an industry to continue." / "Describe the exercise to continue."; the roles hint is dropped (FRM-03, FRM-05) |
| Industry list | native datalist | the prototype's 15 entries |
| Create fails | `Banner` error | Not drawn; FND-13 |

### 3.2 Import mode

| Region | Drawn by | Differs and why |
|---|---|---|
| Header, switch; left: Name, Industry | as 3.1 | none |
| Right, empty: dashed drop zone (2 px `#8C69F0`, tint `#EEEDFE`, radius 8, 28 px padding), bold "Add Your Capability Model", muted sentence, Browse Files + "or drop a file here" | New `FileDrop` | radius nearest step; **a link "Download the import template" is added** (Nethaji's review, comment 8; not drawn) |
| Right, added: teal block, check icon, "**Model added.** 1 top level, 5 groups, 15 capabilities, 33 sub-capabilities. The counts match the totals declared in the file." | `Banner` success with run-in lead | file name and "Choose a different file" added (FRM-07; not drawn) |
| Right, refused | `Banner` error | Not drawn; FRM-07, 5.3: names what is missing or differs, lists extra columns/sheets as "not imported", "Nothing was kept." |
| Hint and button | `ActionRow` | "Add the model to continue." / "Import Model" (prototype says "sample model") |
| Sample Data tab | not built | known difference 3 |

### 3.3 Generating

| Region | Drawn by | Differs and why |
|---|---|---|
| Phase header: Describe done, Generate current, Review upcoming | `StepNav` | none |
| Centred 720 px card in the middle of the content area | `RunCard` + New `Centered` | M3's row padding, gaps, badge, counts (unapproved, listed) |
| Title "Generating Your Capability Map"; line "The map is built in stages, then checked." | `RunCard` | "Replaying a recorded run." dropped for a live run (non-negotiable 4) |
| Five stages: Reading what you wrote, Building the map, Reading the reply, Checking the structure, Saving the map | `StageList` | real names (FRM-09, FRM-23) |
| Cancel | `Button` | returns to the form with inputs kept and the toast "Cancelled generation." (FRM-10) |
| Failure, structure failure | `RunCard` M3 states + Retry + "Open reference data" | structure failure names the rule and node references (FRM-11, DR-3) |

### 3.4 Map review

| Region (in order) | Drawn by | Differs and why |
|---|---|---|
| Phase header, chip "Map to Confirm" | `StepNav`, `PhaseBar` | see 3.0 |
| Amber note, run-in bold lead, no icon: "**This map is a hypothesis.** It comes from industry knowledge, not from evidence. Review it, refine it with AI, then confirm it as the baseline. Discover tests it against your documents." | `Banner` warning with run-in lead | second line states the framework (FRM-22): "Structured using <framework>: general knowledge, verify externally" or "No recognised framework used". Imported/reference: "**Supplied model, imported as given.** Review it, then confirm it as the baseline. Discover tests it against your documents." In M4a "refine it with AI" is omitted until Refine ships (M4b), so the sentence never promises what is absent |
| Counts line bold + small "Counts checked by a script."; Expand All / Collapse All right | `Text`, `Button` | "1 top level," added (FRM-14) |
| Tree: group row (tint, radius 8, 1 px edge, 44 px +/- button, number, bold name, "3 capabilities", chips); capability row indented 24 px; sub-capability row indented 78 px | New `CapabilityTree` (indented list, disclosure buttons) | +/- from the icon set (`minus` added, FND-25); sub rows 44 px high and 14 px (44 px rule, type scale); numbers are stored ids; selected = tint + purple edge |
| Chips (DR-6) | `Chip` | blue "Hypothesis" (generated) or "Supplied" (supplied); a second purple "Refined"/"Edited"/"Stale"; a person-added node has no first chip |
| Refine dock (M4b) | New `RefineDock` | see M4b section 3.6 |
| Dock foot: 12 px hint + primary "Confirm as Baseline" | New `Dock` | none; confirms at once, with a toast |
| Details panel: Where It Sits (path), Status and Basis (status chip, basis, why it is here), "Ask AI to Refine This" (M4b) | `SidePanel`, `DetailList`, `Button` | "What Supports It: None yet. Discover links steps to the map." (FRM-15); blank why = "Not recorded" |
| Direct changes (FRM-17), not drawn | side-panel form modelled on `05-add-step-form.png` | "Change This Item" menu: Rename, Add Below, Move, Remove; each form: intro sentence, fields, required reason, primary + Cancel; Remove through `ConfirmDialog` naming how many nodes go and that history keeps them |

### 3.5 Baseline confirmed

| Region | Drawn by | Differs and why |
|---|---|---|
| Phase header: three checks, chip "Baseline Version 0.1", Download right | `PhaseBar` | see 3.0 |
| Amber note | `Banner` | "**Baseline confirmed.** It comes from industry knowledge, not from evidence. Discover tests it against your documents." (FRM-18 read-only, FRM-12 kept); supplied: "**Baseline confirmed.** Supplied model, imported as given." |
| Teal note | `Banner` success | "**Baseline confirmed. Version 0.1 is frozen.** A later change creates version 0.2 and marks what depends on it as stale." |
| Tree | `CapabilityTree` | read-only; no Refine bar |
| Foot: "Baseline version 0.1 is frozen." + primary "Continue to Discover" | `Dock` | goes to the Discover placeholder until M5 |
| Download menu | `Menu` with a title line | M4a: one format "Excel Workbook (.xlsx)"; M4b adds "PDF (.pdf)" |
| Version 0.2 (FRM-19), not drawn | `ConfirmDialog` then `Banner` + `Chip` | first change opens "This creates version 0.2 and marks what depends on this map as stale."; banner "Version 0.2 is a draft"; stale list ("Nothing depends on this map yet." until M5); chip "Version 0.2, Draft"; foot "Confirm Version 0.2" |

### 3.6 M4b: Refine dock and the PDF

Refine dock rows are in the M4 plan message: collapsed bar (sparkle, bold "Refine with AI", hint, "Scope: Whole map" chip, "Open chat" chip); open (scope chip, "Use the Whole Map" link, minimise; messages max 210 px; four suggestion pills; rounded composer with a 44 px send button; note "Nothing changes until you apply a proposal."); the "Thinking…" bubble also shows the stage name and a Cancel link (AIS-11); proposal card Pending (Apply, Discard 44 px), Applied (green chip + Undo), Discarded (neutral chip); undrawn: a clarifying question, "I could not offer that change: <reason>", a failed call with Retry.

## 4. Data

- `InitiativeRecord.frame` (optional): `{mode: "generate"|"import", inputs: {exercise_about, who_for[], kpis[], extra_context}, import: {source_id, file, sha256}|null}`.
- Records: `capability_map.json` `{schema, version, state, mode, framework, run_id, nodes[]}`; `map_versions.json`; `map_changes.json`; `chat_map.json` (M4b). The reference's `capability_nodes` is never changed; an adapter reads it as a map (`lv`→level, `p`→parent; basis Stated, provenance Manual, status `supplied`, origin `supplied`); the first edit or confirm copies it into `capability_map.json` (copy-on-write).
- Node (DR-2, DR-6): `{id, level, name, parent_id, why, status, origin, basis, provenance, confidence:"Not recorded", verification, source, version}`. Status: proposed, supplied, refined, edited, confirmed, stale. Origin: generated, supplied, added. New ids `<parent id>.<next free number>`; a moved node keeps its id; ids are never renumbered.
- Version record (spec 04 5.4): artefact, version, date, status, counts per level, sources used, mode, rules applied, checks run, changes since generation, who confirmed, input-change impact list; blanks "Not recorded".

## 5. API (state-changing routes need the app's own Origin)

`POST /api/initiatives` (create at submit) · `GET /api/initiatives/{id}/frame` · `POST .../frame/generate` · `POST /api/frame/import/check` (stateless) · `POST /api/initiatives/import` (re-parses the bytes) · `GET /api/frame/import-template.xlsx` · node edits under `.../frame/nodes` · `POST .../frame/baseline` · `GET .../frame/export.xlsx` · M4b: `POST .../frame/refine`, `.../refine/apply`, `.../refine/undo`, `GET .../frame/export.pdf`.

## 6. Verifiers to build (exact prompt names)

`p04`: `single_root`, `parent_exists_one_level_up`, `unique_ids`, `no_duplicate_names_under_one_parent`, `why_present`, `framework_null_or_named_with_why` (four are views of `structure_four_levels`, factored so there is one definition). `p12.refine_map` (M4b): `targets_within_scope`, `parents_exist_one_level_up`, `levels_preserved`, `removes_node_count_matches`, `evidence_quotes_verified_if_present`. Each with planted faults. A helper that records which verifiers ran, so a stage cannot declare one it did not run.

## 7. KPI refusal (DR-4), Excel layout, PDF

As in the decisions file (3.3 to 3.6). The Excel is flat: `Model` (ID, Level, Name, Parent ID, then Why, Status, Origin, Basis, Provenance), `Totals`, `About` (initiative, deliverable, version, state, Reference run or Live, counts, date, confidentiality marking). Round trip export then import returns identical ids, levels, names, parents, counts. Formula injection neutralised. PDF per its brief (M4b).

## 8. Not building

A replay entry point (no recording exists), SSE (polling at 1 s), version comparison screens, Discover links, the Overview and Deliverables list (M8), any edit to a prompt or a spec, pixel-diff automation.

## 9. Decisions taken in Nethaji's absence (digital-twin log)

Each is reversible and listed here for Nethaji to confirm. Taken by Claude Code while Nethaji was away (21 Nov), on his instruction to act as his digital twin and decide for the best outcome and value of the product.

| # | Decision | Why |
|---|---|---|
| 1 | Uploads go to the backend as the raw bytes of the file, not multipart. No `python-multipart` is added. | One dependency fewer, a size limit applied as the bytes arrive, nothing parsed from a form |
| 2 | `openpyxl` 3.1.5 is pinned (MIT; the newest release; `pip-audit` was not available so no audit ran, and the comment in `requirements.txt` says so) | The workbook reader and writer need it |
| 3 | A node a person adds is basis Stated, provenance Manual, origin added, status edited; its "why" is the reason they gave | Nothing in a document states it; the person does; the Details panel says "Added by you. Not from your documents." |
| 4 | A map has no version label until the baseline is confirmed; the next version opens through a dialog on the first change to a frozen map | FRM-18 and FRM-19; the prototype draws the text and no control |
| 5 | What depends on the map (for FRM-19) is computed from the stored units (the evidence units with a placement) and listed; nothing is written to those units | REF-09: loaded data is never changed. Discover (M5) will link steps with a map version |
| 6 | The disabled primary and secondary Button look like the prototype's (a new token `disabled-fill`, `#D0D5E8`) | DR-7 asked for the prototype's button; the disabled state is part of it |
| 7 | `ConfirmDialog` can say an effect and draw a non-danger confirm | "This removes Nothing is removed" was wrong for the new-version question |
| 8 | The phase header's title is a level-2 heading over a form, and `Heading` gained a title-size prop | One level-one heading per page (FND-17) |
| 9 | `FormPage` (1080 px, centred, no padding of its own) is a layout part; `Panel` has a form size | The screen frame already pads the content area |
| 10 | Escape closes only the top layer: the right-hand panel ignores an Escape that a menu already used | Found while opening the Download menu |
| 11 | The size warnings of the `p04` review bounds are stored on the run (as warnings) and on the map, and are not shown on the screen | The prompt says they are for the reviewer, never a failure or a target |
| 12 | `Refine with AI` on the reference map stays refused until `LIVE_AI_ON_REFERENCE_DATA` is set | D1 is not recorded; the M4 plan review said no live run on BASF data until it is |
| 13 | The running backend on port 8000 was stopped and started again with the launcher so the new routes load | The old process held the old code |
| 14 | Two synthetic initiatives were made in `data/` while checking the screens in the browser, one of them with one live run of `p04` on synthetic input (the plan allowed one live check outside the gate); they are deleted at the end of the build | `data/` is gitignored; Home should not be left with test rows |
| 15 | The M4a gate was run on a clean worktree of the M4a commit, with the venv, the node modules and the `engagements` folder linked in | The working tree already held M4b work in progress |
| 16 | The PDF design brief (`docs/checks/M4b-pdf-design-brief.md`) was drafted and approved by Claude Code in Nethaji's place | He asked to be represented while away; he confirms or changes it |
| 17 | Each screen of Frame says its own Help: a screen gives the shell its Help content with `useHelp`, and the Help goes when the screen does | The code comments and DR-4 said the Help text states the KPI guess; no Help text existed |
| 18 | The KPI check keeps its known false positives ("3D printing", "3M supplier", "4K video" are refused); the Help says so and both test tables pin them. Digits are ASCII only on both sides so the screen and the backend agree | A heuristic with a stated limit is better than a rule that tries to be clever; reword the name |
| 19 | A supplied model is checked as a map before it is kept (four levels, one root, parents, unique ids); a file that would be kept and then refuse every edit is refused with the reason. An id may not hold a slash, a backslash, ?, # or % because it travels in an address | DR-3: nothing is kept that fails the structure check |
| 20 | Reading a workbook is bounded in cells (200 000 per sheet) and in time, is done off the event loop, and a file is parsed once per request | A stray cell far to the right made reading take over 20 seconds on the loop |
| 21 | A generated map with any proposed item taken out for not fitting its schema fails the run and keeps nothing; the run record names each item and its rule. A map that appears while a run is going is kept and the run does not write over it | DR-3: a map is one thing; a hole nothing on screen shows is worse than a retry |
| 22 | The map and its change log commit together: if the log cannot be written the map is put back; a version record is replaced by label so a second try leaves one | A frozen map with no record, or a change that is on the map and not in the log, would be a false statement |
| 23 | The id of a removed item is never given to a new item (the change log names every id ever used) | History and the Discover links of M5 must keep meaning the item they named |
| 24 | A group has "Add Group" in its menu, because the prototype's tree draws no top-level row; the top level cannot be renamed from the screen | FRM-17 at the top level, without a row the prototype does not draw |
| 25 | Until M8, opening an initiative with a map still goes to Overview (HOM-09, approved in M2); this is left as the spec says and listed as an open question | A change to Home is a change to an approved milestone |
| 26 | A synthetic initiative made by the dev seed script reads as a supplied model with one node and cannot be confirmed | The seed script is dev-only and outside the gate; it is not used in the demo |
| 27 | "Stale" is a computed list, not a mark written to the evidence units; the words say "lists as stale" | REF-09: loaded data is never changed |
| 28 | The Details panel keeps its M1 accessible name "Details of the selected item" and a spec change note records the difference from "Evidence panel" | The Designer reviewed the M1 word |
| 29 | The Refine panel carries the Live badge; a supplied map shows Live once a live Refine run has added items to it; the reference initiative keeps Reference run for the loaded map | FND-07, non-negotiable 4: live content is badged Live; see the change request of 21 Nov |
| 30 | `.env.example` now sets `LIVE_AI_ON_REFERENCE_DATA=false` with a comment; the real `.env` was not read or changed | The M4 plan review: no live run on BASF data until D1 is recorded; a copied example must not allow it |
| 31 | A split or merge card says how many existing items below the targets will be removed, counted by code | The person must know what goes before pressing Apply (FRM-16) |
| 32 | A failed confirm takes back the version record it wrote and puts the map back; a failure of the putting back is logged | A frozen baseline that was never confirmed would be a false statement on screen and in the PDF |
| 33 | The PDF replaces characters of right-to-left and joining scripts (Hebrew, Arabic and the like) like any character the font lacks, and says so on page 1; the PDF's metadata date is fixed at 1 Jan 2000 so the same map gives the same bytes (the page shows the real date) | The PDF library does no shaping or bidirectional ordering; wrong text is worse than a counted replacement |
| 34 | A PDF that cannot be laid out gives "The PDF could not be made. Nothing was changed. The Excel download holds the same map." | AIS-13: what failed, what was kept, what to do |
| 35 | The generator's notes and an import's warnings are shown on the review; the size warnings are not | AIS-06, FRM-08; decision 11 stands for the size warnings |
| 36 | The state of a map is read once per request: the change log once, the suggested requests cached | The state is read every second while a request runs |
| 37 | Retry sends the request as first sent, with its scope, and leaves a new request being typed alone; one press of Send, Apply, Discard or Undo acts once | FRM-16, FND-13 |
| 38 | M4a and M4b are committed on one branch, `m4a-frame`, in separate commits | The two share the service, the routes, the schemas, the API module and the map review; the split is by commit, not by branch |
| 39 | `.gitattributes` makes every checkout LF, on Windows too | A clean checkout converted files to CRLF and failed the Prettier check and the font notice's file hashes |
| 40 | A reply whose own words fail the excluded-term check is shown, and the finding is recorded on the run; the chat marks nothing | The message that explains why a request was refused has to be able to name what was asked for; a visible flag on a model reply is a design choice for Nethaji |
| 41 | The downloads carry the badge the screen carries; a supplied map with live-added items says so in the Excel About sheet and in the PDF band | DR-1, FND-07: a download must not say less than the screen |
| 42 | A card that waits for Apply is described from the map as it is now; Apply and Discard store the words the person decided on | What a split or a merge removes must be what Apply removes, even if items were added by hand since |
| 43 | Zero-width characters in a pasted request are dropped; the PDF's BOM is not treated as a script that needs shaping | Text pasted from a document or a web page must not be refused for a character that draws nothing |
| 44 | The Testing Library's async timeout is five seconds | One screen test failed under load and passed alone |
| 45 | `LIVE_AI_ON_REFERENCE_DATA` in the real `.env` was not read or changed; a reviewer saw that it is true on this machine | The environment file holds the key and is Nethaji's; the change request asks him to decide |
| 46 | When a generated reply fails its own checks (a unit that does not fit the schema, a structure fault, an excluded term anywhere in it) it is thrown away, not repaired, and the model is asked again, up to three asks in all; each failed ask is a warning on the run and a parse failure on its record. The run fails only if all three fail, and then names the item ids and the rule | A live run failed on one stray comma in one of 112 items (`parent_id` of node 1.1.2 was "1.1,"), and a second on the word "big rocks" in a note. Non-negotiable 3 forbids repair, not a second ask |
| 47 | The reference initiative's Frame screen no longer carries the BASF handling note; the amber note can be dismissed and stays dismissed per initiative in this browser | Nethaji's request of 21 Nov |
| 48 | The screen body is a positioned box, so screen-reader-only text is clipped by it and the main column does not scroll too | Two vertical scroll bars at about 125 percent zoom |
| 49 | No Live chip is shown anywhere on screen (phase header, Refine panel, generation card); the Reference run badge stays | Nethaji's request of 21 Nov ("remove all the live chips"); it overrides non-negotiable 4 for the screens and can be reversed |
| 50 | Every message (a toast) is drawn as a banner in one place, at the top of the screen under the top bar, centred, 720 px at most: teal for a confirmation, amber for a warning, red for an error; one at a time, a new one replaces the old; it leaves after ten seconds unless it carries Undo; a Dismiss button | Nethaji's request of 21 Nov |
| 51 | The "Notes from the generator" box and the notes under the counts are gone; the generator's notes stay stored on the map | Nethaji's request of 21 Nov |
| 52 | The counts row reads "Capability Map" then the counts of groups, capabilities and sub-capabilities; "1 top level" and "Counts checked by a script." are gone from the screen; the downloads and the import summary are unchanged | Nethaji's request of 21 Nov |
| 53 | The Refine conversation can be made taller or shorter with a handle in its header, in six steps kept in this browser | Nethaji's request of 21 Nov |
| 54 | The Refine conversation's height is changed by a grip in the middle of a separator at the top of the open panel (the familiar way), not by a button; it drags smoothly, takes the arrow keys, and is kept in this browser. It replaces the six-step icon button of the day before | Nethaji's request of 21 Nov, as a UI and UX judgement: a grip is learned by every editor and mail client and is the muscle memory; a button asks a person to learn it |
| 55 | The conversation's scroll bar runs to the panel's edge so it lines up with the map's; the map and the conversation scroll independently, each in its own region, as two panes do | Nethaji's request; one scroll bar per pane, in one column, reads as one system |
| 56 | A sub-capability is nested 24 px inside its capability's row and runs full width; a capability says how many sub-capabilities it has | Nethaji's request of 21 Nov |
| 57 | The title of the counts row is a level-2 heading, "Capability Map", 16 px bold in the navy of the phase title: one step above the group names. (It was 22 px for one round and was reduced on request.) | Nethaji's request; it also gives the map its own heading in the outline |
| 58 | The default test timeout is 30 s and the gate's slowest tests are no longer flaky under load | A test passed alone and timed out at 5 s while the gate shared the machine |

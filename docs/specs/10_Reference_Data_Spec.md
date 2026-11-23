# 10 Reference Data Spec: SWIFT PTW Initiative

**Version:** 0.1 draft for review | **Date:** 20 Nov 2026 | **Owner:** Nethaji | **Status:** Not approved

**Labels:** [F] fact from a named source | [P] proposal | [U] unknown

**Numbering:** the file number is an ID, not the build order. The order to read and build in is in `README_Execution_Order.md` (and 09, section 4.1).

**Depends on:** specs 01 v0.2, 02 v0.2, 03, 04, 05, 06, 07. This spec defines how the pre-created SWIFT PTW initiative on Home is built from the BASF data. It is the fallback for the demo, not the main path [F: chat].

## 0. Sources and gaps

**Sources used**
- `WS1_AsIsProcessMap_RoleMatrix.html`: the v0.8 Explorer file. Size 9,631,373 bytes; sha256 `dbd69db9c995ca27222c331680fc5945c1983842701d9931f0537797249836e7`, matching the seed record [F: computed]. Blocks read: `reg`, `cm`, `rm`, `slides`, `rmslides`.
- Seed zip: `inputs/` (eight BASF files), version records, docs 02, 03, 04, 07 [F]
- Client deck v0.3, slides 13 to 21 (hierarchy cross-check) [F]
- Solution document v0.5 [F]

**Not settled by the sources**
- **No fit-gap exists** in the reference run; BASF templates are missing [F: seed doc 02]. The reference initiative shows Frame and Discover results only.
- **A baseline label** (v0.1 or other) for the map is not in the records [U].
- **Vijay Mohan's workbook** and method notes are not in hand [F: seed D2, D8].
- **What the 29 summary cards, 15 RC audit comments and crosswalk rows map to** in the prototype is not defined; the prototype has no screen for them [F].
- **Deck v0.3 conflicts with the v0.8 data** on counts (387 units, 31 differences, 25 open questions vs 336, 27, 21) [F: computed]. The hierarchy matches exactly [F: 24 L3 and 86 L4 IDs and names identical].

## 1. Problem, user, outcome

**Problem [P].** If a live step fails during the BASF meeting, the consultant needs a complete, honest initiative to switch to, built from the real findings, so the walkthrough can continue.

**User [F].** The consultant, presenting to the BASF team.

**Outcome.** An initiative named SWIFT PTW is on Home on first run, loaded from the v0.8 data, every screen badged Reference run, with counts equal to the version records.

**Leading indicators the app records:** counts loaded per entity, checks passed. Baselines [U].

## 2. Fixed, open, and who decides

| Item | Status | Decider |
|---|---|---|
| Home opens with one pre-created initiative, SWIFT PTW, as the fallback | Fixed [F: chat] | Nethaji |
| Data basis is the v0.8 file; deck hierarchy matches; no deck-only counts on screen | Fixed [F: chat] | Nethaji |
| BASF data on screen is accepted; live AI on it is allowed | Fixed [F: chat] | Nethaji |
| Reference initiative cannot be renamed or deleted | Approved [F: "go ahead"; spec 03] | Nethaji |
| Requirements are not pre-seeded; the user sends rules live | **Proposed** [P] | Nethaji |
| Baseline label (5.4) | **Open** | Nethaji |

## 3. Requirements

- **REF-01** On first run, if the reference initiative is missing, the app creates it from the v0.8 file placed in `engagements/basf-ptw/`. The folder is gitignored [F: seed README; spec 01 section 6].
- **REF-02** Before loading, the loader checks the file's SHA-256 against the recorded value. A mismatch stops the load and names the difference [F: seed principle "reproducibility"; P].
- **REF-03** The loader reads the JSON blocks `reg`, `cm`, `rm`, `slides` and `rmslides` by their IDs, parses them as data, and executes no script from the file [F: seed doc 12 non-goals; P].
- **REF-04** Every entity is created with provenance, basis, confidence and verification status as recorded in the data. Fields the data does not hold are "Not recorded" [F: principles].
- **REF-05** The initiative is flagged `reference: true`. Every screen of it shows the Reference run badge (spec 01 FND-07). It cannot be renamed or deleted (spec 03 HOM-12).
- **REF-06** After loading, the loader checks that the counts in section 4 equal the data, and records the check result. A failed check marks the initiative "Could not be fully loaded" and lists the difference [P: seed doc 12 M3 acceptance].
- **REF-07** SWIFT or 1C content is never counted as as-is evidence. The 25 units from 1C stay in the target set [F: seed doc 02; v0.8 record rule 1].
- **REF-08** Source files are placed under the initiative's uploads folder with their source IDs. Pages the product renders itself come from these files. The 71 slide images embedded in the v0.8 file are used for those pages and the remaining pages render from the PDFs [F: image counts; spec 02 AIS-17].
- **REF-09** Live AI is allowed on the reference initiative [F: chat]. A live run on it creates a new run record; it never overwrites the loaded data. The user can reload the loaded data by deleting the initiative's data folder and restarting [P].
- **REF-10** (changed 23 Nov 2026 on Nethaji's instruction, UIR-13) The line "BASF-confidential working data; not hosted" is **not shown on any screen**: not on the Home card or list, and not on Overview, Deliverables, Decide, Deliver, Frame or Discover. The handling marking stays in the headers and footers of the downloads (workbook and PDF) of the reference initiative, so anything that leaves the app is still marked. The "Could not be fully loaded" notice (REF-06) is a separate item and stays [F: chat, 23 Nov 2026; was P: seed doc 11 section 5].

## 4. Mapping from the v0.8 file to the product

Counts are computed from the file on 20 Nov 2026 [F: computed].

| Product entity (spec) | v0.8 block and key | Count | Transformation |
|---|---|---|---|
| Capability map nodes (04) | `cm.nodes` | 119: one L0, one L1, 7 L2, 24 L3, 86 L4 | Show L1 to L4 as the four levels (118 nodes). The L0 node is an HCLTech wrapper outside the model and is kept as the initiative's top label [F: seed doc 02] |
| Evidence units (05) | `cm.units` | 336: 288 read from text, 48 by vision; sources 1A 239, 1B-CW 43, 1B-HW 29, 1C 25 | Keep source, page, location, quote, type, L3, L4, flags; vision units show "spot-check pending" |
| Source records (05) | `reg.sources` | 8 files: 1A, CW, HW, CS, QA, SWIFT, BRIEF, 1C | Roles: 1A, CW, HW, CS as-is; QA reference; 1C and SWIFT target; BRIEF brief [F: v0.8 "use" text] |
| Page coverage (05) | `reg.coverage_1a` | 103 slides (1A) | Text, image-read, no-process-content per slide; slides 24, 26 to 29, 78, 79, 97 to 102 read from the slide [F] |
| Process steps (05) | `reg.cw_steps`, `hw_steps`, `cs_steps` | 90: CW 29, HW 31, CS 30 | One step record per entry; variant = CW, HW or CS; keep stage, lane, role, label, quote, anchor, basis, confidence, mode |
| Stages and lanes (05) | `reg.stages`, `lanes`, `hw_lanes`, `cs_lanes` | 6 stages; lanes 6, 7, 7 | Lanes and stages come from data (DIS-10) |
| Handovers, control paths, crossovers, connections | `reg.*_handovers`, `*_control_paths`, `*_crossovers`, `*_connections` | Handovers 14, 15, 14; control paths 6, 6, 6; crossovers 8, 7, 6; connection points 16, 13, 11 | Feed the handover and control-path views |
| Differences (05 Gaps) | `cm.flags` | 27 (DF-01 to DF-27) | Open items of type Difference with severity as recorded |
| Questions (05) | `reg.questions`, `cm.oq`, `rm.rq` | Q 24, OQ 21, RQ 10 | One clarification entity with `namespace` Q, OQ or RQ; original IDs kept as aliases [F: seed D7] |
| BASF answers | `cm.ans`, `cm.unm` | 17 mapped, 10 unmapped | Attached to the questions they address |
| Not-supplied documents | `cm.rns` | 22 | Open items of type Not Supplied |
| Map vs Evidence | `cm.units` placements (`l3`, `l4`); `cm.items` and `cm.links` as a cross-check | 336 units | Coverage status computed from the unit placements (spec 05 5.2), not copied; the recorded items and links are used only to check the result |
| Roles (05) | `rm.roles` | 24: 13 Core, 11 Supporting | Tier as recorded |
| Responsibilities, duties, authority | `rm.resp`, `duties`, `auth` | 63; 56; 20 | Under the role they belong to |
| RACI rows and cells (05) | `rm.rows` | 111 rows (CW 36, HW 38, CS 37); 234 cells: 200 Stated, 34 Inferred; R 142, A 58, C 3, I 31 | One row per entry with its permit type as a plain column (no switcher) |
| Rules (05) | `rm.rules` | 23: 8 segregation of duties, 3 precondition, 3 delegation, 4 qualification restriction, 5 legal or audit reference | Loaded as recorded. These are only the rules about roles. The product's rules register is wide (DIS-27) and no recorded wide register exists for BASF, so the rest comes from a live run. Legal or audit rules carry "Verify Externally" [F] |
| Role conflicts | `rm.anom` | 15 (A-01 to A-15) | With the proposed interpretation as recorded |
| Role questions | `rm.rq`, `rm.qx` | 10 role questions; 16 process-map questions that touch roles | Linked as recorded |
| Other permit types | `rm.other` | 6 | Shown as "not enough information" |
| Fit-gap, requirements | none | 0 | **Not in the data.** Shown as Not Created Yet; rules are sent live |

**Flags the data carries [F: computed]:** 56 of 111 RACI rows have no Accountable role (49 with no A in the reading, 7 with no role at all); 3 rows have joint A. These show as No A, Joint A and No Role in the matrix.

## 5. Design notes

### 5.1 What is loaded and what is computed
Loaded as recorded: the units, steps, roles, rows, rules, conflicts, questions, answers and the hierarchy. Computed by the product from them: coverage status, review flags, counts on Home and Overview, deliverable statuses. A recorded number is never typed by hand [F: principles].

### 5.2 Load procedure [P]
1. Check the file exists and the hash matches.
2. Parse the blocks as JSON.
3. Create the initiative record with `reference: true`.
4. Create source records, then pages, then units, steps, roles, rows, rules, conflicts, questions.
5. Copy page images into the uploads folder.
6. Run the count check (REF-06) and write the result.
7. Rebuild the Home index.

### 5.3 Two handling notes
- **Deck counts.** The deck reports 387 units; the data has 336. The deck has aggregates only, so no unit-level screen can use it. No deck-only count appears on screen [F: chat].
- **Client-safe wording.** The v0.8 file's content was scanned for client-safe wording; the product shows it as recorded and adds no effort or baseline figure [F: seed v0.8 record].

### 5.4 Baseline label [U]
The records name the map inside Explorer v0.7 (and v0.6 for the content). A product baseline number is not recorded. Until you decide, the map shows its status as "Supplied" with the date from the record and no version number [P].

### 5.5 States
| State | Behaviour |
|---|---|
| Empty | The initiative loads on first run; an empty Home appears only if the data file is missing |
| Loading | Load shows named steps; the file is large (9.6 MB) |
| Partial | Count check fails: the initiative says "Could not be fully loaded" with the list |
| Error | File missing, hash mismatch, or parse failure: name it and say where to place the file |
| Reference run | Badge on every screen |

## 6. Stories (Gherkin)

### R1 First load (REF-01 to 06)
```
Given the v0.8 file is in engagements/basf-ptw/
When the app starts for the first time
Then SWIFT PTW appears on Home with the Reference run badge

Given the file's hash does not match
Then the load stops and names the difference
And no partial initiative is created

Given loading finishes
Then the capability map shows 118 nodes in four levels
And the steps show 90
And the RACI matrix shows 111 rows
```
**DoR:** Ready once the file is in place.

### R2 Counts equal the records (REF-06)
```
Given the initiative is loaded
Then evidence units total 336, of which 288 are text and 48 are vision
And differences total 27
And roles total 24

Given a count does not match
Then the initiative says "Could not be fully loaded" and lists the difference
```
**DoR:** Ready.

### R3 Target content is not as-is evidence (REF-07)
```
Given units from 1C
Then they are not counted in as-is totals

Given the as-is evidence total
Then it shows 311 as-is units
```
**DoR:** Ready. The 311 figure is recorded in the seed [F: doc 02].

### R4 Live use on reference data (REF-09)
```
Given I run Refine with AI on the reference map
When I apply a proposal
Then the change is stored as a new edit on top of the loaded data
And the loaded data is unchanged in history

Given I delete the initiative's data folder and restart
Then the reference initiative is loaded again
```
**DoR:** Ready.

## 7. Non-goals
- Loading anything other than the v0.8 file for this initiative.
- Rebuilding the Explorer or any BASF deliverable file.
- Showing deck-only counts.
- A fit-gap result, harmonisation report, WS3 or WS4 output.
- Committing BASF data to the repo [F: seed README].

## 8. Traceability

| Requirement | Problem or outcome | Story | Source |
|---|---|---|---|
| REF-01 to 05 | A ready fallback | R1 | Chat, seed [F] |
| REF-06 | Counts equal records | R2 | Seed doc 12 M3 [F] |
| REF-07 | Keep target out of as-is | R3 | Seed doc 02 [F] |
| REF-08 | Real page evidence | R1 | Spec 02 [F] |
| REF-09, 10 | Live use, handling | R4 | Chat, seed doc 11 [F] |

## 9. Assumptions and open items

**Assumptions**
- The v0.8 file is the data source for the demo and remains in `engagements/`.

**Open items**
| Item | Owner |
|---|---|
| Baseline label for the map (5.4) | Nethaji |
| Whether summary cards, RC audit comments and the crosswalk get a screen | Nethaji |
| Vijay Mohan's workbook, to settle the deck's 387 and 31 | Nethaji, Vijay |
| Slide images beyond the 71 embedded come from the PDFs in the seed `inputs/` folder | Engineer |
| Hash check on the seed's eight source PDFs | Engineer |

## 10. Decisions for you to approve
1. Requirements are not pre-seeded; the user sends rules live.
2. The baseline shows "Supplied" with the record date until a label is decided.
3. The reference data can be reloaded by deleting its data folder and restarting.

# 04 Frame Spec: Blueprint Studio

**Version:** 0.1 draft for review | **Date:** 20 Nov 2026 | **Owner:** Nethaji | **Status:** Not approved

**Labels:** [F] fact from a named source | [P] proposal | [U] unknown

**Numbering:** the file number is an ID, not the build order. The order to read and build in is in `README_Execution_Order.md` (and 09, section 4.1).

**Depends on:** `01_Foundation_Spec.md` v0.2, `02_AI_Service_Spec.md` v0.2. Frame is capability map creation [F: chat]; its output is the capability map and its baseline.

## 0. Sources and gaps

**Sources used**
- Prototype `Main.dc.html`: New Initiative form, generation stages, map screen, baseline, Refine with AI [F]
- Seed stage contract `phase1_frame.yaml` and docs 04, 05, 06 [F]
- v0.8 Explorer file, `cm` block (119 nodes: one L0, one L1, seven L2, 24 L3, 86 L4) [F: counted]
- Solution document v0.5 and spec 02 [F]

**Not settled by the sources**
- **"Who It Is For" is shown as (required) in the prototype**, but your decision is that it is optional and that the product does not depend on it [F: prototype; chat]. The prototype needs a one-word change [U: whether you want it changed].
- **The import file layout** is not defined anywhere. The BASF model arrived as a workbook shaped like the seed's `S2_Spine` sheet [F], but its columns are not in the files I have [U]. 5.3 proposes one.
- **The status values on map nodes.** The prototype shows a "Refined" chip and the deliverable text "a status on every item" [F]; the full list is not shown [U]. 5.2 proposes values.
- **Baseline version label for the reference initiative.** The records name the capability map inside Explorer v0.7 and do not give a baseline number for the product [U].

## 1. Problem, user, outcome

**Problem [P].** A discovery exercise needs a shared, checkable view of the business capabilities in scope before anyone reads a single document. Without it, findings have nowhere to attach and gaps cannot be seen.

**User [F].** The consultant, starting a new exercise in any industry. BASF permit to work is one instance.

**Outcome.** The consultant ends Frame with a four-level capability map they have confirmed, frozen as a baseline, either generated from what they wrote or imported as supplied.

**Leading indicators the app records:** nodes per level, nodes changed after generation, and the time the baseline was confirmed. Baselines [U].

## 2. Fixed, open, and who decides

| Item | Status | Decider |
|---|---|---|
| Two ways to start: Generate It for Me, or I Already Have One (import) | Fixed [F: chat, prototype] | Nethaji |
| Frame inputs: name, industry, what it is about, current KPIs (optional), extra context (optional) | Fixed [F: chat] | Nethaji |
| "Who it is for": optional, no dependency | Fixed [F: chat]; prototype wording [U] | Nethaji |
| Four levels, same depth as the seeded map | Fixed [F: chat] | Nethaji |
| Phase strip: Describe, Generate, Review and Confirm | Fixed [F: prototype] | Nethaji |
| Baseline: v0.1 frozen, a later change creates v0.2 and marks dependents stale | Fixed [F: prototype text] | Nethaji |
| Target solution is chosen in Design and validate, not Frame | Fixed [F: chat] | Nethaji |
| Import workbook layout (5.3) | **Proposed** [P] | Nethaji, Engineer |
| Node status values (5.2) | **Proposed** [P] | Nethaji, Designer |

## 3. Requirements

**Start and inputs**
- **FRM-01** The New Initiative screen shows the heading "New Initiative", the line "Tell us about the exercise. The capability map starts from what you write.", and a two-way choice: "Generate It for Me" and "I Already Have One" [F: prototype].
- **FRM-02** The form has: Initiative Name (required), Industry (required; pick from a list or type your own), What the Exercise Is About (required; "what is being looked at, what is not working, and what decision this feeds"), Current KPIs (optional; "Names only, no figures"), Anything Else We Should Know? (optional) [F: prototype].
- **FRM-03** "Who It Is For" accepts role or function tags, each added with Enter. It is optional. If entered, the tags are kept with the initiative and given to the generator as context; the product does not require them and does not depend on them to find roles [F: chat; P: mechanism].
- **FRM-04** KPI tags are names only. A figure typed as a KPI is refused with a message, because the product records no baselines [F: prototype hint; project principle].
- **FRM-05** The primary button stays disabled until required fields are valid, and a line beside it says what is missing: "Describe the exercise to continue." in Generate mode, "Add the model to continue." in Import mode [F: prototype wording].

**Import (supplied model)**
- **FRM-06** In Import mode the user adds a capability model workbook. It is imported as written, not generated [F: prototype].
- **FRM-07** The import checks the node counts against the totals declared in the file, and shows "Model added." with the counts and "The counts match the totals declared in the file." If they do not match, import stops, names the difference, and keeps nothing [F: prototype; seed "counts equal declared constants"].
- **FRM-08** Imported nodes are stored as supplied, with provenance Manual and basis Stated. The product never edits an imported node without the user choosing Edit and giving a reason [F: seed ledger default; spec 01 FND-11].

**Generate**
- **FRM-09** Generation runs `p04.generate_capability_map` (spec 02) and shows its progress as a list of named steps with Done, In progress and Waiting. The steps are the real steps the product performs, and their number is not fixed. The prototype's five names ("Reading what you wrote", "Choosing a way to structure the industry", "Building the value chain", "Adding capabilities and sub-capabilities", "Checking the structure") are an example of the display, not a requirement [F: prototype; chat decision].
- **FRM-10** The user can Cancel generation. Cancelling returns to the form with what they entered [F: prototype].
- **FRM-11** The structure check (stage 5) is a script: exactly four levels, unique numbering, every node below level 1 has one parent, no duplicate names under one parent. A map that fails is not shown as complete; the failure is named and Retry offered [P: seed "counts equal declared constants"].
- **FRM-12** A generated map is a hypothesis. Each generated node carries basis Inferred, provenance Automated, and a short "why it is here" line, and the screen says the content is general knowledge, not from the user's documents [F: seed "treat AI-proposed hierarchy as Hypothesis"; prototype "why" text; P].
- **FRM-13** Generated and imported maps use the same screen, with the same four levels.
- **FRM-22** **Industry framework.** The generator is industry agnostic. From the initiative's industry and subject it chooses a recognised public process or capability framework to structure the map, if one fits, and says which one and why. If none fits it says so; it never invents one. The choice is shown on the map banner as "Structured using <framework>: general knowledge, verify externally", or "No recognised framework used". A framework the user names in "Anything else we should know?" takes priority. In v1 the product does not fetch or store framework text; the model uses the framework as a guide only [F: chat decision; P: mechanics]. The number of level 2 groups, and the depth and size of each branch, are decided by the chosen framework and the exercise, never by a fixed count and never by any existing dataset [F: chat decision].
- **FRM-23** **Honest progress.** The steps shown in FRM-09 match real steps (for example reading inputs, generating, parsing, checking structure). The screen never shows stages the product does not perform.

**Review the map**
- **FRM-14** The map screen shows a banner with the title, a one-line note, and the counts per level, plus Expand All and Collapse All [F: prototype].
- **FRM-15** Each node shows its number, name and status. Selecting a node opens the Evidence panel with where it sits, its status and basis, why it is here, and what supports it. In Frame, "what supports it" is empty for generated nodes until Discover links steps to them [F: prototype panel; P].
- **FRM-16** Refine with AI is available with scope "Use the Whole Map" or a chosen node. A proposal can add, rename, move or remove nodes inside the scope. Nothing changes until Apply; Apply marks affected nodes "Refined"; Undo restores them [F: prototype; spec 02 AIS-18].

**Baseline and versions**
- **FRM-17** The user can edit, add, move or remove a node directly, with a reason, before confirming. The change is logged and the original is kept [spec 01 FND-11].
- **FRM-18** "Confirm baseline" is the gate for Frame. It freezes the map as version 0.1, records who confirmed it and when, and writes a version record (4.4). After that, the map is read-only except through a new version [F: prototype; seed gate].
- **FRM-19** A later change to a confirmed map creates version 0.2. Everything that depends on the map, such as step links and coverage, is marked stale and listed [F: prototype text; seed rule].
- **FRM-20** Confirm baseline is disabled while a generated map has unresolved structure failures [P].
- **FRM-21** Download of the confirmed map is Capability Map, Version 0.1, as an Excel workbook or PDF [F: prototype download spec]. Format detail is in spec 07.

## 4. Stories (Gherkin)

### F1 Start an initiative (FRM-01 to 05)
```
Given I open New Initiative
When I leave Initiative Name empty
Then the primary button is disabled
And a line says what is missing

Given I type a KPI as "Cost down 12%"
When I press Enter
Then it is refused with a message that KPIs are names only

Given I leave "Who It Is For" empty
When all required fields are valid
Then the primary button is enabled
```
**DoR:** Ready. Prototype wording for "Who It Is For" needs the optional change [U].

### F2 Generate a map (FRM-09 to 13)
```
Given valid Generate-mode inputs
When I choose Generate Capability Map
Then I see the five named stages with their state
And the map appears with four levels

Given the structure check finds a duplicate name under one parent
Then the map is not shown as complete
And the failure is named
And Retry is offered

Given generation is running
When I choose Cancel
Then I return to the form with my inputs kept
```
**DoR:** **Not ready** until `p04.generate_capability_map` is written and tested (spec 02). Display and stage names are ready.

### F3 Import a model (FRM-06 to 08)
```
Given a workbook whose counts match its declared totals
When I add it
Then I see "Model added." with the counts
And the map is stored as supplied

Given a workbook whose level 4 count differs from its declared total
Then import stops and names the difference
And nothing is kept
```
**DoR:** **Not ready** until the workbook layout is agreed (5.3).

### F4 Review and refine (FRM-14 to 17)
```
Given a map
When I choose Expand All
Then every level opens
And Collapse All closes them

When I select a node
Then the Evidence panel shows where it sits, status, basis and why it is here

Given I ask Refine with AI to add a capability under one group
When I Apply the proposal
Then the new node shows "Refined"
And Undo removes it
```
**DoR:** Ready for display. Refine depends on `p12.refine_map`.

### F5 Confirm the baseline (FRM-18 to 20)
```
Given a map I have reviewed
When I choose Confirm baseline
Then a toast says "Baseline confirmed. Version 0.1 is frozen." and closes itself after ten seconds or when it is dismissed, and the chip beside the Capability Map heading says "Baseline Version 0.1" (changed 23 Nov 2026, UIR-01, UIR-04: no box stays on the page)
And a version record is written

Given the baseline is confirmed
When I change a node
Then version 0.2 is created
And dependents are marked stale and listed
```
**DoR:** Ready.

## 5. Design notes

### 5.1 Components used (spec 01, 5.5)
Page, Panel, Field, TextInput, TextArea, Select with pick-or-type, TagInput, SegmentedControl, FileDrop, Button, ProgressStrip, staged progress list, CapabilityTree, SidePanel (Evidence, Refine), ChatPanel, Chip, Banner, Toast, ConfirmDialog. No new component is proposed.

### 5.2 Node record and status [P]
```json
{
  "id": "1.2.3",
  "level": 3,
  "name": "...",
  "parent": "1.2",
  "why": "...",
  "status": "proposed",
  "basis": "Inferred",
  "provenance": "Automated",
  "version": 1
}
```
Status values: `proposed` (generated, not yet confirmed), `refined` (changed by an applied Refine with AI), `edited` (changed by the user), `confirmed` (in a frozen baseline), `stale` (a dependency changed). The IDs follow the source when a model is imported (BASF uses C1.n.n.n [F]); generated maps are numbered 1, 1.1, 1.1.1, 1.1.1.1 [P].

### 5.3 Import workbook layout [P]
One sheet "Model" with columns: ID, Level (1 to 4), Name, Parent ID. One sheet "Totals" with the declared count for each level. The importer reads exactly these and ignores nothing silently: any extra column is listed as not imported. The BASF model arrived in a differently shaped workbook [F: seed], so a mapping step may be needed for it; the reference initiative loads from the v0.8 data instead (spec 10).

### 5.4 Version record [F: seed cross_cutting.yaml; P: fields]
At confirm, write: artefact, version, date, status, counts per level, sources used (the form inputs), mode (generated or imported), rules applied, checks run with results, changes since generation, who confirmed, and the input-change impact list. Fields that have no value show "Not recorded".

### 5.5 UX laws applied
| Law | Decision |
|---|---|
| Hick's | One choice at the start: generate or import |
| Postel's | Industry accepts a pick or free text; tags accept Enter or comma |
| Tesler's | The system checks structure and counts, not the user |
| Doherty | Named stages shown from the first moment |
| Goal-gradient | The strip shows Describe, Generate, Review and Confirm |
| Miller's | Four levels, expandable by group |
| Von Restorff | "Confirm baseline" is the single primary action on the map |
| Prägnanz | The tree stays a plain indented list, not a diagram |

### 5.6 States
| State | Behaviour |
|---|---|
| Empty | The form, with nothing prefilled [F: chat] |
| Loading | Named stages with Cancel |
| Partial | Generated with failed structure check: shown as incomplete, with the failure |
| Error | API failure: name it, keep inputs, Retry, or "Use Reference run" (spec 02 AIS-14) |
| Rejected | A node removed in review stays in history |
| Stale | After a change to a confirmed map (FRM-19) |
| Approved | Baseline confirmed, read-only |
| Reference run, Live | Badge per spec 01 |

## 6. Non-goals
- Choosing a target solution (spec 06).
- Reading documents (spec 05).
- Maturity ratings, industry-framework scoring, or any score for capabilities [F: seed doc 00 C4, client-safe rule].
- Researched or sourced industry models. The prototype labels general knowledge as such [F].
- Version comparison screens beyond listing what is stale.

## 7. Traceability

| Requirement | Problem or outcome | Story | Source |
|---|---|---|---|
| FRM-01 to 05 | Start with the right inputs | F1 | Prototype, chat [F] |
| FRM-06 to 08 | Use a model the client already has | F3 | Prototype, seed [F] |
| FRM-09 to 13 | Generate a checkable map | F2 | Prototype, spec 02 [F] |
| FRM-14 to 17 | Review and refine | F4 | Prototype [F] |
| FRM-18 to 21 | Baseline the map | F5 | Prototype, seed [F] |

## 8. Assumptions and open items

**Assumptions**
- Industry "pick from the list" uses a short fixed list [U: contents] and free text.

**Open items**
| Item | Owner |
|---|---|
| Change "Who It Is For" from (required) to optional in the prototype | Nethaji |
| Import workbook layout (5.3) | Nethaji, Engineer |
| Node status values (5.2) | Nethaji, Designer |
| Baseline version label for the reference initiative | Nethaji |
| `p04.generate_capability_map` prompt and its structure checks | Draft v1 written (`prompts/`), untested |
| Stage display: show the real steps of the run (decided: no fixed number of stages) | Closed [F: chat] |
| A library of curated framework summaries, if wanted after v1 | Nethaji |
| Industry list contents | Nethaji |

## 9. Decisions for you to approve
1. Node status values in 5.2.
2. Import workbook layout in 5.3.
3. KPI refusal when a figure is typed (FRM-04).

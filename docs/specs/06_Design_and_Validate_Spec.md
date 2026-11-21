# 06 Design and Validate Spec: Blueprint Studio

**Version:** 0.1 draft for review | **Date:** 20 Nov 2026 | **Owner:** Nethaji | **Status:** Not approved

**Labels:** [F] fact from a named source | [P] proposal | [U] unknown

**Numbering:** the file number is an ID, not the build order. The order to read and build in is in `README_Execution_Order.md` (and 09, section 4.1).

**Depends on:** specs 01 v0.2, 02 v0.2, 05. Design and validate is the future-state assessment [F: chat]. It compares the as-is findings with one target solution and produces a fit-gap and a requirements set from current to target state [F: chat decisions, solution doc 3].

## 0. Sources and gaps

**Sources used**
- Prototype `Main.dc.html`: Design screen steps, Describe the Product form, target documents, Fit-Gap and Requirements tabs, detail panel [F]
- Seed `phase3_design_validate.yaml`, `engagement_rules_basf.md` section 4 (WS2 rules), docs 04, 05, 06, 07 [F]
- Solution document v0.5 [F]

**Not settled by the sources**
- **No fit-gap exists in the reference run.** The BASF fit-gap, the harmonisation report, WS3 and WS4 outputs are not started [F: seed doc 02 section 2.5]. The reference initiative cannot replay a Design and validate result [F].
- **Gap types.** The prototype offers Process, Compliance or Control, Feature, None. The BASF rules also list "migration blocker" [F: seed WS2]. Whether to add it is [U].
- **Must-Have.** "Must-Have is proposed until the client defines it" [F: prototype; seed]. BASF's definition is pending [F: seed U11].
- **BASF templates** for the fit-gap matrix and for tests are missing [F: seed doc 04 3.7, 3.10]. Their headers cannot be locked.
- **Traceability beyond fit-gap.** The prototype has no acceptance-criteria or test screens, so "Must-Have linked to disposition, action and test" cannot be shown, only the link to a disposition [F: prototype].

## 1. Problem, user, outcome

**Problem [P].** Once today's process is evidenced, the question is how well a chosen target fits it, where it does not, and what must change. Answering from memory or opinion loses the evidence.

**User [F].** The consultant, with reviewer duties.

**Outcome.** For one named target, each requirement has a disposition, a gap type, and a quote from the target documents or an honest "Not Evidenced".

**Leading indicators the app records:** requirements by disposition, count of "Not Evidenced", count of edits to model proposals, count of Must-Have proposed vs defined. Baselines [U].

## 2. Fixed, open, and who decides

| Item | Status | Decider |
|---|---|---|
| Step 1 "Which Target Solution?", step 2 target documents, step 3 Fit-Gap and Requirements | Fixed [F: prototype] | Nethaji |
| Dispositions: Standard Fit, Configurable, Local Process Change, Unsupported, Not Evidenced | Fixed [F: prototype; seed] | Nethaji |
| "Unsupported" only with a verified quote from the target documents | Fixed [F: prototype text; seed] | Nethaji |
| Silence in the target documents reads "Not Evidenced" and adds a question | Fixed [F: prototype; seed] | Nethaji |
| Must-Have is proposed until the client defines it | Fixed [F] | Nethaji |
| Compare one target at a time | Fixed [F: prototype text] | Nethaji |
| Gap types list (add "migration blocker"?) | **Open** | Nethaji |
| Requirements created from rules arrive with disposition "Not recorded" | **Proposed** [P] | Nethaji |

## 3. Requirements

**Choose the target (step 1)**
- **DSV-01** The first screen asks "Which Target Solution?" with "The fit-gap compares today's process with one target at a time." Two choices: "Yes, I Have One" and "No, Suggest Options" [F: prototype].
- **DSV-02** "Yes, I Have One" opens "Describe the Product": Vendor (required), Product (required), Module or Edition, Version or Release, Deployment (Not Decided, Cloud, On-Premises, Hybrid), and Where It Stands (Already in Use, Selected, Shortlisted). The note says many vendors sell several products under one name, and these details tell them apart [F: prototype].
- **DSV-03** "No, Suggest Options" shows the suggestions from Solution Options (spec 05 DIS-36). They are example solution categories and, only where the model is confident they exist, example products, commonly considered for the initiative's capabilities and findings. They are not ranked, they are never described as meeting the target state, and each keeps "Basis: General Knowledge", "Verify Externally" and a line that the model's knowledge may be out of date. The user chooses one to run the fit-gap against; the fit-gap, not the suggestion, tests the fit [F: prototype; chat decision].
- **DSV-04** The chosen target is saved as a Target Solution Profile record with the details entered or chosen [F: prototype deliverable].

**Add target documents (step 2)**
- **DSV-05** The screen is titled "Add Documents for <target>" and says that without target documents every line would read "Not Evidenced". Files are added as in Discover with role Target; they never count as as-is evidence [F: prototype; seed].
- **DSV-06** The screen lists the target sources with ID, file, role and pages, in a real table [F: prototype; spec 01 FND-22].
- **DSV-07** The user can proceed without target documents. Every disposition then reads "Not Evidenced" and the screen says so [F: prototype text; P].

**Fit-Gap and Requirements (step 3)**
- **DSV-08** **Where requirements come from.** Requirements come from the rules register: one rule becomes one requirement, and several rules are combined only when they state the same obligation for different variants or sources. A requirement can also be added by hand, or a step can be promoted to a requirement by the user with one click, with no model involved: its Today text is the step's exact label and its Needed text is written by the user, or "Not recorded". Steps and gaps do not become requirements automatically; descriptive steps stay on the process map [F: chat decision; BASF library P6].
- **DSV-09** Fit-gap runs `p10.classify_fit_gap` (spec 02) against the target documents only. Each requirement gets a disposition, a gap type, and, where the target documents say something, a quote with its source and location [F: prototype; seed].
- **DSV-10** A disposition of Unsupported is accepted only with a quote that verifies against the target documents. Without one the disposition is changed to Not Evidenced and a question is added to the clarification log [F: seed; spec 02 verifier].
- **DSV-11** The Fit-Gap tab shows a table: Requirement, Description, Disposition, Gap Type, Target Source, Edited. Chips above it show the count per disposition. Filters: gap type (All Gap Types, Process, Compliance or Control, Feature, None), Must-Have (All Requirements, Must-Have, Not Must-Have), and Clear Filters [F: prototype].
- **DSV-12** The Requirements tab shows: Requirement, Description, Today (As-Is), Needed (Target), Must-Have, Fit-Gap, Edited [F: prototype]. A short line says "Must-have is proposed until the client defines it." [F: prototype].
- **DSV-13** Selecting a line opens the detail panel: where it sits in the capability map, coverage, steps that support it, what the sources say, evidence from the as-is side and the target quote, and "Question to Ask" [F: prototype].
- **DSV-14** In the panel the user can change Disposition (the five values), Gap Type, and Must-Have (Yes (proposed) or No (proposed)), then Save Changes. An edit needs a reason, keeps the original proposal in history, and marks the line Edited [F: prototype; spec 01 FND-11].
- **DSV-15** Delete is available with a confirm dialog: "Delete <ID>? This removes the requirement and its fit-gap line." It needs confirmation and offers Keep [F: prototype].
- **DSV-16** A requirement created from a rule shows the rule ID as its source reference and disposition "Not recorded" until the fit-gap runs. The count of requirements and the count with a recorded disposition are shown separately [F: chat; P]. The rule's Must-Have flag, criteria and trigger words are carried onto the requirement and remain proposed [F: chat decision].
- **DSV-17** The fit-gap report shows counts by disposition. "Not Evidenced" is reported separately and is never presented as a gap or as a fit [F: seed WS2 rule].
- **DSV-18** Everything shown is illustrative if the target documents are illustrative. The screen says "Illustrative and synthetic" when the target documents are synthetic [F: prototype wording].

**Gate**
- **DSV-19** The Design and validate gate ("requirements and fit confirmed") freezes a version with a version record, as in spec 04 (FRM-18). It is blocked while any Must-Have requirement has no recorded disposition [F: seed gate G3; P: blocking rule].
- **DSV-20** **Search coverage.** Fit-gap classification gives the model every evidence unit from the target documents, in batches when there are many. If the target set is too large to do that, the run is marked "Partial search" and every Not Evidenced line shows it, so silence is never claimed on a partial search [F: chat decision; P: marker].
- **DSV-21** **Today and Needed.** On the Requirements tab, Today (As-Is) is the rule's exact words from the source. Needed (Target) is the same obligation restated in neutral words, with no target or tool wording, written by `p10.draft_requirements` under the rule that it may not add an actor, number, time limit or condition the rule lacks [F: chat decision].
- **DSV-22** **Evidence for each disposition.** Every disposition other than Not Evidenced cites target units and the exact words that show it. Unsupported needs a unit that says in so many words the target cannot or does not do it. Not Evidenced adds a question to the clarification log and is reported separately from gaps and fits. Retain, standardise or retire, origin classes and effect fields from the seed are not in v1 [F: seed, prototype; chat decision].
- **DSV-23** **Sampled review.** The product selects a sample of classified lines for a person to read. A reviewer agreement figure is shown only after a reviewer has actually reviewed a sample, and reads "Not recorded" until then [F: seed; principles].

## 4. Stories (Gherkin)

### V1 Choose a target (DSV-01 to 04)
```
Given findings
When I choose "Yes, I Have One"
Then I see the Describe the Product form
And Vendor and Product are required

Given I choose "No, Suggest Options"
Then I see the shortlist with "Basis: General Knowledge" on every suggestion

When I choose one target
Then a Target Solution Profile is saved
```
**DoR:** Ready.

### V2 Add target documents (DSV-05 to 07)
```
Given a chosen target
When I add a target guide
Then it is listed with role Target and its page count
And it is not counted as as-is evidence

Given I proceed without target documents
Then every disposition reads Not Evidenced
And the screen says why
```
**DoR:** Ready.

### V3 Run the fit-gap (DSV-08 to 10, 17)
```
Given requirements and target documents
When I run the fit-gap
Then each requirement has a disposition and a gap type

Given the model proposes Unsupported without a quote
Then the disposition becomes Not Evidenced
And a question is added to the clarification log

Given the model proposes Unsupported with a quote that does not verify
Then the proposal is rejected with the reason
```
**DoR:** **Not ready.** `p10.classify_fit_gap` is to be specified (spec 02).

### V4 Review lines (DSV-11 to 15)
```
Given the Fit-Gap tab
When I filter to Compliance or Control
Then only those lines show
And Clear Filters restores them

When I open a line and change its disposition with a reason
Then it shows Edited
And the original proposal stays in history

When I choose Delete
Then a dialog says what is removed
And Keep leaves it unchanged
```
**DoR:** Ready for display.

### V5 Requirements from rules (DSV-16)
```
Given a rule sent from Roles and RACI
When I open Requirements
Then the requirement shows the rule ID as source
And disposition "Not recorded"

Given 10 requirements and 4 with a recorded disposition
Then the screen shows "10 requirements" and "4 with a disposition" separately
```
**DoR:** **Not ready.** Depends on DIS-28 and the prototype change [U].

### V6 Confirm (DSV-19)
```
Given a Must-Have requirement without a recorded disposition
When I try to confirm
Then confirm is blocked and names the requirement

Given every Must-Have has a disposition
When I confirm
Then a version is frozen with a version record
```
**DoR:** Ready to specify; Must-Have definition pending [F].

## 5. Design notes

### 5.1 Components used (spec 01, 5.5)
Page, Panel, SegmentedControl (the two choices), Field, TextInput, Select, Chip, Button, FileDrop, DataTable with filters, Tabs, SidePanel (detail), ChatPanel (Refine fit-gap scope), ConfirmDialog, Toast, Banner. No new component is proposed.

### 5.2 Requirement and fit-gap record [P]
```json
{
  "id": "REQ-001",
  "description": "...",
  "sources": [{ "kind": "step", "id": "STEP-0007" }, { "kind": "rule", "id": "SD-01" }],
  "must_have": "proposed_yes",
  "fit_gap": {
    "disposition": "Not Evidenced",
    "gap_type": "Process",
    "target_source": null,
    "quote": null,
    "basis": "Inferred",
    "confidence": "Low",
    "provenance": "Automated",
    "verification": "proposed"
  },
  "edited": false,
  "history": []
}
```
Must-Have values: proposed_yes, proposed_no, defined_yes, defined_no (defined only after the client defines the term). Disposition "Not recorded" is stored as `null`.

### 5.3 Where each AI step stands
| Function | Prompt | Verifier |
|---|---|---|
| Suggest targets | `p09.suggest_targets` | None; badged General Knowledge |
| Classify fit-gap | `p10.classify_fit_gap` | "Unsupported" needs a verified target quote |
| Draft requirement text | `p10.draft_requirements` | IDs resolve; source kept |
| Refine fit-gap | `p12.refine_fitgap` | Proposal verifier |

### 5.4 UX laws applied
| Law | Decision |
|---|---|
| Hick's | A two-way choice at the start; five dispositions; a few filters |
| Recognition over recall | Chips show counts; the panel shows the evidence beside the choice |
| Error prevention | Unsupported without a quote cannot be saved; delete needs confirmation |
| Postel's | Description fields accept free text; the product maps text to fields |
| Von Restorff | The disposition chip is the one coloured element in each row |
| Proximity | The panel groups the as-is evidence and the target quote together |

### 5.5 States
| State | Behaviour |
|---|---|
| Empty | No requirements yet: say what creates them (steps, gaps, rules) |
| Loading | Named stages while fit-gap runs; Cancel |
| Partial | Some lines classified, some failed: failed lines say why |
| Error | Name the failure, what was kept, Retry, "Use Reference run" |
| Rejected | A rejected proposal is listed with its verifier reason |
| Stale | Upstream baseline changes mark requirements and fit-gap stale |
| Approved | A confirmed version is read-only |
| Reference run, Live | Badge per spec 01 |

## 6. Non-goals
- Acceptance criteria, test scripts, negative tests, compliance checklists (WS4 is outside the prototype) [F: prototype].
- Data configuration templates (WS3).
- A harmonisation assessment report.
- Business case and roadmap (spec 07).
- Comparing several targets side by side [F: "one target at a time"].
- Researched, sourced vendor recommendations.

## 7. Traceability

| Requirement | Problem or outcome | Story | Source |
|---|---|---|---|
| DSV-01 to 04 | Name the target | V1 | Prototype [F] |
| DSV-05 to 07 | Compare against documents, not memory | V2 | Prototype, seed [F] |
| DSV-08 to 10, 17 | Evidence-bound disposition | V3 | Prototype, seed [F] |
| DSV-11 to 15 | Review and edit | V4 | Prototype [F] |
| DSV-16 | Rules become requirements | V5 | Chat [F] |
| DSV-19 | Confirm the fit | V6 | Seed gate G3 [F] |

## 8. Assumptions and open items

**Assumptions**
- Target documents are PDFs or similar readable files, handled by spec 02's document processing.

**Open items**
| Item | Owner |
|---|---|
| Add "migration blocker" as a gap type? | Nethaji |
| BASF definition of Must-Have; the Must-Have blocking rule at the gate | Nethaji, BASF |
| BASF fit-gap template headers and order | Nethaji, BASF |
| Fit-gap exists in no reference run; the reference initiative shows requirements from rules only, then fit-gap runs live | Nethaji (spec 10) |
| Prompts p09, p10, p12.refine_fitgap | Spec 02 build |
| Prototype change for "Send to requirements" | Nethaji |

## 9. Decisions for you to approve
1. Requirements from rules arrive with disposition "Not recorded" (DSV-16).
2. The gate is blocked while a Must-Have has no recorded disposition (DSV-19).
3. Whether to add "migration blocker" to the gap types.

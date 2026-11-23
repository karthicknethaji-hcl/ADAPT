# 05 Discover Spec: Blueprint Studio

**Version:** 0.1 draft for review | **Date:** 20 Nov 2026 | **Owner:** Nethaji | **Status:** Not approved

**Labels:** [F] fact from a named source | [P] proposal | [U] unknown

**Numbering:** the file number is an ID, not the build order. The order to read and build in is in `README_Execution_Order.md` (and 09, section 4.1).

**Depends on:** specs 01 v0.2, 02 v0.2, 04. Discover is the as-is assessment [F: chat]: documents in, an evidenced process map, roles and RACI, coverage against the capability map, gaps and questions, and optional solution options out.

## 0. Sources and gaps

**Sources used**
- Prototype `Main.dc.html`: evidence screen, staged analysis, five findings tabs, review actions [F]
- Seed `phase2_discover.yaml`, docs 04 to 07; v0.8 Explorer file (`reg`, `rm`, `cm` blocks) [F]
- Solution document v0.5 (Roles and RACI approved; rules link to requirements; no permit-type switcher) [F]

**Not settled by the sources**
- **Process variants.** The prototype's process map shows "Variants found: standard, hot work, confined space entry" [F]. You decided there is no permit-type switcher on the RACI matrix because it is specific to this customer [F: chat]. Whether the process map keeps its variant view is [U]. 5.3 assumes it stays as shown in the prototype.
- **What the prototype's "Mark This Page as Checked" writes** and how many pages a person must check [U].
- **How the capability coverage status is computed.** The prototype shows Evidenced, Partly Evidenced and Not Evidenced [F]; the thresholds are not visible [U]. 5.2 proposes a rule.
- **The "Review" flag rules** on process steps and RACI rows are only partly visible in the code [U]; 5.2 proposes them.
- The link from a rule to a requirement is not in the prototype yet [U] (solution doc 5).

## 1. Problem, user, outcome

**Problem [P].** Documents describe how work is done today, scattered across slides, forms and procedures. A consultant needs an evidenced picture, where every step, role and control traces to a page, and a plain list of what is missing, unclear or in conflict, before anyone proposes a future state.

**User [F].** The consultant, with reviewer duties, reading findings and deciding what to accept, edit or reject.

**Outcome.** The consultant ends Discover with reviewed findings: each step, role and rule traceable to a source page, each gap listed with a question, and nothing skipped silently.

**Leading indicators the app records:** pages processed, read by vision, unreadable; units proposed, verified, rejected; items accepted, edited, rejected; open items by type. Baselines [U].

## 2. Fixed, open, and who decides

| Item | Status | Decider |
|---|---|---|
| Phase strip: Collect Evidence, Assess, Validate Findings, Approve Baseline | Fixed [F: prototype] | Nethaji |
| Source roles: As-Is, Reference, Target, Brief | Fixed [F: prototype] | Nethaji |
| Findings tabs: Process Map, Roles and RACI, Map vs Evidence, Gaps and Questions, Solution Options | Fixed [F: prototype] | Nethaji |
| Roles and RACI: three views (Matrix, Roles, Rules and Conflicts); no permit-type switcher | Fixed [F: chat; prototype render] | Nethaji |
| Review actions: Accept, Edit (reason required), Reject, Reset, Comment | Fixed [F: prototype] | Nethaji |
| Rules link to requirements | Fixed [F: chat]; mechanics proposed | Nethaji |
| Coverage rule (5.2) | **Proposed** [P] | Nethaji |
| Review-flag rules (5.2) | **Proposed** [P] | Nethaji |
| Roles shown without a permit-type switcher; permit type as a column | **Proposed** [P] | Nethaji |

## 3. Requirements

**Collect evidence**
- **DIS-01** The evidence screen says "Add Your As-Is Evidence", with "Upload the training material, forms and procedures that show how the work is done today." and "Every step, role and control we find is traced back to its source page." [F: prototype].
- **DIS-02** Files are added by Browse Files or drop. Each gets a source ID, SHA-256, a role (As-Is, Reference, Target, Brief) the user can change, and a page count [F: prototype; spec 02 AIS-15].
- **DIS-03** The As-Is Sources list shows Source, File, Role, Pages and Coverage per file. It is a real table (spec 01 FND-22) [F: prototype columns].
- **DIS-04** Reading Coverage shows how many pages were read as text, read from images, and cannot be read, plus total pages, and "Mentioned, Not Supplied" documents [F: prototype].
- **DIS-05** Pages that cannot be read become open items of type Not Read, so nothing is skipped silently. Pages read from images are marked for a spot-check [F: prototype text; spec 02 AIS-16].
- **DIS-06** The user acknowledges unread pages before analysis can start [F: seed R5].
- **DIS-07** Documents referred to but not supplied are listed, each with a disposition of Needed or Decide [F: seed R4].

**Assess (analysis)**
- **DIS-08** Analysis runs in five named stages: "Reading the documents", "Extracting steps and roles", "Building the process map", "Linking steps to the capability map", "Finding gaps and unknowns" [F: prototype stage names]. It uses pipelines P-01 to P-08 and P-11 (spec 02), with Cancel and the failure handling in spec 02.
- **DIS-09** Every evidence unit, step, role, responsibility, RACI cell and rule carries source ID, location, quote, basis, confidence, provenance and verification (spec 01 section 6). A unit that fails a verifier is rejected and listed [spec 01 FND-10].

**Process Map tab**
- **DIS-10** The map is a swimlane: stages left to right, roles as lanes. Steps show an ID, label and flags. Lanes and stages come from the data, not the code [F: prototype; solution doc 5].
- **DIS-11** Three views: swimlane, handovers, and control paths [F: prototype]. A variant filter shows the standard flow and the variants found [F: prototype text; U].
- **DIS-12** Solid arrows follow the order the sources give. A dashed purple arrow is a flow the user added. An amber badge marks an open item on a step. A purple badge marks a handover to another role. "Review" marks a step that needs attention [F: prototype legend].
- **DIS-13** A step the user adds needs a description, a role, a stage, and a reason it is missing from the documents. It is labelled "Not Stated in Source", shows the reason, and carries provenance Manual. Optional "Comes After" and "Flows Into" must respect left-to-right order or an error names the rule [F: prototype].
- **DIS-14** A step can be connected to a next or previous step by its round buttons, and the connection is saved as a user flow [F: prototype legend].
- **DIS-15** The Evidence panel for a step shows source text (or the page image for image-read pages), variant, role, stage, basis, confidence, provenance, the linked capability, flow from and to, and checks. For image-read pages it offers "Mark This Page as Checked" [F: prototype].
- **DIS-16** Review: Accept, Edit, Reject, Restore, Reset Review. Edit needs a reason and keeps the original. A rejected step stays visible and no longer counts toward coverage or handovers [F: prototype].
- **DIS-17** Steps with no home in the capability map are listed under "Steps Outside the Map" with "None. Every step lines up with a capability." when empty [F: prototype].
- **DIS-18** Comments can be added to a step and are saved with the step [F: prototype].
- **DIS-19** "Needs Review (n)" and "Review Next" take the user through steps still needing attention [F: prototype].

**Roles and RACI tab**
- **DIS-20** The tab has three views: Matrix, Roles, and Rules and Conflicts, with a search box beside them. "Rules and Conflicts" holds three sections: Rules, Role Conflicts and Role Questions [F: prototype, confirmed by rendering it].
- **DIS-21** The Matrix has steps as rows and roles as columns. Each cell shows letters R, A, C, I. A solid letter is stated in the source, a dashed letter is inferred, and a ringed letter was added by the user. This is not conveyed by colour alone. The key to the matrix is not text under it: a Key button at the end of the toolbar row opens a popover; letters and flags also show their meaning on hover with the four letters, the three looks, the flags No Role, No A and Joint A, and "Select a step or a cell for its evidence" [F: prototype; spec 01 FND-17; changed 23 Nov 2026, UIR-14].
- **DIS-22** Rows are flagged No A (no Accountable role stated), Joint A (more than one Accountable role), or No Role (no role stated). An "Accountable Role Coverage" bar with a sentence shows counts, not percentages, for example "5 of 17 steps have one Accountable role, 1 has two, 9 have none, and 2 name no role." [F: prototype render].
- **DIS-23** A "Stated Only" toggle hides inferred letters. "Needs Review (n)" and "Review Next" work as in the Process Map [F: prototype].
- **DIS-24** There is no permit-type switcher [F: chat]. When rows come from several permit types, each row shows its permit type in a plain column that search can filter [P: solution doc 5].
- **DIS-25** Selecting a cell shows its evidence: role, tier, step, source, source verb quoted, assignment, basis and confidence. The user can Accept, Edit (choose letters, give a reason), Reject, Reset, and comment. An added assignment shows basis "Added by You" [F: prototype].
- **DIS-26** Roles lists each role with tier (Core or Supporting), RACI letter counts, responsibilities, rules and status. Selecting a role shows its RACI involvement, responsibilities, authority and eligibility, and the rules that name it [F: prototype].
- **DIS-27** Rules lists every business rule the sources state (a wide register, not only rules about roles), each with ID, type, exact statement, applies-to roles and source. Types come from the engagement profile: mandatory field, signature or approval, control or check, segregation of duty, precondition, validity or time limit, qualification or competence, delegation, notification, handover or change of responsibility, closure or completion, record-keeping or audit, legal or regulatory reference, financial control, other. A rule that cites a law, regulation or standard carries "Verify Externally" [F: prototype shows five types; chat decision: wide register].
- **DIS-28** **Rules link to requirements.** Each rule has a "Send to requirements" action that creates a requirement seeded from the rule: the rule ID is kept as the source reference, source and location are kept, Must-Have is "proposed", the rule's Must-Have flag, criteria and trigger words are carried over (still proposed), and fit-gap disposition is "Not recorded" until Design and validate runs [F: chat; P: mechanics]. A rule can be sent once; the action then shows the requirement ID. A bulk action "Send all Must-Have" is proposed because the register is wide [P].
- **DIS-29** Role Conflicts lists each conflict with what the sources say and a proposed interpretation (Inferred). A conflict is never resolved silently [F: prototype; seed rule].
- **DIS-30** Role Questions lists open role questions with an "Open in Gaps and Questions" link. Steps with no Accountable role, and role conflicts, also create open items of type Role Gap and Role Conflict [F: prototype].

**Map vs Evidence tab**
- **DIS-31** The tab lists each capability group and capability with a status chip: Evidenced, Partly Evidenced, or Not Evidenced, with the count of evidence units behind it (and the steps those units support). Selecting a row shows its units and steps [F: prototype; chat decision: units are the evidence base].
- **DIS-32** Status is computed by the system from the linked steps, not typed (5.2) [P].

**Gaps and Questions tab**
- **DIS-33** Open items (left) have a type, a title, a priority chip (High, Medium, Low), the question to ask, and what the sources say. Types: Outside the Map, Not Supplied, Not Evidenced, Role Gap, Role Conflict, Not Read, Difference [F: prototype].
- **DIS-34** The user ticks open items to turn them into workshop questions (right), or uses "Add All High Priority". A question can be edited, reordered, added by hand, and downloaded [F: prototype].
- **DIS-35** One clarification entity with a namespace field holds all questions, so there is one log, not three [F: seed D7; solution doc 5].

**Solution Options tab**
- **DIS-36** The tab lists solution suggestions grouped by category, each tied to the findings that made it relevant. Each category says what kind of solution it is (COTS product, configurable platform, open source, custom build, or not known). Products are named only where the model is confident they exist; otherwise the category stands alone. Each shows vendor, deployment, a fit line, "Watch out for" and what it is commonly considered for. Nothing is ranked, scored or described as meeting the target state, and categories follow the order of the capability map. Every suggestion is badged "Basis: General Knowledge" and "Verify Externally", and the tab says the names are illustrative, from the model's general knowledge which may be out of date, not from the user's documents. The user can shortlist several [F: prototype; chat decision; P: no ranking in v1].

**Approve**
- **DIS-37** "Approve Discover" freezes the findings as a version with a version record, as in spec 04 (FRM-18), and marks dependent artefacts stale on a later change [F: prototype strip; seed gate G2]. It is disabled while image-read steps still need a spot-check, and the footer says how many: "2 image-read steps need a spot-check before approval. Select a step marked “To check”." "Review Next" reaches them, and "Mark This Page as Checked" clears each [F: prototype render].
- **DIS-39** **Evidence units are the base layer.** Analysis first splits the pages into evidence units: one statement, step, obligation, restriction, permission, role statement or form field per unit, with its exact quote, source, location and, where the source's own heading names it, its variant. Steps, roles, rules, RACI cells, open items and questions cite units. Capability coverage counts units. Units are shown in the Details panel as the evidence behind whatever is selected [F: chat decision; seed G1.1].
- **DIS-40** **Stages and lanes come from the documents.** If a source names its stages, they are used exactly and marked Stated. If not, the model proposes short labels, shown as "HCLTech label" and Inferred, each citing the units it rests on. Lanes are the roles as the sources write them. The number of stages and lanes is decided by the material. The user can rename, reorder, add or remove them [F: chat decision].
- **DIS-41** **Exact-word labels.** A step label is the source's own words, cut only with an ellipsis and never so as to drop a negation, condition, role or number. The full quote is in Details. There is no separate shortened label in v1 [F: chat decision].
- **DIS-42** **Open items: code first.** Not Read, Not Evidenced, Role Gap, Role Conflict and Outside the Map are computed by code. The model proposes only Not Supplied and Difference items, each citing units. A difference is never resolved silently; precedence is shown as precedence, not validation [F: chat decision; BASF library].
- **DIS-43** **Must-Have flag on rules.** Each rule carries a proposed Must-Have value (Yes, Unsure or No) with the criteria that fired and the exact words that fired them. Criteria: safety critical; check or approval; legal, regulatory or compliance reference; financial regulation; explicitly mandated (the source marks the item mandatory or states a consequence for not doing it); blocks other work (something must be done before another step may proceed). The flag stays "proposed until the client defines Must-Have" [F: chat decision; BASF library; P: wording of "explicitly mandated"].
- **DIS-44** **A wide Rules view needs more than the prototype shows.** Because the register can be long, the Rules section needs a type filter, a Must-Have filter and search, in the same style as the Fit-Gap filters. These are not in the prototype [P].
- **DIS-38** The Evidence panel is titled "Details" and opens from a tab on the right edge; Refine with AI is a bar docked at the bottom of the findings with a scope chip (for example "All steps" or "All Rows") and "Open chat" [F: prototype render].

## 4. Stories (Gherkin)

### D1 Add and read documents (DIS-01 to 07)
```
Given I add three files
Then each gets a source ID, a hash and a role I can change

Given a page has no text layer
Then it is counted as read from images
And it is marked for a spot-check

Given a page cannot be read
Then it appears as an open item of type Not Read

Given pages cannot be read
When I choose Analyse without acknowledging them
Then analysis does not start
```
**DoR:** Ready for display and counts. Image reading depends on `p02.transcribe_page`.

### D2 Analyse (DIS-08, 09)
```
Given documents and a confirmed baseline
When I start analysis
Then I see the five named stages

Given a model proposes a step whose quote is not on the cited page
Then the step is rejected with the reason

Given analysis fails halfway
Then verified units are kept and labelled partial
And Retry is offered
```
**DoR:** **Not ready.** The prompts `p03.extract_steps`, `p06.map_steps_to_capabilities`, `p07.*` and `p08.*` are to be specified.

### D3 Process map (DIS-10 to 19)
```
Given findings
When I open the Process Map
Then I see stages left to right and roles as lanes

When I add a step with no reason
Then it is refused

When I add a step "Flows Into" an earlier stage
Then I see "Flows run left to right. ..." naming the rule

When I Reject a step
Then it stays visible and no longer counts toward coverage

When I open "Review Next"
Then the next step needing attention is selected
```
**DoR:** Ready for display; data from spec 10 for the reference initiative.

### D4 Roles and RACI (DIS-20 to 27, 29, 30)
```
Given RACI findings
When I open the Matrix
Then I see steps as rows and roles as columns
And stated, inferred and added letters look different without colour

Given a step has no Accountable role
Then its row shows No A
And an open item of type Role Gap exists

When I turn on Stated Only
Then inferred letters are hidden

When I edit a cell and give a reason
Then the cell shows the ringed letter with basis Added by You
And the original stays in history
```
**DoR:** Ready for display. Scale at 111 rows by 24 roles is untested [U].

### D5 Rules to requirements (DIS-28)
```
Given a rule of type Precondition
When I choose Send to requirements
Then a requirement is created with the rule ID as its source reference
And Must-Have shows "proposed"
And disposition shows "Not recorded"

Given the rule was already sent
Then the action shows the requirement ID instead
```
**DoR:** **Not ready.** The prototype has no such action yet [U]; the Design and validate requirements list (spec 06) must accept it.

### D6 Coverage, gaps, questions (DIS-31 to 35)
```
Given linked steps
When I open Map vs Evidence
Then each capability shows Evidenced, Partly Evidenced or Not Evidenced

Given open items
When I tick two and add them
Then they appear as workshop questions I can edit and reorder

Given a question I downloaded
Then it appears in the download with its ID and its source reference
```
**DoR:** Ready for display; download format in spec 07.

### D7 Solution options (DIS-36)
```
Given findings
When I open Solution Options
Then every suggestion shows "Basis: General Knowledge" and "Verify Externally"
And the tab says the names are illustrative
```
**DoR:** Ready.

## 5. Design notes

### 5.1 Components used (spec 01, 5.5)
Page, Panel, FileDrop, DataTable, Chip, Button, Tabs, ProgressStrip, staged progress list, Swimlane and StepBox, RaciMatrix and RaciLetter, CapabilityTree, SidePanel (Evidence, Refine), EvidenceBlock, PageImage, Legend, HistoryList, QuestionCard, Menu, ConfirmDialog, Toast. No new component is proposed.

### 5.2 Rules [P]
**Coverage status.** Computed from evidence-unit placements. A capability is Evidenced if at least one non-rejected As-Is unit is placed on it, or on one of its children, and none of those units awaits a page check; Partly Evidenced if units exist but some await a check, or all are Inferred or Low confidence; Not Evidenced if no unit is placed. Units from non-As-Is sources never count. Recomputed on every change.

**Review flags.** A step is flagged for review if it is image-read and unchecked, inferred with low confidence, or has an open item. A RACI row is flagged if it has no Accountable role, more than one, no role, or an inferred letter with low confidence.

**Provenance wording on the Evidence panel** follows the prototype: "Automated", "Automated, pending a page check", "Automated, pending review", "Automated, accepted by you", "Edited by you", "Rejected by you", "Added by you, not stated in source" [F: prototype].

**Accountable Role Coverage** shows counts such as "N of M rows have no Accountable role", never a percentage that could be read as quality.

### 5.3 Process map variants [P, U]
The prototype's standard flow plus variants stay as shown, with the variant as a filter on the same map. If the BASF data holds three variant row sets, the filter lists them. This is separate from the RACI decision: the RACI matrix has no permit-type switcher.

### 5.4 UX laws applied
| Law | Decision |
|---|---|
| Hick's | Five tabs; filters limited to Stated Only and Needs Review |
| Miller's | Counts chunked: pages, steps, items |
| Proximity and Common Region | Evidence panel groups source, basis, review and comments |
| Von Restorff | Amber and purple badges mark open items and handovers; "Review" marks attention |
| Zeigarnik | "Needs Review (n)" shows unfinished review work |
| Recognition over recall | Key to the matrix in a popover drawn with the real letters and flags; legend beside the map |
| Tesler's | The system computes coverage, flags and counts |
| Error prevention | Flow-order rule, required reasons, acknowledge-before-analyse |

### 5.5 States
| State | Behaviour |
|---|---|
| Empty | Evidence screen with nothing added; analysis disabled |
| Loading | Five named stages with Cancel |
| Partial | Some pages unread or some units rejected: shown with counts |
| Error | Name the failure, what was kept, Retry, or "Use Reference run" |
| Rejected | Visible, not counted |
| Stale | After a baseline change upstream, dependents list as stale |
| Approved | Baseline approved, read-only |
| Reference run, Live | Badge per spec 01 |

**Scale [U].** The BASF data has 90 steps, 24 roles, 111 RACI rows, 336 evidence units. The prototype matrix has a sticky header and scrolls inside its own panel [F: render]; behaviour, filtering and swimlane readability at BASF scale are untested and need a test before the build is called done.

## 6. Non-goals
- Choosing a target or running fit-gap (spec 06).
- A permit-type switcher on the RACI matrix [F: chat].
- External audit loop, review-pack import and export, ledger, and impact-map screens from the seed (not in the prototype) [F: solution doc 2].
- Any maturity score or effort figure.
- Resolving conflicts automatically.

## 7. Traceability

| Requirement | Problem or outcome | Story | Source |
|---|---|---|---|
| DIS-01 to 07 | Nothing skipped silently | D1 | Prototype, seed [F] |
| DIS-08, 09 | Checked extraction | D2 | Spec 02 [F] |
| DIS-10 to 19 | Evidenced process | D3 | Prototype [F] |
| DIS-20 to 30 | Who does and owns each step | D4, D5 | Prototype, chat [F] |
| DIS-31, 32 | Coverage against the map | D6 | Prototype [F] |
| DIS-33 to 35 | Gaps become questions | D6 | Prototype, seed D7 [F] |
| DIS-36 | Options with honest basis | D7 | Prototype [F] |
| DIS-37 | Baseline for findings | D3 | Prototype, seed [F] |

## 8. Assumptions and open items

**Assumptions**
- Reference-initiative data comes from the v0.8 file (spec 10).

**Open items**
| Item | Owner |
|---|---|
| Coverage and review-flag rules (5.2) | Nethaji |
| Process-map variant handling (5.3) | Nethaji |
| Prototype change: "Send to requirements" on Rules | Nethaji |
| What "Mark This Page as Checked" records | Designer, Engineer |
| Prompts p02, p03, p06, p07, p08 | Spec 02 build |
| Scale test of matrix and swimlane | Engineer |
| Sticky headers and keyboard flow in the matrix, to confirm in a browser | Engineer |

## 9. Decisions for you to approve
1. Coverage and review-flag rules in 5.2.
2. Process-map variants stay as in the prototype (5.3).
3. "Send to requirements" once per rule, with disposition "Not recorded".

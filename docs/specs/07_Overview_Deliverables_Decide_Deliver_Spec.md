# 07 Overview, Deliverables, Decide and Deliver Spec: Blueprint Studio

**Version:** 0.1 draft for review | **Date:** 20 Nov 2026 | **Owner:** Nethaji | **Status:** Not approved

**Labels:** [F] fact from a named source | [P] proposal | [U] unknown

**Numbering:** the file number is an ID, not the build order. The order to read and build in is in `README_Execution_Order.md` (and 09, section 4.1).

**Depends on:** specs 01 v0.2, 02 v0.2, 03 to 06. This spec covers four screens: Overview, Deliverables, and the Decide and Deliver pages, which are stubs [F: chat]. Overview is added here because the prototype has it and no other spec owns it.

## 0. Sources and gaps

**Sources used**
- Prototype `Main.dc.html`: Overview, Deliverables list and downloads, Decide and Deliver previews [F]
- Seed docs 04, 05, 06, 07, 09, 11 [F]
- Solution document v0.5 [F]

**Not settled by the sources**
- **Download formats.** The prototype lists, for different deliverables, Excel, CSV, PDF, PowerPoint, Word and PNG, and creates no file ("Prototype: no file is created.") [F]. Spec 02 tested only `openpyxl` and `python-docx` for install [F]. PDF, PowerPoint and PNG export libraries are not tested [U].
- **Decide and Deliver content.** The BASF run did not exercise phases 4 and 5. No effort or cost baseline exists [F: seed doc 04, 10 U12].
- **Overview "Recent Activity"** content rules are only partly visible [U]; 5.2 proposes them.

## 1. Problem, user, outcome

**Problem [P].** The consultant needs one place that shows where an initiative stands and what it has produced, and a way to take outputs out of the product without retyping.

**User [F].** The consultant, and anyone they hand files to.

**Outcome.** From Overview, the consultant sees the next action and what needs a decision; from Deliverables, they can open or download any output with its version and status.

**Leading indicators the app records:** deliverables created per initiative, downloads made, time since last change. Baselines [U].

## 2. Fixed, open, and who decides

| Item | Status | Decider |
|---|---|---|
| Overview with Pipeline, In This Initiative, Needs Your Decision, Recent Activity, and a next-action card | Fixed [F: prototype] | Nethaji |
| Deliverables list across all phases, filter by phase, Open and Download, Download All | Fixed [F: prototype] | Nethaji |
| Decide and Deliver are stubs labelled "Upcoming in a Future Release" | Fixed [F: chat; prototype] | Nethaji |
| Costs, benefits, dates, owners show "Not recorded" | Fixed [F: principles] | Nethaji |
| Roles and RACI Matrix appears in Deliverables | Fixed [F: chat] | Nethaji |
| Which download formats are real in v1 | **Open** (5.3) | Nethaji |
| Download file contents and names (5.4) | **Proposed** [P] | Nethaji |

## 3. Requirements

**Overview**
- **OVW-01** Overview shows the initiative name and "Everything for this discovery initiative lives here." [F: prototype].
- **OVW-02** A next-action card shows a title, a line of body text, and one button. The next action follows the chain: Generate the capability map, Confirm the baseline, Add documents, Analyse the documents, Review the findings, Choose a target solution, Review the fit-gap [F: prototype].
- **OVW-03** The Pipeline panel shows the five phases (Frame, Discover, Design and Validate, Decide, Deliver) with each phase's state, and opens the phase when selected [F: prototype].
- **OVW-04** "In This Initiative" shows counts for the Capability Map, As-Is Sources, Process Steps and Open Items. A count that has not been produced shows "Not recorded" [F: prototype; spec 01 FND-06].
- **OVW-05** "Needs Your Decision" lists decisions waiting on the user, each with a link to where it is made (5.2) [F: prototype].
- **OVW-06** "Recent Activity" lists the latest changes with time and what changed, drawn from the change log [F: prototype; P].

**Deliverables**
- **DLV-01** The screen shows "Deliverables: Everything generated in this initiative, across all phases." [F: prototype].
- **DLV-02** A table lists each deliverable with Name, Kind (Document, Dataset or Record), Status, Contents, Actions (Open, Download). Rows can be filtered by phase (All Phases, Frame, Discover, Design and Validate, Decide, Deliver). A real table (spec 01 FND-22) [F: prototype].
- **DLV-03** The deliverables are the 14 in the prototype [F: prototype]:
  - Frame: Capability Map, Capability Hierarchy.
  - Discover: As-Is Sources, Process Steps and Evidence, As-Is Process Map, Map Against Evidence, Open Items, **Roles and RACI Matrix**, Workshop Questions.
  - Design and validate: Target Solution Profile, Fit-Gap Analysis, Requirements.
  - Decide: Business Case (Upcoming).
  - Deliver: Roadmap and Features (Upcoming).
- **DLV-04** Status shows the real state, from the underlying artefact: Not Created Yet, Draft, Draft, to Confirm, Baseline v0.1, Recorded, Draft v0.1, Approved v0.1, or Upcoming [F: prototype]. The content count shows what exists, for example "5 stages, 5 roles", and "Not recorded" if nothing yet [F: prototype].
- **DLV-05** Download produces a real file. The menu lists only formats that work in this version (5.3). A deliverable that is not yet created, or is Upcoming, has Download disabled with the reason [F: prototype; chat decision on honest UI].
- **DLV-06** Every downloaded file states the initiative, deliverable, version and status, and whether the content is a Reference run or Live. Blank fields are "Not recorded". Counts in the file equal the counts on screen [P: seed doc 07 "counts equal data"].
- **DLV-07** Download All produces one archive of every available deliverable in its default format, listing any skipped with the reason [F: prototype action; P: archive].
- **DLV-08** Open goes to the screen that shows the deliverable, for example the Roles and RACI tab for the roles matrix [F: prototype].
- **DLV-09** Downloads are built by deterministic code from stored data, not by a model. Running the same download twice on unchanged data gives the same content [F: seed principle "builds are deterministic"].

**Decide (stub)**
- **DCD-01** The page shows a banner: "Upcoming in a Future Release. Preview of the business case template. Nothing here is generated or saved in this prototype. Costs and benefits stay blank until real figures are recorded." In the product the second sentence reads "Nothing here is generated or saved in this version." [F: prototype; P: wording].
- **DCD-02** A seven-part template is shown: Problem and Objectives, Options Considered, Costs and Effort, Benefits, Risks and Dependencies, Recommendation, Approvals. Each part has a status chip: From Earlier Phases, Input Needed, Pending Your Decision, or Not Started [F: prototype].
- **DCD-03** "Pulled in from Earlier Phases" shows what exists for the initiative, such as capability map, requirements and open items, with real counts. "Cost and Effort" and "Benefits" show "Not recorded". No figure is created [F: prototype; principles].
- **DCD-04** The page lists what the user will be able to do later: compare options on cost, risk and fit, record assumptions next to every number, export the business case for approval [F: prototype].
- **DCD-05** The page has no input fields that save, and no Generate action [F: prototype; chat].

**Deliver (stub)**
- **RDM-01** The page shows a banner: "Upcoming in a Future Release. Preview of the roadmap and features view." with the chip "Illustrative" [F: prototype].
- **RDM-02** Three columns, "Now" (fits the target as it is), "Next" (needs configuration or a process change), "Later" (waits on answers or a workaround), hold cards. If the initiative has requirements with recorded dispositions, cards come from them (Standard Fit to Now, Configurable and Local Process Change to Next, others to Later) and say so. If it has none, the columns show an empty state [F: prototype; P: mapping].
- **RDM-03** "Release Plan" shows Release Dates and Team and Owners as "Not recorded", and "Features in Scope" shows "N requirements feed the feature list" [F: prototype].
- **RDM-04** The page has no input fields that save [F: chat].

## 4. Stories (Gherkin)

### O1 Overview (OVW-01 to 06)
```
Given an initiative with a generated map
When I open Overview
Then I see the next action "Confirm the baseline"
And Pipeline shows Frame as current

Given no documents have been analysed
Then Process Steps and Open Items show "Not recorded"

Given a decision is waiting
Then it appears under Needs Your Decision with a link
```
**DoR:** Ready.

### L1 List deliverables (DLV-01 to 04, 08)
```
Given an initiative in Discover
When I open Deliverables
Then I see 14 rows across all phases
And Roles and RACI Matrix is listed under Discover

Given I filter to Frame
Then only Capability Map and Capability Hierarchy show

Given a deliverable is not created
Then its status is Not Created Yet
And Download is disabled with the reason
```
**DoR:** Ready.

### L2 Download real files (DLV-05 to 07, 09)
```
Given a created deliverable
When I choose Download and an Excel format
Then a file is produced
And it states the initiative, version, status and Reference run or Live
And its counts equal the counts on screen

Given a field has no recorded value
Then the file shows "Not recorded"

When I choose Download All
Then one archive is produced
And any skipped deliverable is listed with the reason
```
**DoR:** Ready for xlsx, csv, docx. **Not ready** for formats whose library is untested [U].

### L3 Honest stubs (DCD-01 to 05, RDM-01 to 04)
```
Given I open Decide
Then I see "Upcoming in a Future Release"
And Cost and Effort and Benefits show "Not recorded"
And no field saves

Given requirements with recorded dispositions
When I open Deliver
Then cards sit in Now, Next or Later by disposition and the page says they come from requirements

Given no requirements
Then the columns show an empty state

Given the Release Plan
Then dates and owners show "Not recorded"
```
**DoR:** Ready.

## 5. Design notes

### 5.1 Components used (spec 01, 5.5)
Page, Panel, StatTile, ProgressStrip, Chip, Button, Tabs, DataTable (Deliverables), KebabMenu or Menu (download formats), Banner, Toast, EmptyState. The three columns in Deliver reuse the Card base. No new component is proposed.

### 5.2 Rules [P]
**Needs Your Decision.** Lists: Confirm baseline (Frame), Approve baseline (Discover), unacknowledged unread pages, open Role Conflicts awaiting a proposed reading, Must-Have requirements lacking a disposition, and confirm of the fit-gap. Each links to where it is made.

**Recent Activity.** The latest changes from the change log: baseline confirmed, analysis finished, step added, requirement edited. Each line has the time and the item. If none, say "No activity yet".

**Status of a deliverable** comes from its artefact: not created, draft, draft to confirm, baseline or approved with version, recorded (for sources and the target profile), upcoming.

### 5.3 Download formats: options for v1
| Option | What is real in v1 | Gains | Gives up |
|---|---|---|---|
| A. Tested formats only (recommended) | Excel, CSV, Word | Every offered format works; libraries already resolved in the dry run | PDF, PowerPoint and PNG not offered |
| B. Add PDF | A, plus PDF via a library to be tested | Covers Capability Map and Fit-Gap PDFs | Library untested, so effort and risk unknown |
| C. All formats in the prototype | Adds PowerPoint and PNG of the process map | Matches the prototype | Needs diagram rendering; the most uncertain |
Menus list only the formats that work; formats not offered are not shown disabled with an apology, they are simply absent [P]. **Recommendation: A, then add PDF after a library check.** Decision owner: Nethaji.

### 5.4 File contents and names [P]
- Name: `<initiative>_<deliverable>_<version>_<yyyymmdd>.<ext>`.
- Excel: a cover sheet with initiative, deliverable, version, status, mode, date and counts; then one sheet per dataset. Counts on the cover equal the rows.
- CSV: one file per dataset, with a header row.
- Word: the document with the same cover block.
- No effort, hours or baseline figures [F: principles].
- The roles matrix workbook has sheets Roles, RACI (rows with permit type as a column), Responsibilities, Rules, Conflicts, Role Questions [P: from the v0.8 structure].

### 5.5 UX laws applied
| Law | Decision |
|---|---|
| Hick's | One row action per format list; one next action on Overview |
| Von Restorff | The next-action card is the one prominent element |
| Zeigarnik | Overview shows what is unfinished; status shows "Not Created Yet" |
| Jakob's | A file table with Open and Download |
| Honest UI | Stubs say so; blanks say "Not recorded" |

### 5.6 States
| State | Behaviour |
|---|---|
| Empty | Overview of a new initiative shows "Generate the capability map"; Deliverables shows Not Created Yet rows |
| Loading | Download shows progress if it takes longer than 400 ms |
| Partial | Some deliverables created: others show Not Created Yet |
| Error | A download that fails names the reason and what was kept |
| Stale | A deliverable built from a stale source shows Stale |
| Approved | Approved version noted in Status |
| Reference run, Live | Badge, and stated in the file |

## 6. Non-goals
- Generating a business case, roadmap, estimates, costs, benefits, dates or owners.
- Approval workflows, e-signature, or sharing links.
- PDF, PowerPoint and PNG exports until a library is chosen (5.3).
- Hosting, email, or sending files anywhere.

## 7. Traceability

| Requirement | Problem or outcome | Story | Source |
|---|---|---|---|
| OVW-01 to 06 | See where an initiative stands | O1 | Prototype [F] |
| DLV-01 to 04, 08 | See what has been produced | L1 | Prototype [F] |
| DLV-05 to 07, 09 | Take outputs out without retyping | L2 | Prototype, principles [F] |
| DCD-01 to 05, RDM-01 to 04 | Show where it goes, without inventing | L3 | Prototype, chat [F] |

## 8. Assumptions and open items

**Assumptions**
- Excel, CSV and Word builds use `openpyxl` and `python-docx`, which resolved in the dry run [F].

**Open items**
| Item | Owner |
|---|---|
| Download formats for v1 (5.3) | Nethaji |
| Cover-sheet fields and file naming (5.4) | Nethaji |
| "Needs Your Decision" and "Recent Activity" rules (5.2) | Nethaji |
| Rules for the Deliver column mapping | Nethaji |
| Libraries for PDF, PowerPoint and PNG, if wanted | Engineer |

## 9. Decisions for you to approve
1. Option A for download formats, with PDF added after a library check.
2. File contents and names in 5.4.
3. The Needs Your Decision list in 5.2.

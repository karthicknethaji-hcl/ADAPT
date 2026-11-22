# M8 Overview, Deliverables, Decide and Deliver against the prototype: what was compared, what differs, and why

**Status:** built and checked by Claude Code on 22 to 23 Nov 2026 in an autopilot run ("Approved by delegation"). Nothing here is signed off by a human. The Designer and Nethaji review the differences below, already found and explained.
**Rules that force a difference** (the numbering of the M5 to M7 comparisons): RD-1 controls are at least 44 px; RD-2 real labels, not placeholders; RD-3 text at least 12 px; RD-4 an off-scale size goes to the nearest token; RD-5 "Not recorded" for a blank (FND-06); RD-6 the Reference run and Live badges (FND-07); RD-7 tokens only.
**Kept as built by Nethaji's instruction:** the left rail and the shell (not listed as differences).

## How it was checked

The prototype screenshots `07-overview`, `07-deliverables`, `07-deliverables-download`, `07-decide`, `07-deliver` at 1440 x 960, and the prototype's markup and CSS (read for values only). The running product in the built-in browser at 1440 x 960 against a scratch backend (`serve_scratch.py` in the session's scratch folder, not committed): the synthetic reference initiative loaded by the real loader, plus a live initiative with three requirements, a chosen target and a fit-gap made without a model. Sizes were read with `getBoundingClientRect` and computed style, and every screen was also looked at in a screenshot. No real data and no BASF text were used and no model was called.

**Opened in the browser:** Overview (reference), Deliverables (reference and live, with the Download menu of the Fit-Gap row open), Decide (reference), Deliver (live, with cards in Later), the Design fit-gap header with its Download menu open (live), and the Discover Roles and RACI tab opened by the address `?tab=roles` with its header Download menu open (reference: Excel and CSV).
**Not opened in the browser, covered by Vitest only:** the loading line and the page-level error of the four screens; the empty phase filter result; the "Preparing ..." toast of a slow download; the Stale chip; the role-conflicts "not evaluated" line; Overview of a live initiative with several decisions; Decide of a live initiative; Deliver of the reference initiative. Two measured differences are small and not worth a rule of their own: the Overview columns are 757 and 379 wide against 763 and 380 (the page padding), and the Pipeline tiles 138 high against 135 (RD-4).

## Regions

| Screen | Prototype | Product |
| --- | --- | --- |
| Overview | Two columns (2fr, 1fr): title, next-action card, Pipeline; In This Initiative, Needs Your Decision, Recent Activity | `Columns` (wide), `PageHeader`, `NextActionCard` (new), `Pipeline` (new), `Panel` with `DetailList`, `DecisionList` (new), `ActivityList` (new) |
| Deliverables | Title and Download All; search, phase select, count; one list with a band per phase | `PageHeader` (large), `FilterBar`, `GroupedTable` (new, a real table) with `Chip`, `Button`, `DownloadMenu` |
| Decide | Title and chip, purple banner, template and "Pulled in" in two columns, dock | `ScreenFrame` with `Dock`, `FormPage`, `Banner` variant `upcoming` (new), `TemplateList` (new), `DetailList`, `BulletList` (new) |
| Deliver | Title and chip, purple banner, Now, Next and Later, Release Plan, dock | `ScreenFrame` with `Dock`, `Banner` upcoming, `RoadmapColumn` (new), `Panel` with `DetailList` |

## Measured at 1440 x 960

| Thing | Prototype | Product |
| --- | --- | --- |
| Overview title | 22 px, bold, navy | 22 px, 700, rgb(0, 48, 135) |
| Overview left column | x 256 to 1019 (763 wide) | x 260 to 1017 (757 wide) |
| Overview right column | x 1036 to 1416 (380 wide) | x 1033 to 1412 (379 wide) |
| Next-action card | 131 to 210 (79 high) | 196 to 274 (78 high; the handling note sits above it on the reference) |
| Pipeline tiles, first row | four, about 182 x 135 | four, 180 x 138 |
| Pipeline fifth tile | full width of the column | full width (757 x 120) |
| Deliverables title | 26 px | 26 px |
| Deliverables table | x 256 to 1416 | x 256 to 1401 (1145 wide) |
| Deliverables search and select | 260 x 40 and about 172 x 40 | 260 x 44 and 174 x 44 (RD-1) |
| Deliverables Open and Download | 40 high | 44 high (RD-1) |
| Decide columns | x 296 to 1005 and 1021 to 1376 | x 296 to 1005 (709) and 1021 to 1376 (355): the same |
| Decide dock button | at the bottom right | 166 x 44 at x 1250, y 904 |

## Differences, each with its reason

| # | Difference | Reason |
| --- | --- | --- |
| 1 | The Overview title is the initiative's name, as the prototype's is; the rail item and the tab title say "Overview" | The prototype draws the name as the title; tab title per FND-17 |
| 2 | A Reference run badge beside every title, and the handling note as a banner on the reference initiative | RD-6 (FND-07); REF-10 |
| 3 | Pipeline names 14 px and lines 12 px (prototype 15 and 13) | RD-4 nearest token |
| 4 | Pipeline status words come from the backend ("Supplied, not confirmed", "Findings to Review", "Waits for Frame") and Decide and Deliver read "Upcoming" in a neutral chip | OVW-03; the prototype's words for states the product does not have are replaced by what is recorded |
| 5 | In This Initiative reads "Not recorded" for a count not produced, never "None yet"; Open Items shows "3 recorded, computed: Not recorded" as Home words it; the map line lists the four level counts | OVW-04, FND-06, M5 R12; decision D-16 of the M5 record |
| 6 | Needs Your Decision lists the decisions of spec 07 5.2 and not only the next action; with none it reads "Nothing needs you right now" in the same box, which is not a button; a check that did not run is said in words | OVW-05, M8-V2 |
| 7 | Recent Activity shows the latest five with a time under each line, and says "No activity yet" instead of hiding the panel | OVW-06, spec 07 5.2, M8-V6 |
| 8 | A new column "Output type" (Deterministic, Gen AI, Augmented LLM workflow, or Not recorded) | Autopilot brief section 2; spec 00 section 3 output labels; decision D-04 |
| 9 | Contents read "Not recorded" for a blank, and a second line gives the reason a Download is off ("Needs: a chosen target", "No download format in this version"); the button points at it | DLV-04, DLV-05, M8-V1 |
| 10 | A phase-less staleness line "Staleness not evaluated" under the status of a row that has no stale rule; an amber Stale chip where Discover or Design says so | Spec 07 5.6; autopilot brief section 3 |
| 11 | Status words come from stored records: "Draft", "Approved v0.1", "Confirmed v0.1", "Recorded", "Supplied, not confirmed", "Not recorded" for Workshop Questions | DLV-04; decision D-07 |
| 12 | The CSV format is labelled "CSV (.zip of .csv files)" | Decision D-14 |
| 13 | The table is 1145 wide and not 1160; a minimum width makes it scroll in its box on a narrow screen | RD-4 (`--size-content-max`); the table never squeezes its words into letter-wide columns |
| 14 | Row heights are larger (about 101 px against 61) because Contents holds two lines and the buttons are 44 px | Differences 9 and RD-1 |
| 15 | No sticky header on the table | A real table (FND-22); the prototype's header is positioned static in its markup |
| 16 | Download All toast says what was included instead of "Prototype: no file is created", and a real zip with a MANIFEST.csv is made | DLV-07 |
| 17 | Decide's banner says "in this version" | DCD-01 |
| 18 | Decide's status chips follow the DCD-02 words; a row reads "From Earlier Phases" only where the artefact exists | DCD-02, DCD-03 |
| 19 | Deliver cards carry only the recorded disposition and, where recorded, the question; the prototype's invented sentences are dropped; a fourth column "No disposition recorded" appears only when it holds a card; the banner says the cards come from the requirements; a line says the mapping is proposed | RDM-02 is [P]; decision D-17; autopilot brief section 2 |
| 20 | The Deliver cards keep the "Illustrative" chip although they come from requirements | RDM-01 labels the page Illustrative; the roadmap holds no date or owner |
| 21 | The Deliver columns are a grid of at least 300 px each, so a fourth column wraps to a second row | Library `Grid`; the three-column case is the same as the prototype's |
| 22 | The header Download of Discover and Design is offered per tab and only when the deliverable can be downloaded | DLV-05 (formats that work only) |
| 24 | The map's Contents read "Level 1: n, Level 2: n, Level 3: n, Level 4: n" (prototype: "5 groups, 15 capabilities"); the roles row reads "N rows, M roles" (prototype: "17 steps, 7 roles"); Decide's Capability Map line uses the level wording | The product's map has four levels and the RACI rows are permit-type rows, not steps; counts come from the stored data (FND-06, DLV-06) |
| 25 | Workshop Questions has the status "Not recorded" (prototype: "Draft"); fit-gap and requirements read "Confirmed v0.1" (prototype: "Approved v0.1") | DLV-04 (status from the real state); decisions D-07 and D-25 |
| 26 | The Capability Map and Hierarchy have Download off until the baseline is confirmed | The prototype's `ready` is the baseline; Frame's own Download (M4) appears only when confirmed; decision D-20 |
| 27 | A download slower than 400 ms shows a "Preparing ..." toast | Spec 07 5.6, Loading |
| 23 | The layer line "Internal working draft, not a client deliverable" under the list | Decision D-05 |

## Nielsen critique (read from the screens)

- Visibility of status: every row names its state in words and says why a download is off. Recognition: the Output type chip repeats the pipeline names the specs use.
- Error prevention: Download All is off, with a visible line, until something can be downloaded.
- Known weakness: on a 1280 px screen the Deliverables table shows its Actions column only after a sideways scroll below about 900 px of content; a Designer ruling on the column set is open.

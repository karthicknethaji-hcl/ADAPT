# M6 Discover II against the prototype: what was compared, what differs, and why

**Status:** M6a only (the three tabs after the Process Map, on reference data, no AI). M6b and M6c add their sections. Nothing here is signed off by a human.
**Scope change (Nethaji, M6 approval):** Solution Options is not part of Discover. There is no Solution Options tab, button, note or pointer anywhere in Discover, and the version record no longer lists it. It belongs to Design (M7).
**Rules that force a difference:** the recurring ones are RD-1 (36 or 40 px controls become 44 px), RD-3 (11 px text becomes 12 px), RD-4 (off-scale sizes go to the nearest token step, spec 01 5.7), RD-5 (the Reference run badge follows the status chip; no Live chip), RD-6 (a blank reads "Not recorded"). Amber is for borders only, never text.
**Kept as built by Nethaji's instruction:** the left rail and the shell (not listed as differences).
**Numbering:** V1 to V8, Q1 and the gap numbers in the reasons are those of the M6 plan Nethaji approved in chat on 22 Nov 2026 (the build record lists each decision). They are not the V numbers of the M5 plan. Where a spec line exists the spec ID is given as well.

## How it was checked

The prototype's screenshots at 1440 x 960 (`05-roles-*.png`, `05-map-vs-evidence.png`, `05-gaps-questions*.png`) and its CSS and markup (read for values only). The running product in the built-in browser with the viewport emulated at 1440 x 960 (and 1280 x 720 for the matrix), against a scratch copy of the loaded reference initiative (the real v0.8 data, in a scratch folder, so nothing in `data/` was written). Sizes were read with `getBoundingClientRect` and computed style. Only counts and ids appear here; no BASF text.

**Opened in the browser:** the Matrix (panel closed and open, a cell selected, the cell Edit form saved end to end, Stated Only not toggled by hand), Roles, Rules and Conflicts (Rules, Role Conflicts, Role Questions), Map vs Evidence, Gaps and Questions (a tick, un-tick), the frozen state (Version 0.2 approved) and the draft state (Version 0.3 opened in the scratch copy), and the loading line of each tab.
**Not opened in the browser, checked by test only:** the one empty state of Roles and RACI (a live initiative with a built map was not available); the error state with Retry; Map vs Evidence for a live initiative (units, steps and Steps Outside the Map with real step counts); the question composer; the Role Questions section against a live initiative. The prototype has no screenshot of any of these.

## Regions

| Screen | Prototype | Product |
| --- | --- | --- |
| Roles and RACI, Matrix | one card: a header row (joined Matrix, Roles, Rules and Conflicts, a search box, then Stated Only, Needs Review (n) and Review Next at the right); the Accountable Role Coverage row (label, 220 x 14 bar, sentence); the grid with the Step column and the header fixed; the legend under the card | the same, in `SegmentedControl`, `AccountableBar` (new) and `RaciMatrix` (new, a real table), with `RaciLetter` (new) in the cells and `StepBadge` for the flags |
| Roles view | a table: Role (name and id), Tier, RACI Letters, Responsibilities, Rules, Status chip | `DataTable` with selectable rows, the same six columns, narrow columns fitted to their content |
| Rules and Conflicts | "Rules" table (Rule, Type chip, Statement, Applies To, Source); "Role Conflicts" rows (id, Conflict chip, topic, roles); "Role Questions" rows (tick, id, type chip, priority chip, title, link) | the same: `DataTable`, `RowButton` with a lead, `OpenItemRow` |
| Map vs Evidence | a white panel: group bars ("2 of 3 evidenced"), capability rows indented, a status chip each; "Steps Outside the Map" under it | `CoverageList` (new) in a card; the same headings; the status note under the card |
| Gaps and Questions | two cards side by side: Open Items (heading, "Add All High Priority", type pills, the list) and Workshop Questions (heading, "Add a Question", the cards) | the same, two cards in a 1 to 1.3 grid, each scrolling inside itself; `OpenItemRow` and `QuestionCard` (new) |
| Details panel | opens on selection; Source Text, a detail list, the assignment, Review, Comments | the same sections in the shell's panel, for a cell, a step row, a role, a rule, a conflict, a capability and an open item |

## Measured at 1440 x 960

| Thing | Prototype | Product |
| --- | --- | --- |
| Roles card | x 257, width about 1158 | x 260, width 1152 (the content column is at most 1200 px wide, as M4 and M5) |
| Step column | 280 px | 280 px |
| Role column | 96 px | 96 px |
| Permit Type column | not drawn | 72 px (DIS-24) |
| Header row | 52 px minimum | 149 px for the tallest header cell with this data: some role names are long and wrap to many lines in 96 px (the prototype's names are two words). Not a chosen size: it is the data. See question 1 |
| Row | 60 px minimum | 79 px for a two-line step (a 60 px minimum is kept) |
| Letter circle | 22 px | 22 px, 12 px bold |
| Accountable Role Coverage bar | 220 x 14 | 220 x 14, 9999 px radius |
| Toolbar controls | 36 px | 44 px (RD-1) |
| Card edge | 1 px panel border, 8 px corners | the same |
| Roles table header, row | padding 8 px 12 px, header text 13 px bold (heights not measured) | 45 px, 46 px (RD-4: text is 14 px) |
| Roles table columns (Role, Tier, RACI Letters, Responsibilities, Rules, Status) | 1.5fr, 100, 170, 110, 70, 210 px | 551, 96, 136, 132, 61, 159 px (the narrow ones take the room their content needs) |
| Map vs Evidence group bar | padding 4 px 10 px, 8 px corners | 31 px high; capability rows 44 px (prototype 44 px minimum); rows indented 24 px (prototype 24 px); status chip 20 px high |
| Map vs Evidence card | fills the area | x 260, y 178, 1152 x 651 (the note under it takes the rest) |
| Gaps, Open Items card, panel closed | 1 part of the width (basis 380 px) | x 260, 528 wide, 681 high |
| Gaps, Workshop Questions card, panel closed | 1.3 parts (basis 420 px) | x 800, 612 wide, 681 high |
| Gaps, both cards, Details panel open | the cards wrap and stack; the first spans the content width (x 257 to 1035 in the screenshots) | stacked, each x 256, 765 wide, 681 high; the area scrolls |
| Search box | 200 px wide, 36 px high | 200 px wide, 44 px high (RD-1) |
| Matrix row pitch, a one-line step | about 67 px | 79 px for a two-line step, 60 px minimum |
| Open item row | 56 px minimum, tick 20 px in a 32 px column | 63 px (two lines of title), tick 20 px in a 44 px target (RD-1) |
| Question card | padding 10 px 12 px; select and icon buttons 36 px (height not measured) | 138 px; textarea 60 px; priority select 44 x 93; the three icon buttons 44 x 44 |
| Page scroll | none on any of the three tabs | none; each card scrolls inside itself |
| At 1280 x 720, matrix with the panel open | not drawn | the matrix window is 152 px high (the toolbar wraps to three lines); it scrolls inside itself and the page does not scroll |

## Differences, each with its reason

| # | Difference | Reason |
| --- | --- | --- |
| 1 | No Download button on any tab | Downloads are M8 (spec 07), as M5's R7. |
| 2 | No Refine with AI dock on Roles and RACI or on Gaps and Questions. Nothing is drawn in its place | Refine for roles and questions is M6c, by Nethaji's slice order. The prototype draws it; it is built then. |
| 3 | The panel is titled "Details" on all three tabs (the prototype says "Evidence" on Map vs Evidence and Gaps and Questions); no vertical edge tab, it opens on selection | V8 (accepted by Nethaji, a departure from the approved prototype); FND-04 and DIS-38 wording, as M5. |
| 4 | Selects, pills, the search box, the three icon buttons of a question and the tick boxes are 44 px targets | RD-1. |
| 5 | The step badges (No A, Joint A, No Role, Review) are 12 px; the prototype's are 11 px. Chips are 12 px in both | RD-3. |
| 6 | The "Review" badge is an amber tint with an amber edge, not solid amber. ("Joint A" is solid purple and "No Role" solid red, white text, as the prototype draws them) | Amber is for borders only (design system), as the M5 step badges. |
| 7 | Chip text is the text colour, not black | A token, as M1. |
| 8 | A Permit Type column in the matrix when the rows have more than one permit type; none otherwise | DIS-24 and V1 (accepted). |
| 9 | A rejected letter stays in its cell, struck through, and its name says "rejected" | FND-11 (a rejected unit stays visible and stops counting). |
| 10 | An empty cell shows its "+" on keyboard focus as well as on hover | FND-17. |
| 11 | The coverage bar is a new component, `AccountableBar`, not a fourth part of `CoverageBar` | The plan said a fourth part; `CoverageBar` is typed for pages and a fourth part would have changed that contract. Same look (teal, amber, grey hatched, red hatched). |
| 12 | The Rules table shows "Must-Have: Yes" (or "Not recorded") as a chip beside the type, and a filter row (type, Must-Have, Clear Filters, "n of N rules") above it | V2 and V3 (accepted); DIS-43 and DIS-44. The search box in the header row filters the rules too. |
| 13 | "Send to Requirements" is a button in a rule's Details; a rule already sent shows its requirement id instead | V4 (accepted); DIS-28; the known prototype difference 2 (spec 09 3.2). |
| 14 | The status of a role reads "Named in Frame, Confirmed", "Named in Frame, Not Found in Documents" or "Found in Documents", computed | V6 (accepted); DIS-26. The wording is a proposal. |
| 15 | A live initiative's Role Conflicts section reads "Not evaluated in live runs. Joint accountability is flagged in the matrix." | Nethaji's Q1; a departure from DIS-29 and DIS-42, recorded in the change list. |
| 16 | A computed open item (Not Evidenced, Outside the Map, Not Read, Role Gap) shows "Not recorded" for its priority | DIS-42 and RD-6: nothing records a priority for a computed item. |
| 17 | Map vs Evidence rows say "19 units, steps Not recorded" where the prototype says "2 steps" | DIS-31 and DIS-39 (units are the evidence base); the reference steps cite no units, so their count is Not recorded (FND-06). |
| 18 | Group and capability numbers are the map's own ids ("C1.1.1"), not "1.1" | Gap 5 (accepted): a node's number is its id. |
| 19 | Steps Outside the Map reads "Not recorded. Which steps lie outside the map is worked out once the steps are linked to the capability map." for the reference initiative | FND-06: nothing was computed, so it is not "None". |
| 20 | The Workshop Questions list starts with the 55 recorded questions of the reference initiative (Q 24, OQ 21, RQ 10) with their own ids, and a recorded question cannot be removed (it can be edited and moved) | DIS-35 and spec 10 (one clarification entity with a namespace); REF-09 (the loaded data is kept). The prototype's list starts empty. |
| 21 | "Add a Question" opens a small form; the question is stored when it has words | A stored question may not be empty; the prototype's blank card cannot be saved honestly. |
| 22 | A question's priority select offers High, Medium and Low, and shows "Blocking" or "Not recorded" as it is until a person picks one | FND-06 and the recorded Blocking word (M2 change request, gap 25). |
| 23 | A question's words are saved when the box is left, not on every key | One history entry per edit, not one per letter (FND-11). |
| 24 | "Add All High Priority" is off, with its reason, when no item is recorded as High | DIS-34; nothing is guessed to be High. |
| 25 | Role Questions rows wrap their link under the title on a narrow column | The prototype's row wraps the same way. |
| 26 | The table header and body text is 14 px (the prototype's header is 13) | RD-4: 13 px is not on the type scale. |
| 27 | Every change is refused while the baseline is frozen, each control off with the one sentence "Process Map baseline approved. Version 0.2 is frozen. Open version 0.3 to change it." | R6; FND-11. |
| 28 | The matrix header is as tall as its longest role name needs | Data, not a design choice. A Designer question. |
| 30 | The accountable bar's hatch is 8 px per period (prototype 7) and its edge is the control-border colour | RD-4 (space scale); the edge colour is the token for that grey. |
| 31 | Card header paddings are 12 px (prototype 10 and 14) | RD-4. |
| 32 | The Roles table's narrow columns take the room their content needs; the Role column takes the rest (prototype: fixed 100, 170, 110, 70, 210 px) | The tokens have no 170 or 210 px size; `DataTable` fits a column to its content, which keeps a long role name on fewer lines (RD-4, nearest token). Measured widths are in the table above. |
| 33 | A Role Questions row is a bordered card with a 44 px tick column; the prototype draws a ruled row with an inline tick | RD-1 (the tick's 44 px target) and the one `OpenItemRow` the Gaps list also uses. The id, chips, title and link are in one row that wraps, as the prototype. |
| 34 | Map vs Evidence has a note under the card saying how the status is worked out | DIS-32: the status is computed, so the screen says what it was computed from, and "Not recorded" when nothing is placed yet (FND-06). |
| 36 | The Workshop Questions empty sentence is "Tick open items on the left. Each one becomes a question here that you can edit and reorder." | The prototype's "and download" is left out because there is no download in this milestone (row 1). |
| 37 | A question shows an "Edited" chip after a change; a Gaps note appears when roles were not extracted | FND-11 (an edited unit says so); DIS-42 (a kind of item that cannot be listed says why). |
| 38 | Leaving a tab and coming back reads it again and starts from its first view (the prototype keeps the choice) | A change made on another tab (a role question ticked on Roles) must show on this one; only the Process Map stays mounted. A Designer question if the choice should be kept as well. |
| 39 | The panel opens on selection; no vertical Details tab on the right edge | FND-04 (one panel for Help, Refine and Details). DIS-38's "from a tab" is a spec correction already recorded for M5 (M5 build record, section 6, item 4). |
| 40 | "Needs Review (n)" is the backend's count of rows; the prototype's count is of steps | DIS-21 and spec 10: the rows are RACI rows, not steps. |

## Questions for the Designer

1. The matrix header is 149 px tall with the real role names, and at 1280 x 720 with the Details panel open the matrix window is 152 px, so almost no row is visible beside a 149 px header. Keep the prototype's 96 px role column, or let the role columns be wider when a name is long, or both?
2. A step under Steps Outside the Map sends the person to the Process Map tab, where its Details are. The prototype opens the step's evidence in the panel without leaving the tab. No rule forces the difference, so it is a question: build the step Details into this tab too?


## Components added with catalogue entries

`RaciLetter`, `RaciMatrix`, `AccountableBar`, `OpenItemRow`, `QuestionCard`, `CoverageList`, `FilterBar`; `StepBadge` gains the kinds No A, Joint A and No Role; `RowButton` gains a lead and a chosen look; `Icon` gains arrow-up and arrow-down. New size tokens (all proposed, for the Designer): `matrix-step`, `matrix-role`, `matrix-permit`, `matrix-row`, `matrix-head`, `letter`, `accountable-bar`, `item-min`, `pane-a`.

## M6b and M6c: the extraction panel and the Refine docks (not measured in the browser)

**Not done: the screens below were not opened in the built-in browser at 1440 x 960, and no value was measured from the page.** A backend that started before M6b was already serving port 8000 and was not stopped, so the new routes were not there (see the M6b and M6c build record, section 4). Under the definition of done this part of the milestone is **not complete**. What was done instead: the states are drawn by Vitest and read by role, name and text (`FindingsTabs.test.tsx`, `FindingsRefine.test.tsx`), with an axe check on the Roles tab with the dock open.

What is drawn, and from which library parts (nothing here is a new component, so there is no new catalogue entry):

| Region | Built from | Reason it looks as it does |
| --- | --- | --- |
| The Roles tab before roles exist | `EmptyState` with one `Button`, "Extract Roles, Rules and RACI", off with the backend's reason when it cannot run | The one empty state of M6a (decision 15); the prototype has no empty state for this tab. |
| The extraction running, failed or stopped | `RunCard` (the card the analysis uses), three stages named by the backend, the counts the verifiers made, Cancel, and Retry | DIS-08's card, AIS-11 to AIS-13. The title and one line are new words: "Extracting Roles, Rules and RACI", "Each role, rule and letter is checked against its source unit." |
| The Refine bar on Roles and on Gaps and Questions | `RefineDock`, the dock the Process Map and the capability map use | FND-04 and DIS-45: one Refine pattern. The hint and the scope chip are worded for the tab. The prototype draws no dock on these tabs (its screenshots show the capability map's and the Process Map's). |

Differences from the prototype, each with its reason:

| # | Difference | Reason |
| --- | --- | --- |
| 41 | The Roles tab and Gaps and Questions have a Refine bar under the card; the prototype draws it only on the Process Map | DIS-45, approved in the M6 amendments (Refine for roles and questions). The look is the Process Map's dock, not a new one. |
| 42 | The Roles dock's scope follows a selected row, role or rule ("Scope: RC-ST-01") and widens to "All rows, roles and rules"; the Gaps dock's scope is always "All questions" | The Process Map's dock narrows to the selected step the same way. Gaps has no selected question to follow in this version [P]. |
| 43 | Nothing about Refine is drawn for the reference initiative differently, and a request on it is only possible while live AI is enabled | `LIVE_AI_ENABLED`; the run service refuses otherwise and the dock shows the backend's words. |

## Questions for the Designer (M6b and M6c)

3. Measure and approve the extraction panel and both docks in the browser (they could not be opened here). Should the Gaps dock narrow to a selected question as the Roles dock does?

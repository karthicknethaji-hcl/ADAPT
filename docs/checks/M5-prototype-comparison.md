# M5 Discover against the prototype: what was compared, what differs, and why

**Status:** Sections are added slice by slice. Each section says how it was checked. Nothing here is signed off by a human.
**Rules that force a difference:** the recurring ones are RD-1 (36 or 40 px controls become 44 px), RD-2 (24 px ports and the red x get a 44 px hit area), RD-3 (11 px text becomes 12 px), RD-4 (off-scale sizes go to the nearest step, spec 01 5.7), RD-5 (the Reference run badge follows the status chip and there is no Live chip anywhere, M4 decision 49), RD-6 (a blank reads "Not recorded"). Others are named where used: R1, R6, R7, R9, R12 and the visual contract in `docs/change-requests/2026-11-21-m5-build-plan-and-visual-contract.md`, and spec IDs.

## Collect Evidence, Assess and Running (M5a)

**What it covers.** The Discover page shell (phase header, tab strip of the findings screen), Collect Evidence, Assess (sources and reading coverage) and the analysis Running screen with its failed, partial and stopped states. Screens: `05-evidence-empty.png`, `05-evidence-sources.png`, `05-analysis-stages.png`, and the header and tab strip of `05-ready-to-approve.png`. The Process Map itself, Details, Refine, Approve and the footer of the findings screen are other slices and are not in this section.

**How it was checked.** The prototype's CSS and markup (read for values only) and its screenshots at 1440 x 960. The running product in the built-in browser with the viewport emulated at 1440 x 960; element sizes read with `getBoundingClientRect` and computed style. **The backend that was running did not have the Discover routes yet** (`GET .../discover` answered 404 from an older process), so the screens were opened with the page's `fetch` replaced in the browser by synthetic states in the backend's shape (no BASF data): Collect Evidence, Assess with four sources and one unreadable page, Running, and the reference initiative's findings and its read-only sources. **Not opened against the real backend; the lead must open each screen once the routes are served.** Not opened in the browser: the failed, partial and stopped cards, the Stale chip and banner, the no-baseline banner and the Live AI texts. They are covered by tests that render the real routes (`DiscoverPage.test.tsx`), and their sizes are those of the library parts measured in M3 and M4. The browser pane here is 1024 px wide, so screenshots crop the 1440 px page; every figure below is a measurement, not a reading of a screenshot.

### Regions

| Screen             | Prototype                                                                                                                                                                      | Product                                                                                                                                                                                                                                           |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Header             | "Discover", chip "In Progress", four steps, Download at the right on the findings screen                                                                                       | "Discover" as the page's level-one title, the same chip and four steps on `PhaseBar` and `StepNav`; the Reference run badge after the chip on the reference initiative only; an amber "Stale" chip at the right when links are stale; no Download |
| Collect Evidence   | roomy dashed zone in the middle, heading, two sentences, Browse Files and "or drop files here", one small line; foot with the hint and a disabled Start                        | the same, in `FileDrop` (new roomy size, several paragraphs); foot "Add your as-is evidence to start the assessment." and a disabled "Start As-Is Assessment"                                                                                     |
| Assess             | two panels about 2:1, top-aligned: As-Is Sources (header row, rows with a select and a bar) and Reading Coverage (bar, legend, two rows, note); foot with the counts and Start | the same: `Columns` in a new "wide" proportion, a real `DataTable`, the new `CoverageBar`, `DetailList`, the note, the foot in `Dock`                                                                                                             |
| Running            | 720 px card in the middle: title, one sentence, five stages, Cancel                                                                                                            | the same in `RunCard` with the five stages named by the backend                                                                                                                                                                                   |
| Findings tab strip | white band under the header, five text tabs with a 3 px purple bar under the chosen one                                                                                        | the same in `TabList` (underline look); fixed under the header while the panel scrolls                                                                                                                                                            |

### Measured at 1440 x 960

| Thing                         | Prototype                                                                     | Product                                                                  |
| ----------------------------- | ----------------------------------------------------------------------------- | ------------------------------------------------------------------------ |
| Phase header height           | 52 px                                                                         | 53 px (hairline under it; as in M4)                                      |
| Collect zone, width           | 700 px (x 486 to 1186)                                                        | 720 px (x 476 to 1196)                                                   |
| Collect zone, height          | about 261 px                                                                  | 248 px                                                                   |
| Zone title, description       | 16 px bold; description 52 characters wide, first sentence wraps to two lines | 16 px bold; description 498 px (52ch), first sentence wraps to two lines |
| Browse Files                  | 44 px high                                                                    | 44 x 118                                                                 |
| Foot (dock)                   | 65 px high, hint 12 px, Start 44 px                                           | 69 px high with one line of hint, hint 12 px, Start 44 px                |
| Assess, left panel            | x 257, 761 wide                                                               | x 260, 757 wide                                                          |
| Assess, right panel           | x 1036, about 380 wide                                                        | x 1033, 379 wide                                                         |
| Both panels start             | y 118                                                                         | y 117                                                                    |
| Table header row              | 36 px                                                                         | 37 px                                                                    |
| Table row                     | 57 px (a 40 px select and 8 px above and below)                               | 61 px (a 44 px select and 8 px above and below)                          |
| Role select                   | 130 px wide, 40 high                                                          | 130 px wide, 44 high                                                     |
| Row coverage bar              | 130 x 10                                                                      | 130 x 10                                                                 |
| Total coverage bar            | 18 px high                                                                    | 18 px high, 345 wide                                                     |
| Reading Coverage label column | 150 px                                                                        | 150 px                                                                   |
| Running card                  | 720 x about 390, x 476                                                        | 720 x 445, x 476; five stages 49 px each (prototype 45)                  |
| Findings tab strip            | y 101 to 146 (45 px)                                                          | y 101 to 146 (45 px); tabs 44 px high                                    |

### Differences, each with its reason

| #   | Difference                                                                                                                                                                   | Reason                                                                                                                                                                      |
| --- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Collect zone 720 px wide, not 700                                                                                                                                            | RD-4: the nearest size token (`--size-empty-max`).                                                                                                                          |
| 2   | Collect zone padding 24 px and gap 16 px (prototype 28 and 14), so the zone is 248 px high, not 261                                                                          | RD-4: nearest steps of the space scale (spec 01 5.7).                                                                                                                       |
| 3   | The zone's title is a bold 16 px line inside a labelled group, not a heading element                                                                                         | `FileDrop` as M4 built it, named for a screen reader by its title. Spec 01 FND-17: the group is named, the page has one level-one heading.                                  |
| 4   | Controls have 8 px corners, not 6                                                                                                                                            | RD-4: nearest radius step.                                                                                                                                                  |
| 5   | Foot 12 px above and below (prototype 10), so 69 px, not 65                                                                                                                  | RD-4, as the M4 dock.                                                                                                                                                       |
| 6   | The Reference run badge follows the status chip; no Live chip on any screen; nothing at the right edge ("Help", "Sample Data")                                               | RD-5 and FND-04: Help is the top-bar button.                                                                                                                                |
| 7   | No Download on the findings screen                                                                                                                                           | R7: downloads are M8 (spec 07).                                                                                                                                             |
| 8   | Panels 4 px narrower on each side at 1440                                                                                                                                    | The content column is at most 1200 px wide (`--size-content-max`), as M4.                                                                                                   |
| 9   | Select 44 px high, rows 61 px (prototype 57)                                                                                                                                 | RD-1.                                                                                                                                                                       |
| 10  | Table header and body text 14 px (prototype 13 for the header); the legend 14 px (prototype 13)                                                                              | RD-4: 13 px is not on the type scale (12, 14, 16, 18, 22, 26).                                                                                                              |
| 11  | The hatch of the part that cannot be read is 4 px red, 4 px white (prototype 3 and 2 in the row bar, 4 and 3 in the total bar)                                               | RD-4: nearest step of the space scale.                                                                                                                                      |
| 12  | The bar's edge is the control border colour, 1 px, the track is white                                                                                                        | Prototype value kept (`#6b6b68`) as the `control-border` token.                                                                                                             |
| 13  | A file with no recorded coverage shows the words "Not recorded", not a bar; a source with no pages shows "No pages"                                                          | RD-6 and FND-06: an empty bar would read as 0.                                                                                                                              |
| 14  | "Mentioned, Not Supplied" reads "Not recorded" before the analysis has run and "N documents" (or "None") after it                                                            | RD-6, R12 and DIS-07. The prototype's "3 documents" is sample data.                                                                                                         |
| 15  | A list of the documents under that row, each with a Needed or Decide chip and its provenance wording, drawn after the analysis only                                          | DIS-07, M5 plan section 4 (not drawn by the prototype). A model proposal says so; Needed or Decide is not editable yet (see open items in the report).                      |
| 16  | An acknowledgement tick box in Reading Coverage when pages cannot be read; Start stays disabled until it is ticked and the foot says why                                     | DIS-06 (not drawn). The tick box is a new library part, `Checkbox`, built from the prototype's `ck` row.                                                                    |
| 17  | The foot adds a second sentence when Start is disabled (no As-Is source, Live AI off, no baseline, pages not acknowledged) and the Live AI notice when the backend sends one | R1, R9, DIS-06. The Live AI texts are the backend's own, unchanged.                                                                                                         |
| 18  | A banner with a link to Frame when no baseline is confirmed; an amber banner and chip "Stale" when Frame moved on after the links were made                                  | R9 (not drawn).                                                                                                                                                             |
| 19  | The reference initiative's sources are read-only, with no Start, no upload and "Back to the Findings" in the foot                                                            | M5 plan section 4 and REF-09. The button is needed because the current step of the header is not a button.                                                                  |
| 20  | "Back to the Findings" in the foot of Assess and Collect Evidence once the analysis has run, in place of Start                                                               | Same: the screens stay reachable and the way back is one button.                                                                                                            |
| 21  | Running: the sentence is "Each step is checked against its source page." with no "Replaying a recorded run"                                                                  | Contract row for Assess running; non-negotiable 4 (a live run is not a replay).                                                                                             |
| 22  | Running: the counts of proposed, verified and rejected under the stages                                                                                                      | AIS-11.                                                                                                                                                                     |
| 23  | Running: stage rows 49 px (prototype 45)                                                                                                                                     | `StageList` as M3 built it (the M3 comparison).                                                                                                                             |
| 24  | Running: failed, partial and stopped states, with Retry, what was kept, and "Back to the Sources"                                                                            | AIS-12, AIS-13 (not drawn).                                                                                                                                                 |
| 25  | Running: the card has the Cancel button only while it runs; the finished steps of the header are disabled                                                                    | A cancel is for a run in progress; a finished step is a button back (M5 plan section 4) but not while the run is going, so the person cannot leave a run they are watching. |
| 26  | The findings tab strip has 12 px of padding at the sides of each tab, not 14                                                                                                 | RD-4.                                                                                                                                                                       |
| 27  | The tabs after Process Map open the existing pending notice "Built in milestone M6"; the Process Map tab says "Built in the next slice"                                      | M5 plan section 4 (shell row) and section 1: the Process Map is the next slice; no stand-in is drawn in its place.                                                          |
| 28  | The Refine bar and the footer of the findings screen are not drawn yet                                                                                                       | They belong to the Process Map slices (M5 plan section 1); not part of this section.                                                                                        |
| 29  | The two sentences of the zone are separate paragraphs, as the prototype has them                                                                                             | `FileDrop` takes several paragraphs; nothing differs.                                                                                                                       |

### New or changed library parts for this section

`CoverageBar` (new), `Checkbox` (new), `TabList` and `TabPanel` (split out of `Tabs`, which gains the underline look), `FileDrop` (roomy size, several paragraphs), `DataTable` (compact rows, fitted columns, 8 px corners when compact), `DetailList` (wide label column), `Columns` (wide proportion, top-aligned). Each has a catalogue entry in every state. New tokens: `size-coverage-bar` (10 px), `size-coverage-bar-lg` (18 px), `size-coverage-bar-min` (130 px), `size-select-min` (130 px), `size-detail-label-wide` (150 px), `size-measure` (52ch), each the prototype's own value. The three colours of the bar are listed as fill-only for its stylesheet.

## Process Map (M5b)

**What it covers.** The Process Map tab of the findings screen: the swimlane, Control Points and Handovers; the Variant select; Needs Review and Review Next; the step Details panel for a text step, an image-read step, an inferred step, a step a person added and the Edit form; Add Step; connect mode; the foot with the approval of the baseline; the approved state; the Home count (R12). Prototype screens: `05-process-map-swimlane.png`, `-control-points.png`, `-handovers.png`, `05-process-step-evidence.png`, `-image-read.png`, `-inferred.png`, `05-add-step-form.png`, `05-review-next-step.png`, `05-ready-to-approve.png`, `05-discover-approved.png`. The Refine bar of the prototype is another slice and is not drawn here. Rows 27 and 28 of the M5a section (the Process Map tab and the foot as not yet built) are replaced by this section.

**How it was checked.** The prototype's CSS (read for values only) and screenshots; the running product in the built-in browser with the viewport emulated at 1440 x 960 (and at 1525 x 792 and 1280 x 720 for the card's height only); sizes read with `getBoundingClientRect` and computed styles. The page ran against the real backend routes, on a scratch copy of the reference initiative (its own data folder and port, local only; the working data folder and the running app were not touched). Every interaction below was done in that page: open the three views, the variant select, a step's Details, Accept, Edit with a reason, Add Step (a refusal and a success), connect mode (start, Escape, complete from the first target and by click), Approve, the approved state, Open Version 0.2 and the draft that follows. Behaviour is also covered by tests (jsdom, with axe on each state).

**What could not be opened, said plainly.**

- A live (analysed) initiative: it needs live AI, which is off for any non-synthetic source (R1), so only the reference initiative was opened. Its steps are all text steps, none is image-read, and none needs review.
- The Needs Review, Review Next and image-read states were opened on the reference with a local development middleware that marks three steps as needing review and one as image-read in the response only (nothing is stored; the middleware is not in the repository). The image shown in that Details is the reference's own page image from the page route. The "Mark This Page as Checked" button called the real count route, which answered 0 units for that page (the reference has no image-read unit); the dialog for 4 units with one that stays rejected is covered by tests only and was not opened in the browser. (Before the zero case was handled the page showed a dialog that said "Mark 0 units"; it now says in words that no unit is waiting and opens no dialog.)
- The built-in pane scales a 1440 x 960 page to about 55 % in its screenshots. Sizes are measured from the page, not judged by eye; focus rings and the dashed amber target edge were not judged at a true 100 % zoom. Contrast is proven from the token values (the style check), not by axe, which cannot compute colour in jsdom.
- The "Role not stated" lane and "Stage not stated" column of a band, the "Not named in source" band, and the stale and no-baseline notes were not opened on real data; they are covered by tests and by the catalogue entries of the Swimlane.

### Regions

| Screen | Prototype | Product |
| --- | --- | --- |
| Card | white card, 1 px panel border, 8 px corners; header row with the joined three-way switch at the left and Needs Review (n), Review Next and Add Step at the right; the map below, scrolling inside the card; the legend under the card | the same, in a card that fills the height of the area (new `ScreenFrame` fill) with the map scrolling inside it and the legend under it; the Variant select sits after the switch |
| Swimlane | sticky stage header with a Role cell and a navy cell per stage; lanes striped white and surface tint; step cards 178 x 104; arrows solid blue and dashed purple; ports on hover and focus; red x on the selected step's arrows | the same, from `layoutSwimlane` (M5a); under All variants one band per variant with a repeated header |
| Control Points | table: Step, Control, Role, Stage, Source; a row selects the step | `DataTable` with a choosable row (the first cell is a button stretched over the row) |
| Handovers | table: purple H badge, From Role, To Role, Steps, Source | the same, plus a Variant column under All variants |
| Details, text step | Source Text with the passage marked; the fields; Flow; Roles; Evidence with Show Page; Checks; Review; Comments; closing note | the same order; `QuoteBox`, `DetailList`, `LinkButton`, `CheckList`, `ReviewActions` |
| Details, image-read step | dashed placeholder and "The model read: ..." | the real page image (`PageImage`) and "The model read: ..." |
| Details, added step | "Not Stated in Source. Added by you." and the reason | the same, in a `QuoteBox` |
| Add Step | panel form: intro, description, role, stage, comes after, flows into, error, reason, Add Step and Cancel | the same order, in the same panel |
| Connect mode | amber bar under the header: text, rule, Cancel; valid steps outlined | the same (`ConnectBar`, `StepCard` target state) |
| Foot | one line of hint at the left, the primary at the right | the same (`Dock`); wording and button per R6 |

### Measured at 1440 x 960

The product figures are with the panel closed unless said, on the reference initiative (three variants, so the first band has its variant line).

| Thing | Prototype | Product |
| --- | --- | --- |
| Card | x 256, 1160 wide, about 613 high (y 162 to 775) | x 260, 1152 wide, 556 high from y 237 (the reference's handling note and a 12 px gap sit above it); border 1 px #D0D5E8, radius 8 |
| Header row | 57 px (36 px controls, 10 px above and below) | 69 px (44 px controls, 12 px above and below, hairline under) |
| Switch buttons | 36 px high; 14 px bold | 44 px high: Swimlane 100, Control Points 132, Handovers 107 wide; 14 px bold |
| Variant select | not drawn | 130 x 44, 14 px |
| Needs Review (n), Review Next, Add Step | 40 and 36 px high | 152 x 44, 117 x 44, 97 x 44 |
| Role cell, stage cells | 120 and 210 wide, about 36 high, 13 px bold | 120 x 36 and 210 x 36, 14 px bold |
| Variant line of a band | not drawn | 36 px high, sticky with the header |
| Step card | 178 x 104: strip 20, box 62, source line 20 | 178 x 104: strip 20, box 62, source line 20 |
| Card text sizes | id 12, badge 11, label 13, source line 11 | id 12, badge 12, label 14, source line 12 |
| Legend | 12 px, three lines at 1440 | 12 px, #3d3d3a, 54 px high (three lines) |
| Foot | 65 px high, hint 12 px, button 44 px | 69 px high, hint 12 px, Approve Process Map Baseline 244 x 44 |
| Control Points table | header 36, rows 35 | header 45, a row 45 (one line) or 67 (two lines); columns Step 73, Control 414, Role 214, Stage 317, Source 133 |
| Handovers table | header 36, rows 35 | header 45, rows 45 to 67; columns Handover 90, Variant 74, From 238, To 233, Steps 418, Source 82 |
| Details panel | 380 wide, header 56 | 380 wide, header 56, title 16 px, close 44 x 44 |
| Details section labels | 12 px bold navy under a rule | 12 px bold navy under a rule |
| Details fields | label column 100, 14 px | label column 100, 14 px |
| Page image frame | placeholder 110 high | 332 wide, 195 high around a 314 x 177 image (the page scaled to the panel) |
| Flow link, remove button | link 36, remove 32 x 32 | link 44 high, remove 44 x 44 around the same drawn square |
| Evidence box | 6 px corners | 8 px corners, 14 px text |
| Buttons in the panel | 40 px high | 44 px high |
| Add Step form fields | textarea rows 2, inputs 44 | textareas 60, selects and inputs 44, all 347 wide |
| Connect bar | about 53 high, Cancel 36 | 778 x 61, amber #FAEEDA, 1 px amber under it; Cancel 82 x 44; text 14 bold, rule sentence 12 |
| Connect target | dashed amber 2 px on the amber tint | dashed 2 px #C8870A on #FAEEDA |
| Home tile | figure large, label under | 225 x 99; figure 26 px; the computed line 12 px beneath it |
| Home card count | not drawn | 18 px figure, "recorded, computed: ..." 12 px beside it |
| Card height at 1525 x 792 | not measured | card 388, map window 317; the page body does not scroll |
| Card height at 1280 x 720 | not measured | card 371, map window 300; the body scrolls (the content is never less than 520 px high (it was 560 px until the end-to-end check of 22 Nov, see docs/checks/M5-e2e-check.md finding 7)) |

### Differences, each with its reason

| # | Difference | Reason |
| --- | --- | --- |
| 1 | Controls 44 px high (switch, Needs Review, Review Next, Add Step, buttons in the panel, form fields), so the header row is 69 px, not 57 | RD-1 |
| 2 | The remove and connect buttons are 44 px targets around the same 24 px drawn circle; the Details remove button is 44 x 44, not 32 | RD-2, RD-1 |
| 3 | Text of 11 px (badges, source line) is 12 px; 13 px (labels, stage header, table header, form text) is 14 px | RD-3, RD-4 |
| 4 | A Variant select after the switch; "Showing all variants" in the legend in place of "Showing the standard flow"; the variants named from the data, or "No variant is named in the sources" | DIS-11, R10 (not drawn) |
| 5 | Under All variants, one band per variant with its own lanes and a repeated stage header, and a variant line above each (none when there is one band) | R10, V12 option B |
| 6 | A trailing lane "Role not stated" and trailing column "Stage not stated" for steps whose source names none | R10; the layout engine (M5a) |
| 7 | Flows that go back to an earlier stage are not drawn: the legend counts them and the step's Details lists them | R13 and the M5a checkpoint |
| 8 | Dimming is the muted text, surface fill and neutral border of the tokens, not opacity .55 | R13 |
| 9 | No sample "UK-n" cards | R13: they are the prototype's sample data |
| 10 | The step's variant reads "Not named in source" where the prototype always reads "Standard flow" | V12 |
| 11 | Control Points and Handovers are real tables; a row is chosen by the button in its first cell, which covers the row; rows are at least 45 px high | RD-1 (the target is the whole row); FND-22 |
| 12 | Handovers has a Variant column under All variants and the numbers restart for each variant | R10, R3 |
| 13 | The Control column adds "(control path: ...)" for a step in a recorded control path | R11 |
| 14 | The Source column does not wrap | the prototype's single line |
| 15 | Provenance reads the seven wordings of spec 05 5.2 (for example "Automated, pending a page check") and confidence reads "(set by a rule)" when a rule derived it | spec 05 5.2, R8 |
| 16 | Capability lists every path of the step, or "Outside the Map", or "Not recorded" | plan section 6 (p06 rows), RD-6 |
| 17 | A "Control point" row in the fields: "Yes (set by you; reason: ...)", "Yes (recorded control path: ...)" or "Not recorded" | R11, V10 |
| 18 | Roles reads "Not recorded" with no link and no letters | Roles and RACI are built in M6 (plan section 4) |
| 19 | The Evidence quote shows "Line n of the page text" and, on a drawn arrow, "relation read from a drawn arrow"; a vision page says the quote check proves only that the words are in the reading | A1, A2, V1 (a) |
| 20 | Image-read: the real page image in place of the dashed placeholder, with a "could not be shown" state | AIS-17, plan section 4 |
| 21 | "Added by You" chip and basis word "Added by You" on a person's step and flows | A7 |
| 22 | Removing a flow the sources state asks for a reason in a form under the row; one a person added goes at once | R8 |
| 23 | A flow that goes back is listed with "This flow goes back to an earlier stage. The map does not draw it." | R13 |
| 24 | Review uses `ReviewActions` as M1 built it: icons on the buttons and Restore in place of Reject for a rejected step; the state chip and the reasons are in one row | FND-11 (the M1 library entry, approved with M1). The icons are a Designer question, listed in the report |
| 25 | The Edit form adds a Control Point select (Yes or No) and keeps the reason required; Role and Stage list the data's own and "Not stated in source" | R11, V10, DIS-16 |
| 26 | Comments show the one local person as "You" | spec 01 (actor `local`), FND-12 |
| 27 | Add Step: Role and Stage list the data's lanes and stages (a lane carries its variant when there are several); a Variant select appears only when a shared lane is chosen on a map that names variants | DIS-13, DIS-11, plan section 4 |
| 28 | Add Step: "(optional)" is on the label and "A step ID. Pick from the list or type it." is a hint under the box, not "(optional, a step ID)" in the label | `Field` and `PickOrType` (M4), FND-17 |
| 29 | Add Step: the refusal is a red error banner with its title, not the amber box | Banner error is announced at once (FND-17); the text is the backend's |
| 30 | The foot reads "N image-read steps need a spot-check before approval. Select a step marked "Review"." and the button reads "Approve Process Map Baseline", off while any is unchecked | R6, DIS-37 |
| 31 | After approval: chip "Process Map approved, Version 0.1", all four steps done, foot "Process Map baseline approved. Version 0.1 is frozen.", no "Continue to Design and Validate", and nowhere "Discover is approved" | R6 |
| 32 | A note at the top of the tab lists what the version freezes and what is "not built in this version", with "Open Version 0.2" and its dialog; edits are off with the reason | R6 (not drawn) |
| 33 | A draft after "Open Version 0.2": chip "Version 0.2, Draft", foot "Version 0.2 is a draft. Version 0.1 stays as it was approved.", edits on, Approve offered again | R6 (the backend's wording) |
| 34 | No Download; no vertical Evidence tab; no Refine bar yet | R7; FND-04; Refine is another slice (plan section 1) |
| 35 | Needs Review and Review Next only in the swimlane view, as drawn; Review Next runs over all bands and switches the variant to All variants when the next step is in another | DIS-19, R10 |
| 36 | A page that is checked says so in words and its button goes | R2 (not drawn) |
| 37 | The card fills the height of the area but the content is never less than 520 px high (it was 560 px until the end-to-end check of 22 Nov, see docs/checks/M5-e2e-check.md finding 7); below that the body scrolls | the prototype's card fills the area; a floor keeps the map usable at 1280 x 720 (new token `size-fill-min`) |
| 38 | Home: the card and the tile show the recorded count labelled as recorded, with the computed count beside it ("49 recorded, 3 computed"; "computed: None"; "computed: Not recorded"); the tile adds a line "plus N computed" | R12, FND-06; a listed difference from the approved M2 card |
| 39 | Stage names are shown as the data gives them; the prototype's "Stage 1: " prefix is part of its sample data | RD-6 (no invented text) |

### New or changed library parts for this section

`QuoteBox`, `PageImage`, `CheckList`, `LinkButton` (new); `DataTable` (choosable rows, bare); `ReviewActions` (Restore, lock, flags, no label); `PickOrType` (labelled options); `SwimlaneLegend` (lead sentence); `Swimlane` (fill, read-only); `ScreenFrame` and `TabPanel` (fill); `InitiativeCard` and `StatTile` (the computed line). Each has a catalogue entry in every state. New tokens: `size-fill-min` (520 px, was 560), `size-flow-label` (44 px), `size-flow-step` (140 px).

## Refine, Not Supplied editing, Home list (M5b part 2)

**What it covers.** Refine with AI docked under the Process Map (DIS-38, A5, V2; prototype `05-refine-process-panel.png`); the Needed or Decide edit of a Not Supplied item on the Assess screen (DIS-07; `05-evidence-sources.png` draws the row, not the edit); the Process Map keeping its view and selection when the tab is left; the List view's open-items cell on Home (R12). The dock is the M4 `RefineDock`; its own sizes were measured and listed in the M4 comparison, and only what is new is measured here.

**How it was checked.** The running product in the built-in browser at 1440 x 960, on a scratch copy of the reference initiative with its own data folder and ports (backend 8010, Vite 5180, local only, Live AI switched off). The user's data folder, ports 8000 and 5173 and `.env` were not changed. The scratch backend was started from a three-line Python entry that reads the process environment only: the launcher also reads the real `.env`, whose values win over the shell, so it would have used the real data folder and port. One earlier start through the launcher did not take the scratch folder, failed to bind the busy port 8000 and shut down at once; it ran against the real `.env` settings, and nothing it wrote was looked for. The servers, the scratch folder and the scratch Vite config were removed afterwards. Sizes are from `getBoundingClientRect` and computed style; the pane scales its screenshots to about 55 %, so no figure is read by eye. Behaviour is also covered by Vitest with axe (`ProcessRefine.test.tsx`, `NotSuppliedEdit.test.tsx`, `HomeScreen.test.tsx`, `RefineDock.test.tsx`, `Tabs.test.tsx`).

**What was opened, and what was not.**

- Opened against the real backend: the closed bar and the open dock with the backend's own pills and an empty conversation; a step chosen on the map (the scope chip and "Use All Steps"); Send on the reference initiative, answered with the backend's refusal, shown exactly in the dock; the Assess screen with the 22 recorded Not Supplied items, the Edit form and a real Save (the item then showed "Edited by you", "As recorded: Needed." and the reason line, and focus returned to Edit); the Approve call and, after it, a real refused edit (409, the backend's frozen sentence); Home in the List view; leaving the Process Map for Roles and RACI and coming back (the Control Points view and the chosen step kept, the Details panel closed).
- Opened with a stubbed answer for the Refine conversation only (the page's `fetch` replaced in the browser for `GET .../refine`, in the backend's shape, with synthetic text; nothing stored; the stub is not in the repository): a conversation with a pending, an applied, a discarded and an undone proposal; the thinking bubble with a stage and Cancel; a failed answer with Retry; Apply and Undo switched off with the reason while a request is being answered; the same with the real frozen sentence after Approve. **A model answer was never produced.** Refine needs live AI, which is off for this data (R1), so no real proposal, no real Apply, Discard or Undo and no real run were seen. The exact R1 text ("Live AI is off: data-handling clearance not recorded") was not seen in the browser, because the scratch backend's switch was off and it answered with its own earlier refusal ("Live AI is switched off. Set LIVE_AI_ENABLED=true in the environment file to allow model calls. No run was started."). The R1 text, Apply, Discard and Undo acting once, Cancel and Retry are covered by tests with the API stubbed.
- Not opened: a live (analysed) initiative; a Not Supplied item whose recorded value is neither Needed nor Decide (the reference holds only Needed); a clarifying question; the "I could not offer that change" line (both are covered by tests); an edit refused for "already that value" (tests only); the dock at 1525 x 792 and 1280 x 720; focus rings at a true 100 % zoom.

### Measured at 1440 x 960

| Thing | Prototype | Product |
| --- | --- | --- |
| Closed bar | not drawn (the prototype shows the panel open) | 1208 x 52 at x 232, y 840, white; sparkle 20; "Refine with AI" bold; hint 12 px; chips "Scope: All steps" 107 x 20 and "Open chat" 77 x 20, 12 px |
| Process Map card with the closed bar | about 473 high (y 162 to 635, panel open) | 1152 x 505 (556 before the bar was there) |
| Open panel, empty, two pills | about 198 high (y 697 to 895, from the screenshot) | 1208 x 246 at y 646; Minimize chat 44 x 44; pills 187 x 44 and 142 x 44; box 1090 x 45; Send 44 x 44; note 12 px |
| Scope chip, a step chosen | "Scope: ST-05" | "Scope: CW-02" (the step's id), 108 x 20 |
| Use All Steps | not drawn | link button 94 x 44 beside the chip |
| Conversation log | not drawn | 210 high, scrolls, newest at the bottom |
| Proposal card | not drawn | 628 wide; pending 121 high with Apply 74 x 44 and Discard 87 x 44; applied 121 with the green chip and Undo 43 x 44; discarded and undone 98 with a neutral chip |
| Thinking bubble | not drawn | "Thinking…" and the stage name, 12 px; Cancel 54 x 44 |
| Failed answer | not drawn | the sentence and Retry 99 x 44 |
| Reason Apply and Undo are off | not drawn | one line, 12 px, 18 high, under the log; the buttons are disabled and described by it |
| Dock open, the map card | not measured | the content is never less than 520 px high (it was 560 px until the end-to-end check of 22 Nov, see docs/checks/M5-e2e-check.md finding 7), so at 1440 x 960 the body scrolls (499 px visible); the map card is 371 high, and with the approved note above it very little of the map shows until the panel is minimised |
| Not Supplied row | not drawn | the name wraps in its own column; chip, then Edit 61 x 44; a row 66 high with a one-line name |
| Not Supplied form | not drawn | select 342 x 44, reason box 342 x 60, Save 66 x 44, Cancel 82 x 44 |
| Home List, Open Items cell | not drawn | one line of 12 px text, column 280 wide, row 69 high ("49 recorded, computed: Not recorded") |

### Differences, each with its reason

| # | Difference | Reason |
| --- | --- | --- |
| 1 | The panel starts closed as a bar and opens on a press; the prototype draws it open | The `RefineDock` as M4 built it and the lead's instruction for M5b; the bar is the prototype's own collapsed look. **[P] for Nethaji to confirm.** |
| 2 | Pills are only those the backend returns. Under the v1 prompt the backend returned "Merge duplicate steps" and "Check the roles"; "Suggest missing handovers" is hidden | V2 and A5 (an operation that cannot pass is not offered) |
| 3 | The note reads "Nothing changes until you apply a proposal." and the prototype's "Prototype: replies are recorded examples." is gone | Plan section 4 (Refine row); the product's replies are not recorded examples |
| 4 | The scope chip names the step id and a "Use All Steps" link widens it; the prototype draws "Scope: All steps" and one example "Scope: ST-05" with no way to widen | AIS-19 and FND-17 (a scope that follows the selection must be possible to widen; the M4 pattern) |
| 5 | Minimize, pills and Send are 44 px, so the panel is about 48 px taller than drawn | RD-1 |
| 6 | The messages, the proposal states (Pending, Applied with Undo, Discarded, Undone), the thinking bubble with a stage and Cancel, the failed answer with Retry | AIS-11, AIS-13, AIS-18 (not drawn; M4 library entries) |
| 7 | Apply and Undo are disabled with the backend's reason, said once; Discard stays on | DIS-38, R6 (a frozen baseline) and the backend's rule that Apply is refused while a request is being answered (not drawn) |
| 8 | A refused request shows the backend's words in the dock, exactly | AIS-13, R1 (not drawn) |
| 9 | The dock is shown on the Process Map tab under all three views and is absent on the other tabs | DIS-38 (Refine of the Process Map); the hint names steps, roles and order |
| 10 | No Live chip on the dock | M4 decision 49 (RD-5) |
| 11 | A Refine panel that cannot be read is said in a banner at the top and the dock is not drawn | FND-17 (no silent failure); a panel with no state has nothing to draw |
| 12 | Not Supplied: an Edit button on each item, an inline form (Needed or Decide, a required reason, Save and Cancel), the model's original proposal and the history line, the wording `provenance_text`; the reference's items can be edited too | DIS-07 (not drawn), FND-11 (reason and history), REF-09 (the reference is changed only by a copy-on-write edit) |
| 13 | After approval Edit is disabled and the backend's frozen sentence is said once above the list | R6, FND-11; the same words the backend answers a refused edit with (seen with a real refused call) |
| 14 | A recorded value that is neither Needed nor Decide is shown as recorded and the form starts with nothing chosen | DIS-07, non-negotiable 1 |
| 15 | The row's chip and Edit button sit in their own columns and a long name wraps in its own | the narrow panel (about 342 px of content): a flowing row pushed them onto unequal lines |
| 16 | Leaving the Process Map tab keeps its view, variant, Needs Review filter and chosen step; the Details panel, the Add Step form and a connect in progress are closed while it is away, and the Details panel does not reopen by itself on return (choosing the step again opens it) | DIS-10 and the lead's instruction. **[P]**: a panel that opens by itself on return would take focus from the tab list the person is using (FND-17) |
| 17 | Home List: the Open Items cell reads "49 recorded, 3 computed", "49 recorded, computed: None", "49 recorded, computed: Not recorded", "Not recorded, 4 computed" and, with nothing of either, "Not recorded"; it read "49 open items" | R12 and FND-06; the same words as the card. A listed difference from the approved M2 list row |

### New or changed library parts for this section

`RefineDock` gains `clearScopeLabel` and `blockedReason` (Apply and Undo off with one reason, Discard on; `LinkButton` gets a disabled look) and `TabPanel` gains `keepMounted`. Each has a catalogue state and tests. No new tokens.

## Added after the conformance check (22 Nov)

### Differences the check found unlisted, each with its reason

| # | Difference | Reason |
| --- | --- | --- |
| 1 | Details has an "Open Items" section (the open items that touch the step: Outside the Map and the Not Supplied or Difference items that cite its units); the prototype's step panel draws no such section | DIS-12 (an amber badge marks an open item on a step) needs the reader to be able to see which item it is; DIS-42 (the items are computed). Shown only when the step has one. |
| 2 | A step with no incoming flow and at least one outgoing flow is drawn as the start pill | The prototype draws the start step as a pill and the state does not say which step starts a flow; the product derives it from the flows (a [P] decision of the Process Map slice) |
| 3 | The card's source line for a step a person added reads "Added by you, not in source"; DIS-13 says the card is labelled "Not Stated in Source" | FND-12 and spec 05 5.2 give the wording "Added by you, not stated in source" for provenance; the card keeps the shorter form so it fits the 178 px card and Details says "Not Stated in Source" in full |
| 4 | The frozen note beside a disabled edit names the next version from the current one ("version 0.2", later "0.3") | R6, FRM-19 |

### Milestone seams recorded by the check (not built in M5, and not stand-ins)

- **DIS-17, "Steps Outside the Map"** (the list and the sentence "None. Every step lines up with a capability."): the prototype draws it on the Map vs Evidence tab, which is M6. M5 shows "Outside the Map" per step in Details and counts it in the computed open items. The list is built with Map vs Evidence.
- **DIS-05 and story D1 scenario 3, the Not Read open items**: they are computed and counted (Home's computed count) and the pages are counted on the Assess screen. The list of open items is the Gaps and Questions tab, which is M6.

## Added after the end-to-end check, user-facing fixes (22 Nov)

Findings O1 to O13 of `docs/checks/M5-e2e-check.md`. Each row is a visible difference from the prototype, with its reason. Measured values for these parts are not yet taken in the browser: the fidelity pass for them is open (below).

| # | Difference | Reason |
| --- | --- | --- |
| 1 | Details ends with a **History** section after Comments: every stored entry, oldest first, as "Edited by You, 22 Nov 2026, 14:05 UTC", the reason or note, and for an edit each changed field as "Role: was Clerk, now Manager". The prototype's step panel draws no History list. Notes an applied Refine proposal leaves ("Lane changed by an applied proposal", "Proposed in Refine, applied by you") show here. A step with no entry says "Nothing has been done to this step yet." | FND-11 ("the original stays in history"), DIS-16, plan section 2 (V2: "Details shows ..."). New library part `HistoryList` with catalogue entry and tests. **[P]** The time is written in UTC as "22 Nov 2026, 14:05 UTC": the app shows no other time, so there was no format to follow. |
| 2 | Approve Process Map Baseline opens a confirmation dialog first: it names what the version freezes and what is not built in this version (from the backend's own lists), says a later change opens the next version, and ends "This cannot be undone." The confirm button reads "Approve Process Map Baseline". The prototype draws no dialog. | FND-05 (an action that freezes a version states its effect and whether it can be undone), R6 (the words), non-negotiable 1 (nothing is invented: a list the backend did not send is left out). It never says Discover is approved. **[P]** Frame's Confirm as Baseline has no dialog; this one is for Nethaji to confirm. |
| 3 | One frozen sentence everywhere a control is off or a change is refused: "Process Map baseline approved. Version 0.1 is frozen. Open version 0.2 to change it." (the backend's own). The panel's shorter "The Process Map baseline is approved. ..." is gone. | R6, FND-11; the backend answers a refused edit with this sentence |
| 4 | The Variant list is off, with "No variant is named in the sources." beside it, while no source names a variant. The prototype's list is always on. | V12 and DIS-11 (a variant is never invented); FND-17 (a control that cannot do anything says why instead of looking dead) |
| 5 | Enter sends a Refine message and Shift+Enter inserts a line (unchanged: this was built with the dock in M4 and is tested for Frame and for Discover). No difference. | Recorded because finding O9 could not be reproduced in the test environment |
| 6 | After Mark This Page as Checked, focus goes to the Details panel (the place Review Next and Add Step use), because the button that opened the dialog is gone | FND-17 (focus is never left on the page body) |
| 7 | Check lines in Details and the "I could not offer that change" lines in Refine read in plain sentences, not check names ("The step rests only on text read from an image that no person has checked ..."). A warning says what to do. | FND-06 (words a person can use), AIS-09; the check names stay on the run record |
| 8 | When every proposal of a Refine reply is refused, the chat shows only the refusal; the model's own text stays on the run record | AIS-13, non-negotiable 3 (the product does not repeat a claim its own checks refused) |
| 9 | Home: a live initiative with an analysis counts its stored Not Supplied and Difference items as recorded ("1 recorded, 1 computed"); a live initiative with no analysis reads "Not recorded"; the reference keeps "49 recorded" | FND-06, HOM-03; extends difference 38 of the Process Map table above |

**Not yet measured:** the History list, the Approve dialog and the disabled Variant list have not been opened in the built-in browser at 1440 x 960 and measured; that pass is open and the milestone is not done until it is made.

## Changes from Nethaji's review of 22 Nov 2026 (first use of the page)

Each row is a visible difference from the prototype or the spec's wording, made on his direction in chat. Measured in the built-in browser at 1440 x 960 on a live initiative with three sources.

| # | Difference | Reason |
| --- | --- | --- |
| 1 | The Collect Evidence button reads **Upload**, not "Browse Files". Frame's import keeps "Browse Files". | Nethaji's direction, 22 Nov. FileDrop already takes a label, so no new component. |
| 2 | The line under the button, "Each source is logged with an ID and a role you can change.", is gone. | Nethaji's direction: it repeats the two sentences above it. |
| 3 | The foot no longer says "Add your as-is evidence to start the assessment." on the empty screen, and no longer carries "N sources, N pages. ..." on Assess. The foot says only why Start is off (the backend's own Live AI, baseline, role or unread-page sentence) and the Live AI notice. `coverageLine` is removed. | Nethaji's direction: the Reading Coverage panel already gives the counts. **Kept on purpose:** the reason Start is off. Removing it would leave a dead button with no reason, against FND-17 and R1/V11. |
| 4 | The As-Is Sources panel has an **Upload More Files** button at the right of its heading (secondary, plus icon, 183 x 44 px, measured). It takes PDFs, several at a time, and adds them without leaving Assess. It is off with the reason already shown below the table once the analysis has built the map, and absent on the reference initiative. The prototype draws no way to add files from Assess. | Nethaji's direction (no easy way to add files after the first upload); DIS-02 (more than one file may be added), FND-17. New library component `FileButton` with a catalogue entry and tests. |
| 5 | A banner's action (Retry) keeps the size of its own words (71 to 99 px wide, 44 px high, measured) instead of stretching across the banner. | Nethaji's direction: it read as a full-width panel, not a button. Applies to every banner with an action; minimum control height 44 px kept. |

| 6 | The header has **three steps**: Assess, Validate Findings, Approve Baseline. The prototype's first step, Collect Evidence, is not drawn. While nothing is added, Assess is the current step and the screen is the empty upload zone. Going back to the zone after files are added is gone with it: files are added from Upload More Files on Assess. | Nethaji's direction, 22 Nov 2026 (the step was not needed, and it was a way into a screen with no way back: the Assess step was the current one, so it was not a button). The backend still reports four steps; the screen shows three. |
| 7 | A refusal ("... was not added") and the other error banners on Discover have a **Dismiss** button (44 x 44 px, measured). Before, a refusal stayed until the next upload. Only the banner that was closed goes. | Nethaji's direction, 22 Nov 2026; FND-17. Uses the library's existing Banner close button. |
| 8 | The Process Map screen has **nothing above or below the card but a problem**: the "BASF-confidential working data; not hosted." banner is gone from every Discover screen (it stays on Home), and the note under the swimlane ("Showing all variants. Variants found: ... Solid blue arrows ...") is gone. The arrow kinds, badges and how to connect are in the Help panel ("Reading the map"). A one-line note under the card appears only when the map could not place a flow, so nothing is dropped silently. The card is 630 px high at 1440 x 960 (measured) and fills the screen. | Nethaji's direction, 22 Nov 2026 (maximum room for the swimlane); FND-04 (Help holds the explanation). Backward flows stay listed in a step's Details. |
| 9 | The approval dialog is short: title "Approve version 0.1?", "Version 0.1 will be frozen and cannot be changed. Any later change opens version 0.2." and "This cannot be undone." The buttons are **Cancel** and **Approve**. The lists of what is frozen and what is not built are gone from the dialog. | Nethaji's direction, 22 Nov 2026. Replaces the wording of difference 2 above. R6's rule that the product never says Discover is approved still holds. |
| 10 | The foot button reads **Approve Baseline** (it was "Approve Process Map Baseline"). With nothing waiting, the foot has no line at the left ("Approving freezes version 0.1 of the Process Map." is gone); a blocker the backend names is still shown. | Nethaji's direction, 22 Nov 2026. |
| 11 | After approval there is **no box above the map**. The foot's one action becomes **Open Version 0.2** (151 x 44 px, measured), which asks first as before. The foot still says "Process Map baseline approved. Version 0.1 is frozen." Edits stay off, each with the same one sentence. | Nethaji's direction, 22 Nov 2026 (the box took the room the swimlane needs); R6 (the foot's sentence). |
| 12 | The swimlane has **one stage header** at the top of the whole map, not one in each variant band. It stays at the top while the map scrolls. A band now carries only its "Variant: ..." line. The prototype repeats the header in each band. | Nethaji's direction, 22 Nov 2026: the repeated headers stuck at the top together and overlapped as the map scrolled. The columns are the same in every band, so nothing is lost. |
| 13 | A stage name in the header takes **up to three lines** and the navy header grows to fit (74 px for three lines, 55 for two, 36 for one; measured in the browser, no name clipped). A longer name ends in an ellipsis and the full name is the cell's title. Before, a long name was cut off at two lines inside a 36 px header. | Nethaji's direction, 22 Nov 2026. |
| 14 | A note the analysis raises while it runs (a reply asked about again, a page that could not be read) is a **toast** with a Dismiss button that closes itself after 10 seconds, worded to say the run is still going ("Still running. The answer for S1 pages 96 to 100 was too long and was cut off, so those pages are being asked about again in smaller parts."). It is no longer an amber box in the run card, and an ended run shows no such box either (the card says how it ended). Notes already there when the page opens are not raised again. The prototype's run card draws no notes. | Nethaji's direction, 22 Nov 2026 (the amber box read like a failure beside "Running"); FND-05 (a toast confirms or warns and closes itself). The backend's text is a log line and stays on the run record unchanged. |

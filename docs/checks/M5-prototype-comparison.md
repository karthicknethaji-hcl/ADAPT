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
| Card height at 1280 x 720 | not measured | card 371, map window 300; the body scrolls (the content is never less than 560 px high) |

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
| 37 | The card fills the height of the area but the content is never less than 560 px high; below that the body scrolls | the prototype's card fills the area; a floor keeps the map usable at 1280 x 720 (new token `size-fill-min`) |
| 38 | Home: the card and the tile show the recorded count labelled as recorded, with the computed count beside it ("49 recorded, 3 computed"; "computed: None"; "computed: Not recorded"); the tile adds a line "plus N computed" | R12, FND-06; a listed difference from the approved M2 card |
| 39 | Stage names are shown as the data gives them; the prototype's "Stage 1: " prefix is part of its sample data | RD-6 (no invented text) |

### New or changed library parts for this section

`QuoteBox`, `PageImage`, `CheckList`, `LinkButton` (new); `DataTable` (choosable rows, bare); `ReviewActions` (Restore, lock, flags, no label); `PickOrType` (labelled options); `SwimlaneLegend` (lead sentence); `Swimlane` (fill, read-only); `ScreenFrame` and `TabPanel` (fill); `InitiativeCard` and `StatTile` (the computed line). Each has a catalogue entry in every state. New tokens: `size-fill-min` (560 px), `size-flow-label` (44 px), `size-flow-step` (140 px).

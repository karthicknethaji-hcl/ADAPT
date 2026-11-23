# M4a Frame against the prototype: what was compared, what differs, and why

**Date:** 21 Nov 2026 | **For:** Nethaji and the Designer | **Status:** Built, opened in the built-in browser at 1440 x 960 and measured. **Not signed off by a human.** Built while Nethaji was away, with Claude Code taking decisions as his digital twin; every such decision is in section 9 of `docs/change-requests/2026-11-21-m4-build-plan-and-visual-contract.md` for him to confirm.

**What M4a is.** Slices 1 to 4 of the M4 plan (DR-5): the New Initiative form in both modes, the generation page, the map review with its Details panel, direct changes, the baseline, the next version, and the Excel download. Refine with AI and the PDF are M4b and are not part of this comparison.

**How it was measured.** The prototype's own stylesheet and markup (`docs/prototype/Blueprint_Studio_prototype.dc.html`, read for values only; nothing copied), its screenshots `04-*.png` at 1440 x 960, and the running product at the same size with element sizes read from the page (`getBoundingClientRect` and computed style). The product uses tokens, so a value off the scale takes the nearest step (spec 01 5.7); each such step is listed in section 3. The Frame screens were first built from the visual contract (`2026-11-21-m4-build-plan-and-visual-contract.md`), which Nethaji approved, and then opened.

**Not part of this comparison.** The left rail and the shell around the screens are as M1 and M2 built them. **Nethaji asked on 21 Nov that the rail be kept as built** (superseded on 23 Nov 2026 by his new rail design, UIR-06 to UIR-12). Help is a top-bar button, the user is "LU" and there is no right-edge tab (M1 Designer review, FND-01, FND-04).

## 1. The screens, region by region

### New Initiative, Generate mode (`04-new-initiative-empty.png`, `-filled.png`)

| Region | Prototype | Product |
|---|---|---|
| Phase header | "Frame", chip "In Progress", steps Describe (current), Generate, Review and Confirm | the same, as `StepNav` on the rebuilt `PhaseBar`; the title is a level-2 heading here because the form has its own page title |
| Title and line | "New Initiative" 28 px, one line, switch at the right | 26 px (nearest step), the same line, the joined switch at the right |
| Switch | "Generate It for Me" filled, "I Already Have One" | the same, joined, 44 px high, radius 8 |
| Panel | one panel, two equal columns | one panel (1080 wide), two equal columns, 48 px between them |
| Left column | Initiative Name, Industry (hint), Who It Is For (hint) | the same fields in the same order |
| Right column | What the Exercise Is About (hint), Current KPIs (hint), Anything Else We Should Know? | the same |
| Action row | hint, then "Generate Capability Map", disabled until valid | the same, right-aligned |

### New Initiative, Import mode (`04-new-initiative-import-*.png`)

| Region | Prototype | Product |
|---|---|---|
| Left column | Initiative Name, Industry | the same |
| Right column, empty | dashed lilac drop zone: "Add Your Capability Model", a line, Browse Files, "or drop a file here" | the same, plus "Download the import template" under it |
| Right column, added | teal block: tick, "Model added." and the counts, "The counts match the totals declared in the file." | the same, plus the file name and "Choose a different file" |
| Action row | "Add a name and an industry to continue." and "Import Model" | the same words; with the model missing: "Add the model to continue." |

### Generating (`04-generation-stages.png`)

Card of 720 px in the middle of the content area; title "Generating Your Capability Map"; five stage rows with a marker and a word at the right; Cancel under the list. Built as M3's `RunCard` in the centred body of the screen frame. The stage names are the product's real steps (FRM-09, FRM-23).

### Map review (`04-map-collapsed.png`, `-expanded.png`, `-node-evidence.png`)

| Region | Prototype | Product |
|---|---|---|
| Phase header | chip "Map to Confirm", steps Describe and Generate done, Review and Confirm current | the same; plus the Live or Reference run badge after the chip |
| Note | amber, bold lead, no icon | the same; a second line names the framework (FRM-22) |
| Counts row | bold counts, "Counts checked by a script.", Expand All and Collapse All | the same, with "1 top level," added in front (FRM-14) |
| Tree | group rows (tinted, 44 px "+" or "-" button, number, bold name, "3 capabilities", chip), capability rows indented, sub-capability rows indented further | the same, drawn by the new `CapabilityTree` |
| Foot | hint at the left, "Confirm as Baseline" at the right | the same, in the new `Dock` |
| Details panel | 380 px, tinted header with the id chip and the name, Where It Sits, Status and Basis, "Ask AI to Refine This" | the same, with "What Supports It" and "Change This Item" added; "Ask AI to Refine This" is in M4b (see `M4b-prototype-comparison.md`) |

### Baseline confirmed (`04-map-baseline-confirmed.png`)

Chip "Baseline Version 0.1", all three steps done, Download at the right, the amber note, the teal note "Baseline confirmed. Version 0.1 is frozen.", the tree, and the foot "Baseline version 0.1 is frozen." with "Continue to Discover". The product is the same; the Download opens a menu titled "Capability Map, Version 0.1" with the Excel workbook and, from M4b, the PDF.

## 2. Measured at 1440 x 960

| Thing | Prototype | Product |
|---|---|---|
| Phase header height | 52 px | 53 px (a 1 px hairline under it) |
| Phase title | 22 px bold navy | 22 px bold navy |
| Step dot, label, underline | 18 px, 14 px, 3 px purple under the current | 18 px, 14 px (700 on the current), 3 px purple |
| Form column | 1080 px wide, centred (x 296) | 1080 px, x 296 |
| Title | x 296, y 120 | x 296, y 117 |
| Form panel | x 296, y 193, 1080 x 410 | x 296, y 192, 1080 x 411 |
| Name field | x 333, 479 wide, 44 high | x 329, 483 wide, 44 high |
| About field | x 860, 479 wide | x 860, 483 wide |
| Inputs, buttons, switch | 44 px high | 44 px high |
| Disabled primary button | `#D0D5E8` fill, dark text | `#D0D5E8` fill (token `disabled-fill`), `#3d3d3a` text |
| Details panel | x 1060, 380 wide, header 56 px, tint `#F4F6FA` | x 1060, 380 wide, header 56 px, tint `#F4F6FA` |
| Id chip | navy, white 12 px bold, radius 4 | navy, white 12 px bold, radius 4, 20 high |
| Panel title | 15 px bold | 16 px bold (nearest step) |
| Section labels | 12 px bold navy, a rule above | 12 px bold navy, a rule above |
| Tree toggle buttons | 44 px square | 44 px square |
| Capability rows | 44 px high | 44 px high |
| Selected row | tint, purple edge | tint `#EEEDFE`, 1 px purple edge |
| Dock foot | 65 px | 69 px |

## 3. What still differs, and why

| Difference | Why it stays | Who can change it |
|---|---|---|
| Title 26 px, the prototype's 28 px | Spec 01 5.7: the type scale has no 28; nearest step | The Designer |
| Panel radius 12 and padding 24 and 32, the prototype's 16 and 28 and 36 | Spec 01 5.7: nearest steps of the radius and spacing scales | The Designer |
| Borders and the focus ring on controls are 1 px, the prototype's 1.5 px | The library's border token, since M1 | The Designer |
| Hints and the "(required)" marks are the muted colour `#6b6b68`, the prototype's `#3d3d3a` | Spec 01 5.7 item 6: the prototype's `.muted` is renamed and recoloured to the muted token, which passes 4.5:1 | The Designer |
| "Who It Is For" says "(optional)" and its hint is new wording | Spec 04 FRM-03, known difference 1 | Nethaji |
| The third hint ("Add at least one role or function") is gone | Spec 04 FRM-05 and FRM-03 | Nethaji |
| The tag remove button has a 44 px hit area, the prototype's 28 | `design-system.md`: minimum control height 44 px | The Designer |
| The send button, Apply and Discard (M4b) are 44 px, the prototype's 40 | the same rule | The Designer |
| Sub-capability rows are 44 px high and 14 px text, the prototype's 40 and 13 | the same rule and the type scale | The Designer |
| A sub-capability is indented 100 px from its group's edge, 24 px in from the capability's row, the prototype's 78 px, which put it level with the row | Nethaji's request of 21 Nov: the nesting was not visible; one more step of the space scale | Nethaji |
| A sub-capability's row runs to the right edge like a capability's and a group's, whatever the length of its name | Nethaji's request of 21 Nov: the rows ended at their words and left the edge ragged | Nethaji |
| A capability row says how many sub-capabilities it has ("3 sub-capabilities"), as a group row says how many capabilities | Nethaji's request of 21 Nov | Nethaji |
| The "+" and "-" on the tree buttons are drawn by the icon component | Spec 01 FND-25: one icon set | The Designer |
| Dock foot is 69 px high, the prototype's 65 | nearest step of the spacing scale (12, not 10) | The Designer |
| Gap between the blocks of the content area is 12 px, the prototype's 14 | nearest step | The Designer |
| The Reference run badge after the chip, on the reference initiative only. **The Live chip was removed everywhere (the phase header, the Refine panel, the generation card) on Nethaji's request of 21 Nov**, so live content no longer carries a chip on screen; the downloads still say Live in their About sheet and PDF band | FND-07 for Reference run; the removal is Nethaji's instruction, which overrides non-negotiable 4 for the screen (decision 49) | Nethaji |
| The framework line in the note | Spec 04 FRM-22 | Nethaji |
| The counts row is a title, "Capability Map" (a level-2 heading, 16 px bold navy: one step above the group names (14 px) to mark the top, in the colour of "Frame"), then "7 groups, 22 capabilities, 54 sub-capabilities"; the prototype's line has no title, and "1 top level" is not counted in it | Nethaji's request of 21 Nov: no top level is named anywhere on the screen, so counting one confuses; FRM-14 still counts all four levels in the data and the downloads | Nethaji |
| Numbers are the stored ids (1.1 for the first group), the prototype's 1 | Spec 04 5.2 and FRM-08: generated maps are numbered 1, 1.1, 1.1.1, 1.1.1.1; a supplied map keeps its ids | Nethaji |
| "Hypothesis" is shown for a generated node, "Supplied" for a supplied one, and Refined, Edited or Stale beside it | DR-6; never from the basis | Nethaji |
| The amber note after the baseline is confirmed no longer says "review, refine, then confirm it" | Spec 04 FRM-18: the map is read-only | Nethaji |
| The amber note mentions "refine it with AI" only when the map can be refined (a draft with a Refine conversation); otherwise it does not promise it | The note never promises what is absent (FND-13); superseded for M4b, where Refine ships | Nethaji |
| The prototype's "Sample Data" tab and button are not built | Spec 09 section 3.2, known difference 3 | Nethaji |
| The generation title still reads "Generating Your Capability Map" after a failure | M3's card; the prototype draws only the running state | The Designer |
| The generation card shows Proposed, Verified and Rejected counts (a count not known says "Not recorded") | Spec 02 AIS-11: counts come from the verifiers | Nethaji |
| A pressed toggle (the switch, a filter pill) has a heavier lower edge as well as the tint, so being on is not shown by colour alone | `design-system.md`: meaning is never colour alone; the prototype's pressed and hover looks are the same; new token `shadow-pressed` | The Designer |
| Frame has its own Help copy in the right-hand panel (what the form is for, the KPI check is a guess, the import template, the stages, change and baseline) | Spec 01 FND-04, DR-4, FRM-03; the prototype draws no Help text | Nethaji |
| The Details panel's accessible name is "Details of the selected item"; spec 04 FRM-15 and spec 01 FND-04 call it "Evidence panel" | M1 built and the Designer reviewed this word; **spec change note for Nethaji**: either the specs say Details or the panel says Evidence | Nethaji |
| The Change This Item menu says "Edit", the contract's "Rename" | The form changes the name and, or, why the item is here (FRM-17), so "Rename" would promise less than it does | Nethaji |
| The menu has "Add Group" on a group | The prototype's tree has no row for the top level, so a group could not be added at that level from the screen otherwise (FRM-17). Renaming the top level is not offered | Nethaji |
| The Add form has one reason, "Why It Belongs on the Map", which is also the logged reason; the other forms have a separate "Reason for ..." | A second box would ask the same question twice (FRM-17) | Nethaji |
| A form takes the place of the panel's body and gives the header its title ("Edit This Item", "Add Below", "Add a Group", "Move This Item", "Remove This Item"), as the prototype's Add a Step form does | Same as the prototype; listed so the titles are checked | The Designer |
| A kept change shows a message ("Changed 1.2. The change is logged.", "Added under 1.2.", "Added a group.", "Moved 1.2.", "Removed 1.2. The change history keeps it."). **Every message of the product now appears at the top of the screen, centred under the top bar, as a banner with a Dismiss button: teal for a confirmation, amber for a warning, red for an error; one at a time (a new message replaces the old); it leaves by itself after ten seconds** (decision 50) | Spec 01 FND-05: a change is announced; the position, colours and timing are Nethaji's request of 21 Nov | Nethaji |
| "Lists what depends on the map as stale" and "Listed as stale by this version", the contract's "marks" | Nothing is written to the evidence units that depend on the map (REF-09: loaded data is never changed); the stale list is worked out from the stored units each time | Nethaji |
| There is no note after the counts ("Counts checked by a script." and its variants were removed on Nethaji's request of 21 Nov) | Nethaji's request | Nethaji |
| A confirmed supplied map's amber note says "Supplied model, imported as given." and no more | Aligned to the contract; the earlier extra sentence was dropped | Nethaji |
| The Basis row says "then edited by you" or "then refined with AI" for a changed node | The words never claim more than the model or the file said (FND-13) | Nethaji |
| The framework line carries the model's reason for the choice | Spec 04 FRM-22: the framework "and why" | Nethaji |
| Focus goes into a form when it opens, back to "Change This Item" when it closes, to the tree after a removal and to the page title after Confirm as Baseline | `frontend.md` and FND-17: focus is never left on a control that is gone | The Designer |
| A removed item is no longer listed anywhere on the screen; the change history holds it | Spec 04 5.6 draws no list of removed items; recorded as a non-goal (FND-13 Rejected) | Nethaji |
| The generator's notes and the warnings of an import are stored on the map and not shown on the screen (they were shown in a box under the amber note for one round and removed on Nethaji's request of 21 Nov); nor are the review-bounds size warnings (decision 11) | Nethaji's request: "we do not need notes from the generator" | Nethaji |
| The amber note has a Dismiss button (a close icon, 44 px) and stays closed for that initiative in this browser until a different note replaces it | Nethaji's request of 21 Nov, to give the map the room; the chips on every item still say Hypothesis or Supplied, so closing the note hides nothing | Nethaji |
| The reference initiative's Frame screen has no "BASF-confidential working data; not hosted." line (it stays on its Home card and on the pending page, and the downloads keep their marking) | Nethaji's request of 21 Nov: "we do not want that at all" on this screen | Nethaji |
| Only the screen's body scrolls: the shell's main column no longer scrolls as well | The body is now positioned, so the text that is only for a screen reader is clipped by it (a second vertical scroll bar showed at about 125 percent zoom) | The Designer |
| Opening an initiative with a map goes to Overview, which says "Built in milestone M8", so Frame is reached from the rail until M8 | HOM-09 (M2, approved); **open question for Nethaji**: send the next-action link to its phase until M8 | Nethaji |

## 4. States the prototype does not draw (composed, for Nethaji's screenshot review)

Each was opened in the browser. They are composed from existing parts and need the review that DR-5 and the M4 plan review ask for before M4a is signed off.

| State | What it shows | Rule behind it |
|---|---|---|
| A KPI that holds a figure | the message under the field, the text kept in the box, nothing added | FRM-04, DR-4 |
| The import template link | a link inside the drop zone | M4 plan review, comment 8 |
| An import that is refused | red block, "Model not added." and the problem, "Nothing was kept.", the file name, "Choose a different file" | FRM-07, 5.3 |
| The initiative is made but the map could not be started | an error banner "The map was not started" above the form | FND-13, AIS-14 |
| Generation failed | M3's failed card in the page, with Retry and Open reference data | AIS-13, FRM-11 |
| Change This Item | a menu of Edit, Add Below, Add Group (on a group), Move, Remove | FRM-17 |
| Edit, Add Below, Add a Group, Move, Remove forms | in the Details panel, in place of its body, with the header retitled: a sentence, the fields, a required reason, the action and Cancel | FRM-17, the prototype's Add a Step form |
| The right-hand Help panel on each Frame screen | the screen's own Help copy | FND-04, DR-4 |
| A toast after each kept change | one sentence | FND-05 |
| The remove dialog | names how many items go and that the history keeps them | FND-05 |
| A frozen map's Change This Item | opens "Create version 0.2?", which says it lists what depends on the map as stale and that nothing is removed | FRM-19 |
| Version 0.2, draft | chip "Version 0.2, Draft", a blue note, "Confirm Version 0.2" | FRM-19 |
| The Download menu | a title line and one format | DR-1, spec 07 5.3 |
| The reference initiative's map | a handling note, "Supplied model, imported as given.", the Reference run badge, "Supplied" chips | REF-05, REF-10 |

## 5. All states opened

Opened at 1440 x 960: New Initiative empty (Generate); the filled form; the KPI refusal; Import mode empty; Import with a model added; Import with a file refused; generating (live, a real run on synthetic input); a generation that failed; the map review, collapsed, a group expanded and a capability selected; Change This Item and the Edit form; an edit saved (the "Edited" chip, the panel title following the name); Confirm as Baseline; the confirmed baseline with its toast; the Download menu; the "Create version 0.2?" dialog; version 0.2 as a draft; the reference initiative's map. At 400 px wide: the form and the map review show no sideways scroll, and no control is under 44 px.

Opened afterwards, on a synthetic imported map at 1440 x 960, after the review fixes: the Add Below, Add a Group, Edit, Move and Remove forms, and the remove dialog. Measured from the page: the panel is 380 wide at x 1060 and 912 high; the header takes the form's title and the body holds only the form; the first field has focus when a form opens (the reason box for Move and Remove, which have no other box on that map); every button is 44 high; Cancel puts focus back on "Change This Item"; the remove dialog is 520 x 216, names "4 items", says they stay in the change history, and opens with focus on Cancel. The form matches the prototype's Add a Step form region by region: header with the title and the close button, an intro sentence, labelled fields with "(required)", the primary button disabled until valid, then Cancel.

**Not opened, and why:** nothing in M4a is left unopened. Narrow screens were checked by measuring, not by looking at every state. Each state above was opened at 1440 x 960 by Claude Code, not by a person; the Designer's review is still to come.

## 6. New or changed library parts that need the Designer

New: `StepNav`, `TextArea`, `TagInput`, `PickOrType`, `FileDrop`, `ActionRow`, `Dock`, `CapabilityTree`, `DetailList`, `SectionLabel`, `IdChip`, `DownloadMenu`, `FormColumns`, `FormPage`, `ScreenFrame`, `DetailsContent`. Changed: `Button` (weight 700, deep-purple secondary text, the prototype's disabled looks, a heavier lower edge when pressed), `SegmentedControl` (joined), `Banner` (run-in lead, a tick), `Field` (hint under the control, "(optional)"), `Heading` (title size at any level), `Menu` (title line, custom trigger), `Panel` (form size), `ConfirmDialog` (an effect sentence, a non-danger confirm), `PhaseBar` (rebuilt), `SidePanel` (Details mode), `TopBar` (page name), `Icon` (minus, send). New tokens: `shadow-pressed`, `form-max`, `disabled-fill`, `step-dot`, `side-head`, `detail-label`, `node-name`, `node-id-2`, `node-id-3`, `node-id-4`, `preview-screen`, `border-width-underline`, `tag-box-min`, `tag-min`, `tag-remove`, `tag-text`; all marked proposed.

## 7. How it is kept honest

Every state of every new part is in the catalogue, and the catalogue test pins the required ones. The Frame screens have 123 tests on top of the component tests, naming their stories. The visual match itself is not automated: only the Designer's check can sign it off.

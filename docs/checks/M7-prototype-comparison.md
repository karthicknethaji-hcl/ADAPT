# M7 Design and validate against the prototype: what was compared, what differs, and why

**Status:** built and checked by Claude Code on 22 Nov 2026, unattended. Nothing here is signed off by a human. The Designer and Nethaji review the differences below, already found and explained.
**Rules that force a difference** (the numbering of the M5 and M6 comparisons): RD-1 controls are at least 44 px (the prototype's are 36 or 40), RD-3 text is at least 12 px, RD-4 an off-scale size goes to the nearest token step (spec 01 5.7), RD-5 the Reference run badge follows the status chip and no Live chip is drawn (M4 decision 49), RD-6 a blank reads "Not recorded". Others are named where used.
**Kept as built by Nethaji's instruction:** the left rail and the shell (not listed as differences).

## How it was checked

The prototype's screenshots `06-*.png` at 1440 x 960 and its markup and CSS (read for values only). The running product in the built-in browser at 1440 x 960, against a scratch backend (`serve_scratch.py` in the session's scratch folder, not committed): the synthetic reference initiative loaded by the real loader into a scratch data folder, two rules sent to requirements, two target units, and a gateway that answers from recorded replies with a delay. No real data and no BASF text were used and no model was called. Sizes were read with `getBoundingClientRect` and computed style, and every screen was also looked at in a screenshot.

**Opened in the browser:** Target Solution with the Yes path (form) and the No path (the button, then the suggestions, with the badges and a category-only entry); Target Documents of the reference (recorded documents with their units) and of a fresh initiative (no document, no requirement: the foot says why Run is off); the running Fit-Gap (stages, counts, per-stage time, Cancel); a failed run (the two asks thrown away, the error, Retry, Retry from this stage, the blocker in the foot); the finished Fit-Gap tab with its chips and table; Details of a line with its fields, Reason, Evidence, Where It Sits; the Delete confirmation in the panel; the Requirements tab; the Refine dock (closed bar, open chat, two proposal cards, Apply, the toast, the line turned Edited, Undo offered); Confirm Fit-Gap and the frozen state (the blue note with "Open Version 0.2", the foot, "Continue to Decide"); version 0.2 open (the Draft chip).
**Not opened in the browser, covered by Vitest only** (the prototype draws none of them): the loading line and the page-level error; the amber Stale chip; the partial-search banner and "None found (partial search)"; the rejected-proposal note under a line; the deterministic path; the empty Requirements tab; the Refine failed request and the frozen Apply. They render in the tests and were not measured.

## Regions

| Screen | Prototype | Product |
| --- | --- | --- |
| Header | "Design and Validate", chip, three steps, Download (step 3) | `PhaseBar` with `StepNav` (the shell's), the Reference run badge, no Download (V1) |
| Step 1 | Title, two cards, "Describe the Product" panel or the product list | `RadioCardGroup` (new library part), `Panel`, `Field`; the list under "Suggested solutions" |
| Step 2 | A centred panel, a dashed drop zone, a table, "Run Fit-Gap" | `Panel`, `FileDrop`, `DataTable`, `Dock` |
| Step 3 | Tab strip, amber banner, one card (filters, chips, table), Refine dock, foot | `TabList`, `Banner`, `FilterBar` with `FilterChips` (new), `DataTable`, `RefineDock` (M4), `Dock` |
| Details | Fields, Evidence, Save Changes, Delete | the shell's side panel with the same order plus the sections the spec adds |

## Measured at 1440 x 960

| Thing | Prototype | Product |
| --- | --- | --- |
| Step 1 title | 22 px, bold, blue | 22 px, 700, rgb(0, 48, 135) |
| Step 1 column | 980 px, centred | 1080 px, centred (x 296 to 1376; the centre is the same) |
| Choice cards | 480 x 75, gap about 20 | 532 x 72, gap 16 |
| Selected card | tinted fill, purple edge | fill rgb(238, 237, 254), edge rgb(95, 30, 190), radius 8, a heavier lower edge |
| Describe panel | 760 px | 720 px |
| Inputs and selects | 44 px high (read from the screenshot) | 44 px |
| Step 2 panel | 760 px, x 457 | 686 px of content in a 720 px panel, x 493 |
| Documents table | header 36, rows about 39 | header 45, rows 46 |
| Add More Files, Run Fit-Gap | not drawn / 152 x 44 | 133 x 44, 137 x 44 |
| Tab strip | 44 px | 45 px |
| Fit-Gap table | x 257, 1158 wide | x 261, 1150 wide |
| Search box | 240 x 36 | 260 x 44 |
| Filter chips | 36 px | 44 px, 124 to 183 wide |
| Table header and rows | 36 / 37 | 45 / 46 |
| Columns Fit-Gap, Requirement, Description, Disposition, Gap Type, Target Source | 76, 80, 1.6fr, 170, 160, 120 | 73, 109, 655, 114, 85, 114 |
| Details panel | x 1060, 380 wide | x 1060, 380 wide |
| Details fields | 332 wide | 332 wide, selects 44, Requirement 81, Reason 60 |
| Save Changes, Delete | 44 px high | 124 x 44, 76 x 44, Delete edge rgb(163, 45, 45) |
| Refine dock (closed) | sparkle, hint, scope chip, Open chat | the same, as in M4 to M6 |

## Differences, each with its reason

| # | Difference | Reason |
| --- | --- | --- |
| 1 | No Download button on step 3, and nothing drawn in its place | Downloads are M8 (spec 07). Same as M5 and M6. |
| 2 | The "Sample Data" side tab is not drawn | Spec 09 section 3.2 item 3. "Help" is the shell's. |
| 3 | The Reference run badge after the status chip; no Live chip | RD-5; M4 decision 49. |
| 4 | The two choices are cards (`RadioCardGroup`), not the `SegmentedControl` spec 06 5.1 lists | The prototype draws cards; a spec's silence on layout does not permit a different one. The spec change list says so. |
| 5 | The suggestion panel is "Suggested solutions" with a button "Suggest Options", category headings, two badges on every card, the kind of solution, "Commonly considered for", and category-only entries that cannot be chosen | DSV-03 and DIS-36 (no recommendation, badges, categories); AIS-11 (a model run is started by a person, with stages and Cancel); DSV-02 (a target needs a vendor and a product). |
| 6 | "Run Fit-Gap" is enabled with no target document, and the foot says every line will read Not Evidenced | DSV-07. |
| 7 | An "Add More Files" button and the reading note under the table; pages that could not be read in a banner | DSV-05 and AIS-15 (every page processed or listed); the same as Discover's "Upload More Files". |
| 8 | The documents table has a Units column; Source shows the stored id (T1, 1C), not T1 and T2 | DSV-06 asks for the id; "Not recorded" for a blank (RD-6). |
| 9 | Table rows are 46 px and filter controls 44 px; the search box is 260 px | RD-1; RD-4 (260 is the library filter bar's width). |
| 10 | Column widths differ; there is no minimum width and no sideways scroll | RD-4. The table narrows inside the card; the prototype's 880 and 920 px minimums have no token and `DataTable` has no hook for one. Open for the Designer. |
| 11 | The chips and the disposition chips carry the library's chip colours (green fit, amber change, red Unsupported, dashed Not Evidenced) | Chip meaning (design-system rules); colour is never the only cue because the words are on the chip. |
| 12 | A sixth chip, "Not Recorded (n)", only when n is more than 0; the count words are "10 requirements, 4 with a disposition" | DSV-16, FND-06. |
| 13 | "Clear Filters" appears only while a filter is on | The library's `FilterBar` rule (M6); a button that does nothing is not drawn. |
| 14 | Migration Blocker is in the Gap Type select and the filter | Nethaji's decision Q1; a deliberate difference from the prototype. |
| 15 | **Removed on review, 22 Nov 2026 (decision 41):** the amber note above the table is gone and the partial-search sentence stands alone, only when the search was partial. Earlier text: the amber banner had no "Illustrative and synthetic" prefix; it adds a "Partial search" sentence when the search was partial | DSV-18 (the prefix only when the documents are synthetic, which the API does not say) and DSV-20. Amber is a border here, never text colour. |
| 16 | **Removed on review, 22 Nov 2026 (decision 41):** the line "Generated <date>, run <id>" is gone. Earlier: a small factual line under the banner | Amendment B; decision 49. |
| 17 | The Details panel has a Reason field, a "Cite target unit" select and a "Words that show it" field when a quote is needed, and the sections Where It Sits, Steps That Support It, What the Sources Say, Question to Ask, Reading, Status and Basis, History | DSV-13, DSV-14, DSV-10, FND-09, FND-11. |
| 18 | The Must-Have select has "Not recorded" | FND-06, RD-6. |
| 19 | The foot says the gate's blocker and the sampled-review line; the button is "Confirm Fit-Gap" until confirmed, then "Continue to Decide" with "Open Version 0.2" as a secondary button in the foot beside it (moved from a blue note above the table on review, decision 41) | DSV-19, DSV-23, Q3, FRM-19 (the pattern of the other phases). The prototype draws no gate. |
| 20 | The Delete confirmation has an optional reason | The review rule keeps a reason in history (FND-11). |
| 21 | The running, failed, partial, stale, frozen and draft states | Not drawn in the prototype; they use the run card (M3), the banner and the chip patterns of M4 to M6 (spec 06 section 5.5). The stage list, the per-stage time and "Retry from this stage" follow amendment G. |
| 22 | The Refine dock shows the shared `RefineDock` as M4 to M6 do, with "Use All Lines", the note "Nothing changes until you apply a proposal." and a "Reason:" appended to a card | The shared component (FND-20); the card has no reason slot. |

**Questions for the Designer:** (1) the table's minimum width (difference 10); (2) the delete confirmation: the prototype's amber box in the panel is built, DSV-15 says "confirm dialog"; (3) the Cancel button's look, still the library's (M3 note).

## Heuristic critique (Nielsen) and what to test with people

| Heuristic | Finding | To test with users |
| --- | --- | --- |
| 1 Visibility of status | The run card names each stage, its time and its counts; a failed stage says what was kept | Does a person know whether to wait, retry or cancel? |
| 2 Match with the real world | Dispositions and gap types are the client's words; "Not Evidenced" is explained in the banner | Do consultants read Not Evidenced as "the documents are silent" and not as "a gap"? |
| 3 Control and freedom | Cancel in every stage; Undo after a Refine apply; Keep on a delete; version 0.2 is a draft | Is "Open Version 0.2" found when a frozen line must change? |
| 4 Consistency | The same chips, panel, dock and foot as M4 to M6 | none |
| 5 Error prevention | Unsupported cannot be saved without a quote; a reason is required; the gate names the requirement | Do people understand why Save Changes is off until a reason is typed? |
| 6 Recognition over recall | The evidence sits beside the choice in Details | Is the "Cite target unit" select usable with many units? (it lists every target unit: a search is needed at scale) |
| 7 Flexibility | Filters, search, keyboard operation of cards and the table | Do people reach the Requirements tab early? (step 3 opens only when requirements exist) |
| 8 Minimal design | Details is long; History and Status are at the bottom | Which sections are read? |
| 9 Error recovery | Every refusal is a plain sentence and says nothing was changed | Are the sentences enough? |
| 10 Help | The shell's Help has Design text; the banner says the rules | none |

## What was not done, and why

- **The table's minimum width** (difference 10) is left for the Designer; no token exists for it.
- **A "Cite target unit" search** for a large target set: the select lists every target unit (reference: 25; a 60-page guide may hold hundreds). Listed in the decisions file.
- **The states in the "not opened" list** were not measured in the browser.

## Review of 22 Nov 2026: Fit-Gap tab on a 14 inch screen (decision 41)

Measured in the built-in browser with the rail open and Details closed. The filter row (search box, five disposition chips, gap type select) is on one line at 1366 px (row 1069 px wide: search 198, chips 663, select 168) and at 1280 px (row 983 px: search 112, chips 663, select 168). Before: 1366 px needed about 1330 px and wrapped to a second line with the select and "8 of 8 lines". With Details open (380 px) the row is narrower than the chips and wraps; that is the fallback and is not hidden.

Differences from the prototype, with reasons: the chips drop the brackets round the count ("Standard Fit 0") and sit closer (8 px padding, 4 px apart), height still 44 px (control minimum height rule); the search box is 96 to 200 px, not the prototype's fixed width (one line at the width asked for, Nethaji's review); the gap type select is cut with an ellipsis above 168 px and shows the full word as its title (same reason); "n of N lines" and Clear Filters are under the table, not in the row (same reason); the notes and the generated line are gone (same reason). New proposed tokens: `size.search-min` 96 px and `size.select-compact` 168 px, for the Designer to confirm.

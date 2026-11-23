# M2 Home against the prototype: what differed, what was changed, what still differs and why

**Date:** 21 Nov 2026 | **For:** Nethaji and the Designer | **Status:** Built and measured. **Not signed off.** The Designer's review of the screens is still theirs (`M2-manual-visual-checklist.md`).

**How it was measured.** The prototype's own stylesheet and Home markup (`docs/prototype/Blueprint_Studio_prototype.dc.html`, read for values only, nothing copied), its screenshots in `docs/prototype/screens/03-home-*.png` at 1440 px wide, and the running product at the same 1440 x 960 viewport, with real element sizes taken from the page. The product uses tokens, not the prototype's raw values, so a few sizes land on the nearest token (the scale is 4, 8, 12, 16, 24 px and the type scale 12, 14, 16, 18, 22, 26); each such step is listed in section 3.

**What the first build got wrong.** It followed the spec's words and the M1 components, and never laid Home out as the prototype does. It was one column where the prototype is two (counts and the phase bar on the left at 1.6 parts, Needs Your Attention on the right at 1 part, both as tall as each other), it showed "Where They Are" as five words, it drew Needs Your Attention as centred links, and its cards were link-style text lines with a bordered kebab. Spec 03 section 2 says the layout is "Fixed: as in the prototype".

## 1. Region by region

| Region | Prototype | Product before | Product now |
|---|---|---|---|
| Page title | 26 px bold navy (Home only; other pages 22) | 22 px | 26 px on Home through a `large` title; other pages keep 22 |
| Subtitle | 14 px, body text colour | muted grey | body text colour |
| Content area | 16 px above and below, 24 px at the sides, 1180 px wide | 24 px all round | 16 / 24 px (every page), 1200 px wide |
| Top bar | 48 px | 52 px | 48 px (token `topbar`) |
| Summary layout | two columns, 1.6 : 1, equal height | one column | `Columns` 1.6 : 1, equal height; stacks under 800 px; with nothing waiting the counts take the full width |
| Count tiles | three equal tiles, number first (26 px navy bold, line height 1.1), label under it (12 px), radius 12 | label first, number 22 px dark, radius 8 | number first, 26 px navy bold, compact line height, label 12 px under it, radius 12, three equal columns |
| Where They Are | title (14 px bold) with "n in progress" at the right, a stacked bar 14 px high with a dark thin edge sized by count, legend with 12 px swatches ("3 Frame", "1 Discover"...) | text only | `PhaseBar`: the same bar and legend, five colours from tokens; `role="img"` with the counts in words and a legend that carries the meaning |
| Needs Your Attention | white panel, 16 px title, each item a bordered full-width row: bold name, small line under it, 52 to 56 px high | centred link and a loose line | `RowButton` rows, bold name and small line, about 56 px; accessible name "Open SWIFT PTW: Confirm the baseline" |
| Filter row | search 260 px wide with a placeholder and no label, two selects, spacer, Cards / List pills | labelled stack of three fields | search 260 px with the placeholder, selects showing their value, pills at the right; each still has a real label for screen readers (kept out of sight) |
| Pills | pill, light border; the one on has a purple edge, tint, bold | pill, no bold | same, and the one on is bold |
| Card | 3 columns, 12 px radius, hover lifts 2 px with a shadow, the whole card opens | one column text lines, shadow only | grid of cards, 12 px radius, lift and shadow on hover, the whole card opens (the name is the one button, stretched over the card) |
| Card name | 17 px bold, black | 14 px purple link | 18 px bold, text colour |
| Chip row | industry chip (light outline) and the Sample chip | "Industry: ..." line, badge beside the name | industry chip (light outline), then the Reference run or Synthetic badge, in one row |
| Progress | strip: five 6 px segments, 4 px apart, done teal, current purple, not started light grey; "Phase 3 of 5, Design and Validate" under it | "Phase: ..." line above; current segment 12 px; not started dashed | prototype strip and the prototype wording; "All phases complete" when all five are done; the supplied state stays hollow with a teal edge |
| Counts on the card | Capabilities, Open Items, Deliverables: 18 px bold, label 12 px | only "Open items: n" | all three, 18 px bold; a blank reads "Not recorded" |
| Footer | "Updated 2 days ago" left, "**Next:** ..." right | two stacked lines | the same, at the foot of the card |
| Kebab | three horizontal dots, no border, 36 px | bordered box, vertical dots | horizontal dots, no border, 44 px square |
| Card menu | Rename and Delete (red), 160 px, no icons | 220 px with icons | 160 px, no icons, Delete red |
| Rename | same card, 1.5 px purple edge, bold label, Save and Cancel at the foot | plain card, medium label | purple edge, bold label, buttons at the foot |
| List | white box, 12 px radius, header row on the grey tone in bold, bold names with the chip, small text in the other columns, "12 open items", dots at the right with no header | grey small header, plain columns, "Actions" shown, a bare number | the same; the dots column keeps its header for screen readers only |
| Empty state | dashed box, centred, 720 px, title, text, button | solid box, muted text | dashed, centred, 720 px, text colour |
| No match | the same dashed box with one line | blue banner | the dashed box with the line and the Clear button |
| Inputs | 1.5 px edge | 1 px | 1.5 px |
| Field labels | bold | medium | bold |

## 2. Measured at 1440 x 960

| Thing | Prototype | Product now |
|---|---|---|
| Title size and width | 26 px, about 125 px wide | 26 px, 125.7 px wide |
| Content left edge | 256 px | 256 px |
| Segment height and gap | 6 px, 4 px | 6 px, 4 px |
| Phase bar height | 14 px | 14 px |
| Search box width | 260 px | 260 px |
| Columns | 704 : 440 (1.6 : 1) | 695 : 434 (1.6 : 1; the page scrollbar takes the rest) |
| Card width in three columns | 376 px | 371 px (same scrollbar) |
| Attention row height | 56 px | about 56 px |
| Count number | 18 px bold | 18 px bold |
| Card radius, tile radius | 12 px | 12 px |

## 3. What still differs, and why (so nobody mistakes it for a miss)

| Difference | Why it stays | Who can change it |
|---|---|---|
| Controls are 44 px high (the prototype's search, selects and pills are 40) | `design-system.md`: minimum control height 44 px | Nethaji |
| Card padding is 24 px (prototype 20 / 22), block gaps 24 px (prototype 20), card title 18 px (17), tile padding 12 / 16 px (14 / 18) | The tokens are the scale 4, 8, 12, 16, 24 and 12, 14, 16, 18, 22, 26; spec 01 5.7 maps the prototype's values to the nearest | The Designer, by adding a step |
| A pill's edge is the control border grey, not the light panel grey | A control's border must be 3:1 against its background (`design-system.md`); the light grey is not | The Designer |
| A card's border is the panel border colour, not a faint black | The token set has one panel border colour | The Designer |
| "Not recorded", not "None" or "No open items" | Spec 01 FND-06 | Nethaji |
| "Reference run" and "Synthetic", not "Sample" | Spec 01 FND-07 and ruling H | Nethaji |
| Search, Phase and Sort by keep a label for screen readers, out of sight | Spec 01 FND-17 asks for labels, not placeholders; the sighted look is the prototype's | Nethaji |
| The count tile label says "(from 2 of 4 initiatives)" when a total is made from fewer initiatives | Change request gap 15: a total must say what it is made from | Nethaji |
| Needs Your Attention lists every waiting initiative; the prototype lists four | Nothing in spec 03 limits it | Nethaji |
| The list's columns fit their content; the prototype fixes their widths and opens the row from anywhere | Only the name is the button in a real table; the row is not | The Designer |
| The Home subtitle and the tile labels use the body text colour, as the prototype does | Spec 01 5.7 item 6 recolours the prototype's muted text to the muted token; the prototype's own Home subtitle and tile labels are the body text colour. This build follows the prototype. It needs a ruling | Nethaji |
| **Capabilities** is the number of nodes at levels 1 to 4 in the stored map (118 for SWIFT PTW); **Deliverables** reads Not recorded until M8 | HOM-06 lists open items only and decision E said so; you asked for the prototype's card, so I added them. The definition of "capability" is mine and is open for the spec | Nethaji (spec 03 HOM-06 and section 6) |
| The shell around Home is as M1 built it: **Help** is a button in the top bar (the prototype: a tab on the right edge), (note of 23 Nov 2026: the account menu has since moved to the foot of the rail, UIR-09 to UIR-11) the **account** is a menu in the top bar (the prototype adds a name block at the foot of the rail), the Home item in the rail has an icon (the prototype: none), the user is "LU" (the prototype: "KN") | Spec 01 FND-01 and FND-04 and the Designer's M1 review of 21 Nov; the prototype's name block shows a person, and the product has one local user | Nethaji and the Designer |

## 4. New or changed components that need the Designer (catalogue entries exist for each)

`PhaseBar` (and the **new colour `sky`**, #B5D4F4, the prototype's fifth phase colour, proposed), `RowButton`, `NameButton`, `Columns`, the plain `Chip`, the borderless dots `KebabMenu`, `EmptyState` (dashed, no title), `DataTable` (rounded, bold header), `ProgressStrip` (prototype look), `StatTile`, `Card` (roomy, editing), `InitiativeCard`, large and small `Heading`, `Field` with a hidden label, `EvidenceBlock` with the stored "Not recorded" word.

## 5. How it is kept honest

- Every new component is in the catalogue in each of its states, and a test fails if one is missing.
- The style check allows the five phase colours as bare fills in the phase bar's own stylesheet only; the same fill anywhere else still needs a text colour and an allowed pair (three tests).
- Tests for the layout, the card's three counts, the legend, the attention panel, the hidden labels and the keyboard flow.
- The visual match itself is **not** automated: only the Designer's check can sign it off.

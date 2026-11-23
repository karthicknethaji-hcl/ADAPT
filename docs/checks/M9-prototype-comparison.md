# M9 prototype comparison

**Date:** 23 Nov 2026 | **Opened in the built-in browser at 1440 x 960 (and 1280 x 720, and 720 x 480 for 200% zoom).** M9 draws no new screen and no new component. This file lists what M9 changed that a person could see, and the one component M9 touched that the prototype draws (the Roles and RACI matrix), with sizes measured from the page.

**Rules that force a difference:** the numbering of M5 to M8: RD-1 controls 44 px, RD-2 real labels, RD-3 text 12 px, RD-4 nearest token, RD-5 "Not recorded", RD-6 the badges, RD-7 tokens only. M9 adds one: **FND-17** (WCAG 2.2 AA: keyboard operation, a visible focus ring).

## Screens opened

Every screen of the milestone was opened on both initiatives, at 1440 x 960: Home (cards and list, with 2 and with 202 initiatives), New Initiative (refused, offline), Overview, Frame, Discover (Process Map: Swimlane, Control Points, Handovers; Roles and RACI: Matrix, Roles, Rules and Conflicts; Map vs Evidence; Gaps and Questions), Design and Validate, Deliverables, Decide, Deliver, and the catalogue. No screen could not be opened. Every menu, dialog and inline form of these screens was **not** re-opened by M9: no code of any of them changed, and M5 to M8 opened them.

## What changed that can be seen

| # | Difference from the prototype | Reason | Seen |
|---|---|---|---|
| 1 | A screen whose body scrolls and holds nothing to focus (for example Deliver) shows a 2 px purple ring inside its body when a keyboard reaches it. The prototype draws none: it has no keyboard stops. | FND-17: a stop must show where it is. The ring is the app's own (`--border-width-focus`, `--color-purple`), drawn inside because the frame cuts off an outer ring. | Deliver, reference initiative, Tab to the body; screenshot read by eye |
| 2 | None for the matrix, the avatar button or anything else: they look as before. | The grid role, the single tab stop, the account button's name and the lookup maps change what a keyboard and a screen reader meet and how fast the matrix answers, not what is drawn. | below |

## The matrix, measured (reference initiative, 111 rows by 24 roles, 1440 x 960)

| Part | Prototype | Measured | Note |
|---|---|---|---|
| Step column | 280 px (the prototype's `rlab`) | 280 px | same |
| Header and Step column fixed while the rest scrolls | `position: sticky` on both | sticky on both | same |
| Permit Type column | a plain column, never a switcher (DIS-24) | 72 px, text | same as M6 |
| Role header | 52 px, two-line names | 149 px with the longest BASF role names wrapped | the M6a question "header height with long role names" is still open for the Designer; not changed by M9 |
| Row height | 60 px minimum | 79 px with the longest step labels | content, as M6 |
| Cell button | 96 px by the row | 95 x 78 px | the 1 px hairline |
| Text | 13 px in the prototype, off the scale | 14 px | RD-4, as M6 |
| Selection | tint and a 2 px outline on the chosen cell | unchanged | |
| Order of the page: header, tabs, toolbar, coverage bar, matrix, legend, Refine dock, Approve foot, Details panel | as in `05-roles-matrix.png` | the same order (screenshot at 1440 x 960 read against the prototype's) | |

At 1280 x 720 the matrix window is 983 x 247 px, and **603 x 203 px with the Details panel open** (about three rows); that is the Designer's M6a question, still open.

## Questions for the Designer, from M9 (none changed)

1. The fit-gap filter chips on Design are one row that does not wrap: at 200% zoom the last chip is 30 px past the edge of the screen body (the body scrolls sideways, so it can be reached). Wrap, or leave?
2. The Fit-Gap tab of a live initiative has a heading level jump (h3 under the page's h1). Which level should it be?
3. Home counts "Open Items 49" (stored) and says "computed: Not recorded", while the Gaps and Questions tab lists 65 (the 49 and 16 computed by code). Should Home count the computed items for the reference too?

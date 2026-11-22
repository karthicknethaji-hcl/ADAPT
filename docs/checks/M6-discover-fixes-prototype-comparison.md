# M6 Discover fixes: prototype comparison

Branch `m6-discover-fixes`, 23 Nov 2026. These are fixes to Discover (M6) raised by Nethaji on 22 Nov 2026 from four screenshots. The reference screens are `docs/prototype/screens/` for Discover, Roles and RACI and Gaps and Questions (see `docs/prototype/README.md`). Opened in the built-in browser at 1440 wide, against the real initiative (Version 0.4 draft, 568 rules).

## What was opened

| Screen or state | Opened | How |
|---|---|---|
| Roles and RACI, Matrix, scrolled 200 px | Yes | Real initiative; corner cell, Step cells measured |
| Roles and RACI, Rules and Conflicts | Yes | 568 rules, header row, count, Requirement column, tick boxes |
| Gaps and Questions with the "not extracted" note | Not opened live | The real initiative has roles extracted, so it sends no note. Covered by the unit test `DIS-34, FND-05` and the catalogue entry; the toast itself is the same Toast component the Fit-Gap run uses |
| Bulk send, confirm dialog, sent state | Not opened live | The running backend predates the new route and was not restarted here. Covered by backend tests (service, HTTP, loopback guard) and the unit tests `DIS-28` through the real routes with the findings API stubbed |

## Measured values (1440 wide)

| What | Measured |
|---|---|
| Matrix, corner "Step" cell after scrolling the rows 200 px | top 0 of the scroll box, `z-index` 3, is the element at its centre; Step cells below are `z-index` 2 |
| Rules view header row: view switch, search, Rule type, Must-Have | one row, all at the same top, each 44 px high, row 69 px high |
| Rules table top edge | 315 px from the top of the page (the filter bar that used to sit between header and table is gone) |
| Count | "568 of 568 rules" inside the Rules heading line, as a status |
| Tick box target | 44 x 44 px |
| Same header row with the Details panel open (card 780 wide) | two rows, 121 px high: view switch and search on the first, the two filters (168 px each) on the second. The view switch alone is about 310 px, and the line is 22 px short of holding all four. This is not worse than before (the filter bar was a separate row at every width); it is listed, not hidden |

## Differences from the prototype, each with its reason

| # | Difference | Reason |
|---|---|---|
| 1 | Rules and Conflicts: the filters are in the card header beside the search box, not in a second bar under it; "n of N rules" is beside the "Rules" heading | Requested by Nethaji, 22 Nov 2026 (screenshot 3): the table is the focus. The prototype draws the Fit-Gap filter bar as its own row; this view had been given the same bar |
| 2 | Rules table: a tick-box column in front, "Select All Shown (n not sent)", "Send Selected to Requirements" and a Requirement column ("Sent: REQ-n" or "Not sent") | Requested by Nethaji (screenshot 3 and his note on sent state). The prototype draws none of these. Designed on the usual practice: a header box that shows a dash when only some are ticked; 44 px targets (rule: minimum control height); a sent state in words, not colour alone (rule: meaning is never colour alone); a confirm before a send that cannot be undone from this screen (FND-05); a sent row cannot be ticked. Designer approval for this deviation is still to be asked |
| 3 | Gaps and Questions: the "not extracted" notice is a toast (amber, "warning"; the banner was blue "info"), not an inline banner, and is not shown again once shown (remembered in this browser per initiative) | Requested by Nethaji (screenshot 1), including "once dismissed, do not bring it back". The 10 second hide and the Dismiss button are the existing Toast component (`ToastProvider.tsx`, FND-05's toast), not new behaviour. Side effect to decide on, not hidden: after the toast is gone nothing on screen says why no Role Gap or Role Conflict item is listed |
| 4 | Matrix: the "Step" corner cell is one layer above the Step cells (new token `--z-sticky-corner`, 3) | A defect, not a design choice: the prototype's header and Step column are both fixed (DIS-21; the `RaciMatrix` header says so) and the Step cells painted over the header. jsdom cannot test a layer: the live measurement above is the evidence |
| 5 | Rules table, details of difference 2: the Requirement column is second (after Rule), "Sent: REQ-n" is a blue chip and "Not sent" a neutral one; a selection line beside the heading shows "n selected" (and "m hidden by the filters"), "Clear Selection", and "Select All Shown (n not sent)" while nothing is selected; the header box repeats select-all | The same request. Position: where the eye lands first, so the answer to "was this sent" needs no scrolling. Chip colours follow the chip meaning rule (blue information, neutral not recorded) and every state carries words |
| 6 | New library parts: `DataTable` `selection` (tick column) with `TickBox`, `FilterBar` `embedded`, token `--z-sticky-corner`, each with catalogue entries (DataTable: three tick states; FilterBar: embedded) | Rule: a pattern the prototype lacks is built as a library component with its catalogue entry, never a stand-in. The token is marked proposed like its neighbours. Designer approval: not yet asked |
| 7 | The confirm dialog before a bulk send ("Send n rules to Requirements?", cannot be undone from this screen) | FND-05 (confirm before an action that cannot be undone). Not opened live (backend restart); covered by the unit test |

## Not changed

Everything else on these screens, including the Matrix summary, Stated Only, Needs Review, Review Next, the Roles view, the Details panel and Refine, is as before and as approved.

# M9 UI refinements: prototype comparison (23 Nov 2026)

Every visible difference from the prototype that these changes introduce, with its reason, and the values measured in the browser. Source of the requests: Nethaji, 23 Nov 2026, consolidated in `docs/change-requests/2026-11-23-ui-refinements-consolidated-spec.md` (UIR-01 to UIR-14). Measured in the built-in browser at 1440 x 960 on the reference initiative (SWIFT PTW), branch `m9-ui-refinements`. Designer approval is still needed for the first four rows.

## Differences, each with its reason

| # | Screen and region | Prototype | Now | Reason |
|---|---|---|---|---|
| 1 | Frame header | Status chip beside the title "Frame" | No chip in the header; the chip is beside "Capability Map", before the counts | Nethaji's instruction; spec 01 FND-03 changed (UIR-04) |
| 2 | Discover findings, Design fit-gap | Status chip beside the phase title | Chip at the right end of the tab strip, on the line the tabs take | Nethaji's instruction; no height added, in line with his 22 Nov rule that nothing sits above the Process Map card (UIR-04, B2) |
| 3 | Left rail | "Navigation" label over Home; Home below the header; initiative caption; no dividers; no user card | Home and the toggle in one row; divider; no label; no caption; divider before Deliverables; user card at the foot | Nethaji's before and after image of 23 Nov (UIR-06 to UIR-09). This replaces the earlier instruction to keep the rail as built |
| 4 | Top bar | Avatar menu at the right | No avatar; Help only | Nethaji's instruction; the rail card is the one account control (UIR-11) |
| 5 | Frame, confirmed | A teal box "Baseline confirmed. Version 0.1 is frozen. A later change creates version 0.2 and lists what depends on it as stale." stays on the page | No box; a toast that closes in 10 s or on Dismiss | Nethaji's instruction (UIR-01, UIR-02) |
| 6 | Frame, amber note, confirmed | Opens "Baseline confirmed." | Opens "This map is a hypothesis." (generated) or "Supplied model, imported as given." (supplied) | UIR-02: the confirmation is said once, in the toast and the chip |
| 7 | Roles matrix | Two legend lines under the matrix | A Key button at the right end of the coverage strip that opens a popover | Nethaji's instruction, option A (UIR-14) |
| 8 | Home card and list, Overview, Deliverables, Decide, Deliver | "BASF-confidential working data; not hosted." | Not shown | Nethaji's instruction; spec 10 REF-10 changed (UIR-13). The downloads keep the marking |
| 9 | Capability Map PDF, page 1 | A bordered state band | A "State" line in the facts | Nethaji's instruction (UIR-05) |

## Measured values

| What | Value |
|---|---|
| Rail width expanded, collapsed | 232 px, 56 px |
| Rail top row | 44 px high; Home 163 x 44 at the left; toggle 44 x 44 at the right |
| Divider under the top row | 1 px, 215 px wide (the rail's inner width) |
| Rail groups with an initiative | Overview to Deliver (6 links), 1 divider, Deliverables (1 link); 2 dividers in all |
| User card expanded | 215 x 55 px, grey `surface` background, radius 8 px; avatar 36 px, purple, full radius; name 14 px bold; role 12 px muted; no overflow |
| User menu expanded | Opens above the card: panel 279 x 251 px, bottom edge 4 px above the card |
| Rail collapsed | Toggle (44 x 44) above Home (39 x 44); card 39 x 44 showing "KN" only; menu opens to the right of the card with the bottoms level |
| Rail on a 700 px window | 56 px wide, no toggle, top row is Home alone, card is the initials circle |
| Navigation name | "Main" with no initiative; "Main, SWIFT PTW" with one |
| Account controls | 1 in the rail, 0 in the top bar, on all seven screens opened |
| Frame chip | "Map to Confirm", then "Baseline Version 0.1", beside the h2 "Capability Map" on the same row; header holds no chip |
| Frame confirm toast | Present 1.5 s after the press, with Dismiss; gone after 10.5 s; no green box; foot says "Baseline version 0.1 is frozen." |
| Discover tab strip | 45 px high (unchanged); chip "In Progress" at x 1337 to 1416, on the strip's line |
| Roles matrix | Key button 86 x 44 px; strip 38 px before and 61 px after; table area 472 px before and 497 px after (+25 px); legend text gone |
| Key popover | 358 x 504 px, below the button, takes focus; lists the four letters, three looks, three flags and the evidence hint |
| "BASF-confidential" text | Absent on Home, Overview, Deliverables, Decide, Deliver, Frame, Discover |

## Opened, and not opened

Opened and measured: Home (cards), Frame (review and confirmed), Discover findings (Process Map and Roles and RACI, Key closed and open), the user menu expanded, collapsed and on a narrow window, Overview, Deliverables, Decide, Deliver.

**Not opened in the browser:** the Design fit-gap step with its chip (a fit-gap run, which needs live AI or a stored state, is not available for the reference initiative); Home in List view (the same `EntryNotice` as the card, covered by `HomeScreen.test.tsx`). The chip on the Design strip is covered by `DesignPage.test.tsx` and the catalogue. The Designer should look at it once a Design state exists.

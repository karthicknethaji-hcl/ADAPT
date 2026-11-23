# M9 UI refinements: prototype comparison (23 Nov 2026)

Every visible difference from the prototype that these changes introduce, with its reason, and the values measured in the browser. Source of the requests: Nethaji, 23 Nov 2026, consolidated in `docs/change-requests/2026-11-23-ui-refinements-consolidated-spec.md` (UIR-01 to UIR-14). Measured in the built-in browser at 1440 x 960 on the reference initiative (SWIFT PTW), branch `m9-ui-refinements`. Designer approval is still needed for the first four rows.

## Differences, each with its reason

| # | Screen and region | Prototype | Now | Reason |
|---|---|---|---|---|
| 1 | Frame header | Status chip beside the title "Frame" | No chip in the header; the chip is beside "Capability Map", before the counts | Nethaji's instruction; spec 01 FND-03 changed (UIR-04) |
| 2 | Discover findings, Design fit-gap | Status chip beside the phase title | Chip at the right end of the tab strip, on the line the tabs take | Nethaji's instruction; no height added, in line with his 22 Nov rule that nothing sits above the Process Map card (UIR-04, B2) |
| 3 | Left rail, top | "Navigation" label with the toggle; Home on its own line below; the initiative name as a caption | Home and the toggle in one row; a divider under it; no label; no caption (the name is in the breadcrumb and in the navigation's accessible name) | Nethaji's before and after image of 23 Nov (UIR-06, UIR-07). This replaces the earlier instruction to keep the rail as built |
| 3a | Left rail, user card | A flat card at the foot with a rule above it: initials circle, name, role, chevron (`08-account-menu.png`) | The same parts on a light grey rounded card, no rule above it; the menu has Profile, Settings, Sign Out (the prototype: Profile, Preferences, Restart Prototype, Sign Out) | Nethaji's image of 23 Nov (UIR-09); Restart Prototype is removed by spec 08 USR-02. The prototype's divider above Deliverables is kept (UIR-08) |
| 4 | Top bar | Avatar menu at the right | No avatar; Help only | Nethaji's instruction; the rail card is the one account control (UIR-11) |
| 4a | Screens with no artefact yet: Frame Describe and Generate, Discover Assess, Design Target and Documents | A status chip ("In Progress") in the phase header | No chip: there is nothing yet for it to describe; the steps show progress | UIR-04 (decision 2 of the plan) |
| 5 | Frame, confirmed | A teal box "Baseline confirmed. Version 0.1 is frozen. A later change creates version 0.2 and lists what depends on it as stale." stays on the page | No box; a toast that closes in 10 s or on Dismiss | Nethaji's instruction (UIR-01, UIR-02) |
| 6 | Frame, amber note, confirmed | Opens "Baseline confirmed." | Opens "This map is a hypothesis." (generated) or "Supplied model, imported as given." (supplied) | UIR-02: the confirmation is said once, in the toast and the chip |
| 7 | Roles matrix | Two legend lines under the matrix | A Key button at the end of the toolbar row that opens a popover; letters and flags also explain themselves on hover | Nethaji's instruction, option A; the placement and the tooltips were approved on 23 Nov after a mock-up (UIR-14) |
| 8 | Home card and list, Overview, Deliverables, Decide, Deliver | "BASF-confidential working data; not hosted." | Not shown | Nethaji's instruction; spec 10 REF-10 changed (UIR-13). The downloads keep the marking |
| 9 | Capability Map PDF, page 1 | A bordered state band | A "State" line in the facts. The not-validated caution for a hypothesis or supplied map is now a plain line among the facts and no longer a box, so it is less prominent | Nethaji's instruction (UIR-05). The wording is unchanged and no page reads as validated; whether the caution needs more weight is for the Designer |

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
| Roles matrix | Key button 86 x 44 px in the toolbar row; strip 38 px (unchanged); table area 472 px before, 497 px with the Key in the strip, **520 px with the Key in the toolbar row (+48 px)**; legend text gone; tooltips on letters and flags present |
| Key popover | 358 x 504 px, below the button, takes focus; lists the four letters, three looks, three flags and the evidence hint |
| "BASF-confidential" text | Absent on Home, Overview, Deliverables, Decide, Deliver, Frame, Discover |

## Opened, and not opened

Opened and measured: Home (cards), Frame (review and confirmed), Discover findings (Process Map and Roles and RACI, Key closed and open), the user menu expanded, collapsed and on a narrow window, Overview, Deliverables, Decide, Deliver.

**Re-measured after the review fixes (1440 x 960):** pressing the toggle leaves the same button focused; the collapsed rail draws the toggle (44 x 44 at y 60) above Home (39 x 44 at y 112) with both dividers and the card as a 39 x 44 circle; the expanded card's accessible name is "KN Karthick Nethaji Discovery consultant" with no label attribute; the collapsed card is named "Account menu for Karthick Nethaji KN".

**Fixed after review, before sign-off:** the rail toggle keeps keyboard focus when pressed; the expanded card is named by its initials, name and role; the Key popover scrolls inside a short window and Tab walks it; the note a person closed during review shows once more on the frozen baseline.

**Not opened in the browser:** the Design fit-gap step with its chip (a fit-gap run, which needs live AI or a stored state, is not available for the reference initiative); Home in List view (the same `EntryNotice` as the card, covered by `HomeScreen.test.tsx`). The chip on the Design strip is covered by `DesignPage.test.tsx` and the catalogue. The Designer should look at it once a Design state exists.

## Design fit-gap chip: opened live on a synthetic initiative (23 Nov 2026)

The step that could not be opened before was opened with a live run on a synthetic initiative (invented equipment-loan documents, no BASF material, `LIVE_AI_ON_REFERENCE_DATA` off): Frame import, baseline, two documents, live analysis, live role and rule extraction, seven rules sent to requirements, a typed target and one product sheet, a live fit-gap, then Confirm Fit-Gap in the browser at 1440 x 960. Thirteen live calls in all (the call log of the run).

| Check | Measured |
|---|---|
| Header of the Design phase bar | "Design and Validate", the three steps, Download. No chip |
| Fit-Gap tab, open | Chip "In Progress", purple, at x 1338 to 1416, y 114, 78 x 20 px, on the tab strip's line; strip 45 px (no height added) |
| Requirements tab, open | The same chip in the same place |
| After Confirm Fit-Gap | Toast "Fit-gap confirmed. Version 0.1 is frozen." with Dismiss; gone after 10.5 s; chip "Confirmed, Version 0.1" in the green chip style, on both tabs; no status box on the page; foot shows Open Version 0.2 and Continue to Decide |
| Chip group name | "State of the fit-gap" |

One run was interrupted by the test setup itself (the backend process was stopped during the first analysis); the app marked it "interrupted, retryable" and a retry completed. No live call had been made by then.

# M2 manual visual and accessibility checklist: Home and the reference initiative

**For:** the Designer (sign-off) and Nethaji. **Browser:** Microsoft Edge, the installed one. **Why manual:** no automated visual comparison exists. jsdom has no layout, so the automated tests cannot see colour contrast, a focus ring, or whether a screen matches the prototype. The automated checks that do run are listed at the end so nobody assumes more than they prove.

**Nothing below is signed off.** Every Result cell and the sign-off table are blank on purpose.

**How to run it**
1. Start the backend from `backend/`: `..\.venv\Scripts\python.exe -m app`. The first start loads the SWIFT PTW reference initiative from `engagements/basf-ptw/` (a few seconds; Home shows the step it is on).
2. Start the frontend from `frontend/`: `npm run dev`.
3. Open `http://localhost:5173/` in Edge (not `127.0.0.1`: a rename or delete from that address is refused by the guard).
4. Compare with the prototype screens `docs/prototype/screens/03-home-*.png`. Differences the specs ask for are listed in section 4, so a difference there is expected.
5. To see more than one initiative, make some synthetic ones in a **separate** folder and point the app at it (the script refuses `data/`):

```powershell
.venv\Scripts\python.exe scripts\dev\seed_synthetic_initiatives.py --target C:\temp\bs-demo-data
```

Then stop the backend and start it again with `DATA_DIR=C:\temp\bs-demo-data` in `.env`. The synthetic initiatives carry the Synthetic badge. **The Synthetic badge is proposed and not yet approved (section 3).** Remove the line from `.env` afterwards.

Mark each row Pass, Fail (say what) or Not applicable. A Fail is a finding for the next session, not a reason to edit a spec.

## 1. Home screens against the prototype

| # | Check | Result |
|---|---|---|
| 1.1 | **Cards** (`03-home-cards.png`): the 26 px title and line with New Initiative at the right; below them two columns, the three counts and the Where They Are bar at the left and Needs Your Attention at the right (as tall as each other); then the filter row; then the cards. Compare size by size with `M2-home-prototype-comparison.md`. | |
| 1.2 | **List** (`03-home-list.png`): Name, Industry, Progress, Updated, Open Items and the actions menu, as a table. | |
| 1.3 | **Card menu** (`03-home-card-menu.png`): Rename and Delete. | |
| 1.4 | **Rename** (`03-home-rename.png`): the card is replaced by a box with Save and Cancel; Escape cancels; focus returns to the card. | |
| 1.5 | **Delete dialog** (`03-home-delete-dialog.png`): the title names the initiative, the text says what is removed and that it cannot be undone, focus starts on Cancel. | |
| 1.6 | **Empty** (`03-home-empty.png`): to see it, start the app with `DEMO_DATA_DIR` pointing at an empty folder and a new `DATA_DIR`. A banner also says the reference file was not found and where to place it. | |
| 1.7 | **No match** (`03-home-no-match.png`): type text that matches nothing. The message is the spec's words and Clear Search and Filter clears both. | |
| 1.8 | **First start**: while the reference data loads, a banner names the step ("Step 3 of 7: Building the records."). It disappears by itself and the SWIFT PTW card appears. | |

## 2. The reference initiative (spec 10, REF-05, REF-10; story H6)

| # | Check | Result |
|---|---|---|
| 2.1 | The SWIFT PTW card carries the **Reference run** badge and no handling line (removed 23 Nov 2026, REF-10, UIR-13), Industry Manufacturing, Phase Discover, Open items 49, and "Next: Confirm the baseline". | |
| 2.2 | Its progress strip shows Frame as a **hollow segment with a solid teal edge**, Discover as the taller purple segment, and the other three hollow with a dashed edge. Hover or screen reader: "Frame: Supplied (imported), not confirmed". | |
| 2.3 | It is listed in Needs Your Attention, naming "Confirm the baseline". | |
| 2.4 | Its menu: Rename and Delete are greyed, and each says "The reference initiative cannot be renamed or deleted." Arrow keys still reach them; Enter does nothing. | |
| 2.5 | Open it: Overview opens as a page that says "Built in milestone M8", carries the Reference run badge and the handling line, and the rail and the breadcrumb name SWIFT PTW. Try Frame, Discover, Design and Validate, Decide, Deliver and Deliverables from the rail: each says which milestone builds it and keeps the badge. | |
| 2.6 | The counts: Initiatives, Deliverables Generated reads **Not recorded** (nothing counts deliverables until M8), Open Items. With a synthetic initiative whose count is not recorded, the Open Items label says "from N of M initiatives". | |

## 3. Components and states that need the Designer (FND-23, FND-21)

These exist in the catalogue and are used by Home. Approve each, or say what to change.

| # | Item | Why | Approved |
|---|---|---|---|
| 3.1 | **ProgressStrip, the supplied state** (hollow, solid teal edge) | The reference initiative's Frame is "Supplied (imported), not confirmed" (change request, section 4.3). The look is **proposed**. | |
| 3.2 | **Badge, the synthetic kind** (amber, "Synthetic") | Ruling H: a synthetic initiative is badged Synthetic, never Reference run. **Proposed.** | |
| 3.3 | **InitiativeCard, the notice slot** | Carries the handling line and, if a load did not match, "Could not be fully loaded" and the differences. | |
| 3.4 | **Not built, a stand-in used until approved** (gap 11): a skeleton card (a "Loading initiatives" banner after 400 ms), an unreadable-initiative card (a warning banner with the folder and reason), (the "Where They Are" bar is built now). | The prototype draws them; the inventory has no such components. | |
| 3.5 | **TextInput takes a ref** | So the rename form can put the cursor in the box. No visual change. | |
| 3.6 | **EvidenceBlock, the stored word "Not recorded"** (a neutral chip in Basis, Confidence and Provenance; a blank Source and Location read Not recorded) | An imported unit holds the word where the file states nothing (change request gap 18). New catalogue state: "Imported, the file states nothing". | |
| 3.7 | **The Home components rebuilt to the prototype**: `PhaseBar` and the `sky` colour, `RowButton`, `NameButton`, `Columns`, the plain `Chip` (industry), the borderless horizontal-dots `KebabMenu`, `EmptyState` (dashed, with no title), `DataTable` (rounded, bold header), `ProgressStrip`, `StatTile`, `InitiativeCard`, the large page title (26 px, Home only). | Nethaji asked for Home to look as the prototype does. Each has a catalogue entry in every state. | |

## 4. Differences from the prototype that the specs or the rules ask for

| # | Difference | Source | Accept |
|---|---|---|---|
| 4.1 | A blank reads **Not recorded**, where the prototype says "None" or "No open items". | Spec 01 FND-06 | |
| 4.2 | The card shows **Capabilities, Open Items and Deliverables**, as the prototype does. Capabilities is the number of nodes at levels 1 to 4 in the stored map; Deliverables reads Not recorded until M8. (Spec 03 HOM-06 lists open items only, and the first build followed it; Nethaji asked for the prototype's card.) | Nethaji, 21 Nov | |
| 4.3 | **Search, Phase and Sort by look as the prototype's** (a placeholder, the value) and keep a real label for screen readers, out of sight. | Spec 01 FND-17 | |
| 4.4 | The card says "Phase 2 of 5, Discover" under the strip, as the prototype does ("All phases complete" when all five are done). | Prototype | |
| 4.5 | **Where They Are** is the prototype's stacked bar with its legend. The five colours are the prototype's; the fifth (`sky`, #B5D4F4) is a new token, proposed. | Prototype; gap 11 | |
| 4.6 | A total made from fewer initiatives than there are says so in its label. | Change request gap 15 | |
| 4.7 | "Sample" is **Reference run**; there is no "Restart Prototype". | Spec 01 FND-07 | |
| 4.8 | The page title is navy 22 px, as the Designer set on 21 Nov. | M1 review | |
| 4.9 | The buttons in Needs Your Attention are **named with what is needed** ("Open SWIFT PTW: Confirm the baseline") for a screen reader; the words on screen are unchanged. | Review finding: two buttons were both called "SWIFT PTW" | |

## 5. Keyboard, zoom and motion

| # | Check | Result |
|---|---|---|
| 5.1 | Everything on Home can be done without a mouse: search, the selects, the view switch (it announces pressed or not pressed), open a card, the menu with arrow keys, rename, delete. | |
| 5.2 | After a **rename** focus is on the renamed card. After a **delete**, **Dismiss** (the "That did not work" banner), **Retry** and **Clear Search and Filter**, focus is somewhere sensible (the page title; the search box for Clear), never lost to the top of the page. | |
| 5.5 | Open `/initiatives/ini-00000001/overview` while the reference data is still loading (first start): the page says "Opening the initiative" and opens by itself, never "Page not found". | |
| 5.3 | Navigating from Home to an initiative moves focus to the new page's title. | |
| 5.4 | Zoom 200 and 400 percent: no page-wide sideways scroll; the List scrolls inside its own box. | |

## 6. Network (FND-16, non-negotiable 7)

| # | Check | Result |
|---|---|---|
| 6.1 | Edge DevTools, Network, reload `http://localhost:5173/`. Every request goes to `localhost:5173`, including `/api/actor` and `/api/initiatives`. Nothing goes to another host. | |
| 6.2 | Stop the backend and reload: Home says "The initiatives could not be loaded", names why, and offers Retry. Start the backend and press Retry: the list appears. | |

## Sign-off

| Role | Name | Date | Decision (Pass / Pass with findings / Fail) | Findings |
|---|---|---|---|---|
| Designer | | | | |
| Nethaji (PM) | | | | |

## What the automated checks already prove (so this list is not repeated by hand)

- Every Home story H1 to H6 and requirement HOM-01 to HOM-14, through the real routes with the backend stubbed: the counts and what a total is made from, Where They Are, Needs Your Attention, search, filter, sort, Cards and List, rename and delete with their refusals, the reference initiative's badge and disabled actions, waiting, failing, the reference load with named steps, a missing or changed file, an incomplete load, and a folder that could not be read (`HomeScreen.test.tsx`, `HomeStates.test.tsx`, `homeModel.test.ts`).
- Each screen of an initiative has one level-one heading, names the initiative, carries the right badge, and names the milestone that builds it (`InitiativeRoutes.test.tsx`).
- The pages pass axe-core as whole pages in the cards, list, empty, error, rename and initiative states.
- A toast raised under an open confirm dialog is announced (the toast region sits outside the inert page; `Toast.test.tsx`). No Home action can raise one while a dialog is open, so there is nothing to check by hand.
- Not proven by any test: focus ring visibility, real colour contrast on screen, fidelity to the prototype, behaviour in a screen reader, and layout at 200 and 400 percent zoom. That is what this checklist is for.

# M1b manual visual and accessibility checklist

**For:** the Designer (sign-off) and Nethaji. **Browser:** Microsoft Edge, the installed one (156.x or later; version 157.0.4341.60 was installed on the build laptop on 21 Nov 2026). **Why manual:** no automated visual comparison exists in M1. jsdom has no layout, so the automated tests cannot see colour contrast or whether a focus ring is visible, and nothing compares the screens with the prototype pixel by pixel. The automated checks that do run are listed at the end so nobody assumes more than they prove.

**How to run it**
1. Start the backend: from `backend/`, `..\.venv\Scripts\python.exe -m app`.
2. Start the frontend: from `frontend/`, `npm run dev`.
3. Open `http://localhost:5173/` and `http://localhost:5173/catalogue` in Edge.
4. Compare with the prototype screens in `docs/prototype/screens/` (`03-home-*`, `08-account-menu.png`) and the live prototype link in `docs/prototype/README.md`. The catalogue content is synthetic and labelled Illustrative.

Mark each row Pass, Fail (say what) or Not applicable. A Fail is a finding for the next session, not a reason to edit a spec.

## 1. Focus ring (spec 01 FND-17, section 5.2 finding 3)

| # | Check | Result |
|---|---|---|
| 1.1 | Press Tab from the top of Home. Focus moves to the skip link, which appears at the top left, then through Help, the account button, the rail toggle and Home. Every stop shows a 2 px purple ring with a 2 px gap, on a white and on a tinted background. | |
| 1.2 | On the catalogue page, Tab through every Button variant, Chip-free controls, the Field inputs, the Select, the segmented control, the Tabs and the Menus. Every stop is visible. | |
| 1.3 | Toasts (catalogue, Toast): the Undo and Dismiss buttons sit on the navy toast and show a **white** ring. | |
| 1.4 | The menu items show a ring and a tinted fill when focused by arrow key. | |
| 1.5 | Open the delete dialog (catalogue, ConfirmDialog). Focus starts on Cancel. Tab and Shift+Tab never leave the dialog. Escape closes it and focus returns to the button that opened it. | |

| 1.6 | Open Help with the mouse, then with Enter on the keyboard. Focus lands in the panel. Escape closes it and focus returns to the Help button. | |
| 1.11 | On the navy top bar, the product link and Help show a **white** focus ring (the avatar left the top bar on 23 Nov 2026, UIR-11). The content area and the Help panel show no outline when the page places focus there. | |
| 1.7 | In the rail, the active item is distinguishable without colour: it is bold and has a purple edge. | |
| 1.8 | Go from Home to another address (the catalogue, then back, with the browser's Back). After each move focus is on the new page's title, not lost to the top of the page. | |
| 1.9 | Open a delete dialog on a card, confirm it, and watch where focus goes: to the page content, never to nowhere. Click the dialog's own text, then press Escape: it closes. | |
| 1.10 | While a dialog is open, Tab never reaches anything behind it, and a screen reader's virtual cursor stays in the dialog. | |

## 2. Contrast (FND-17, section 5.2)

The pairs are proven from the token values by `contrast.test.ts`. This is the check that the screen actually uses them.

| # | Check | Result |
|---|---|---|
| 2.1 | Body text, muted text and the "Not recorded" italic read clearly on white and on the grey surface. | |
| 2.2 | Every chip reads clearly. Chip text is the dark grey Text colour, not black: **a visible difference from the prototype** (change request, item 5). Note whether you accept it. | |
| 2.3 | The amber chip: the border is amber, the text is the dark grey Text colour (amber never carries text). | |
| 2.4 | Input and Select borders are visible against white (control border, 3:1 or better). | |
| 2.5 | Windows High Contrast: turn it on (Settings, Accessibility, Contrast themes). Buttons, inputs, menus, the focus ring and the progress strip segments stay visible. | |
| 2.6 | The progress strip: done, current and not started differ by more than colour (solid teal, taller solid purple, hollow dashed). In Windows High Contrast the current segment is still the tallest. | |
| 2.7 | Toast (catalogue, Toast): a toast with no Undo goes after about six seconds, waits while the pointer is over it or focus is inside it, and starts again when it leaves. | |

## 3. Visual fidelity to the approved prototype

| # | Check | Result |
|---|---|---|
| 3.1 | Top bar: a solid navy bar with the product name in white at the left and Help in white at the right, no avatar, and no divider line. (The avatar moved to the user card at the foot of the rail on 23 Nov 2026, UIR-11; `08-account-menu.png` still draws it at the top.) | |
| 3.2 | Rail (changed 23 Nov 2026, UIR-06 to UIR-12): 232 px wide, collapses to 56 px. Home at the left of the top row with the icon-only toggle at the right (hover shows "Collapse navigation"), a divider under the row, no "Navigation" label, no initiative caption; with an initiative: Overview to Deliver, a second divider, Deliverables; the user card at the foot. Collapsed: the toggle above Home, same items in the same order, the card is the initials circle. Pressing the toggle keeps keyboard focus on it (catalogue, Rail). | |
| 3.3 | Account menu (the user card at the foot of the rail): initials, name and role on the card; the menu opens above it (beside it when the rail is collapsed) with the name, then Profile, Settings and Sign Out, each greyed with "Not available in this version". There is no Restart Prototype. | |
| 3.4 | Type: DM Sans, sizes 12, 14, 16, 18, 22, 26 only. The smallest text (12 px) is readable. Page titles are 22 px, sections 16 and sub-sections 14, as in the prototype (changed after the first review: titles were 26). | |
| 3.5 | Radii: 4, 8 and 12 px and the pill. Controls are at least 44 px high. | |
| 3.6 | Cards and chips: compare the InitiativeCard states with `03-home-cards.png` (layout, badge position, "Next:" line). Differences are expected where the spec changed the prototype: "Sample" is now "Reference run". | |
| 3.8 | The page title (level-one heading) is navy, as in the prototype, and 22 px. Section headings stay in the dark Text colour. (Navy chosen by Nethaji on 21 Nov.) | |
| 3.7 | The tokens marked proposed (amber tint, green tint, purple border, the whole spacing scale) look right. Say whether to confirm or change them in `tokens.json`. | |

## 3b. Components that spec 01 section 5.5 does not name (FND-23: Designer approval)

These are used already and are in the catalogue. Approve each, or say what to change.

| # | Component | Why it exists | Approved |
|---|---|---|---|
| 3b.1 | Badge (Reference run, Live, Illustrative) | FND-07 and FND-08 need one component for the three badges | |
| 3b.2 | Value (Not recorded) | FND-06 needs one place that decides what a blank looks like | |
| 3b.3 | Text, Heading | Type scale in one place | |
| 3b.4 | Stack, Cluster, Grid | The only place an inline style is allowed (FND-24) | |
| 3b.5 | PageHeader | Page title, description, badges and the one primary action | |
| 3b.6 | ReviewActions and EvidenceBlock (display only) | Accept, Edit, Reject, Reset Review, Comment and the evidence fields, ready for M5 | |
| 3b.7 | The chip colours chosen for Live (blue), Illustrative (amber), Confidence Medium (blue) and Provenance Edited and Manual (blue) | Spec 01 section 5.3 has no entry for them | |

## 4. Keyboard, zoom and motion

| # | Check | Result |
|---|---|---|
| 4.1 | Everything on Home, the catalogue and the menus can be done without a mouse. Arrow keys move in menus and tabs; Escape closes a menu. | |
| 4.2 | Browser zoom 200 percent and then 400 percent (a window of 1280 px or wider): no content is lost, there is no horizontal scrolling of the page except inside a wide table's own box, and the rail stays usable. At and below 800 CSS px the rail stays collapsed with no toggle, and Help opens as a drawer over the page. Built from the breakpoint-narrow token; the build laptop's check at 400 px wide found no sideways scroll on Home or the catalogue. | |
| 4.4 | A wide table (catalogue, DataTable, narrow the window): it scrolls inside its own box, the box takes a Tab stop, and arrow keys scroll it. | |
| 4.3 | Turn on "Reduce motion" in Windows. The card hover shadow does not animate. | |

## 5. Privacy and network (FND-16, non-negotiable 7)

| # | Check | Result |
|---|---|---|
| 5.1 | Open Edge DevTools, Network tab, reload `http://localhost:5173/`. Every request goes to `localhost:5173` (including the fonts). Nothing goes to another host. | |
| 5.2 | The Network tab shows `/api/actor` answered 200 with the local user. Stop the backend and reload: the user card shows a person icon and "Account", the account menu says why and offers Retry, and the page still works. Start the backend and press Retry: the initials appear. | |

## Sign-off

| Role | Name | Date | Decision (Pass / Pass with findings / Fail) | Findings |
|---|---|---|---|---|
| Designer | | | | |
| Nethaji (PM) | | | | |

## What the automated checks already prove (so this list is not repeated by hand)

- Every colour pair a rule sets (text on background, border on background) is in `tokens.json` `allowedPairs`, and each listed pair meets 4.5:1 (text) or 3:1 (control border). Amber is in no text pair (`contrast.test.ts`, `style-check.mjs`). That a component puts the right pair in the right place is for the Designer's visual check.
- No raw colour (in any property), size (including negative), radius, font size, line height, font weight, duration, shadow, z-index, media width, custom property, `var()` fallback, inline style, inline icon or external address in feature code (`scripts/style-check.mjs`, ESLint). It reads flat CSS only (a nested rule is refused), looks at the text of strings and CSS, and cannot see a value built at run time or a class name given by a spread prop. A control's border must be a control-border colour; text-only rules are checked for the text colour but not for the background they land on.
- Each component in the catalogue renders in the states listed in `REQUIRED_STATES` in `CataloguePage.test.tsx` (a state deleted from an entry fails that test), with real names, roles and keyboard behaviour, and passes axe-core except colour contrast. Loading, Partial and Stale states are not in the library: they belong to the screens that fetch data (M2 to M4).
- The built HTML and CSS name no network address, and the fonts are bundled (`npm run build` runs `scripts/check-built.mjs`, which is part of the gate).
- Not proven by any test: focus ring visibility, real colour contrast on screen, fidelity to the prototype, behaviour in a screen reader, and layout at 200 and 400 percent zoom. That is what this checklist is for.

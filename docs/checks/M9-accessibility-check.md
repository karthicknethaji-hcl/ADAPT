# M9 accessibility check

**Date:** 23 Nov 2026 | **Standard:** WCAG 2.2 AA (spec 01 FND-17; spec 09 section 4.3 accepts a manual review where tooling is missing) | **No screen reader was used.** Nothing here shows how the product sounds in NVDA, JAWS or VoiceOver: the names, roles and states are what axe and the tests read from the page.

## 1. How it was checked

1. **axe in the test runner (jsdom):** every screen has at least one `expectNoAxeViolations` call in its tests. A new test (`routeCoverage.test.ts`) reads the routes from `App.tsx` and fails when a routed screen has none. Colour contrast is switched off in jsdom (no layout), so contrast is proven from the token values (`ui/tokens/contrast.test.ts`) and, new in M9, in a real browser (below).
2. **axe in a real browser, with contrast:** proved to work with no new dependency and no network call. The page fetches `axe-core` (already a dev dependency) from the Vite dev server (`/node_modules/axe-core/axe.min.js`) and runs it with the WCAG 2.0, 2.1 and 2.2 A and AA tags and the best-practice rules, on the page as rendered at 1440 x 960. Both initiatives were walked: the reference (SWIFT PTW) and the live one. Counts only below; no page text left the browser.
3. **State matrix** (`docs/checks/M9-state-matrix.md`, from `scripts/eval/state_matrix.py`): for each module, how many test mentions name each state of spec 01 section 5.4. No cell is empty without a reason; four were empty and are now covered or explained (Deliverables badge and approved row got tests).
4. **Real keyboard, in the browser:** the Tab order of the Roles and RACI tab, the arrow keys in the matrix, and 200% zoom (an emulated 720 x 480 window for a 1440 x 960 page). Reduced motion: read from the CSS only (see 5).

## 2. Real-browser axe results (1440 x 960)

| Screen | Violations | Could not decide ("incomplete") |
|---|---|---|
| Home, New Initiative, Overview, Deliverables, Decide, Deliver (reference) | none (one experimental rule, see 3) | Deliverables: `th-has-data-cells` (group rows of the grouped table); Deliver: `aria-prohibited-attr` |
| Frame (both), Design (both) | none | none |
| Discover, reference: Process Map (Swimlane, Control Points, Handovers), Roles and RACI (Matrix, Roles, Rules and Conflicts), Map vs Evidence, Gaps and Questions | none | Swimlane: `color-contrast` on 20 elements (a layer of flow lines overlaps the cards, so axe cannot read the background) |
| Home, Overview, Deliverables, Decide, Deliver, Frame (live initiative, run again after the speed fix) | none | Deliverables: `color-contrast` on one sticky table header cell (axe could not read its background), `th-has-data-cells`; Deliver: `aria-prohibited-attr` |
| Design (live initiative) | `heading-order`: an h3 follows an h1 (the first run on the live initiative also showed `page-has-heading-one` while the Overview was still loading, 2 s at that time; it does not appear now that the read takes 0.2 s) | none |
| Catalogue | landmark and heading rules fire by construction (it previews a top bar, a rail and a panel on a page that has them; the jsdom test exempts the same rules) | `aria-valid-attr-value` 7, `th-has-data-cells` 1 |

**No colour contrast failure on any screen opened.** The only places axe could not compute contrast are the swimlane cards (flow lines overlap them); the card text is black on white, so the pair is 21:1 by the token values.

## 3. Found and fixed (no visible change)

| Finding | Fix | Test |
|---|---|---|
| The RACI matrix had about 2,700 tab stops (listed by M6a for M9) | an ARIA data grid with one tab stop: arrows, Home, End, Ctrl+Home, Ctrl+End, Page Up, Page Down; Enter and Space choose; Review Next and Details unchanged. The scroll box is no longer a tab stop of its own. Real browser: 1 tab stop of 2,799 buttons; Tab order checked (toolbar, search, filters, Review Next, the matrix once, Refine, Approve). | `RaciMatrix.keyboard.test.tsx`, 16 tests, written first (15 failed before the change) |
| The Deliver screen (and any screen body that scrolls and holds nothing to focus) was a scrolling region a keyboard could not reach (axe `scrollable-region-focusable`) | the screen body becomes a tab stop only while it scrolls and holds nothing focusable. The first version drew its focus ring outside the body, where the frame cut it off (seen in the browser: focus was on the body and no ring showed); the ring is now drawn inside, same 2 px purple | `ScreenFrame.test.tsx`, 4 tests; the ring itself was checked by eye in the browser (jsdom has no layout) |
| The account button's name was "Account menu for Local user (LU)": axe reads "(LU)" in brackets as a different word from the visible "LU" (WCAG 2.5.3 Label in Name) | "Account menu for Local user LU" | existing shell tests (they match the start of the name) |

## 4. Found and not changed (listed, with the reason)

- **Experimental axe rule `label-content-name-mismatch` still fires** on the Needs Your Attention rows of Home ("Open SWIFT PTW: Confirm the baseline" over two stacked lines of text) and on the Refine with AI bar. Each name contains the words of the visible text; the rule compares joined text and is marked experimental by axe. Dropping "Open" from the names would lose what the control does. Not changed.
- **Design (live initiative) heading order:** an h3 sits under the page's h1 with no h2 (the Fit-Gap tab). A heading level is a content decision for the Designer; not changed.
- **`th-has-data-cells`, `aria-prohibited-attr`** are "incomplete": axe could not decide, and nothing in the page is wrong that I could find. Not changed.
- **200% zoom** (720 x 480 for a 1440 x 960 page): no page scrolls sideways on Home, New Initiative, Overview, Frame, Discover, Design, Deliverables or Decide. On Design the fit-gap filter chips are one row 663 px wide inside a body 664 px wide that starts further right: the last chip ("Not Evidenced") is 30 px past the edge and reachable only by scrolling the body sideways. The chips do not wrap. That is a layout choice for the Designer (wrapping changes the look at narrow widths only); not changed.
- **The matrix window at 1280 x 720 with the Details panel open** is 603 x 203 px (see the scale check, section 5). The M6a question to the Designer, still open.

## 5. What was not covered

- **No screen reader** (see the top).
- **A keyboard-only walk of every screen** was not done by hand. It is covered by the tests that drive each screen with the keyboard (menus, dialogs that trap and restore focus, the grid), by axe, and by the real Tab and arrow checks on the busiest screen (Roles and RACI). A person should do the other screens once.
- **Reduced motion:** `ui/global.css` switches off animation, transition and smooth scrolling under `prefers-reduced-motion: reduce` for every element. I could not switch the preference on in the built-in browser, so this is read from the CSS, not observed.
- **Focus ring at a true 100%:** the built-in pane scales the page in screenshots, so the ring was not judged by eye (the M5 record says the same). The token (2 px, `--border-width-focus`) is checked by the style check.
- **A hidden pane:** the built-in browser's pane was hidden during this work, so frame timing is throttled; all measures use timers and DOM observers, not animation frames.

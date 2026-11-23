# UI refinements, 23 Nov 2026: consolidated change spec ("spec of specs")

**Status:** requirements agreed with Nethaji in chat on 23 Nov 2026. **Nothing is built.** Build starts only when Nethaji says "approved". Branch for the build: `m9-hardening` (three untracked test files already there are left alone).
**Purpose:** one place that says what is to be implemented, why, where, and how it is verified. If this file and a chat message disagree, ask.
**Labels:** [F] fact stated by Nethaji in chat | [P] proposal by Claude that Nethaji accepted | [A] assumption, listed in section 9 for confirmation.
**Requirement IDs:** `UIR-nn` are new and local to this file. Commits name the UIR ID and the spec ID it changes.

---

## 1. Register of changes

### Group A: Frame, toasts and status chips

**UIR-01 Baseline confirmation is a toast only (Frame).** [F]
- Remove the green banner "Baseline confirmed. Version 0.1 is frozen. A later change creates version 0.2 and lists what depends on it as stale." that shows whenever a map is confirmed (`MapReview.tsx`, the `confirmed ? <Banner variant="success">` block).
- The toast raised on confirm stays: "Baseline confirmed. Version 0.1 is frozen." It goes after 10 seconds or on Dismiss.
- The sentence "A later change creates version 0.2 and lists what depends on it as stale" no longer appears on screen. It stays in the Frame help text [F, answer 4].
- The foot ("Baseline version 0.1 is frozen.") and the chip (UIR-04) stay.

**UIR-02 One rule for transient messages across the product.** [F: "uniform across the application"; P: the rule]
- A message about something that **just happened** is a toast: one at a time, closes itself after 10 seconds (`TOAST_SECONDS`), has Dismiss, pauses while the pointer or focus is on it.
- A **standing condition** or an **error that needs action** stays a banner. Kept as they are: Stale, No baseline, "Version 0.2 is a draft", the red "Nothing was changed" and "could not be loaded" boxes, "Adding files…", Design's "Version 0.1 is confirmed and frozen. Open version 0.2 to change it." on the Target and Documents steps (it explains why the controls are off).
- A toast with an **Undo** button stays until used or dismissed (WCAG 2.2.1). This is deliberate and unchanged.
- Changes that follow from the rule [P, accepted]:
  - Frame's amber note over a confirmed map loses its opening "Baseline confirmed." (`frameModel.ts`, `noteFor`). The hypothesis caution and the framework line stay, and the note stays closable.
  - Frame's "Model added." green box on the import form (`DescribeForm.tsx`) becomes a toast. [A-4]
- Discover ("Process Map baseline approved. Version 0.1 is frozen.") and Design ("Fit-gap confirmed. Version 0.1 is frozen.") already raise toasts. No persistent confirmation box exists there. Verified by audit on 23 Nov.

**UIR-03 Toast behaviour is tested the same way on all three phases.** [P]
- One test per phase that its confirm toast appears, closes by itself after `TOAST_SECONDS`, and closes on Dismiss. A test that no green or success box appears on a later visit to a confirmed Frame, Discover or Design.

**UIR-04 The status chip leaves the phase header and sits beside the artefact it describes.** [F, answers 1 and 2; P: placement in Discover and Design]
- Header (`PhaseBar`): title, steps, Stale chip, Reference run badge and Download only. The `status` chip is no longer drawn there, in any phase.
- Frame: the chip comes after the "Capability Map" heading, before the counts line: `Capability Map [chip] 7 groups, 22 capabilities, 55 sub-capabilities`. It carries every state the header carried: "Map to Confirm", "Version 0.2, Draft", "Baseline Version 0.1". It is shown only once a map exists, so the Describe and Generate screens ("In Progress") have no chip; the steps already show progress. [A-3]
- Discover: the chip ("In Progress" or "Process Map approved, Version 0.1") sits next to the Process Map title, on the Process Map tab only. [A-5]
- Design and Validate: the chip ("In Progress" or "Confirmed, Version 0.1", green when confirmed) sits next to the fit-gap title, on the fit-gap step only. [A-5]
- Chip colour meaning is unchanged (purple in progress, green approved).
- The component is the existing `Chip`. No new library component. The catalogue entries for the phase bar change.

**UIR-05 Capability Map PDF: the state band is removed.** [F: "that box can be removed"; A-1 for scope]
- Page 1 no longer draws the bordered band that repeats "Baseline version 0.1, frozen on …" (`backend/frame/pdf.py`, `_band` and its table).
- The facts line stays: "Version: 0.1 · Baseline · date".
- Recommended scope [A-1]: remove the band only where it repeats the version and state (a confirmed baseline). The not-validated caution and the origin note (Reference run, Live items) are not lost: they move into the facts block, or remain where the band is for Hypothesis, Supplied and Draft states.
- The Excel workbook is unchanged.

### Group B: Left rail and account

**UIR-06 Rail top row.** [F]
- The "Navigation" label is removed.
- Home moves into the top row, on the left, with the collapse toggle on the right of the same row.
- A divider line sits under that row.

**UIR-07 No initiative caption in the rail.** [F; P: accessible name]
- "Initiative: <name>" is removed from the rail.
- The navigation landmark's accessible name becomes "Main, <initiative name>" when an initiative is open, so a screen reader still says which initiative the menu belongs to. [F, answer 5]

**UIR-08 Deliverables is set apart.** [F]
- A second divider sits under Deliver, so Deliverables is its own group. Overview, Frame, Discover, Design and Validate, Decide and Deliver keep their order, icons, wording and active highlight.

**UIR-09 User card at the bottom of the rail.** [F]
- Pinned to the bottom, on a light grey rounded card: a purple initials circle, a bold name, a muted role line and a chevron.
- Clicking it opens a menu **above** the card with **Profile**, **Settings** and **Sign Out**. All three are disabled and each says "Not available in this version". No screen exists behind them. [F, answer 1]

**UIR-10 The local user is Karthick Nethaji.** [F, answer 2]
- Backend actor record (`backend/app/actor.py` and the `Actor` API type): name "Karthick Nethaji", initials "KN", and a new role field "Discovery consultant". The id stays `local`.
- A blank value renders "Not recorded". The values are dummy display values: there is still no sign-in and no user table.

**UIR-11 The top-bar avatar and its menu are removed.** [F, answer 3]
- The rail card is the only account control. Help, the product name and the breadcrumb stay.

**UIR-12 Collapsed rail.** [F, answer 4: "your recommendation is fine"; P: details]
- The collapse toggle stacks above the Home icon. The two dividers stay.
- The user card shrinks to the initials circle. Its menu opens beside it.
- On a narrow screen the rail has no toggle: the top row is Home alone.
- Every item keeps its accessible name when collapsed.

### Group C: Home notice and RACI key

**UIR-13 "BASF-confidential working data; not hosted." is removed from every screen.** [F, 23 Nov]
- Remove it from: the Home card and the Home list view (`EntryNotice`), Overview, Deliverables, Decide and Deliver (the info banners that use `REFERENCE_HANDLING_NOTE`). It is already absent on Frame, Discover and the Process Map.
- Kept: the "Could not be fully loaded" warning (REF-06), and the handling marking in the headers and footers of the Excel and PDF downloads of the reference initiative.
- Spec 10 REF-10 and the "Handling" list in spec 00 are **already updated** (23 Nov) to say so.

**UIR-14 RACI legend becomes a Key button with a popover (option A).** [F]
- Remove the two legend lines under the matrix (`rolesModel.ts` `LEGEND`, `RolesTab.tsx` where it renders). The matrix gets the space: about 55 px, roughly half a row more at 1440 x 960.
- Add a **Key** button (info icon and the word) at the right end of the "Accountable Role Coverage" strip. It adds no height to the strip. Minimum control height 44 px.
- It opens a popover "How to read this matrix" with: the four letters (R Responsible, A Accountable, C Consulted, I Informed); how a letter looks (solid: stated in the source, dashed: inferred, ringed: added by you), drawn with the real chips so they are recognised, not recalled; the three flags (No Role, No A, Joint A) with their meanings taken from the existing flag texts in `rolesModel.ts`; and the line "Select a step or a cell for its evidence."
- Behaviour: opens on click or Enter, closes on Escape, outside click and a second press; focus returns to the button; the popover has a name and is announced. Shown on the Matrix view only, as the legend is today.
- A new library component is added only if `Menu` or `Popover` in `src/ui` cannot hold this content. If so it gets a catalogue entry in every state. [A-6]

---

## 2. Decision log

| # | Decision | By | When |
|---|---|---|---|
| D1 | Confirmation shows as a toast only, 10 s or Dismiss, uniform in Frame, Discover, Design | Nethaji | 23 Nov |
| D2 | All chip states move out of the header | Nethaji | 23 Nov |
| D3 | Uniform across Discover and Design too | Nethaji | 23 Nov |
| D4 | Amber note and other transient messages follow the same rule | Nethaji | 23 Nov |
| D5 | Lost "A later change creates version 0.2…" sentence is fine | Nethaji | 23 Nov |
| D6 | "The proposed changes are good" (the four recommended answers in the earlier plan: all chip states, Frame only versus all phases, amber note, the lost sentence; and decisions 1 to 4 of the plan) | Nethaji | 23 Nov |
| D7 | Rail: Profile, Settings, Sign Out | Nethaji | 23 Nov |
| D8 | Local user is Karthick Nethaji, role "Discovery consultant" | Nethaji | 23 Nov |
| D9 | Top-bar avatar removed | Nethaji | 23 Nov |
| D10 | Collapsed rail as recommended | Nethaji | 23 Nov |
| D11 | Initiative name moves into the nav landmark's accessible name | Nethaji | 23 Nov |
| D12 | Handling line removed from all five places, spec updated directly | Nethaji | 23 Nov |
| D13 | RACI legend: option A (Key button with popover) | Nethaji | 23 Nov |

---

## 3. Spec edits

| Spec ID | Now says | Will say | When |
|---|---|---|---|
| REF-10 (spec 10) | Banner on Home card and screens | Not shown on any screen; downloads keep the marking | **Done 23 Nov** |
| "Handling" list (spec 00, first bullet) | Banner on screen [P] | Superseded note | **Done 23 Nov** |
| FND-01 (spec 01) | Top bar shows product name, breadcrumb and an account menu; Profile, Preferences, Sign Out | Top bar shows product name and breadcrumb (and Help). The account menu is in the rail: Profile, Settings, Sign Out | At build |
| FND-02 (spec 01) | Rail shows Home and, with an initiative, the initiative name, Overview, five phases and Deliverables | Rail shows Home in the top row with the toggle; with an initiative open: Overview, five phases, then a divider and Deliverables. No initiative caption; the name is in the landmark's accessible name. The user card sits at the bottom | At build |
| FND-03 (spec 01) | Phase bar shows title, a status chip, progress strip, Download | Phase bar shows title, progress strip, Stale chip, Reference run badge and Download. The status chip sits beside the artefact heading on its screen | At build |
| FND-05 (spec 01) | A toast confirms an action and offers Undo | Add: it closes after 10 s or on Dismiss; a message about something that just happened is a toast, a standing condition or an error is a banner | At build |
| USR-01 (spec 08) | Avatar menu shows initials and name; Profile, Preferences, Sign Out disabled | The rail's user card shows initials, name and role; Profile, Settings, Sign Out disabled, each "Not available in this version". No account control in the top bar | At build |
| DIS-21 (spec 05) and its principle line | Legend beside the matrix | The key is a button in the coverage strip that opens a popover; no legend text under the matrix | At build |
| FRM-18 and story F5 (spec 04) | "Then the screen says 'Baseline confirmed. Version 0.1 is frozen.'" | "…in a toast" (already satisfied); the chip names the baseline beside the Capability Map heading | At build |
| Capability Map PDF page 1 (spec 07, `M4b-pdf-design-brief.md`) | State band on page 1 | No state band; version, state and date stay in the facts line | At build |
| `docs/checks/M2-manual-visual-checklist.md` item 2.1 | Card carries the handling line | Card does not | At build |

Specs are edited by Claude only where this file says so and Nethaji has approved. The two edits marked Done were authorised in chat on 23 Nov.

---

## 4. Where the code changes (best known; the plan step confirms)

| UIR | Files |
|---|---|
| 01, 02, 03 | `frontend/src/screens/Frame/MapReview.tsx`, `frameModel.ts`, `DescribeForm.tsx`; tests `FramePage.test.tsx`, `frameModel.test.ts`; `Toast.test.tsx` and the Discover and Design page tests |
| 04 | `frontend/src/shell/PhaseBar.tsx`; `Frame/FramePhaseBar.tsx`, `Frame/MapReview.tsx`; `Discover/DiscoverPhaseBar.tsx` and the Process Map tab header; `Design/DesignPhaseBar.tsx` and the fit-gap step header; `catalogue/entries/shell.tsx`; `PhaseBar.test.tsx` and the three page tests |
| 05 | `backend/frame/pdf.py`; PDF tests in `tests/backend` |
| 06 to 08, 12 | `frontend/src/shell/Rail.tsx`, `Rail.module.css`; `Rail.test.tsx`, `AppShell.test.tsx`; catalogue entries for the rail |
| 09, 11 | `frontend/src/shell/UserMenu.tsx`, `TopBar.tsx`, `AppShell.tsx`; `TopBar.test.tsx`, a UserMenu test; catalogue entries for the account menu |
| 10 | `backend/app/actor.py`; `frontend/src/api/client.ts` (`Actor`); `useActor.test.tsx`; backend actor test |
| 13 | `frontend/src/screens/Home/EntryNotice.tsx`; `Overview/OverviewPage.tsx`; `Deliverables/DeliverablesPage.tsx`; `Decide/DecidePage.tsx`; `Deliver/DeliverPage.tsx`; tests in `HomeScreen.test.tsx`, `OverviewPage.test.tsx`, `DeliverablesPage.test.tsx`, `InitiativeRoutes.test.tsx` (the lines that expect the note now expect its absence) |
| 14 | `frontend/src/screens/Discover/findings/RolesTab.tsx`, `rolesModel.ts`; a Key popover; catalogue entry; Roles tab tests |

---

## 5. Tests

- Each test names its UIR ID and the spec ID.
- Update every test that expects the removed items: the green banner, the header chip, the Navigation label and initiative caption, the top-bar avatar, the handling line on five screens, the legend text, and the PDF state band.
- New: toast closes after 10 s and on Dismiss in all three phases (UIR-03); no persistent success box on a later visit; chip sits beside the artefact heading in each state and never in the header (UIR-04); rail order, dividers, accessible name with initiative, collapsed layout and narrow layout (UIR-06 to 08, 12); account menu items disabled with the reason, opens above, is the only account control (UIR-09, 11); the actor's name, initials and role and "Not recorded" for blank (UIR-10); no handling line on any of the five screens while the downloads keep it (UIR-13); the Key button opens, closes on Escape, returns focus, and lists letters, basis styles and flags; the legend text is absent (UIR-14); the PDF has no state band and still shows the facts line (UIR-05).
- axe-core on every changed screen and on the catalogue page. Backend: ruff, mypy, pytest; golden tests per the project gate.

---

## 6. Prototype comparison entries (for `docs/checks/M9-prototype-comparison.md`)

Each is a deliberate difference from the prototype. Reason: Nethaji's instruction of 23 Nov 2026 and, for UIR-04, the change to FND-03. Designer approval is still needed for the first three.

1. Status chip beside the artefact heading, not in the phase bar (UIR-04).
2. Rail layout: Home in the top row, no "Navigation" label, no initiative caption, a divider before Deliverables, a user card at the bottom (UIR-06 to 09, 12). This replaces the earlier "keep the rail as built" instruction.
3. Account menu in the rail, none in the top bar (UIR-09, 11).
4. RACI key as a button and popover (UIR-14).
5. No green confirmation box, no handling line on screen (UIR-01, 13).

---

## 7. How it is verified (definition of done)

1. `scripts/check.ps1` passes, including one run with `GOLDEN_REQUIRED=1`.
2. Fidelity, done before any human review: Frame (every stage and state), Discover and Design (the screens that carry the chip, confirmed and not), Home, Overview, Deliverables, Decide, Deliver, the Roles matrix with the Key closed and open, and the rail expanded, collapsed and narrow, each opened in the built-in browser at 1440 x 960. Measured: chip positions, rail widths and row heights, the matrix's visible rows before and after, the user card height. Listed in the comparison document with reasons.
3. `/code-review` and the `code-reviewer` and `spec-conformance` subagents run; findings fixed or listed.
4. Nethaji and the Designer review the comparison, the catalogue page and the changed screens.

---

## 8. Coverage check against what Nethaji raised

| What Nethaji raised (23 Nov) | Covered by |
|---|---|
| Frame: the baseline message shows forever; it should be a toast gone after 10 s or on dismiss | UIR-01 |
| The toast behaviour must be uniform across the application | UIR-02, 03 |
| PDF of the capability map repeats the baseline version in a highlighted box; remove it | UIR-05 |
| Chip belongs after the capability map, not beside "Frame"; the green box is not needed | UIR-04, 01 |
| All chip states move; none in the header | UIR-04 |
| Uniform across Discover and Design too | UIR-04, 02, 03 |
| Uniform toast behaviour wherever a toast is used, including the amber note | UIR-02 |
| Lost "A later change…" sentence is fine | UIR-01 |
| Left panel: Navigation label removed, Home in the top row with the toggle | UIR-06 |
| Left panel: divider under the top row and before Deliverables | UIR-06, 08 |
| Left panel: initiative caption removed | UIR-07 |
| Left panel: user card at the bottom with initials, name, role, menu | UIR-09 |
| Menu items: Profile, Settings, Sign Out | UIR-09 |
| Use Nethaji's name, not "Local user" | UIR-10 |
| Remove the top-bar avatar | UIR-11 |
| Collapsed rail as recommended | UIR-12 |
| Screen-reader name for the initiative | UIR-07 |
| Remove "BASF-confidential working data; not hosted." from the Home card and all four screens; update the spec | UIR-13 (spec edits done) |
| RACI legend frees table space; Key button with popover | UIR-14 |
| One consolidated spec | this file |
| Do not build until approved | Status line; section 10 |

---

## 9. Assumptions and open items

- **A-1 The PDF.** Screenshot 2 of the first message was a copy of screenshot 1, so the PDF box was not seen. The scope in UIR-05 (remove the band where it repeats the version and state; keep the not-validated caution and the origin note) is Claude's recommendation. Confirm, or say "remove the whole band".
- **A-2 Prior plan decision 3** (what the PDF band carries besides the version) was answered by "the proposed changes are good", which Claude reads as accepting the recommendation in A-1.
- **A-3 Frame chip on Describe and Generate.** "In Progress" has no map heading, so no chip is shown there.
- **A-4 "Model added." as a toast.** It reports the result of a file check on the import form and carries a summary line ("The counts match the totals declared in the file."). It becomes a toast with the same words. Confirm it is not wanted as a standing result beside the file.
- **A-5 Chip placement in Discover and Design.** No prototype screenshot shows it. The mock-up on 23 Nov is indicative. Exact position is settled at the fidelity step and approved by the Designer.
- **A-6 Popover component.** Uses `Menu` or `Popover` from `src/ui` if they fit; otherwise a new library component with a catalogue entry.
- **O-1 Tooltips on matrix chips and flags.** Suggested, not answered. Not built unless approved.
- **O-2 Key opens by itself on a first visit.** Suggested, not answered. Not built unless approved.
- **O-3 Personal name in committed code.** The actor record is in the local repository with no remote. Confirm that is acceptable, or the values can come from `.env` instead.
- **O-4 Memory.** The note "keep the left rail as built" is superseded by UIR-06 to 12 and will be updated when the build starts.

---

## 10. Build order proposed (after approval)

1. Messages and chips: UIR-01 to 04 (frontend). Commit per phase.
2. PDF: UIR-05 (backend).
3. Rail and account: UIR-06 to 12 (frontend, with the actor in the backend).
4. Handling line and RACI key: UIR-13, 14.
5. Spec edits listed "At build", the comparison document, the catalogue entries, then the checks in section 7.

Nothing starts before Nethaji's explicit "approved".

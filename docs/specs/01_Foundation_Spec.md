# 01 Foundation Spec: Blueprint Studio

**Version:** 0.2 draft for review | **Date:** 20 Nov 2026 | **Owner:** Nethaji | **Status:** Not approved

**Changes from v0.1:** added the design-system approach (how components stay uniform), the component inventory from the prototype and how each is carried forward, requirements FND-18 to FND-25, story S-F8, and corrected the control-contrast finding (controls pass; see 5.2).

**Labels:** [F] fact from a named source | [P] proposal | [U] unknown

**Numbering:** the file number is an ID, not the build order. The order to read and build in is in `README_Execution_Order.md` (and 09, section 4.1).

## 0. Sources and gaps

**Sources used**
- Prototype: artifact "Blueprint Studio: happy-path design prototype", `project/Main.dc.html`, read from its link, including the Roles and RACI update [F]
- Solution document v0.5 and the decisions in it [F]
- Seed docs 05, 06, 07, 09 (stage loop, pattern labels, unit schema, journey) [F]
- Contrast ratios, class counts, inline-style counts and the type and radius values, all computed from the prototype file `Main.dc.html` on 20 Nov [F: computed]

**Not available or not checked**
- I read the prototype's code and did not run it in a browser, so interaction details are marked [U] where the code does not settle them.
- The prototype says rejected, stale and error states "come next" [F: its design note]. This spec defines them.
- No prompts, no KPI values, no Method-layer decision (D3).

## 1. Problem and users

**Problem [P].** Many screens across five phases will be built from separate specs. Without one shared rule set, each module will show provenance, blanks, badges and errors differently, and a reviewer cannot trust what they see.

**User [F: solution doc].** One HCLTech consultant on a guided path, working locally. Reviewers and BAs doing evidence-heavy work, so the design favours scanning, comparison and confident decisions over decoration.

**Outcome.** Any unit on any screen shows where it came from, how sure the product is, who touched it, and whether a script verified it, in the same place and the same words.

| Leading indicator the app can record | Baseline |
|---|---|
| Share of units that carry source, location, basis, confidence, provenance and verification status | [U], measured by the app |
| Count of "not recorded" fields on screen (never replaced by a placeholder) | [U] |

## 2. Fixed, open, and who decides

| Item | Status | Decider |
|---|---|---|
| Left-rail shell, phase bar, right-hand panel, tabs, toasts, confirm dialog | Fixed: as in the approved prototype [F] | Nethaji |
| Unit fields and lifecycle | Fixed fields [F: project principles]; lifecycle values proposed [P: seed doc 05] | Nethaji |
| Profile, Settings and Sign Out visible but not actionable | Fixed [F: chat] | Nethaji |
| Where output-pattern chips (Deterministic, Gen AI, Augmented, Agentic) appear | **Open** (D3, Method layer) | Nethaji |
| Chip colour meaning (green, amber, red, blue, purple, neutral) | Variants exist [F]; meaning proposed [P] in 5.3 | Nethaji, Designer |
| Fonts bundled locally | Proposed [P] | Nethaji |
| Control border contrast | Current controls pass [F: 5.2]; re-check any new control | Designer |
| Design-system approach (5.6) | **Proposed**, Option 2 | Nethaji |
| Type and radius scales (5.7) | **Proposed** normalisation | Nethaji, Designer |

## 3. Requirements

Every requirement traces to the problem in section 1. Stories in section 4 carry the acceptance criteria.

**Shell and navigation**
- **FND-01** The top bar shows the product name, a breadcrumb (Blueprint Studio, then the initiative name when one is open) and Help. It has no account control: the account menu is the user card at the foot of the left rail (FND-02). There is no Sign Out screen and no "Restart Prototype" [F: chat; changed 23 Nov 2026, UIR-11: the avatar left the top bar].
- **FND-02** The left rail has Home in its top row, at the left, with the collapse toggle at the right of the same row, and a divider under the row. There is no "Navigation" label. With an initiative open it then shows Overview and the five phases (Frame, Discover, Design and Validate, Decide, Deliver), a second divider, and Deliverables. The initiative's name is not drawn in the rail: it is in the breadcrumb and in the accessible name of the navigation ("Main, <initiative name>"). A user card sits at the foot (USR-01). The rail collapses to a mini rail that keeps the same order, with the toggle stacked above Home and the user card shrunk to its initials circle [F: prototype; changed 23 Nov 2026 on Nethaji's instruction, UIR-06 to UIR-12].
- **FND-03** A phase bar shows the phase title, the steps of that phase, the Reference run badge where the content has one, and a Download control where the screen has downloadable output. It does not show a status chip: the chip (for example "Baseline Version 0.1") sits beside the heading of the artefact it describes: after "Capability Map" on Frame, and at the right end of the tab strip on the Discover findings and the Design fit-gap screens [F: prototype; changed 23 Nov 2026 on Nethaji's instruction, UIR-04].
- **FND-04** One right-hand panel serves Help, Refine with AI and Evidence, one at a time, with a label naming the mode [F: prototype].
- **FND-05** A toast confirms an action and offers Undo where undo exists. A toast without Undo closes by itself after ten seconds and has a Dismiss button; one with Undo stays until used or dismissed. A message about something that just happened is a toast; a standing condition or an error that needs action is a banner. The same holds on every screen, so a confirmation such as "Baseline confirmed" is never left standing on the page. A confirm dialog guards every delete and states what is removed and whether it can be undone [F: prototype; changed 23 Nov 2026, UIR-01 to UIR-03].

**Honest data**
- **FND-06** A field with no recorded value shows "Not recorded". The UI never shows 0, 0%, a dash, or an example value in its place [F: project principles].
- **FND-07** Replayed content carries a **Reference run** badge, on every screen that shows it and on the initiative card on Home. Content made by a model call carries **no badge**: the Live badge was removed on 21 Nov 2026 on Nethaji's instruction (M4 decision 49), put back at initiative level in the M9 hardening run, and removed again on 23 Nov 2026 on his instruction. The downloads still say Live in the Excel About sheet and the PDF facts where content is live. The prototype's "Sample" chip becomes "Reference run" [P].
- **FND-08** Content created from synthetic or illustrative data says so ("Illustrative", "Upcoming in a Future Release") as the prototype already does for Decide and Deliver [F].

**Units and review**
- **FND-09** Every unit stores the fields in section 6 and shows source, location, basis, confidence, provenance and verification status in the Evidence panel [F: project principles; P: field list from seed doc 07].
- **FND-10** A unit that fails its verifier is rejected, listed with the reason, and never repaired automatically [F: project principles].
- **FND-11** Review actions are Accept, Edit, Reject, Reset and Comment. An edit needs a reason and keeps the original in history. A rejected unit stays visible and stops counting [F: prototype].
- **FND-12** Where a unit has no source statement, it shows "Not stated in source" and, if a person added it, the reason they gave [F: prototype].

**States**
- **FND-13** Every module screen defines: empty, loading, partial, error, rejected, stale, approved, Reference run, Live (see 5.4).

**Persistence and environment**
- **FND-14** All data is JSON files plus an uploads folder on local disk, behind a repository interface. The backend binds to 127.0.0.1. There is no login and no user table; a single implicit local user is recorded on every change [F: chat; P: mechanics].
- **FND-15** Writes are atomic (write to a temporary file, then rename) so a crash cannot leave a half-written file [P].
- **FND-16** Fonts and icons load from the app itself, with no third-party network call [P].

**Accessibility**
- **FND-17** WCAG 2.2 AA: keyboard operation, a visible focus ring, labels not placeholders, and no meaning carried by colour alone [F: project principles].

**Design system and uniformity** (see 5.5 to 5.7)
- **FND-18** Colours, type sizes, spacing, radii, shadows and the focus ring are defined once, in a tokens file. A generated stylesheet exposes them as CSS variables [P].
- **FND-19** Feature code uses no raw hex colour, no raw font size and no raw radius. It uses tokens only [P].
- **FND-20** Every shared pattern in the inventory (5.5) is one component in one library. Modules compose those components and do not restyle them [P].
- **FND-21** A component catalogue page shows every component in every state, and is the reference for review [P].
- **FND-22** Tabular data (sources, fit-gap lines, requirements, the RACI matrix) uses a semantic table or grid component. The prototype has no `<table>` elements and builds rows from divs [F: counted], which a screen reader cannot navigate as a table.
- **FND-23** Each module spec lists the components it uses from the inventory. A component not in the inventory needs a catalogue entry and Designer approval before use [P].
- **FND-24** Inline styles are limited to layout values passed as component props. The prototype has 440 inline style attributes [F: counted] and the product must not carry them over [P].
- **FND-25** Icons come from one icon component and one set. The prototype has 28 inline SVGs [F: counted].

## 4. Stories (Gherkin)

Each story has at most five scenarios. DoR = Definition of Ready.

### S-F1 Navigate the shell (FND-01 to FND-05)
```
Given the app is open with no initiative selected
When the page loads
Then the left rail shows Home only
And the account menu (the user card at the foot of the rail) lists Profile, Settings and Sign Out as disabled

Given an initiative is open
When I view the left rail
Then I see Overview, Frame, Discover, Design and Validate, Decide, Deliver and Deliverables in that order

Given the left rail is expanded
When I collapse it
Then the mini rail shows the same items in the same order with accessible names

Given I click a disabled account item
Then nothing opens
And the item explains "Not available in this version"
```
**DoR:** Ready.

### S-F2 Honest blanks (FND-06, FND-08)
```
Given a field has no recorded value
When the screen renders
Then it shows "Not recorded"
And it does not show 0, 0% or an example value

Given Decide shows the business case template
When I view cost and benefits
Then each shows "Not recorded"
And the page is labelled "Upcoming in a Future Release"
```
**DoR:** Ready.

### S-F3 Reference run and Live badges (FND-07)
```
Given an initiative loaded from the reference data
When I open any of its screens
Then the screen shows the Reference run badge

Given I generate a capability map with a model call
When the result renders
Then the screen shows no badge (the Live badge was removed on 23 Nov 2026), and not Reference run

Given a live step fails and I switch to the reference initiative
Then no Live badge is shown anywhere, and Reference run stays on replayed content
```
**DoR:** Ready. The badge placement is proposed in the phase bar [P].

### S-F4 Unit provenance and evidence (FND-09, FND-10, FND-12)
```
Given a step extracted from a document
When I select it
Then the Evidence panel shows source ID, location, basis, confidence, provenance and verification status

Given a model proposes a step whose quote is not found on the cited page
When the verifier runs
Then the unit is rejected
And it appears in a rejected list with the reason
And it is not edited by the product

Given a step added by me
Then the panel shows "Not stated in source" and my reason
```
**DoR:** **Not ready for the verifier scenario:** the verifier library and prompts are "to be specified" [F: seed doc 00]. Ready for the display scenarios.

### S-F5 Review actions (FND-11)
```
Given a proposed unit
When I choose Edit and enter a reason
Then the edit is saved
And the original proposal stays in history

Given a unit
When I choose Reject
Then it stays visible, marked rejected
And it no longer counts toward coverage

Given I rejected a unit
When I choose Reset Review
Then it returns to "Not reviewed"
```
**DoR:** Ready.

### S-F6 Local persistence (FND-14, FND-15)
```
Given I create an initiative and close the app
When I reopen it
Then the initiative is still there

Given a write is interrupted
When the app restarts
Then the previous complete file is intact

Given the backend starts
Then it listens on 127.0.0.1 only
```
**DoR:** Ready.

### S-F7 Waiting and failure (FND-13)
```
Given a step takes longer than 400 milliseconds
When I start it
Then the screen shows progress by stage

Given a model call fails
When the step ends
Then the screen shows what failed and what was kept
And it offers Retry
And nothing is shown as complete
```
**DoR:** Ready. Stage names come from the module specs.

### S-F8 Uniform components (FND-18 to FND-25)
```
Given a developer adds a raw hex colour to feature code
When the style check runs
Then it fails and names the file and the token to use

Given a component exists in the catalogue
When I open the catalogue page
Then I see it in every state defined for it

Given a screen shows the sources list
When a screen reader reads it
Then it is announced as a table with column headers

Given a module needs a pattern that is not in the inventory
When it is proposed
Then it is added to the catalogue and approved by the Designer before the module uses it

Given the same pattern appears on two screens
Then both screens render it from the same component
```
**DoR:** **Partly ready.** The style check and accessibility check can run as static checks. An automated visual comparison needs a browser; whether one can be installed on the non-admin laptop is [U] (seed doc 10, R5). Until confirmed, visual comparison is a manual Designer review against the prototype.

## 5. Design notes

### 5.1 UX laws applied
| Law | Where |
|---|---|
| Jakob's | Left rail, tabs, evidence panel follow familiar patterns [F: prototype] |
| Hick's | One right-hand panel, one mode at a time |
| Doherty threshold | Progress shown if a step exceeds 400 ms |
| Proximity and Common Region | Panels group related fields |
| Von Restorff | One primary action per screen |
| Zeigarnik and Goal-gradient | The progress strip shows unfinished work and remaining steps |
| Tesler's | Verification, counting and versioning run in the system, not by the user |

### 5.2 Tokens [F: prototype CSS; contrast computed]
Font: DM Sans, then system fonts. Licence: SIL Open Font License [F: notice in the prototype file].

| Token | Hex | Contrast on white | Use |
|---|---|---|---|
| Text | #3d3d3a | 10.9 | Body |
| Muted | #6b6b68 | 5.35 (4.94 on #F4F6FA) | Secondary text |
| Navy | #003087 | white on it 11.85 | Brand |
| Purple | #5F1EBE | 8.69 | Primary action, focus ring |
| Deep purple | #411482 | 11.04 on #EEEDFE | Tinted chips |
| Blue | #0F5FDC | 5.69 | Info, links |
| Red | #A32D2D | 7.07 | Rejected, error |
| Teal | #007873 | 5.34 | Verified |
| Amber | #C8870A | **3.03** | Border only |
| Panel border | #D0D5E8 | **1.46** | Decorative panel borders only |
| Control border | #6b6b68 | 5.35 | Inputs |
| Surface, tint | #F4F6FA, #EEEDFE | n/a | Backgrounds |

**Findings**
1. Amber (3.03) must not carry text; it fails 4.5:1. Use deep text colour on the amber tint.
2. Controls pass the 3:1 rule for component boundaries: the input border is #6b6b68 (5.35:1), the secondary button border is purple (8.69:1) and the danger button border is red (7.07:1) [F: CSS]. Only the decorative panel border (1.46) is below 3:1, which is acceptable for a non-interactive container. Re-check any new control.
3. Focus ring is a 2 px purple outline and reduced-motion is honoured [F: prototype].
4. Navy, purple and blue are the Product Studio tokens named in the project brief [F]. Whether the other colours come from Product Studio is [U].

### 5.3 Chips [F: variants; P: meaning]
Variants in the prototype: green, amber, red, blue, purple, neutral (dashed). Proposed meaning, with the label always in text:
| Chip | Meaning |
|---|---|
| Green (teal border) | Verified, accepted, evidenced |
| Amber | Needs review, inferred, low confidence |
| Red | Rejected, failed, unsupported |
| Blue | Information |
| Purple | AI-involved or reference content |
| Neutral dashed | Not recorded, not started |
No chip is colour-only; each has a text label.

### 5.4 States each module must define
| State | Rule |
|---|---|
| Empty | Say what belongs here and the one action to start [F: prototype Home] |
| Loading | Progress by named stage; cancel where safe [F: prototype] |
| Partial | Show what exists, and mark what is missing |
| Error | Name the failure, what was kept, and Retry |
| Rejected | Visible, not counted [F] |
| Stale | An upstream change marks dependents stale and lists them [F: baseline text in prototype] |
| Approved | Frozen version, a later change creates a new version [F: prototype] |
| Reference run, Live | Badge on every screen (FND-07) |

### 5.5 Component inventory and how each is carried forward

**Evidence.** Counts are computed from `Main.dc.html` [F]: 209 CSS classes, 149 buttons, 96 `aria-label` attributes, 28 inline SVGs, 440 inline style attributes, 0 CSS variables, 0 `<table>` elements. The class names below are the prototype's. Where I infer what a class is for from its name, it is marked [U] until read in code review.

| Product component | Prototype evidence [F] | Carry forward |
|---|---|---|
| Button (primary, secondary, tertiary link, danger, pill) | `btn` 20, `btn2` 31, `btnl` 21, `btnd` 5, `pbtn` 9; 44 px minimum height | Carry as is; one component with a variant prop |
| Chip and ID chip | `chip` 55 with variants green, amber, red, blue, purple, neutral; `idchip`, `stepid` 7 | Carry; variant meanings per 5.3; raise the 11 px size to 12 |
| Form field, text, textarea, select, checkbox, radio, pick-or-type | `field` 27, `lbl` 31, `inp` 41; 12 textareas, 16 selects, 3 radios, 4 checkboxes, 2 datalists | Carry; one `Field` wrapper (label, hint, required, error); labels always visible |
| Tag input | `tag`, `tagx`, `tokin`, `tokf` [U]; text "Press Enter to add each one" | Carry as `TagInput` |
| Segmented control | `seg`, `segb`, `segs` (Cards and List; Generate and Import) | Carry |
| File drop zone | `drop` 3; "Browse Files or drop files here" | Carry; add upload progress and error states |
| Page, panel, section heading, two-column | `page` 8, `panel` 15, `sec` 37, `h1` 10, `h2` 25, `h3`, `cols2` 5 | Carry; replace inline widths with props |
| Empty state | `empty` 6 | Carry |
| Cards: initiative, question, option, phase, feature | `icard`, `qcard` 6, `tcard` 3, `pcard` 3, `fcard` [U] | One `Card` base plus variants |
| Left rail and mini rail | `rail`, `rail-mini`, `rail-h`, `ri` 4, `ri-sub`; 232 px and 56 px wide | Carry |
| Phase bar, tabs, progress strip, step dots | `phasebar`, `tabbar`, `tab` 8, `tbtn` 5, `strip`, `sdot` | Carry |
| Right-hand panel | `side` (380 px), `sidehead`, `sidebody`, `sidettl`, `dock` | Carry; one panel, three modes |
| Chat (Refine with AI) | `chat`, `msgs`, `bub` (assistant and user), `chatbar`, `send` | Carry; apply, discard and undo controls are part of the component |
| Menu, menu item, kebab, user menu | `menu` 6, `mi` 8, `mi-danger`, `kebab` 2, `um`, `menu-scrim`; `role=menu` 6 | Carry; add arrow-key navigation [U: whether present] |
| Toast, confirm dialog, banner, stat tile, progress bar | `toast`, `dialog`, `scrim`, `warnb` 6, `stat` 3, `track`, `pbar` 4 | Carry; toast is announced to screen readers (`role=status` exists, 2 uses) |
| Data rows and tables | `qrow` 3, `drow` 2, `rrow` 2, `hrow`; no `<table>` anywhere | **Change:** one `DataTable` with real table or grid semantics (FND-22) |
| Process swimlane | `pm*` classes (`pmb` 10, `pmbox`, `pmcard`, `pmport`, `pmh`) | Carry; lanes and stages come from data, not code |
| RACI matrix and letters | `rcell`, `rlab`, `rhead`, `rl-R`, `rl-A`, `rl-C`, `rl-I`, `rl-inf`, `rl-you`, `rsum` | Carry; solid, dashed and ringed letters; needs the semantic grid |
| Capability tree | `cgrid`, `cpanel`, `cwrap`, `hgrid`, `l2b` [U] | Carry; four levels from data |
| Evidence block, page image, history, legend | `imgph` 2, `hist`, `leg` 2, `prop` [U] | Carry; the placeholder image becomes a rendered page |
| Top bar and avatar | `top`, `brand`, `avatar` | Carry; the avatar menu becomes the user card at the foot of the rail, account items disabled (FND-01, FND-02; changed 23 Nov 2026) |
| Icons | 28 inline SVGs | **Change:** one `Icon` component (FND-25) |

### 5.6 How uniformity is ensured: options and recommendation

**Why this needs a mechanism.** The prototype is not itself a design system. It has 440 inline styles, 12 different corner radii (3 to 31 px), type sizes outside its own scale (13, 17, 18, 28 appear only inline), and no CSS variables [F: counted]. Copying it module by module would copy that drift.

| Option | What it is | Gains | Gives up | Reversibility |
|---|---|---|---|---|
| 0. Do nothing | Each module copies what it needs | No set-up | Drift, as the counts above show | Easy, but cost grows |
| 1. Do less | Port the prototype stylesheet as one global file and rely on convention | Fastest; matches the prototype closely | Raw values remain; inline styles creep back; no check | Easy |
| **2. Tokens, component library, checks, catalogue (recommended)** | Extract tokens once; wrap each inventory pattern as one component; static checks block raw values; a catalogue page shows every state | Uniform by construction, checkable by script, matches the prototype | Set-up effort before modules start | Medium |
| 3. Third-party UI kit themed with the tokens | Adopt an existing component kit | Mature accessibility behaviour | Look may drift from the approved prototype; licence and fit need external verification [U] | Hard |

**Recommendation: Option 2**, built in this order so Home can start without waiting for everything:
1. Extract tokens from the prototype and normalise them (5.7).
2. Build the inventory components the Home screen needs first, then the rest as their modules start.
3. Add the static checks (no raw hex, no raw size, no inline style beyond layout props) and the catalogue page.
4. Designer reviews each module against the prototype link until an automated visual check is possible.

**Enforcement, in order of strength**
1. **Build-time checks:** a style check rejects raw hex and sizes; a lint rule rejects bare `<button>`, `<input>` and `<table>` in feature code [P].
2. **Accessibility check** on the catalogue page and on each screen [P; tooling is [U]].
3. **Module spec checklist (FND-23):** lists the components used.
4. **Claude Code rules:** the design rules go into the repo's `CLAUDE.md` so every build session applies them [P: seed doc 12 has a CLAUDE.md draft].
5. **Designer review** against the prototype link at the end of each module.

**Decision owner:** Nethaji. **What would change it:** if the Monday build window cannot fit the set-up, fall back to Option 1 for the first slice and extract tokens straight after, since the 440 inline styles show how quickly drift starts.

### 5.7 Carry-forward rules and normalisation proposals

1. **The prototype is a visual reference, not code.** It is a design-canvas file; its markup and script are not a build base [F: solution doc 5]. The product re-implements it as React components and keeps the look.
2. **Tokens are extracted once** from the stylesheet colours, then used everywhere.
3. **Type scale [P].** The prototype uses 11, 12, 13, 14, 15, 16, 17, 18, 22, 26 and 28 px. Proposed scale: 12, 14, 16, 18, 22, 26. Nearest-value mapping for the rest. Smallest text is 12 px, so the 11 px chip variant moves up.
4. **Radius scale [P].** The prototype has 12 radii (3, 4, 6, 7, 8, 10, 12, 14, 16, 18, 20, 31). Proposed scale: 4 (small), 8 (panel), 12 (chip and card), full (pill).
5. **Spacing scale** is not yet extracted [U]; the first component build derives it from the CSS gaps and paddings.
6. **Known deviations fixed while carrying:** "Sample" becomes "Reference run"; "Restart Prototype" removed; account items disabled; `.muted` currently has the same colour as body text (#3d3d3a) and is renamed or recoloured to the muted token [F: CSS].
7. **Fidelity check:** each module is compared side by side with the prototype link by the Designer. A pixel comparison is added only if a browser is available [U].

## 6. Unit data model [P: seed doc 07 section 3]

```json
{
  "id": "STEP-0001",
  "kind": "process_step",
  "label": "...",
  "source_id": "S1",
  "location": "p. 6",
  "excerpt": "verbatim text from the source",
  "basis": "Stated",
  "confidence": "High",
  "provenance": "Automated",
  "verification": "verified",
  "review": "not_reviewed",
  "phase": "discover",
  "version": 1,
  "links": [],
  "flags": [],
  "created_by": "prompt:p1.extract_units@v1",
  "reviewed_by": null,
  "reviewed_at": null,
  "history": []
}
```
**Values:** basis Stated or Inferred; confidence High, Medium or Low; provenance Automated, Edited or Manual; verification proposed, verified, vision_spot_check_pending, verified_by_human or rejected [seed doc 05]; review not_reviewed, accepted, edited or rejected.

**Rules [F: seed doc 07]**
- No unit without a source and a location.
- "Not stated in source" is a valid label, not an absence.
- Legal or audit references carry `verify_externally`.
- Inferred units quote the source verb (RACI C and I).
- Question namespaces Q, OQ and RQ become one `clarification` entity with a `namespace` field; BASF answers use typed IDs such as `QA#12`; the BASF "RC" prefix is not reused as an HCLTech prefix.

**Storage layout [P]**
```
data/initiatives/<ini-id>/initiative.json
data/initiatives/<ini-id>/units/<kind>.json
data/initiatives/<ini-id>/uploads/<source-id>_<filename>
data/initiatives/<ini-id>/runs/<run-id>.json
data/logs/llm_calls.jsonl
engagements/basf-ptw/   (reference data, gitignored)
```

## 7. Non-goals
- Authentication, user management, multi-user, hosting, a database (v1 is local and single-user).
- The Method layer and ledger screens (D3 open).
- Any module-specific screen; those are specs 03 to 07.
- Verifier and prompt design; that is spec 02.

## 8. Traceability

| Requirement | Problem or outcome | Story | Source |
|---|---|---|---|
| FND-01 to 05 | Consistent shell | S-F1 | Prototype [F] |
| FND-06, 08 | Never show invented values | S-F2 | Project principles [F] |
| FND-07 | Replay never mistaken for live | S-F3 | Seed doc 09 section 6 [F] |
| FND-09, 10, 12 | Evidence on every unit | S-F4 | Project principles, seed 07 |
| FND-11 | Reviewer stays in control | S-F5 | Prototype [F] |
| FND-13 | Define all states | S-F7 | Project principles [F] |
| FND-14 to 16 | Local, no auth, no database | S-F6 | Chat decision [F] |
| FND-17 | Accessible by default | All | Project principles [F] |
| FND-18 to 25 | One look across the whole product | S-F8 | Prototype counts [F]; options in 5.6 [P] |

## 9. Assumptions and open items

**Assumptions**
- The approved prototype is the Roles and RACI version [F: chat].
- Fonts can be bundled under the OFL.

**Open items**
| Item | Owner |
|---|---|
| D3: where pattern chips appear, and whether a Method view returns | Nethaji |
| Chip meaning table in 5.3 | Nethaji, Designer |
| Spacing scale extraction (5.7) | Designer, Engineer |
| Whether a browser can be installed for visual and accessibility checks | Nethaji |
| Read the [U] class meanings in 5.5 in code review | Designer |
| Verify behaviour in a browser: rail collapse, panel keyboard handling, disabled account items | Engineer |
| Whether the prototype's extra colours come from Product Studio | Nethaji |

## 10. Decisions for you to approve
0. **Design-system approach: Option 2 (5.6)**, and the type and radius scales (5.7).
1. Replace the "Sample" chip with "Reference run" (FND-07).
2. Bundle fonts locally (FND-16).
3. Adopt the chip meaning table (5.3), subject to D3.
4. Adopt the storage layout and atomic writes (section 6, FND-15).

**Status note, 20 Nov:** the decisions in section 10 were taken as accepted when you said "go ahead" after the v0.2 amendments. Please correct me if that was not your intent.

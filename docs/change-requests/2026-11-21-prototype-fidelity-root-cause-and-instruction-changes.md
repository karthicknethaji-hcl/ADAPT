# Change request: why Home was built differently from the prototype, and the instruction changes that stop it recurring

**Date:** 21 Nov 2026 | **Raised by:** Claude Code, at Nethaji's request | **Applies to:** every milestone with a screen (M4 onward most) | **Status:** The instruction changes in section 3 are **made** (they are Claude Code's own instruction files). The spec changes in section 4 are **proposed** and are Nethaji's to make; no spec was edited.

Labels: [F] fact, with its file | [P] proposal | [U] unknown.

## 1. What happened

M2 was built, passed the gate (479 tests, ESLint, tsc, the style check, the build check) and passed two reviewers. Nethaji then opened Home and it looked completely different from the prototype. It was one column where the prototype is two, "Where They Are" was five words where the prototype draws a stacked bar, Needs Your Attention was centred links where the prototype has bordered rows, and the cards were text lines where the prototype has full cards. It took a second pass, after Nethaji's screenshots, to build Home as the prototype shows it (`docs/checks/M2-home-prototype-comparison.md`).

The instructions were not ignored. They were followed, and they were not enough.

## 2. Why: seven causes, heaviest first

**1. Nothing told the builder to build a screen from its screenshot.** [F]
- `CLAUDE.md` called the prototype "a visual reference, not code"; `.claude/rules/design-system.md` said "The look is the approved prototype". Neither says what to do with it: no step names the screenshots, the 1440 x 960 size, or the CSS values.
- `/plan-milestone` told the planner to read CLAUDE.md, the README and the specs. It never mentioned the prototype. The screenshots entered the M2 plan only as a source of **text** (the "None" against "Not recorded" gap, number 16), never as a layout.
- So the plan, the change request and the build were all derived from the spec's words, and the screenshot was consulted for words.

**2. The only fidelity check was a person, at the very end, and it was blank.** [F]
- Definition of done item 6 (CLAUDE.md), spec 01 5.7 item 7, and spec 09 4.3 item 3 all put fidelity in the Designer's review "against the prototype link". The M1 record says that review "has not happened" (line 85) and the M2 sign-off rows are blank.
- The gate cannot see appearance, and I wrote so in both checklists ("Not proven by any test: fidelity to the prototype"). That is the one risk this project cares most about, and it sat on the one step that had not happened. The first person to see the screen was the first to find the problem, at the most expensive moment.

**3. Both reviewers are blind to how a screen looks, and nobody was told to look.** [F]
- `code-reviewer` checks the diff against rules and requirement IDs; its design item is raw hex, restyled components, catalogue entries. `spec-conformance` counts requirement IDs and tests. Neither is told to open a screenshot, and neither can run the app.
- `/review-milestone` was the gate plus those two. The conformance report did say "Not checked: the visual states", and no step existed to own that.
- My own live check at the end of M2 verified values and behaviour (the badge, the strip state, 49 open items). It never compared the page with the prototype, because nothing in my instructions said to.

**4. The layout had no requirement ID, so nothing could fail it.** [F]
- Spec 03 section 2 says "Layout: title, New Initiative action, summary, filters, cards or list. **Fixed: as in the prototype**", in a decision table. The requirements HOM-01 to HOM-14 describe content in words: HOM-03 is "a 'Where They Are' summary: for each phase, how many initiatives are currently in it". Five counts satisfy that sentence.
- CLAUDE.md says every change traces to a requirement ID. A layout with no ID is invisible to traceability and to the conformance matrix. The one place the spec named the layout, no tool read it.

**5. The rules that settle disagreements all lean away from the prototype, and none says who wins on look.** [F]
- "Where the prototype and a spec disagree, the spec wins" (prototype README) was meant for content; it works equally well as a reason to differ on anything.
- "Tokens and library components only", "a component not in the inventory needs a catalogue entry and **Designer approval before use**" and "Home composed from the library" turned a missing component into a **stand-in**. In the M2 change request (gap 11) I replaced the phase bar, the skeleton card and the unreadable card with text and banners "until the Designer approves", and the approval was a text table accepted as "Approve defaults". A table of words gave no way to see what the screen would look like.
- Nearest-token mapping, the 44 px minimum, labels not placeholders, "Not recorded": each is right on its own. Together with the above they made "differ and write it down" the easy road. Recording a difference took the place of approving it.

**6. M1 built the components first, alone, and set the look that Home inherited.** [F]
- Spec 01 5.6 builds "the inventory components the Home screen needs first". M1b made them from the class inventory in 5.5 and the field list of HOM-06, checked only on the catalogue page, where each component is shown alone. The card was a link-style name over text lines, the current progress segment was made taller "so it differs by more than colour", and the rail item bolder; these were logged as "visible differences" (M1 record lines 25 and 38) and the milestone closed.
- In M2 those were "the library", and Home was composed only from it. The catalogue and the tests prove components, never a composition. jsdom has no layout, so 479 green tests described a one-column Home perfectly well.

**7. The prototype link is not usable by Claude, and the files that rely on it assume a person.** [F]
- Spec 09 4.3 and 4.6 and spec 01 5.6 say "against the prototype link". The README says the link may not open for Claude Code. The right asset, the screenshots at 1440 x 960 (`screens/INDEX.md`), was described as "add screenshots here" and a hint, not as the acceptance reference.

**What was mine.** I used the screenshots for text, treated "spec wins" as a general rule, chose stand-ins when the rules made them easy, accepted the M1 look as given, and closed the milestone with the fidelity risk written onto a human checklist. Where I deviated I wrote it down instead of asking. The instruction files made each of those the natural step, which is why they are what is changed.

**A second miss, after the first fix, and what it shows.** Nethaji opened the actions menu in the List view and the panel was cut off and made the table scroll. The panel was drawn inside the table's horizontal-scroll box, which clips it. My comparison had opened every screen the prototype has a picture of, and the prototype has no picture of a list-row menu, so I never opened one. A comparison that covers only what has a screenshot misses everything the screenshots leave out: popovers, dialogs, expandable rows, edge-of-window cases. The review step now says so (section 3, `/review-milestone` and definition of done item 6), and menus are now drawn on the page layer, outside any box that can clip them.

## 3. Instruction changes made (Claude Code's own files)

| File | Change |
|---|---|
| `CLAUDE.md`, How to work | Three new rules: the prototype is the design to match and screenshots are read **for layout** (a spec's silence on layout is no licence; "as in the prototype" is a requirement); **no stand-ins** for anything the prototype draws; **every visible difference is listed with its reason** or it is a defect, and Claude does not choose to deviate but asks |
| `CLAUDE.md`, stack and rule 7 | The prototype is the design to match, region by region; a pattern the prototype draws that the library lacks is built as a library component, never worked around |
| `CLAUDE.md`, definition of done | Item 6 is now a **fidelity check by Claude before any human review**: every screen opened at 1440 x 960 in the built-in browser, compared region by region, sizes measured, a `docs/checks/<milestone>-prototype-comparison.md` written. Item 7: Nethaji and the Designer review that document and the screens, never the first look |
| `.claude/rules/design-system.md` | Rewritten: build from the screenshot first, then fit the library; the list of rules that may force a difference (44 px, contrast, 12 px, labels, "Not recorded", badges, tokens); "nearest token" is a reason, taste is not; a missing component is built in the same milestone |
| `.claude/commands/plan-milestone.md` | New steps: read the prototype for every screen **as a layout**; write a **visual contract** per screen (regions in order, the component for each, each proposed difference with its rule); visual differences are never settled by a default; the contract is part of what is approved |
| `.claude/commands/review-milestone.md` | New step 2, run by Claude: start the app, open every screen at 1440 x 960, compare with the screenshot, **measure** against the prototype's CSS, write the comparison document; an unexplained difference or a missing region is a Major finding; a screen that cannot be opened means the milestone is not done |
| `.claude/agents/spec-conformance.md` | New: "as in the prototype" is a requirement; a **screen-structure** report (regions the prototype draws that the code does not, stand-ins counted as Missing, different column structure); must never write "matches the prototype" for a screen it did not compare |
| `.claude/agents/code-reviewer.md` | Design item adds prototype fidelity: stand-ins, different composition, a difference with no listed reason |
| `docs/prototype/README.md` | "Spec wins" is limited to content, wording and behaviour; the known-differences list is the **whole** list; the screenshots at 1440 x 960 are the acceptance reference, not a hint |

## 4. Spec changes proposed (Nethaji's to make; nothing was edited)

| Spec | Proposed change | Why |
|---|---|---|
| 03, section 2 and each module spec | Turn "Layout: as in the prototype" into a numbered requirement with the regions listed (for Home: HOM-15, the two columns at 1.6 to 1, the counts and Where They Are at the left, Needs Your Attention at the right, then the filter row, then the cards or list). Give every module spec a short **Screens and regions** section naming its prototype screenshots | A requirement with an ID is traced, tested and conformance-checked; a line in a decision table is not |
| 03, HOM-06 and section 6 | The card shows Capabilities, Open Items and Deliverables, and the index has a `capabilities` field | As built on Nethaji's request (build record, decision 8) |
| 01, 5.7 item 6 | Rule on `.muted`: the spec recolours the prototype's muted text to the muted token, but the prototype's Home subtitle and tile labels are the body text colour. This session the Home subtitle and tile labels follow the prototype. Decide which wins, and say it | A real conflict between spec and prototype, found while comparing |
| 01, 5.5 | Add the patterns the first inventory missed: the Where They Are bar, the row button, the two-column summary layout | The inventory gave `pbar` one word in a row with the toast, so a stacked bar was never a deliverable |
| 01, 5.6 and 5.7 item 7, and 09, 4.3 item 3 and 4.6 | Replace "Designer review against the prototype link" with "a measured comparison with the screenshots at 1440 x 960, written by the builder; the Designer reviews that comparison". Replace "the prototype link" in the first-session prompt with "the screenshots in `docs/prototype/screens`". 5.7 item 7 says a pixel comparison is added "only if a browser is available [U]": the built-in browser is available | The link is not usable by Claude, and the spec put the check on the one step that was skipped |

## 5. How we will know it worked

- **M3 (AI service)** has almost no screen, so it is not the test. **M4 (Frame)** is: `/plan-milestone M4` must open with a visual contract per screen (New Initiative, the generation stages, the capability map, the baseline) and a table of every proposed difference with its rule. If it does not, the command or CLAUDE.md is still not enough.
- `/review-milestone M4` must produce `docs/checks/M4-prototype-comparison.md` with measured values. The Designer then reviews differences that have been found and explained, and not the first look.
- Still not automated: whether a screen looks right. A script that captures the product's screens at 1440 x 960 next to the prototype's would help the Designer, and needs a browser in the gate [U]. It is worth doing before M5, which has the densest screens (the swimlane, the RACI matrix); say if you want it.

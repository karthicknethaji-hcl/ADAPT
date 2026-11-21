# M3 staged-progress card against the prototype: what was compared, what differs, and why

**Date:** 21 Nov 2026 | **For:** Nethaji and the Designer | **Status:** Built and measured. **Not signed off.** The Designer's review is still theirs.

**What M3 has to show.** M3 is the AI service. Its one drawn element is the **staged-progress card** (the prototype's "Generating Your Capability Map" and "Running the As-Is Assessment", `screens/04-generation-stages.png` and `05-analysis-stages.png`). The card is built as two library components, `StageList` and `RunCard`, with catalogue entries in every state. **M3 has no screen and no route of its own**: no run can be started from the browser yet (each module adds its start route in M4 onward), so the card is opened here in the catalogue, not in a page. Where the card sits on a page (centred below the phase header, beside the Help tab) is checked in M4, when a screen shows it.

**How it was measured.** The prototype's stylesheet and staged markup (`docs/prototype/Blueprint_Studio_prototype.dc.html`, read for values only, nothing copied), the two screenshots at 1440 x 960, and the running product at the same size, with element sizes read from the page (`getBoundingClientRect` and computed style). Every state in the catalogue entry was opened at 1440 x 960, and again at 400 px wide, for overflow and control size.

**Not part of this comparison.** The left rail and the rest of the shell are as M1 and M2 built them. **Nethaji asked on 21 Nov that the rail be kept as built, and it was not touched.**

## 1. The card, region by region

| Region | Prototype | Product |
|---|---|---|
| Container | a white panel, 1 px `#D0D5E8` edge, 8 px radius, 24 px padding, at most 720 px wide, centred | `Panel` with a new `size="roomy"` (24 px padding): white, 1 px panel edge, 8 px radius, 720 px (token `run-card-max`) |
| Title | `h2`, 16 px bold | `h2`, 16 px bold, the text colour |
| One line under the title | 14 px, text colour, "Replaying a recorded run. ..." | 14 px, text colour; **a replay says "Replaying a recorded run. ..."; a live run says only its own sentence** |
| Stage list | rows ruled with a 1 px `#D0D5E8` line; a 24 px circle, the stage name, and one 12 px word at the right | the same, as `StageList` |
| Marker, done | teal edge, teal check | teal edge, teal check (14 px) |
| Marker, in progress | purple disc, white number | purple disc, white number |
| Marker, waiting | grey edge, number | grey edge, number |
| State words | Done, In progress, Waiting | the same words |
| Cancel | outline purple button under the list | `Button` secondary, left, under the list |

## 2. Measured at 1440 x 960

| Thing | Prototype | Product |
|---|---|---|
| Card width | 720 px | 720 px |
| Card padding | 24 px | 24 px |
| Card radius | 8 px | 8 px |
| Card edge | 1 px `#D0D5E8` | 1 px `#D0D5E8` (the browser rounds a border to a device pixel at the emulated scale, so the page reports 0.8 px; the token is 1 px) |
| Title | 16 px, 700 | 16 px, 700 |
| Note | 14 px | 14 px, `#3d3d3a` |
| Marker size | 24 x 24 | 24 x 24 |
| Marker number | 12 px, 700 | 12 px, 700 |
| Marker colours | done `#007873`; current `#5F1EBE` with white text; waiting `#6b6b68` | done `rgb(0,120,115)`; current `rgb(95,30,190)` with white text; waiting `rgb(107,107,104)` |
| State word | 12 px, `#3d3d3a` | 12 px, `#3d3d3a` |
| Row gap (marker to name) | 12 px | 12 px |
| Row height | 45 px (10 + 24 + 10 + the 1 px rule) | **49 px** (12 + 24 + 12 + the rule) |
| Five rows | 225 px | **245 px** |
| Card height, five stages with Cancel (Running, live) | 391 px | **416.8 px** (re-measured at the close-out on 21 Nov; the build-time figure of 415 px was rounded down) |
| Cancel height | 44 px | 44 px |

## 3. What still differs, and why

| Difference | Why it stays | Who can change it |
|---|---|---|
| Row padding is 12 px (prototype 10), so each row is about 4 px taller and the card about 24 px taller | Spec 01 5.7: a value off the scale takes the nearest step. 10 is equally near 8 and 12; 12 keeps the list from being cramped | The Designer |
| The gaps between title, line, list and Cancel are 12 px (prototype 8, 8 and 14) | The same rule: the card is a `Panel`, whose gap is the 12 px step | The Designer |
| A **Live / Reference run badge** at the right of the title (the prototype has none) | Spec 01 FND-07 and non-negotiable 4: live and replayed content are never mixed up. The position is my proposal | Nethaji, the Designer |
| A live run's line does not say "Replaying a recorded run." | Non-negotiable 4 and spec 02 AIS-14: that sentence is true only of a replay | Nethaji |
| **Counts** (Proposed, Verified, Rejected) under the list when a run counts units; a blank reads Not recorded | Spec 02 AIS-11 asks for them; spec 01 FND-06 for the blank. The prototype has no counts. The position is my proposal | Nethaji, the Designer |
| **The card title and the stage names are `#3d3d3a`; the prototype's are black (`#000`)**, which it takes from `.app{color:#000}` (the `.h2` and `.stg` rules set no colour). Found at the close-out by the conformance review and checked against the stylesheet; it was not listed before | Spec 01 5.2: the palette has one text colour, `#3d3d3a`, and no black; spec 01 5.7: a colour off the palette takes the nearest token. This is the library's body text colour on every screen since M1 | The Designer |
| Small icon size (14 px) and the 24 px step marker and 720 px card width are new tokens, marked proposed | The prototype draws these sizes and the token set had no step for them | The Designer |
| **Found while measuring, not caused by M3:** the Cancel button is the library's `Button`: its text is purple `#5F1EBE` and weight 500 where the prototype's `.btn2` is deep purple `#411482` and weight 700, and its radius is 8 px where the prototype's is 6 px | This has been the library's `Button` since M1 and every Home button shows it. It is not changed here, because it would change every screen. No spec or rule forces it, so it is a **question for Nethaji and the Designer**, not a settled difference | Nethaji, the Designer |
| The check mark is the icon library's check (14 px), where the prototype draws its own path; Retry carries a reset icon, which the prototype does not draw | Spec 01 FND-25: one icon component and one set. The reset icon marks the one action that repeats the run; it is the Designer's to keep or drop | The Designer |
| Narrow screens: at 400 px the card keeps its sides and shows no horizontal scroll, and long stage names wrap onto more lines | Spec 01 FND-17 (reflow). The prototype is drawn at 1440 only | The Designer |

## 4. The states the prototype does not draw

The prototype shows one state, running. The others are **proposed, not approved**: each says so in its catalogue name, and the Designer's brief for them is `docs/checks/M3-run-states-design-brief.md`. They are composed from existing parts (`Panel`, `Banner`, `Button`, `Badge`, `StageList`) and need no other component.

| State | What it shows | Rule behind it |
|---|---|---|
| Cancelling | the same Cancel button, marked aria-disabled so keyboard focus stays on it, reading "Cancelling…", with a line in a persistent status region that it stops at the next safe point | AIS-12: a call already sent cannot be recalled |
| Failed, with Retry | the failed stage with a red cross, later stages "Not run", an error banner naming what failed and what was kept, Retry, and Open reference data | AIS-13, spec 04's error row, FND-13 |
| Failed, a repeat may fail the same way | the same, with Retry, and one more sentence in the banner: "A repeat may fail the same way until the cause is fixed." | AIS-13 and spec 02 4.6: every failure "offers Retry". An earlier build withheld Retry for a rejected key, which the spec does not say; two reviewers flagged it, and it was changed at the close-out so that Retry is always offered and the sentence says when a repeat is unlikely to help. The sentence is my wording, for the Designer |
| Partial after Cancel | a warning that the result is partial and what was kept | AIS-12 |
| Cancelled, nothing kept | an information banner | AIS-12 |
| Completed with a warning | the warning, for example "Every unit was rejected, so none was kept." | spec 02 section 4.6 |

The button that opens the loaded data is worded **"Open reference data"**, not "Use Reference run" (Nethaji, 21 Nov): it opens the loaded SWIFT PTW data, which is not a replay. "Reference run" stays for a replay, which a person chooses.

## 5. All states opened

Opened at 1440 x 960: Running live; Running as a reference run; With counts, some not recorded; Cancelling; Failed with Retry and Open reference data; Failed, a repeat may fail the same way; Partial after Cancel; Cancelled; Completed with a warning; and the three `StageList` states (mid-run, every state, a failed run). For each: the card is 720 px wide, nothing overflows, every control is 44 px high, and each state word is the one the status names. The same states were opened at 400 px wide: no horizontal scroll in any. At 400 px the card is 228 px wide beside the rail, and the "Open reference data" button wraps to three lines (73 px high); every other control stays 44 px. The wrap is the label breaking inside a narrow card, not a clipped control.

**Re-opened at the close-out (21 Nov, `/review-milestone M3`):** all nine `RunCard` entries again at 1440 x 960 and 400 px, with the figures above read from the page. Card 720 x (351.8 to 513.8) px, padding 24, radius 8, edge 1 px `rgb(208, 213, 232)`, title 16 px 700, every control 44 px at 1440. The Cancel button measured 14 px, weight 500, `rgb(95, 30, 190)`, radius 8 px, the library's `Button`, as already listed in section 3.

**Not opened, and why:** the card inside a page, because M3 has no route that shows it (see the top). No run can be started from the browser in M3.

## 6. New or changed library parts that need the Designer (each has a catalogue entry)

`StageList` (new), `RunCard` (new), `Panel` (new `size="roomy"` and an `aside` slot for a badge beside the heading), `Icon` (new `sm` size), and the three proposed tokens `icon-sm`, `step-marker` and `run-card-max`.

## 7. How it is kept honest

- Every state of `StageList` and `RunCard` is in the catalogue, and the catalogue test pins the drawn ones by name.
- Tests for the words, the badge, the replay wording, Not recorded in the counts, Retry on every failure and the sentence for one a repeat may not fix, the "Open reference data" wording, no Cancel on a finished run, and axe on every state.
- The visual match itself is **not** automated: only the Designer's check can sign it off.

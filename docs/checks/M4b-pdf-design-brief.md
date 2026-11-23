# M4b: the Capability Map PDF, design brief

**Date:** 21 Nov 2026 | **Status:** Drafted and approved by Claude Code acting as Nethaji's digital twin, as he asked on 21 Nov while away. **For Nethaji to confirm or change.** It is the brief that DR-1 and the M4 plan review required before the PDF is built.
**Spec:** 04 FRM-21, spec 07 5.3 and DLV-05 and DLV-06, the decisions DR-1 and the PDF section of the M4 plan review decisions (3.5).

## 1. Who it is for and what they do with it

A reviewer who has not seen the map, or the consultant sharing it, opens a PDF to see **what the map covers** and **how sure anyone should be about it**, then prints it or reads it on a screen. They do not edit it. The test of success: someone who has not seen the map can say what it covers within a short, set time. The time is set in the first test round; no figure is invented here.

## 2. What it shows, in order

**Page 1: the overview, one view.**
- The product name and "Capability Map", the initiative name, the version (or "Not confirmed" when there is none), and the date it was made.
- **A "State" line, the first line of the facts, plain, that never reads as validated** (changed 23 Nov 2026, UIR-05: it was a bordered box that repeated the version, which the title block and the footer already carry):
  - Generated and not confirmed: "State: Hypothesis. From industry knowledge, not from the client's documents. Not validated."
  - Supplied (an imported model, or the reference data) and not confirmed: "State: Supplied model, imported as given. Not validated."
  - Confirmed: "State: Frozen on <date>." followed by the sentence for its origin above. The version is in the title block, not repeated.
  - A draft opened from a baseline: "State: Draft. Version 0.1 is the frozen baseline." followed by the sentence for its origin.
- Where it came from: "Live" or "Reference run" (the same badge words as the screen), or for an imported model its file name. For a generated map, the framework line as on screen: "Structured using <framework>: general knowledge, verify externally." or "No recognised framework used."
- The counts per level, as on the screen: "1 top level, 7 groups, 24 capabilities, 86 sub-capabilities".
- **The map on a page:** the level 2 groups as blocks, each listing its level 3 capabilities by name and id, with the number of level 4 items beside each capability. Level 4 detail is on the following pages. The page is built so a reader can see every group and capability at once.

**Pages 2 and on: the detail.** The whole hierarchy as an indented outline in tree order: id, name, and for a generated or added item the reason it is here (one line, "Not recorded" where there is none). Every node of the map appears exactly once.

**Every page:** a header with the product name, "Capability Map" and the initiative name; a footer with the version and state, the date and "Page n of N". For the reference initiative both carry **"BASF-confidential working data; not hosted"**, in the header and in the footer.

## 3. Layout

- **A4 landscape**, margins of 15 mm.
- Black text on white. **No meaning is carried by colour alone**: the State line is words, not a coloured or shaded element, so it reads the same on a black-and-white print. A restrained use of the product's navy and purple is allowed for rules and headings.
- **Minimum text size 9 pt** [P]. Body 10 pt, ids and the footer 9 pt, titles 14 to 18 pt. A test reads the sizes out of the file and fails below 9 pt.
- A font that is **bundled with the app** and embedded in the file, covering Latin, Greek and Cyrillic and the common punctuation. A character the font does not have is replaced by a visible placeholder and the About text says so, never silently dropped. No network call and no hosted font.
- Long names wrap and are never cut. A name of 120 characters fits.

## 4. States the PDF has

| State | The State line says |
|---|---|
| Generated, not confirmed | Hypothesis, not validated |
| Supplied, not confirmed | Supplied model, imported as given, not validated |
| Baseline | Frozen on <date>, then its origin sentence |
| Draft from a baseline | Draft, version M is the frozen baseline, then its origin sentence |
| Reference initiative | each of the above, plus the confidentiality marking on every page |

## 5. What is faked

Nothing. No score, no effort, no maturity, no figure. A blank reads "Not recorded". The PDF holds the same nodes and the same per-level counts as the screen and the `.xlsx`, and a test checks it.

## 6. Acceptance (from the M4 plan review, 3.5)

1. The same nodes and per-level counts as the screen and the `.xlsx`. Tested.
2. The first page shows the state, the version and, for the reference initiative, the confidentiality marking. It does not read as validated.
3. Text is legible at 9 pt or more. Tested from the file.
4. Deterministic: a fixed creation date and document ID, so the same map gives the same bytes. Tested.
5. No network call; non-Latin characters and long names tested; text escaped; planted-fault tests.
6. The library is tested before it is adopted: licence (not AGPL), age (not under about two weeks), `pip-audit` if it can be run, peers, an exact pin, and the setting that makes its output deterministic checked by a test.

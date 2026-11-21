---
paths:
  - "frontend/src/**"
---
# Design system (spec 01, sections 5.5 to 5.7)

- **The prototype is the design.** Build each screen from its prototype screenshot (`docs/prototype/screens/`, captured at 1440 x 960) and the prototype's CSS values (`docs/prototype/Blueprint_Studio_prototype.dc.html`, read for values only): same regions, same order, same column structure, same sizes. Re-implement it as React components; do not copy its markup, classes, inline styles or scripts. Compose the screen from the screenshot first, then fit each piece to the library. Never shape the screen around the components that already exist.
- **A spec that is silent on layout does not permit a different one.** "Layout: as in the prototype" in a spec is a requirement. The spec wins over the prototype on content, wording and behaviour only.
- **Where the library lacks a pattern the prototype draws, build the component in the same milestone,** with its catalogue entry in every state. Never use a stand-in (plain text, a banner, an empty box, "built later") for it. The prototype is the Designer's approved look, so approval is asked for a *deviation*, not for what the prototype shows.
- **A visible difference from the prototype needs a reason,** a spec ID or one of the rules below, written in the milestone's `docs/checks/<milestone>-prototype-comparison.md`. "Nearest token" (spec 01 5.7) is a reason. Taste, "easier to build", "the component already exists" and "to differ by more than colour" are not: ask first.
- **The rules that may force a difference:** minimum control height 44 px; text contrast 4.5:1; control borders 3:1; smallest text 12 px; real labels, not placeholders; "Not recorded" for a blank; the Reference run and Live badges; tokens only; no inline styles outside `src/ui/layout`. Everything else follows the prototype.
- Tokens are defined once (colours, type scale 12, 14, 16, 18, 22, 26, radii 4, 8, 12 and full, spacing, focus ring) and exposed as CSS variables. Feature code uses tokens only. Where the prototype's value is not on the scale, use the nearest step and list it.
- Every shared pattern in the component inventory (spec 01, 5.5) is one component in `src/ui/`. Modules compose these; they do not restyle them.
- A new component gets a catalogue entry showing every state, in the same milestone that needs it.
- Text colours must meet 4.5:1 on their background. Amber is for borders only. Control borders must meet 3:1. Check any new colour pair.
- Fonts and icons load from the app itself, with no third-party network call.
- Chip meaning: green verified, amber needs review, red rejected, blue information, purple AI or reference, neutral not recorded. Always with a text label.

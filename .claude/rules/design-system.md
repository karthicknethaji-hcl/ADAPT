---
paths:
  - "frontend/src/**"
---
# Design system (spec 01, sections 5.5 to 5.7)

- The look is the approved prototype (`docs/prototype/`), re-implemented as React components. Do not copy its markup, classes, inline styles or scripts.
- Tokens are defined once (colours, type scale 12, 14, 16, 18, 22, 26, radii 4, 8, 12 and full, spacing, focus ring) and exposed as CSS variables. Feature code uses tokens only.
- Every shared pattern in the component inventory (spec 01, 5.5) is one component in `src/ui/`. Modules compose these; they do not restyle them.
- A component that is not in the inventory needs a catalogue entry and Designer approval before use. Add it to the catalogue page showing every state.
- Text colours must meet 4.5:1 on their background. Amber is for borders only. Control borders must meet 3:1. Check any new colour pair.
- Fonts and icons load from the app itself, with no third-party network call.
- Smallest text is 12 px. Minimum control height is 44 px.
- Chip meaning: green verified, amber needs review, red rejected, blue information, purple AI or reference, neutral not recorded. Always with a text label.

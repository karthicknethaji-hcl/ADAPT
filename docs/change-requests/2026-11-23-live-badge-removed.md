# Live badge removed again, 23 Nov 2026

**Instruction:** Nethaji, 23 Nov 2026: "live badge can be removed". It follows the M9 hardening ruling that put the Live badge back at initiative level (beside Reference run) on the phase bars, Overview, Deliverables, Decide, Deliver and the Home card and list. It restores M4 decision 49 (21 Nov): content made by a model call carries no badge on screen.

**Changed:**
- `PhaseBar` (and the Frame, Discover and Design bars) no longer take or draw a `live` flag, and a `badge="live"` draws nothing. Reference run is still drawn.
- Overview, Deliverables, Decide and Deliver headers, the Home initiative card (`InitiativeCard` lost its `live` prop) and the Home list no longer draw Live.
- Spec 01 FND-07 and story S-F3 say so.
- Tests that asserted Live now assert its absence, each named for this change.

**Kept, on purpose:**
- The `Badge` component still has a `live` kind and its catalogue entry (the library keeps the pattern; nothing on a screen uses it).
- The backend still sends the `live` flag in the Frame, Discover, Design, Overview, Deliverables, Decide, Deliver and Home responses, and the frontend types still accept it. It is unused on screen. Removing the field is a backend and API change of its own and was not asked for.
- The Excel About sheet and the PDF facts still say Live where content is live (the downloads must not say less than the screen did before; M4 decision 41).

**Not touched:** the REF-09 rule that live AI is allowed on the reference initiative, and the call log, which still records every live call.

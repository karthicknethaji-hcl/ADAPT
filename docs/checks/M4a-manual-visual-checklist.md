# M4a manual visual checklist (Frame), for the Designer, done in Edge

**Date:** 21 Nov 2026 | **Compare with:** `docs/prototype/screens/04-*.png` and `M4a-prototype-comparison.md`. Open the app at 1440 x 960 (`npm run dev` in `frontend/`, `python -m app` in `backend/`). A synthetic initiative is enough; no BASF data is needed. The SWIFT PTW reference initiative is on Home for the supplied-map rows.

The first look and the measurements were done by Claude Code (the comparison file). This list is what only a person can judge. Tick a row, or write what you want changed.

| # | What to do | What to look for | Result |
|---|---|---|---|
| 1 | Home, New Initiative | The form page: phase header ("Frame", chip, three steps), title, the joined switch at the right, one panel in two columns, the action row. Same regions and order as `04-new-initiative-empty.png`. | |
| 2 | Fill the form | Labels, "(required)" and "(optional)", the hints under each box, the tags. "Who It Is For" says optional. | |
| 3 | Type "Cost down 12%" as a KPI, press Enter | The message under the box, the text stays in the box. "ISO 45001 compliance" is accepted. | |
| 4 | Choose "I Already Have One" | The drop zone, Browse Files, the template link. Compare `04-new-initiative-import-empty.png`. | |
| 5 | Download the template, add it | "Model added." with the counts, the file name, "Choose a different file". A broken file shows "Model not added." and "Nothing was kept." | |
| 6 | Generate a map (live) | The staged card in the middle; the Live badge; the stages move on by themselves; the map appears. Compare `04-generation-stages.png`. | |
| 7 | The map | The amber note (with the framework line), the counts line, Expand All and Collapse All, the tree with "Hypothesis" chips, the foot. Compare `04-map-collapsed.png` and `-expanded.png`. | |
| 8 | Select an item | The Details panel: id chip, name, Where It Sits, Status and Basis, What Supports It, Change This Item. Compare `04-map-node-evidence.png`. Escape closes the panel and nothing else. | |
| 9 | Change This Item, Edit | The form in the panel; the reason is required; after Save the item shows "Hypothesis" and "Edited" and the panel's title follows the new name. | |
| 10 | Add Below, Add Group, Move, Remove | Each form takes the place of the panel's body and gives the header its title; the first box has focus; Cancel puts focus back on Change This Item. Add Group is on a group and adds beside it. Remove asks for a reason, then a dialog that says how many items go and that the history keeps them. A toast says each kept change. Compare `05-add-step-form.png`. | |
| 11 | Confirm as Baseline | The green note, the chip "Baseline Version 0.1", the toast, Download at the right. Compare `04-map-baseline-confirmed.png`. | |
| 12 | Download | The menu with its title and one format; the file opens in Excel and the counts equal the screen. | |
| 13 | Change an item of the frozen map | The "Create version 0.2?" dialog says nothing is removed; the button is purple, not red; the draft shows "Version 0.2, Draft" and "Confirm Version 0.2". | |
| 14 | Open SWIFT PTW, Frame | The handling note, "Supplied model, imported as given.", the Reference run badge, "Supplied" chips, no "hypothesis" anywhere. 1 top level, 7 groups, 24 capabilities, 86 sub-capabilities. | |
| 15 | Zoom to 200 and 400 percent | No sideways scroll; the form stacks to one column; every control stays at least 44 px. | |
| 15a | Help | The Help button on the form, the generation page and the map review shows that screen's own copy: the KPI check is a guess, the tags are context, the import template, the stages, change and baseline. | |
| 15b | Pressed switch | The chosen side of the switch has a heavier lower edge as well as the tint. | |
| 16 | Keyboard | Tab reaches every control with a visible ring; the tree rows and their +/- buttons work with Enter and Space; the dialog traps focus and Escape closes it. | |

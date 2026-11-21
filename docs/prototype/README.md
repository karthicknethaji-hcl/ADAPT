# Design prototype

**What it is.** The approved happy-path prototype of Blueprint Studio, including Roles and RACI inside Discover. It was made as a design canvas on claude.ai and is a thinking tool: synthetic content only, no BASF content, no model called, nothing saved.

**Link (open in a browser, signed in):** https://claude.ai/artifact/Wc5UpBG6EYkqa6mbKjmvRX

**Files here**
- `Blueprint_Studio_prototype.dc.html`: a copy of the prototype's source. It is a design-component page and needs the canvas runtime to render, so it will not look right opened on its own. Use it to read the text, states, CSS and logic.
- `prototype-extract.json`: raw design values pulled from the source (colours, sizes, radii, counts).
- `screens/`: add screenshots here, named by spec, for example `03-home-cards.png`, `05-discover-roles-matrix.png`. Claude Code can read images, and the link may not open for it.

**How to use it**
- It is the design to match, region by region: layout, structure, order, sizes and look. It is not code. Do not copy its markup, class names, inline styles (440 of them) or scripts. The product re-implements what it shows as React components with tokens (spec 01, sections 5.5 to 5.7).
- Where the prototype and a spec disagree about **content, wording or behaviour**, the spec wins, and the difference is listed in spec 09, section 3.2. This does not extend to layout and look: a spec's silence about them is never a reason to differ, and a spec line that says "as in the prototype" is a requirement.
- The list of known differences below is the **whole** list. Any other visible difference is a defect unless the milestone's `docs/checks/<milestone>-prototype-comparison.md` gives the rule that forces it.
- Screenshots in `screens/` were captured at 1440 x 960. Compare the running product at the same size.
- Claude Code cannot open the prototype link; the screenshots and the source file are what it has. They are the acceptance reference, not a hint.

**Screen to spec map**
| Prototype screen | Spec |
|---|---|
| Home (empty, cards, list, rename, delete) | 03 |
| New Initiative, generation stages, capability map, baseline | 04 |
| Add evidence, analysis, Process Map, Roles and RACI, Map vs Evidence, Gaps and Questions, Solution Options | 05 |
| Which Target Solution, target documents, Fit-Gap, Requirements | 06 |
| Overview, Deliverables, Decide, Deliver | 07 |
| Profile, Preferences, Sign Out stubs | 08 (not built; items shown disabled) |

**Known differences to carry (spec 09, section 3.2)**
1. "Who It Is For" is shown as required; the product makes it optional.
2. Rules view has no "Send to requirements" action yet; the product adds it.
3. "Restart Prototype" and the "Prototype only" sample buttons are removed; Profile, Preferences and Sign Out are disabled; "Sample" becomes "Reference run".
4. The RACI matrix gets a permit-type column, not a switcher.

# M5a checkpoint (V7): the swimlane at 90 steps and 24 lanes

**Date:** 21 Nov 2026 | **What was rendered:** the catalogue entry "Swimlane at scale" (`/catalogue`, built from `frontend/src/ui/Swimlane`), in the built-in browser. **Data:** synthetic and seeded (90 steps, 24 lanes, 6 stages, one flow per step in order, 9 backward flows, one in ten). **It is not BASF data, and seeded random flows are not BASF topology (A6).** A pass here shows engine behaviour on synthetic data only, never how a real process reads.

## Criteria (set before rendering, in the plan record section 7)

- **C1** No line or arrowhead crosses any card's label area (geometric test over every card, every rendering).
- **C2** At 100% zoom every card label is readable: computed font size at least 12 px, id and badges visible, no clipping except the two-line clamp (the full text is the accessible name).
- **C3** Backward flows differ from stated and user-added flows without colour (dotted line below the cards, hollow arrowhead).

No thresholds are set for crossings, canvas size or render time. The numbers below are as measured, and the judgement of them is Nethaji's.

## Measured (read from the readout in the page, and equal to the figures the layout tests print)

| # | Rendering | Canvas (px) | Cards with a line through the label | Line crossings | Flows drawn | Backward drawn / listed | C1 |
|---|---|---|---|---|---|---|---|
| 1 | One band, backward drawn | 1380 x 5252 | 36 of 90 | 88 | 90 | 9 / 9 | **not met** |
| 2 | One band, backward not drawn | 1380 x 5252 | 0 of 90 | 19 | 81 | 0 / 9 | met |
| 3 | Three bands (3 x 30 steps, 8 lanes each), backward drawn | 1380 x 5320 | 5 of 90 | 42 | 90 | 9 / 9 | **not met** |
| 4 | Three bands, backward not drawn | 1380 x 5320 | 0 of 90 | 9 | 81 | 0 / 9 | met |

Lanes: 24 in every rendering; lane heights 124 to 348 px. Flows not placed: 0.

## C2, as measured

In the "Swimlane at scale" entry the id is 12 px, the label 14 px and the source line 12 px; no visible text in the entry is under 12 px. The label is clamped to two lines (the screenshots show the ellipsis); the card's accessible name carries the full text (tested). **What I could not do:** the built-in browser pane scales a 1440 x 960 viewport down to about 55%, so I could not judge by eye that labels are readable at a true 100% zoom. C2 rests on the computed sizes only. Nethaji or the Designer should look at the catalogue at 100%.

## C3, as measured

The design is a dotted line with a hollow head (the test and the legend say so). At the reduced size of these screenshots, dotted against dashed is hard to tell, so I did **not** confirm C3 by eye. A backward flow also keeps the colour of its kind (blue or purple), so the style is the only difference.

## What it shows

- With backward flows not drawn (the first-version plan), C1 is met in both layouts. The nine flows are counted in the legend line and listed.
- With them drawn, the vertical legs of the backward route cross cards, as a route that runs below both cards implies. 36 cards of 90 in one band, 5 in bands. Bands cut both the crossings and the label hits sharply.
- Forward routing is the prototype's three-case elbow and does not avoid cards. The synthetic data never jumps more than one stage; real data could.

## Screenshots (reduced size)

`docs/checks/M5a-checkpoint/`: `1-one-band-backward-drawn.jpg`, `2-one-band-backward-not-drawn.jpg`, `3-bands-backward-drawn.jpg`, `4-bands-backward-not-drawn.jpg`. They show the top of the scrolling card only (the canvas is about 5,300 px tall).

## For Nethaji

1. Keep backward flows undrawn in the first version (renderings 2 and 4 meet C1), or ask for a better backward route (a lane-gap route or an avoiding router).
2. Look at the catalogue entry at 100% zoom for C2 and C3.
3. The dashed amber connect-target edge on its tint is about 2.6:1, below the 3:1 control-border rule. It is a decorative pair and is also told by its description. A Designer look is advised.

// DIS-10, DIS-12 and the V7 checkpoint (plan section 7): measureLayout counts what is there, with no
// threshold. Small hand-made cases: a line through a card, no line, a crossing.
import { describe, expect, it } from "vitest";
import {
  layoutSwimlane,
  type LayoutEdge,
  type Point,
  type SwimlaneLayout,
  type SwimlaneStep,
} from "./layoutSwimlane";
import { measureLayout, segmentCrossesRectInterior, segmentsCross } from "./measureLayout";

const STAGES = ["a", "b", "c"].map((id) => ({ id, name: `Stage ${id}` }));
const LANES = [{ id: "l1", name: "Lane one" }];

const step = (id: string, stageId: string): SwimlaneStep => ({
  id,
  label: id,
  laneId: "l1",
  stageId,
  variant: null,
  shape: "normal",
});

function edge(key: string, points: Point[]): LayoutEdge {
  return {
    key,
    from: key,
    to: key,
    kind: "stated",
    bandId: "band-1",
    route: "elbow",
    direction: "forward",
    points,
    path: "",
    head: { points: [], path: "", filled: true },
    mid: { x: 0, y: 0 },
  };
}

/** A layout with one card whose box is at (0, 20) and 178 by 62, and the given edges. */
function fake(edges: LayoutEdge[]): SwimlaneLayout {
  const base = layoutSwimlane({
    stages: STAGES,
    lanes: LANES,
    steps: [step("only", "a")],
    flows: [],
    mode: "union",
    drawBackward: false,
  });
  const card = base.cards[0];
  if (!card) throw new Error("no card");
  return {
    ...base,
    cards: [{ ...card, box: { x: 0, y: 20, width: 178, height: 62 } }],
    edges,
  };
}

describe("DIS-10: C1, a line or arrowhead through a label area", () => {
  it("DIS-10: a line that runs through the box is counted, and names the edge", () => {
    const m = measureLayout(
      fake([
        edge("through", [
          { x: -10, y: 51 },
          { x: 200, y: 51 },
        ]),
      ]),
    );
    expect(m.cardsWithLabelIntersections).toBe(1);
    expect(m.labelIntersections).toEqual([{ stepId: "only", edges: ["through"] }]);
  });

  it("DIS-10: no line means no intersection", () => {
    const m = measureLayout(fake([]));
    expect(m.cardsWithLabelIntersections).toBe(0);
    expect(m.labelIntersections).toEqual([]);
  });

  it("DIS-10: a line above the box, along its edge, or ending at its edge is not through it", () => {
    const m = measureLayout(
      fake([
        edge("above", [
          { x: -10, y: 10 },
          { x: 200, y: 10 },
        ]),
        edge("along-the-top-edge", [
          { x: -10, y: 20 },
          { x: 200, y: 20 },
        ]),
        edge("ends-at-the-left-edge", [
          { x: -30, y: 51 },
          { x: 0, y: 51 },
        ]),
        edge("starts-at-the-right-edge", [
          { x: 178, y: 51 },
          { x: 210, y: 51 },
        ]),
      ]),
    );
    expect(m.cardsWithLabelIntersections).toBe(0);
  });

  it("DIS-10: an arrowhead that lies over the box is counted as well as a line", () => {
    const layout = fake([]);
    const head = edge("head", [
      { x: -30, y: 5 },
      { x: -20, y: 5 },
    ]);
    head.head = {
      points: [
        { x: 90, y: 40 },
        { x: 82, y: 30 },
        { x: 98, y: 30 },
      ],
      path: "",
      filled: true,
    };
    const m = measureLayout({ ...layout, edges: [head] });
    expect(m.cardsWithLabelIntersections).toBe(1);
  });

  it("DIS-10: the prototype's elbow across a stage in between does go through that stage's card, and it is counted", () => {
    const layout = layoutSwimlane({
      stages: STAGES,
      lanes: LANES,
      steps: [step("s1", "a"), step("s2", "b"), step("s3", "c")],
      flows: [{ from: "s1", to: "s3", kind: "stated" }],
      mode: "union",
      drawBackward: false,
    });
    const m = measureLayout(layout);
    expect(m.cardsWithLabelIntersections).toBe(1);
    expect(m.labelIntersections[0]?.stepId).toBe("s2");
  });

  it("DIS-10: the same flow between neighbouring stages crosses no label area", () => {
    const layout = layoutSwimlane({
      stages: STAGES,
      lanes: LANES,
      steps: [step("s1", "a"), step("s2", "b"), step("s3", "c")],
      flows: [
        { from: "s1", to: "s2", kind: "stated" },
        { from: "s2", to: "s3", kind: "stated" },
      ],
      mode: "union",
      drawBackward: false,
    });
    expect(measureLayout(layout).cardsWithLabelIntersections).toBe(0);
  });
});

describe("DIS-10: crossings between lines", () => {
  const horizontal = edge("h", [
    { x: 0, y: 50 },
    { x: 100, y: 50 },
  ]);
  const vertical = edge("v", [
    { x: 50, y: 0 },
    { x: 50, y: 100 },
  ]);

  it("DIS-10: a horizontal and a vertical line that cross once are one crossing", () => {
    expect(measureLayout(fake([horizontal, vertical])).edgeCrossings).toBe(1);
  });

  it("DIS-10: lines that only touch at an end, or run side by side, do not cross", () => {
    const touching = edge("t", [
      { x: 50, y: 50 },
      { x: 50, y: 120 },
    ]);
    const parallel = edge("p", [
      { x: 0, y: 60 },
      { x: 100, y: 60 },
    ]);
    expect(measureLayout(fake([horizontal, touching])).edgeCrossings).toBe(0);
    expect(measureLayout(fake([horizontal, parallel])).edgeCrossings).toBe(0);
  });

  it("DIS-10: no lines is no crossings", () => {
    expect(measureLayout(fake([])).edgeCrossings).toBe(0);
  });

  it("DIS-10: segmentsCross and segmentCrossesRectInterior agree with the cases above", () => {
    const a: [Point, Point] = [
      { x: 0, y: 0 },
      { x: 10, y: 10 },
    ];
    const b: [Point, Point] = [
      { x: 0, y: 10 },
      { x: 10, y: 0 },
    ];
    expect(segmentsCross(a, b)).toBe(true);
    expect(segmentsCross(a, a)).toBe(false);
    expect(segmentCrossesRectInterior(a, { x: 4, y: 4, width: 2, height: 2 })).toBe(true);
    expect(segmentCrossesRectInterior(a, { x: 20, y: 20, width: 2, height: 2 })).toBe(false);
  });
});

describe("DIS-10, DIS-12: what else is measured", () => {
  const layout = layoutSwimlane({
    stages: STAGES,
    lanes: LANES,
    steps: [step("s1", "a"), step("s2", "b"), step("s3", "a")],
    flows: [
      { from: "s1", to: "s2", kind: "stated" },
      { from: "s2", to: "s3", kind: "stated" },
      { from: "s2", to: "ghost", kind: "stated" },
    ],
    mode: "union",
    drawBackward: true,
  });

  it("DIS-10: the canvas, the lane heights and the card count are the layout's", () => {
    const m = measureLayout(layout);
    expect(m.canvas).toEqual({ width: layout.width, height: layout.height });
    expect(m.laneHeights).toEqual([
      { bandId: "band-1", laneId: "l1", name: "Lane one", height: 20 + 2 * 104 + 8 },
    ]);
    expect(m.cards).toBe(3);
  });

  it("DIS-12: backward flows drawn and listed, and undrawn flows, are counted", () => {
    const m = measureLayout(layout);
    expect(m.edgesDrawn).toBe(2);
    expect(m.backwardDrawn).toBe(1);
    expect(m.backwardListed).toBe(1);
    expect(m.undrawn).toBe(1);
  });

  it("DIS-12: with the backward flow not drawn it is listed and not drawn", () => {
    const m = measureLayout(
      layoutSwimlane({
        stages: STAGES,
        lanes: LANES,
        steps: [step("s1", "a"), step("s2", "b")],
        flows: [{ from: "s2", to: "s1", kind: "stated" }],
        mode: "union",
        drawBackward: false,
      }),
    );
    expect(m.backwardDrawn).toBe(0);
    expect(m.backwardListed).toBe(1);
    expect(m.edgesDrawn).toBe(0);
  });
});

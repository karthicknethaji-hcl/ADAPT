// DIS-10, DIS-12 (plan sections 2 R10 and R13, and 4): the swimlane layout engine. Hand-made cases
// with the numbers worked out from the prototype's constants, so a change to the geometry fails here.
import { describe, expect, it } from "vitest";
import {
  ROLE_NOT_STATED,
  ROLE_NOT_STATED_ID,
  STAGE_NOT_STATED,
  SWIMLANE_GEOMETRY,
  VARIANT_NOT_NAMED,
  layoutSwimlane,
  type SwimlaneInput,
  type SwimlaneStep,
  stageHeaderHeight,
} from "./layoutSwimlane";

const STAGES = [
  { id: "sa", name: "Stage A" },
  { id: "sb", name: "Stage B" },
];
const LANES = [
  { id: "l1", name: "Lane one" },
  { id: "l2", name: "Lane two" },
];

function step(
  id: string,
  laneId: string | null,
  stageId: string | null,
  extra: Partial<SwimlaneStep> = {},
): SwimlaneStep {
  return { id, label: `Step ${id}`, laneId, stageId, variant: null, shape: "normal", ...extra };
}

function input(overrides: Partial<SwimlaneInput>): SwimlaneInput {
  return {
    stages: STAGES,
    lanes: LANES,
    steps: [],
    flows: [],
    mode: "union",
    drawBackward: false,
    ...overrides,
  };
}

const G = SWIMLANE_GEOMETRY;

describe("DIS-10: the prototype's geometry constants", () => {
  it("DIS-10: the constants are the prototype's, kept in one object", () => {
    expect(G.labelColumn).toBe(120);
    expect(G.stageColumn).toBe(210);
    expect(G.cardWidth).toBe(178);
    expect(G.cardHeight).toBe(104);
    expect(G.stripHeight).toBe(20);
    expect(G.boxHeight).toBe(62);
    expect(G.gap).toBe(8);
    expect(G.lanePadding).toBe(10);
    expect(G.hitArea).toBe(44);
  });
});

describe("DIS-10: union mode, one band", () => {
  const layout = layoutSwimlane(
    input({
      steps: [
        step("s1", "l1", "sa"),
        step("s2", "l1", "sa"),
        step("s3", "l2", "sb"),
        step("s4", "l2", "sa"),
      ],
    }),
  );

  it("DIS-10: one band with no band header, a column per stage and the canvas width of the prototype", () => {
    expect(layout.bands).toHaveLength(1);
    expect(layout.bands[0]?.label).toBeNull();
    expect(layout.bands[0]?.labelHeight).toBe(0);
    expect(layout.stageColumns.map((c) => [c.name, c.left, c.width])).toEqual([
      ["Stage A", 120, 210],
      ["Stage B", 330, 210],
    ]);
    expect(layout.width).toBe(120 + 2 * 210);
  });

  it("DIS-10: a lane is as tall as its tallest stack of cards, in input order", () => {
    const band = layout.bands[0];
    // lane one stacks two cards in Stage A: 10 + 104 + 8 + 104 + 10; lane two stacks one
    expect(band?.lanes.map((lane) => [lane.name, lane.top, lane.height, lane.stack])).toEqual([
      ["Lane one", 36, 236, 2],
      ["Lane two", 272, 124, 1],
    ]);
    expect(layout.height).toBe(36 + 236 + 124);
  });

  it("DIS-10: a card is centred in its column and starts a lane's padding below the lane top", () => {
    const card = (id: string) => layout.cards.find((c) => c.stepId === id);
    expect([card("s1")?.x, card("s1")?.y]).toEqual([136, 46]);
    expect([card("s2")?.x, card("s2")?.y]).toEqual([136, 158]);
    expect([card("s3")?.x, card("s3")?.y]).toEqual([346, 282]);
    expect(card("s1")?.box).toEqual({ x: 136, y: 66, width: 178, height: 62 });
  });

  it("DIS-10: cards come out in reading order: lane, then stage, then stack position", () => {
    expect(layout.cards.map((c) => c.stepId)).toEqual(["s1", "s2", "s4", "s3"]);
  });
});

describe("DIS-10: the three forward routes of the prototype", () => {
  const steps = [
    step("s1", "l1", "sa"),
    step("s2", "l1", "sa"),
    step("s3", "l2", "sb"),
    step("s4", "l2", "sa"),
  ];
  const layout = layoutSwimlane(
    input({
      steps,
      flows: [
        { from: "s1", to: "s2", kind: "stated" },
        { from: "s2", to: "s3", kind: "stated" },
        { from: "s1", to: "s4", kind: "added" },
      ],
    }),
  );
  const edge = (key: string) => layout.edges.find((e) => e.key === key);

  it("DIS-10: the same cell goes straight down from the bottom of one box to the top of the next", () => {
    const e = edge("s1>s2");
    expect(e?.route).toBe("vertical");
    expect(e?.points).toEqual([
      { x: 225, y: 128 },
      { x: 225, y: 178 },
    ]);
    expect(e?.mid).toEqual({ x: 225, y: 153 });
    expect(e?.head.filled).toBe(true);
    expect(e?.head.points[0]).toEqual({ x: 225, y: 178 });
    expect(e?.head.points.slice(1)).toEqual([
      { x: 221, y: 170 },
      { x: 229, y: 170 },
    ]);
  });

  it("DIS-10: another stage goes out of the right side, down at the middle between the cards, into the left", () => {
    const e = edge("s2>s3");
    expect(e?.route).toBe("elbow");
    expect(e?.points).toEqual([
      { x: 314, y: 209 },
      { x: 330, y: 209 },
      { x: 330, y: 333 },
      { x: 346, y: 333 },
    ]);
    expect(e?.mid).toEqual({ x: 330, y: 271 });
    expect(e?.head.points).toEqual([
      { x: 346, y: 333 },
      { x: 338, y: 337 },
      { x: 338, y: 329 },
    ]);
  });

  it("DIS-10: the same stage in another cell runs along the gap on the right, back into the right side", () => {
    const e = edge("s1>s4");
    expect(e?.route).toBe("same-stage");
    expect(e?.kind).toBe("added");
    expect(e?.points).toEqual([
      { x: 314, y: 97 },
      { x: 320, y: 97 },
      { x: 320, y: 333 },
      { x: 314, y: 333 },
    ]);
    expect(e?.head.points[0]).toEqual({ x: 314, y: 333 });
    expect(e?.head.points[1]?.x).toBe(322);
  });

  it("DIS-10: the line is also given as an SVG path", () => {
    expect(edge("s1>s2")?.path).toBe("M225 128 L225 178");
  });
});

describe("DIS-12: flows that go back to an earlier stage", () => {
  const base = input({
    steps: [step("s1", "l1", "sa"), step("s3", "l2", "sb")],
    flows: [
      { from: "s1", to: "s3", kind: "stated" },
      { from: "s3", to: "s1", kind: "stated" },
    ],
  });

  it("DIS-12: a backward flow is listed always, and not drawn unless asked", () => {
    const off = layoutSwimlane({ ...base, drawBackward: false });
    expect(off.backward).toEqual([
      {
        from: "s3",
        to: "s1",
        kind: "stated",
        fromStage: "Stage B",
        toStage: "Stage A",
        drawn: false,
      },
    ]);
    expect(off.edges.map((e) => e.key)).toEqual(["s1>s3"]);
    const on = layoutSwimlane({ ...base, drawBackward: true });
    expect(on.backward).toHaveLength(1);
    expect(on.backward[0]?.drawn).toBe(true);
    expect(on.edges.map((e) => e.key)).toEqual(["s1>s3", "s3>s1"]);
  });

  it("DIS-12: a drawn backward flow runs below both cards and ends in a hollow head", () => {
    const on = layoutSwimlane({ ...base, drawBackward: true });
    const e = on.edges.find((edge) => edge.key === "s3>s1");
    expect(e?.route).toBe("backward");
    expect(e?.direction).toBe("backward");
    // s3 is at (346, 170), s1 at (136, 46): the run is 4 px below the lower card's block
    expect(e?.points).toEqual([
      { x: 435, y: 252 },
      { x: 435, y: 278 },
      { x: 225, y: 278 },
      { x: 225, y: 128 },
    ]);
    expect(e?.head.filled).toBe(false);
    expect(e?.head.points).toEqual([
      { x: 225, y: 128 },
      { x: 229, y: 136 },
      { x: 221, y: 136 },
    ]);
    expect(e?.mid).toEqual({ x: 330, y: 278 });
  });

  it("DIS-12: a flow between steps of the same stage is not a backward flow, whichever way it runs", () => {
    const layout = layoutSwimlane(
      input({
        steps: [step("s1", "l1", "sa"), step("s2", "l2", "sa")],
        flows: [
          { from: "s2", to: "s1", kind: "stated" },
          { from: "s1", to: "s2", kind: "stated" },
        ],
      }),
    );
    expect(layout.backward).toEqual([]);
    expect(layout.edges).toHaveLength(2);
  });
});

describe("DIS-10: the role or the stage is not stated (plan section 4)", () => {
  const layout = layoutSwimlane(
    input({
      steps: [
        step("s1", "l1", "sa"),
        step("s2", null, "sb"),
        step("s3", "l2", null),
        step("s4", "l-unknown", "sb"),
      ],
    }),
  );

  it("DIS-10: a step with no role goes to a trailing lane named Role not stated", () => {
    const lanes = layout.bands[0]?.lanes ?? [];
    expect(lanes.map((lane) => lane.name)).toEqual(["Lane one", "Lane two", ROLE_NOT_STATED]);
    expect(lanes[2]?.id).toBe(ROLE_NOT_STATED_ID);
    expect(lanes[2]?.notStated).toBe(true);
    const card = layout.cards.find((c) => c.stepId === "s2");
    expect(card?.laneName).toBeNull();
    expect(card?.notStated).toBe(true);
    // a lane the data does not know is treated the same: nothing is placed in a lane it was not in
    expect(layout.cards.find((c) => c.stepId === "s4")?.laneId).toBe(ROLE_NOT_STATED_ID);
  });

  it("DIS-10: a step with no stage goes to a trailing column named Stage not stated", () => {
    expect(layout.stageColumns).toHaveLength(3);
    expect(layout.stageColumns[2]).toMatchObject({
      name: STAGE_NOT_STATED,
      left: 120 + 2 * 210,
      notStated: true,
    });
    expect(layout.width).toBe(120 + 3 * 210);
    const card = layout.cards.find((c) => c.stepId === "s3");
    expect(card?.stageName).toBeNull();
    expect(card?.columnIndex).toBe(2);
    expect(card?.notStated).toBe(true);
  });

  it("DIS-10: with every role and stage stated there is neither a trailing lane nor a trailing column", () => {
    const plain = layoutSwimlane(input({ steps: [step("s1", "l1", "sa")] }));
    expect(plain.stageColumns).toHaveLength(2);
    expect(plain.bands[0]?.lanes.some((lane) => lane.notStated)).toBe(false);
  });
});

describe("DIS-12: flows the layout cannot place are listed, never dropped (plan section 4)", () => {
  const layout = layoutSwimlane(
    input({
      steps: [step("s1", "l1", "sa"), step("s2", "l1", "sb")],
      flows: [
        { from: "s1", to: "s2", kind: "stated" },
        { from: "s1", to: "s2", kind: "added" },
        { from: "s1", to: "s1", kind: "stated" },
        { from: "s1", to: "ghost", kind: "stated" },
      ],
    }),
  );

  it("DIS-12: a duplicate, a flow to itself and a flow to an unknown step are in the undrawn list with a reason", () => {
    expect(layout.edges.map((e) => e.key)).toEqual(["s1>s2"]);
    expect(layout.undrawn).toHaveLength(3);
    expect(layout.undrawn.map((u) => u.reason)).toEqual([
      "The same flow is listed twice; the first is drawn.",
      "The flow runs from a step to itself.",
      "The to step ghost is not a step of this process.",
    ]);
  });

  it("DIS-12: every flow is either drawn, listed as backward and not drawn, or undrawn: the counts add up", () => {
    const flows = 4;
    expect(layout.edges.length + layout.undrawn.length).toBe(flows);
  });
});

describe("DIS-10: bands mode, one band per variant (R10)", () => {
  const lanes = [
    { id: "a1", name: "Clerk", variant: "CW" },
    { id: "a2", name: "Officer", variant: "CW" },
    { id: "b1", name: "Clerk", variant: "HW" },
  ];
  const steps = [
    step("c1", "a1", "sa", { variant: "CW" }),
    step("c2", "a2", "sb", { variant: "CW" }),
    step("h1", "b1", "sa", { variant: "HW" }),
    step("n1", "b1", "sb", { variant: null }),
  ];
  const layout = layoutSwimlane(
    input({
      lanes,
      steps,
      mode: "bands",
      flows: [
        { from: "c1", to: "c2", kind: "stated" },
        { from: "c1", to: "h1", kind: "stated" },
      ],
    }),
  );

  it("DIS-10: each variant has its own band under the one stage header, which is not repeated", () => {
    expect(layout.bands.map((b) => b.label)).toEqual(["CW", "HW", VARIANT_NOT_NAMED]);
    expect(layout.headerHeight).toBeGreaterThanOrEqual(G.headerHeight);
    for (const band of layout.bands) {
      expect(band.labelHeight).toBe(G.bandLabelHeight);
      expect(band.headerHeight).toBe(0);
      expect(band.bodyTop).toBe(band.top + band.labelHeight);
    }
    // the first band starts under the header, and the bands follow each other with no gap
    expect(layout.bands[0]?.top).toBe(layout.headerHeight);
    expect(layout.bands[1]?.top).toBe(layout.headerHeight + (layout.bands[0]?.height ?? 0));
    expect(layout.height).toBe(
      layout.headerHeight + layout.bands.reduce((sum, band) => sum + band.height, 0),
    );
  });

  it("the stage header takes one line for short names and grows to three for long ones", () => {
    expect(stageHeaderHeight(["Start"])).toBe(G.headerHeight);
    expect(stageHeaderHeight(["x".repeat(30)])).toBe(G.headerHeight + G.headerLineHeight);
    expect(stageHeaderHeight(["x".repeat(500)])).toBe(G.headerHeight + 2 * G.headerLineHeight);
    expect(stageHeaderHeight([])).toBe(G.headerHeight);
  });

  it("DIS-10: each band has its own lanes: a lane of the same name in two variants is two rows", () => {
    expect(layout.bands[0]?.lanes.map((l) => l.name)).toEqual(["Clerk", "Officer"]);
    expect(layout.bands[1]?.lanes.map((l) => l.name)).toEqual(["Clerk"]);
  });

  it("DIS-10: a step with no variant is in a band named Not named in source, never in another variant's band", () => {
    expect(layout.cards.find((c) => c.stepId === "n1")?.bandId).toBe(layout.bands[2]?.id);
  });

  it("DIS-12: a flow between two variants is not drawn and says why", () => {
    expect(layout.edges.map((e) => e.key)).toEqual(["c1>c2"]);
    expect(layout.undrawn).toEqual([
      {
        from: "c1",
        to: "h1",
        kind: "stated",
        reason:
          "The two steps are in different variants, so the flow cannot be drawn between them.",
      },
    ]);
  });

  it("DIS-10: one variant in bands mode is one band with no label", () => {
    const one = layoutSwimlane(
      input({
        lanes: [{ id: "a1", name: "Clerk", variant: "CW" }],
        steps: [step("c1", "a1", "sa", { variant: "CW" })],
        mode: "bands",
      }),
    );
    expect(one.bands).toHaveLength(1);
    expect(one.bands[0]?.label).toBeNull();
    expect(one.bands[0]?.labelHeight).toBe(0);
  });
});

describe("DIS-10: single mode shows one variant (R10, mode C)", () => {
  const lanes = [
    { id: "a1", name: "Clerk", variant: "CW" },
    { id: "b1", name: "Clerk", variant: "HW" },
    { id: "b2", name: "Officer", variant: "HW" },
  ];
  const steps = [
    step("c1", "a1", "sa", { variant: "CW" }),
    step("h1", "b1", "sa", { variant: "HW" }),
    step("h2", "b2", "sb", { variant: "HW" }),
  ];
  const flows = [
    { from: "h1", to: "h2", kind: "stated" as const },
    { from: "c1", to: "h1", kind: "stated" as const },
  ];

  it("DIS-10: one band, no label, only the chosen variant's lanes and steps", () => {
    const layout = layoutSwimlane(input({ lanes, steps, flows, mode: "single", variant: "HW" }));
    expect(layout.bands).toHaveLength(1);
    expect(layout.bands[0]?.label).toBeNull();
    expect(layout.bands[0]?.lanes.map((l) => l.name)).toEqual(["Clerk", "Officer"]);
    expect(layout.cards.map((c) => c.stepId).sort()).toEqual(["h1", "h2"]);
  });

  it("DIS-12: a flow from a step of another variant is listed as not in this view", () => {
    const layout = layoutSwimlane(input({ lanes, steps, flows, mode: "single", variant: "HW" }));
    expect(layout.edges.map((e) => e.key)).toEqual(["h1>h2"]);
    expect(layout.undrawn).toEqual([
      {
        from: "c1",
        to: "h1",
        kind: "stated",
        reason: "The from step c1 is not in this view (it is in another variant).",
      },
    ]);
  });

  it("DIS-10: union mode merges lanes of the same name into one row and shows every step", () => {
    const layout = layoutSwimlane(input({ lanes, steps, flows, mode: "union" }));
    expect(layout.bands).toHaveLength(1);
    expect(layout.bands[0]?.lanes.map((l) => l.name)).toEqual(["Clerk", "Officer"]);
    expect(layout.bands[0]?.lanes[0]?.laneIds).toEqual(["a1", "b1"]);
    expect(layout.cards).toHaveLength(3);
    expect(layout.undrawn).toEqual([]);
  });
});

describe("DIS-10: an empty process", () => {
  it("DIS-10: no steps is one empty band that still has its stage header", () => {
    const layout = layoutSwimlane(input({ steps: [] }));
    expect(layout.cards).toEqual([]);
    expect(layout.bands).toHaveLength(1);
    expect(layout.height).toBe(G.headerHeight + 2 * (2 * G.lanePadding + G.cardHeight));
  });
});

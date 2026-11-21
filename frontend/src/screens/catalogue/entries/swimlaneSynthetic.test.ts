// DIS-10, DIS-12 (plan section 7, V7 and A6): the synthetic swimlane data is seeded, deterministic and
// the size the checkpoint names, and the engine lays it out in the four renderings the checkpoint lists.
import { describe, expect, it } from "vitest";
import { layoutSwimlane, type SwimlaneMode } from "../../../ui/Swimlane/layoutSwimlane";
import { measureLayout } from "../../../ui/Swimlane/measureLayout";
import { syntheticSwimlane, type SyntheticShape } from "./swimlaneSynthetic";

function layoutOf(shape: SyntheticShape, mode: SwimlaneMode, drawBackward: boolean) {
  const data = syntheticSwimlane(shape);
  return {
    data,
    layout: layoutSwimlane({
      stages: data.stages,
      lanes: data.lanes,
      steps: data.steps,
      flows: data.flows,
      mode,
      drawBackward,
    }),
  };
}

describe("DIS-10: the synthetic data of the V7 checkpoint", () => {
  it("DIS-10: one band is 90 steps, 24 lanes, 6 stages and one flow per step", () => {
    const { steps, lanes, stages, flows } = syntheticSwimlane("one-band");
    expect([steps.length, lanes.length, stages.length, flows.length]).toEqual([90, 24, 6, 90]);
  });

  it("DIS-10: three bands are 3 variants of 30 steps and 8 lanes each", () => {
    const { steps, lanes, flows } = syntheticSwimlane("three-bands");
    expect(steps).toHaveLength(90);
    expect(lanes).toHaveLength(24);
    expect(flows).toHaveLength(90);
    for (const variant of ["Small loan", "Equipment loan", "Renewal"]) {
      expect(steps.filter((s) => s.variant === variant)).toHaveLength(30);
      expect(lanes.filter((l) => l.variant === variant)).toHaveLength(8);
    }
  });

  it("DIS-12: exactly 9 flows point back to an earlier stage, in both shapes (one in ten)", () => {
    for (const shape of ["one-band", "three-bands"] as const) {
      const { data, layout } = layoutOf(shape, shape === "one-band" ? "union" : "bands", false);
      expect(data.backwardMade, shape).toBe(9);
      expect(layout.backward, shape).toHaveLength(9);
      expect(layout.undrawn, shape).toEqual([]);
    }
  });

  it("DIS-10: it is seeded: the same seed gives the same data, another seed another", () => {
    expect(syntheticSwimlane("one-band", 1)).toEqual(syntheticSwimlane("one-band", 1));
    expect(syntheticSwimlane("one-band", 1)).not.toEqual(syntheticSwimlane("one-band", 2));
  });

  it("DIS-10: it is invented wording and ids that cannot be mistaken for recorded steps", () => {
    const { steps } = syntheticSwimlane("one-band");
    expect(steps.every((s) => s.id.startsWith("SY-"))).toBe(true);
    expect(
      steps.every((s) =>
        /loan|equipment|payment|agreement|identity|credit|guarantor|collateral|disbursement|closing/.test(
          s.label,
        ),
      ),
    ).toBe(true);
  });

  it("DIS-10: no step has a null role or stage, so the 24 lanes and 6 stages are the whole canvas", () => {
    const { layout } = layoutOf("one-band", "union", false);
    expect(layout.stageColumns).toHaveLength(6);
    expect(layout.bands[0]?.lanes).toHaveLength(24);
  });
});

describe("DIS-10, DIS-12: the four renderings of the checkpoint lay out and measure", () => {
  const cases: [string, SyntheticShape, SwimlaneMode, boolean][] = [
    ["one band, backward flows drawn", "one-band", "union", true],
    ["one band, backward flows not drawn", "one-band", "union", false],
    ["bands, drawn", "three-bands", "bands", true],
    ["bands, not drawn", "three-bands", "bands", false],
  ];

  it.each(cases)("DIS-10: %s", (_name, shape, mode, drawn) => {
    const { layout } = layoutOf(shape, mode, drawn);
    const m = measureLayout(layout);
    expect(m.cards).toBe(90);
    expect(m.backwardListed).toBe(9);
    expect(m.backwardDrawn).toBe(drawn ? 9 : 0);
    expect(m.edgesDrawn).toBe(drawn ? 90 : 81);
    expect(layout.bands).toHaveLength(shape === "one-band" ? 1 : 3);
    expect(m.canvas.width).toBe(120 + 6 * 210);
    expect(m.canvas.height).toBeGreaterThan(0);
    expect(m.laneHeights).toHaveLength(24);
  });
});

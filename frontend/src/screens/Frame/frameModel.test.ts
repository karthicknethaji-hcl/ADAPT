// What the Frame screens derive from the stored state (stories F4, F5, S-F2, S-F3; M4 plan DR-6).
// Synthetic data only.
import { describe, expect, it } from "vitest";
import type { FrameState, MapNode, MapView } from "../../api/frame";
import {
  basisText,
  buildTree,
  chipsFor,
  countsLine,
  expandableIds,
  footHint,
  noteFor,
  pathText,
  phaseHeader,
  statusChip,
  whyText,
} from "./frameModel";

function node(overrides: Partial<MapNode> & Pick<MapNode, "id" | "level">): MapNode {
  return {
    name: `Name ${overrides.id}`,
    parent_id: null,
    why: "It belongs here.",
    status: "proposed",
    origin: "generated",
    basis: "Inferred",
    provenance: "Automated",
    confidence: "Not recorded",
    verification: "verified",
    source: { kind: "run", ref: "run-0001", location: null },
    version: 1,
    ...overrides,
  };
}

const NODES: MapNode[] = [
  node({ id: "1", level: 1, name: "Equipment loans" }),
  node({ id: "1.1", level: 2, parent_id: "1", name: "Request" }),
  node({ id: "1.1.1", level: 3, parent_id: "1.1", name: "Describe the need" }),
  node({ id: "1.1.1.1", level: 4, parent_id: "1.1.1", name: "Note the item" }),
  node({ id: "1.2", level: 2, parent_id: "1", name: "Issue" }),
];

function view(overrides: Partial<MapView> = {}): MapView {
  return {
    version: null,
    state: "draft",
    mode: "generated",
    framework: {
      name: "A framework",
      why: "Fits.",
      basis: "General knowledge",
      verify_externally: true,
    },
    run_id: "run-0001",
    nodes: NODES,
    counts: { "1": 1, "2": 2, "3": 1, "4": 1 },
    checks: null,
    notes: [],
    changes: 0,
    from_baseline: false,
    ...overrides,
  };
}

function frame(overrides: Partial<FrameState> = {}): FrameState {
  return {
    stage: "review",
    mode: "generate",
    name: "Equipment loans",
    industry: "Manufacturing",
    inputs: null,
    import_file: null,
    run: null,
    map: view(),
    versions: [],
    stale: [],
    reference: false,
    badge: "live",
    chat: null,
    ...overrides,
  };
}

describe("chips (DR-6)", () => {
  it("F4: a generated node says Hypothesis, whatever its basis", () => {
    expect(chipsFor(node({ id: "1.1", level: 2 }))).toEqual([
      { variant: "blue", label: "Hypothesis" },
    ]);
    expect(chipsFor(node({ id: "1.1", level: 2, basis: "Stated" }))).toEqual([
      { variant: "blue", label: "Hypothesis" },
    ]);
  });

  it("F3: a supplied node says Supplied and never Hypothesis", () => {
    const supplied = node({
      id: "C1",
      level: 2,
      origin: "supplied",
      status: "supplied",
      basis: "Stated",
    });
    expect(chipsFor(supplied)).toEqual([{ variant: "plain", label: "Supplied" }]);
  });

  it("F4: a refined or edited node gets a second purple chip, a stale one an amber chip", () => {
    expect(chipsFor(node({ id: "1.1", level: 2, status: "refined" })).map((c) => c.label)).toEqual([
      "Hypothesis",
      "Refined",
    ]);
    expect(chipsFor(node({ id: "1.1", level: 2, status: "edited" }))[1]).toEqual({
      variant: "purple",
      label: "Edited",
    });
    expect(chipsFor(node({ id: "1.1", level: 2, status: "stale" }))[1]).toEqual({
      variant: "amber",
      label: "Stale",
    });
  });

  it("F4: a node a person added has no origin chip, only Edited", () => {
    const added = node({
      id: "1.1.2",
      level: 3,
      origin: "added",
      status: "edited",
      basis: "Stated",
    });
    expect(chipsFor(added)).toEqual([{ variant: "purple", label: "Edited" }]);
  });

  it("F5: a confirmed node shows no extra chip, and the panel's status word says Confirmed", () => {
    const confirmed = node({ id: "1.1", level: 2, status: "confirmed" });
    expect(chipsFor(confirmed).map((c) => c.label)).toEqual(["Hypothesis"]);
    expect(statusChip(confirmed)).toEqual({ variant: "green", label: "Confirmed" });
    expect(statusChip(node({ id: "1.1", level: 2 })).label).toBe("Hypothesis");
  });
});

describe("the Details panel's words", () => {
  it("S-F2: a reason that is not recorded says Not recorded, never a blank", () => {
    expect(whyText(node({ id: "C1", level: 2, why: null }))).toBe("Not recorded");
    expect(whyText(node({ id: "C1", level: 2, why: "  " }))).toBe("Not recorded");
    expect(whyText(node({ id: "C1", level: 2, why: "Because." }))).toBe("Because.");
  });

  it("F4: the basis says where it came from, in the prototype's words", () => {
    expect(basisText(node({ id: "1.1", level: 2 }))).toBe(
      "Inferred from industry knowledge. Not from your documents.",
    );
    expect(basisText(node({ id: "C1", level: 2, origin: "supplied" }))).toBe(
      "Stated in the supplied model.",
    );
    expect(basisText(node({ id: "1.1.2", level: 3, origin: "added" }))).toBe(
      "Added by you. Not from your documents.",
    );
  });

  it("F4, FND-13: the basis never claims more than the model or the file said once a person changed the node", () => {
    expect(basisText(node({ id: "1.1", level: 2, status: "edited", provenance: "Edited" }))).toBe(
      "Inferred from industry knowledge, then edited by you. Not from your documents.",
    );
    expect(basisText(node({ id: "1.1", level: 2, status: "refined", provenance: "Edited" }))).toBe(
      "Inferred from industry knowledge, then refined with AI. Not from your documents.",
    );
    expect(
      basisText(
        node({ id: "C1", level: 2, origin: "supplied", status: "edited", provenance: "Edited" }),
      ),
    ).toBe("Stated in the supplied model, then edited by you.");
  });

  it("F4: where it sits names the level and walks from the unnumbered root", () => {
    expect(pathText(NODES, "1.1.1")).toBe(
      "Level 3, capability. Equipment loans / 1.1 Request / 1.1.1 Describe the need",
    );
    expect(pathText(NODES, "1.1.1.1")).toContain("Level 4, sub-capability.");
    expect(pathText(NODES, "9")).toBe("Not recorded");
  });
});

describe("the counts and the tree", () => {
  it("FRM-14: the counts are per level, and the single top level is not counted in the line", () => {
    expect(countsLine({ "1": 1, "2": 5, "3": 15, "4": 33 })).toBe(
      "5 groups, 15 capabilities, 33 sub-capabilities",
    );
    expect(countsLine({ "1": 1, "2": 1, "3": 1, "4": 1 })).toBe(
      "1 group, 1 capability, 1 sub-capability",
    );
  });

  it("F4: the tree has no row for the root, groups carry a capability count, order is kept", () => {
    const tree = buildTree(NODES);
    expect(tree.map((item) => item.id)).toEqual(["1.1", "1.2"]);
    expect(tree[0]?.summary).toBe("1 capability");
    expect(tree[1]?.summary).toBe("0 capabilities");
    expect(tree[0]?.children[0]?.children[0]?.level).toBe(4);
    expect(expandableIds(tree)).toEqual(["1.1", "1.1.1"]);
  });

  it("F4 (user request): a capability says how many sub-capabilities are under it, as a group does for its capabilities, and a sub-capability says nothing", () => {
    const tree = buildTree(NODES);
    expect(tree[0]?.children[0]?.summary).toBe("1 sub-capability");
    expect(tree[0]?.children[0]?.children[0]?.summary).toBeUndefined();
  });
});

describe("the phase header", () => {
  it("F1: Describe is current at the start", () => {
    const header = phaseHeader(frame({ stage: "describe", map: null }));
    expect(header.status).toBe("In Progress");
    expect(header.steps.map((s) => s.state)).toEqual(["current", "upcoming", "upcoming"]);
  });

  it("F2: Generate is current while generating and after a failure", () => {
    for (const stage of ["generating", "failed"] as const) {
      const header = phaseHeader(frame({ stage, map: null }));
      expect(header.steps.map((s) => s.state)).toEqual(["done", "current", "upcoming"]);
    }
  });

  it("F4: Review and Confirm says Map to Confirm", () => {
    const header = phaseHeader(frame());
    expect(header.status).toBe("Map to Confirm");
    expect(header.steps.map((s) => s.state)).toEqual(["done", "done", "current"]);
  });

  it("F5: a confirmed baseline shows all three done and its version", () => {
    const header = phaseHeader(
      frame({ stage: "confirmed", map: view({ state: "confirmed", version: "0.1" }) }),
    );
    expect(header.status).toBe("Baseline Version 0.1");
    expect(header.steps.map((s) => s.state)).toEqual(["done", "done", "done"]);
  });

  it("F5: a draft made from a baseline says which version", () => {
    const header = phaseHeader(frame({ map: view({ version: "0.2", from_baseline: true }) }));
    expect(header.status).toBe("Version 0.2, Draft");
  });
});

describe("the note over the map", () => {
  it("F4: a generated map is a hypothesis, with the framework line (FRM-22)", () => {
    const note = noteFor(view(), true);
    expect(note.lead).toBe("This map is a hypothesis.");
    expect(note.text).toContain("refine it with AI");
    // the framework line carries the model's reason for the choice (FRM-22: "and why")
    expect(note.framework).toBe(
      "Structured using A framework: general knowledge, verify externally. Fits.",
    );
  });

  it("FRM-22: a map with no framework says so, and the text promises no Refine before it ships", () => {
    const note = noteFor(
      view({
        framework: { name: null, why: "x", basis: "General knowledge", verify_externally: true },
      }),
      false,
    );
    expect(note.framework).toBe("No recognised framework used.");
    expect(note.text).not.toContain("refine");
  });

  it("F3: a supplied map is never called a hypothesis", () => {
    for (const mode of ["imported", "reference"] as const) {
      const note = noteFor(view({ mode, framework: null }), true);
      expect(note.lead).toBe("Supplied model, imported as given.");
      expect(`${note.lead} ${note.text}`.toLowerCase()).not.toContain("hypothesis");
      expect(note.framework).toBeNull();
    }
  });

  it("F5: a confirmed map no longer tells the person to review and confirm it", () => {
    const note = noteFor(view({ state: "confirmed", version: "0.1" }), true);
    // UIR-02: "Baseline confirmed." is said in a toast and by the chip; the note keeps the caution
    expect(note.lead).toBe("This map is a hypothesis.");
    expect(`${note.lead} ${note.text}`).not.toContain("Baseline confirmed");
    expect(note.text).not.toContain("Review it");
    expect(note.text).not.toContain("confirm it as the baseline");
    expect(footHint(view({ state: "confirmed", version: "0.1" }), true)).toBe(
      "Baseline version 0.1 is frozen.",
    );
  });
});

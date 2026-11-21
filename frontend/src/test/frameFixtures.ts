// Synthetic answers from the Frame API, for tests. Nothing here is BASF text.
import { vi } from "vitest";
import * as frameApi from "../api/frame";
import type { FrameState, MapNode, MapView, RunView } from "../api/frame";

export function mapNode(
  overrides: Partial<MapNode> & Pick<MapNode, "id" | "level" | "name">,
): MapNode {
  return {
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

/** One top level, two groups, two capabilities under the first, one sub-capability under each. */
export function mapNodes(overrides: Partial<MapNode> = {}): MapNode[] {
  return [
    mapNode({ id: "1", level: 1, name: "Equipment loans", ...overrides }),
    mapNode({ id: "1.1", level: 2, name: "Request", parent_id: "1", ...overrides }),
    mapNode({ id: "1.1.1", level: 3, name: "Describe the need", parent_id: "1.1", ...overrides }),
    mapNode({ id: "1.1.1.1", level: 4, name: "Note the item", parent_id: "1.1.1", ...overrides }),
    mapNode({ id: "1.1.2", level: 3, name: "Check availability", parent_id: "1.1", ...overrides }),
    mapNode({ id: "1.1.2.1", level: 4, name: "Look in stock", parent_id: "1.1.2", ...overrides }),
    mapNode({ id: "1.2", level: 2, name: "Issue", parent_id: "1", ...overrides }),
    mapNode({ id: "1.2.1", level: 3, name: "Hand over", parent_id: "1.2", ...overrides }),
    mapNode({ id: "1.2.1.1", level: 4, name: "Record the loan", parent_id: "1.2.1", ...overrides }),
  ];
}

export function mapView(overrides: Partial<MapView> = {}): MapView {
  return {
    version: null,
    state: "draft",
    mode: "generated",
    framework: {
      name: "A public framework",
      why: "It fits the area.",
      basis: "General knowledge",
      verify_externally: true,
    },
    run_id: "run-0001",
    nodes: mapNodes(),
    counts: { "1": 1, "2": 2, "3": 3, "4": 3 },
    checks: { run: ["structure_four_levels"], warnings: [] },
    notes: [],
    changes: 0,
    from_baseline: false,
    ...overrides,
  };
}

export function runView(overrides: Partial<RunView> = {}): RunView {
  return {
    run_id: "run-0001",
    mode: "live",
    status: "running",
    stages: [
      { name: "Reading what you wrote", status: "done" },
      { name: "Building the map", status: "in_progress" },
      { name: "Reading the reply", status: "waiting" },
      { name: "Checking the structure", status: "waiting" },
      { name: "Saving the map", status: "waiting" },
    ],
    counts: { proposed: null, verified: null, rejected: null },
    warnings: [],
    error: null,
    kept: null,
    ...overrides,
  };
}

export function frameState(overrides: Partial<FrameState> = {}): FrameState {
  return {
    stage: "describe",
    mode: "generate",
    name: "Synthetic discovery",
    industry: "Insurance",
    inputs: {
      exercise_about: "Understand how loans are requested.",
      who_for: ["Borrower"],
      kpis: ["Turnaround"],
      extra_context: "",
    },
    import_file: null,
    run: null,
    map: null,
    versions: [],
    stale: [],
    reference: false,
    badge: null,
    chat: null,
    ...overrides,
  };
}

/** The state of a map being reviewed. */
export function reviewState(overrides: Partial<FrameState> = {}): FrameState {
  return frameState({
    stage: "review",
    map: mapView(),
    badge: "live",
    chat: {
      messages: [],
      suggestions: [
        "Add a missing capability",
        "Use our own terminology",
        "Split this capability",
        "Merge duplicates",
      ],
      pending: null,
      failed: null,
    },
    ...overrides,
  });
}

/** The state of a baseline that was confirmed. */
export function confirmedState(overrides: Partial<FrameState> = {}): FrameState {
  return frameState({
    stage: "confirmed",
    map: mapView({
      state: "confirmed",
      version: "0.1",
      nodes: mapNodes({ status: "confirmed" }),
    }),
    versions: [{ version: "0.1", confirmed_at: "2026-11-21T12:00:00.000Z", confirmed_by: "local" }],
    badge: "live",
    ...overrides,
  });
}

/** Stub the Frame calls. `state` is what getFrame answers, or a function for several answers. */
export function stubFrame(state: FrameState | (() => Promise<FrameState>)) {
  const getFrame = vi
    .spyOn(frameApi, "getFrame")
    .mockImplementation(typeof state === "function" ? state : () => Promise.resolve(state));
  return {
    getFrame,
    createInitiative: vi.spyOn(frameApi, "createInitiative"),
    startGeneration: vi.spyOn(frameApi, "startGeneration"),
    cancelRun: vi.spyOn(frameApi, "cancelRun"),
    checkImport: vi.spyOn(frameApi, "checkImport"),
    createByImport: vi.spyOn(frameApi, "createByImport"),
    importInto: vi.spyOn(frameApi, "importInto"),
    editNode: vi.spyOn(frameApi, "editNode"),
    addNode: vi.spyOn(frameApi, "addNode"),
    moveNode: vi.spyOn(frameApi, "moveNode"),
    removeNode: vi.spyOn(frameApi, "removeNode"),
    confirmBaseline: vi.spyOn(frameApi, "confirmBaseline"),
    openNewVersion: vi.spyOn(frameApi, "openNewVersion"),
    startRefine: vi.spyOn(frameApi, "startRefine"),
    applyProposal: vi.spyOn(frameApi, "applyProposal"),
    discardProposal: vi.spyOn(frameApi, "discardProposal"),
    undoProposal: vi.spyOn(frameApi, "undoProposal"),
    downloadMapWorkbook: vi.spyOn(frameApi, "downloadMapWorkbook"),
    downloadMapPdf: vi.spyOn(frameApi, "downloadMapPdf"),
    downloadImportTemplate: vi.spyOn(frameApi, "downloadImportTemplate"),
  };
}

// Synthetic answers from the Overview, Deliverables, Decide and Deliver API, for tests. Nothing here is
// BASF text: the names and requirements are made up.
import { vi } from "vitest";
import * as api from "../api/deliverables";
import type {
  DecideState,
  DeliverableRow,
  DeliverablesState,
  DeliverState,
  OverviewState,
} from "../api/deliverables";

export function overviewState(overrides: Partial<OverviewState> = {}): OverviewState {
  return {
    initiative_id: "ini-00000001",
    name: "Synthetic discovery",
    badge: null,
    next_action: {
      title: "Confirm the baseline",
      body: "Every item is a hypothesis. Refine what is off, then confirm.",
      button: "Open the Map",
      path: "frame",
    },
    pipeline: [
      {
        number: 1,
        name: "Frame",
        line: "Capability Map Creation",
        status: "Map to Confirm",
        state: "current",
        path: "frame",
      },
      {
        number: 2,
        name: "Discover",
        line: "As-Is Assessment",
        status: "Waits for Frame",
        state: "todo",
        path: "discover",
      },
      {
        number: 3,
        name: "Design and Validate",
        line: "Future-State Assessment",
        status: "Waits for Discover",
        state: "todo",
        path: "design",
      },
      {
        number: 4,
        name: "Decide",
        line: "Business Case Establishment",
        status: "Upcoming",
        state: "upcoming",
        path: "decide",
      },
      {
        number: 5,
        name: "Deliver",
        line: "Roadmap and Features",
        status: "Upcoming",
        state: "upcoming",
        path: "deliver",
      },
    ],
    counts: [
      {
        label: "Capability Map",
        value: "Level 1: 2, Level 2: 4, Level 3: 8, Level 4: 0, not confirmed",
      },
      { label: "As-Is Sources", value: null },
      { label: "Process Steps", value: null },
      { label: "Open Items", value: null },
    ],
    decisions: [{ text: "Confirm the baseline", path: "frame" }],
    not_evaluated: [],
    activity: [
      { at: "2026-11-22T14:05:00.000Z", text: "Opened a new version of the capability map" },
    ],
    ...overrides,
  };
}

const ROWS: [string, number, string, string, string][] = [
  ["map", 0, "Capability Map", "Document", "Deterministic"],
  ["hierarchy", 0, "Capability Hierarchy", "Dataset", "Deterministic"],
  ["sources", 1, "As-Is Sources", "Dataset", "Deterministic"],
  ["steps", 1, "Process Steps and Evidence", "Dataset", "Augmented LLM workflow"],
  ["process", 1, "As-Is Process Map", "Document", "Augmented LLM workflow"],
  ["coverage", 1, "Map Against Evidence", "Document", "Augmented LLM workflow"],
  ["items", 1, "Open Items", "Dataset", "Gen AI"],
  ["roles", 1, "Roles and RACI Matrix", "Document", "Augmented LLM workflow"],
  ["questions", 1, "Workshop Questions", "Document", "Gen AI"],
  ["target", 2, "Target Solution Profile", "Record", "Deterministic"],
  ["fitgap", 2, "Fit-Gap Analysis", "Document", "Deterministic"],
  ["requirements", 2, "Requirements", "Document", "Deterministic"],
  ["business_case", 3, "Business Case", "Document", "Not recorded"],
  ["roadmap", 4, "Roadmap and Features", "Document", "Not recorded"],
];
const FIRST_ROW: (typeof ROWS)[number] = ["map", 0, "Capability Map", "Document", "Deterministic"];
const OPEN_PATHS: Record<string, string> = {
  roles: "discover?tab=roles",
  business_case: "decide",
  roadmap: "deliver",
};
const PHASES = ["Frame", "Discover", "Design and Validate", "Decide", "Deliver"];

export function deliverableRow(
  key: string,
  overrides: Partial<DeliverableRow> = {},
): DeliverableRow {
  const found = ROWS.find((row) => row[0] === key) ?? FIRST_ROW;
  const upcoming = key === "business_case" || key === "roadmap";
  return {
    key,
    phase: found[1],
    phase_name: PHASES[found[1]] ?? "Frame",
    name: found[2],
    kind: found[3],
    description: `Synthetic description of ${found[2]}.`,
    output_type: found[4],
    status: upcoming ? "Upcoming" : "Not Created Yet",
    status_variant: upcoming ? "purple" : "neutral",
    contents: null,
    exists: false,
    ready: false,
    reason: upcoming ? "No download format in this version" : "Needs: a thing",
    stale: "not_evaluated",
    formats: [],
    open_path: OPEN_PATHS[key] ?? "frame",
    open_enabled: upcoming,
    ...overrides,
  };
}

export function deliverablesState(
  rows: DeliverableRow[] = ROWS.map((row) => deliverableRow(row[0])),
  overrides: Partial<DeliverablesState> = {},
): DeliverablesState {
  return {
    initiative_id: "ini-00000001",
    name: "Synthetic discovery",
    badge: null,
    rows,
    ready_count: rows.filter((row) => row.ready).length,
    layer: "Internal working draft, not a client deliverable",
    ...overrides,
  };
}

export function decideState(overrides: Partial<DecideState> = {}): DecideState {
  const titles = [
    "Problem and Objectives",
    "Options Considered",
    "Costs and Effort",
    "Benefits",
    "Risks and Dependencies",
    "Recommendation",
    "Approvals",
  ];
  return {
    initiative_id: "ini-00000001",
    name: "Synthetic discovery",
    badge: null,
    banner:
      "Preview of the business case template. Nothing here is generated or saved in this version. Costs and benefits stay blank until real figures are recorded.",
    rows: titles.map((title, index) => ({
      number: index + 1,
      title,
      text: `Synthetic line for ${title}.`,
      chip: index === 5 ? "Pending Your Decision" : index === 6 ? "Not Started" : "Input Needed",
      variant: index < 5 ? "amber" : "neutral",
    })),
    pulled: [
      { label: "Initiative", value: "Synthetic discovery" },
      { label: "Capability Map", value: null },
      { label: "Requirements", value: null },
      { label: "Open Items", value: null },
      { label: "Cost and Effort", value: null },
      { label: "Benefits", value: null },
    ],
    can_do_later: ["Compare options on cost, risk and fit."],
    ...overrides,
  };
}

export function deliverState(overrides: Partial<DeliverState> = {}): DeliverState {
  return {
    initiative_id: "ini-00000001",
    name: "Synthetic discovery",
    badge: null,
    banner: "Preview of the roadmap and features view.",
    columns: [
      { key: "now", title: "Now", sub: "Fits the target as it is", cards: [] },
      { key: "next", title: "Next", sub: "Needs configuration or a process change", cards: [] },
      { key: "later", title: "Later", sub: "Waits on answers or a workaround", cards: [] },
      {
        key: "unplaced",
        title: "No disposition recorded",
        sub: "Not placed until a disposition is recorded",
        cards: [],
      },
    ],
    from_requirements: false,
    mapping_note: "Proposed mapping, not a rule.",
    release_plan: [
      { label: "Release Dates", value: null },
      { label: "Team and Owners", value: null },
      { label: "Features in Scope", value: null },
    ],
    ...overrides,
  };
}

/** Stub the four reads. Each answers its state, or a function for a state that depends on the id. */
export function stubDeliverables(
  answers: {
    overview?: OverviewState | (() => Promise<OverviewState>);
    deliverables?: DeliverablesState | (() => Promise<DeliverablesState>);
    decide?: DecideState | (() => Promise<DecideState>);
    deliver?: DeliverState | (() => Promise<DeliverState>);
  } = {},
) {
  const pick = <T>(value: T | (() => Promise<T>) | undefined, fallback: T) =>
    typeof value === "function"
      ? (value as () => Promise<T>)
      : () => Promise.resolve(value ?? fallback);
  return {
    getOverview: vi
      .spyOn(api, "getOverview")
      .mockImplementation(pick(answers.overview, overviewState())),
    getDeliverables: vi
      .spyOn(api, "getDeliverables")
      .mockImplementation(pick(answers.deliverables, deliverablesState())),
    getDecide: vi.spyOn(api, "getDecide").mockImplementation(pick(answers.decide, decideState())),
    getDeliver: vi
      .spyOn(api, "getDeliver")
      .mockImplementation(pick(answers.deliver, deliverState())),
  };
}

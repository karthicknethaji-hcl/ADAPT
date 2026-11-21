// Synthetic answers from the Discover API, for tests. Nothing here is BASF text: the file names, the
// roles and the counts are made up.
import { vi } from "vitest";
import * as discoverApi from "../api/discover";
import type {
  CoverageView,
  DiscoverState,
  NotSuppliedItem,
  PhaseStepState,
  SourceItem,
} from "../api/discover";
import * as refineApi from "../api/discoverRefine";
import type { RefineMessage, RefineProposal, RefineState } from "../api/discoverRefine";
import * as frameApi from "../api/frame";
import type { RunView } from "../api/frame";
import { syntheticFindings } from "./mapFixtures";

/** A Not Supplied item the model proposed and nobody has changed (synthetic). */
export function notSupplied(overrides: Partial<NotSuppliedItem> = {}): NotSuppliedItem {
  return {
    id: "NS-1",
    name: "Synthetic missing form",
    disposition: "Needed",
    disposition_is_proposal: true,
    provenance: "Automated",
    provenance_wording: "Proposed by the model, checked by script",
    source_id: "S1",
    location: "p. 3",
    proposed_by_model: true,
    changed_by_you: false,
    original: null,
    provenance_text: "Proposed by the model",
    history: [],
    ...overrides,
  };
}

export const STEP_NAMES = ["Collect Evidence", "Assess", "Validate Findings", "Approve Baseline"];

function phase(states: PhaseStepState[], approved = false): DiscoverState["phase"] {
  return {
    chip: approved ? "Process Map approved, Version 0.1" : "In Progress",
    version: "0.1",
    approved,
    steps: STEP_NAMES.map((name, index) => ({ name, state: states[index] ?? "todo" })),
  };
}

export const covered = (
  read_as_text: number,
  read_from_images = 0,
  cannot_be_read = 0,
): CoverageView => ({ read_as_text, read_from_images, cannot_be_read });

export function source(overrides: Partial<SourceItem> = {}): SourceItem {
  return {
    id: "S1",
    file_name: "training-deck.pdf",
    role: "As-Is",
    pages: 10,
    pages_recorded: null,
    size_bytes: 1000,
    added_at: "2026-11-21T10:00:00Z",
    synthetic: true,
    coverage: covered(10),
    slice_of_another_source: false,
    ...overrides,
  };
}

export const FROZEN_LIST = [
  "Sources and page inventory",
  "Evidence units",
  "Stages and lanes",
  "Process steps and flows",
  "Capability links (with the map version used)",
  "Handovers and control points, computed from the above",
];
export const NOT_BUILT_LIST = [
  "Roles and RACI",
  "Map vs Evidence",
  "Gaps and Questions",
  "Solution Options",
];

/** The approval part of the state before any approval. */
export function approvalParts(
  overrides: Partial<Pick<DiscoverState, "approval" | "approval_blockers" | "can_approve">> = {},
): Pick<DiscoverState, "approval" | "approval_blockers" | "can_approve"> {
  return {
    approval: {
      version: "0.1",
      date: null,
      frozen: FROZEN_LIST,
      not_built: NOT_BUILT_LIST,
      not_built_text: "not built in this version",
      approved: false,
      draft: false,
      footer: null,
      versions: [],
    },
    approval_blockers: { unchecked_image_steps: 0, other: null, footer: null },
    can_approve: false,
    ...overrides,
  };
}

/** Nothing added yet: the Collect Evidence screen, a confirmed baseline, Live AI allowed. */
export function discoverState(overrides: Partial<DiscoverState> = {}): DiscoverState {
  return {
    initiative_id: "ini-00000002",
    name: "Synthetic discovery",
    screen: "collect",
    phase: phase(["current", "todo", "todo", "todo"]),
    badge: null,
    reference: false,
    sources: [],
    totals: {
      sources: 0,
      pages: 0,
      read_as_text: 0,
      read_from_images: 0,
      cannot_be_read: 0,
    },
    unread: {
      has_unreadable: false,
      pages: [],
      acknowledged: false,
      acknowledged_by: null,
      acknowledged_at: null,
    },
    mentioned_not_supplied: null,
    baseline: { status: "confirmed", confirmed: true, version: "0.1", current_version: "0.1" },
    stale: { stale: false, links_made_against: null, current_version: "0.1" },
    live_ai: { allowed: true, reason: null, notice: null },
    can_start: false,
    cannot_start_reason:
      "Add at least one source with the role As-Is before starting. Nothing was started.",
    can_retry: false,
    run: null,
    findings: null,
    ...approvalParts({
      approval_blockers: {
        unchecked_image_steps: 0,
        other: "There is no process map to approve yet. Nothing was changed.",
        footer: "There is no process map to approve yet. Nothing was changed.",
      },
    }),
    ...overrides,
  };
}

/** Sources added: four sources, 78 pages, 5 read from images, 1 that can't be read (the prototype's
 * numbers, made up for tests). */
export function assessState(overrides: Partial<DiscoverState> = {}): DiscoverState {
  const sources = [
    source({ id: "S1", file_name: "deck-one.pdf", pages: 40, coverage: covered(34, 5, 1) }),
    source({ id: "S2", file_name: "form-one.pdf", pages: 4, coverage: covered(4) }),
    source({ id: "S3", file_name: "form-two.pdf", pages: 4, coverage: covered(4) }),
    source({
      id: "S4",
      file_name: "manual.pdf",
      role: "Reference",
      pages: 30,
      coverage: covered(30),
    }),
  ];
  return discoverState({
    screen: "assess",
    phase: phase(["done", "current", "todo", "todo"]),
    sources,
    totals: {
      sources: 4,
      pages: 78,
      read_as_text: 72,
      read_from_images: 5,
      cannot_be_read: 1,
    },
    unread: {
      has_unreadable: true,
      pages: [{ source_id: "S1", pages: [7] }],
      acknowledged: false,
      acknowledged_by: null,
      acknowledged_at: null,
    },
    can_start: false,
    cannot_start_reason:
      "Acknowledge the pages that cannot be read before starting. Nothing was started.",
    ...overrides,
  });
}

/** The same sources with every page readable: Start is allowed. */
export function readyState(overrides: Partial<DiscoverState> = {}): DiscoverState {
  return assessState({
    totals: { sources: 4, pages: 78, read_as_text: 78, read_from_images: 0, cannot_be_read: 0 },
    sources: assessState().sources.map((item) => ({ ...item, coverage: covered(item.pages ?? 0) })),
    unread: {
      has_unreadable: false,
      pages: [],
      acknowledged: false,
      acknowledged_by: null,
      acknowledged_at: null,
    },
    can_start: true,
    cannot_start_reason: null,
    ...overrides,
  });
}

export const RUN_STAGE_NAMES = [
  "Reading the documents",
  "Extracting steps and roles",
  "Building the process map",
  "Linking steps to the capability map",
  "Finding gaps and unknowns",
];

export function discoverRun(overrides: Partial<RunView> = {}): RunView {
  return {
    run_id: "run-0002",
    mode: "live",
    status: "running",
    stages: [
      { name: RUN_STAGE_NAMES[0] ?? "", status: "done" },
      { name: RUN_STAGE_NAMES[1] ?? "", status: "in_progress" },
      { name: RUN_STAGE_NAMES[2] ?? "", status: "waiting" },
      { name: RUN_STAGE_NAMES[3] ?? "", status: "waiting" },
      { name: RUN_STAGE_NAMES[4] ?? "", status: "waiting" },
    ],
    counts: { proposed: 12, verified: 9, rejected: 3 },
    warnings: [],
    error: null,
    kept: null,
    ...overrides,
  };
}

export function runningState(overrides: Partial<DiscoverState> = {}): DiscoverState {
  return readyState({
    screen: "running",
    run: discoverRun(),
    can_start: false,
    cannot_start_reason: "An analysis is already running on this initiative. Nothing was started.",
    ...overrides,
  });
}

/** The findings screen of an analysed initiative. */
export function findingsState(overrides: Partial<DiscoverState> = {}): DiscoverState {
  return readyState({
    screen: "process_map",
    phase: phase(["done", "done", "current", "todo"]),
    run: discoverRun({
      status: "completed",
      stages: RUN_STAGE_NAMES.map((name) => ({ name, status: "done" as const })),
    }),
    mentioned_not_supplied: [],
    findings: syntheticFindings(),
    can_start: false,
    cannot_start_reason:
      "The analysis of this initiative has already completed. Nothing was started.",
    ...approvalParts({
      approval_blockers: {
        unchecked_image_steps: 1,
        other: null,
        footer:
          "1 image-read step needs a Review before approval. Select a step marked “To check”.",
      },
    }),
    ...overrides,
  });
}

/** The same findings after the baseline was approved: version 0.1 is frozen. */
export function approvedState(overrides: Partial<DiscoverState> = {}): DiscoverState {
  return findingsState({
    phase: phase(["done", "done", "done", "done"], true),
    ...approvalParts({
      approval: {
        version: "0.1",
        date: "2026-11-22",
        frozen: FROZEN_LIST,
        not_built: NOT_BUILT_LIST,
        not_built_text: "not built in this version",
        approved: true,
        draft: false,
        footer: "Process Map baseline approved. Version 0.1 is frozen.",
        versions: [
          {
            version: "0.1",
            date: "2026-11-22",
            confirmed_by: "local",
            mode: "live",
            map_version: "0.1",
          },
        ],
      },
    }),
    ...overrides,
  });
}

/** The reference initiative: findings open, sources as recorded with no role and no counted pages. */
export function referenceDiscoverState(overrides: Partial<DiscoverState> = {}): DiscoverState {
  return discoverState({
    initiative_id: "ini-00000001",
    name: "SWIFT PTW",
    screen: "process_map",
    phase: phase(["done", "done", "current", "todo"]),
    badge: "reference",
    reference: true,
    sources: [
      source({
        id: "R1",
        file_name: "recorded-one.pdf",
        role: null,
        pages: null,
        pages_recorded: "12",
        size_bytes: null,
        added_at: null,
        synthetic: false,
        coverage: null,
      }),
      source({
        id: "R2",
        file_name: "recorded-two.pdf",
        role: null,
        pages: null,
        pages_recorded: null,
        size_bytes: null,
        added_at: null,
        synthetic: false,
        coverage: null,
      }),
    ],
    totals: {
      sources: 2,
      pages: null,
      read_as_text: null,
      read_from_images: null,
      cannot_be_read: null,
    },
    mentioned_not_supplied: [
      {
        id: "NS-1",
        name: "Synthetic missing form",
        disposition: "Needed",
        disposition_is_proposal: false,
        provenance: "Manual",
        provenance_wording: "Manual",
        source_id: "R1",
        location: "p. 2",
        proposed_by_model: false,
        changed_by_you: false,
        original: null,
        provenance_text: "Manual",
        history: [],
      },
    ],
    baseline: { status: "supplied", confirmed: false, version: null, current_version: "0.1" },
    live_ai: null,
    ...approvalParts({ can_approve: true }),
    can_start: false,
    cannot_start_reason:
      "The loaded reference data is not analysed again; it is shown as it was recorded. Nothing was started.",
    findings: syntheticFindings({
      map_version: null,
      open_counts: { not_read: null, outside_the_map: null, total: null },
    }),
    ...overrides,
  });
}

/** Stub the Discover calls. `state` is what getDiscover answers, or a function for several answers.
 * Every change call is spied with no answer of its own: a test that reaches one gives it one. */
export function stubDiscover(state: DiscoverState | (() => Promise<DiscoverState>)) {
  const refine = stubRefine();
  const getDiscover = vi
    .spyOn(discoverApi, "getDiscover")
    .mockImplementation(typeof state === "function" ? state : () => Promise.resolve(state));
  return {
    ...refine,
    getDiscover,
    addSource: vi.spyOn(discoverApi, "addSource"),
    setRole: vi.spyOn(discoverApi, "setRole"),
    acknowledgeUnread: vi.spyOn(discoverApi, "acknowledgeUnread"),
    startAssessment: vi.spyOn(discoverApi, "startAssessment"),
    retryAssessment: vi.spyOn(discoverApi, "retryAssessment"),
    approveBaseline: vi.spyOn(discoverApi, "approveBaseline"),
    editItem: vi.spyOn(discoverApi, "editItem"),
    openNextVersion: vi.spyOn(discoverApi, "openNextVersion"),
    cancelRun: vi.spyOn(frameApi, "cancelRun"),
  };
}

// --- Refine with AI on the Process Map ----------------------------------------------------------

/** A proposal the model offered, synthetic and pending unless said otherwise. */
export function refineProposal(overrides: Partial<RefineProposal> = {}): RefineProposal {
  return {
    id: "P-1",
    op: "reassign_lane",
    title: "Move ST-03 to the role “Manager”",
    detail: "The source names the manager at this step.",
    reason: "The source names the manager at this step.",
    status: "pending",
    can_undo: false,
    ...overrides,
  };
}

export function refineMessage(overrides: Partial<RefineMessage> = {}): RefineMessage {
  return {
    id: "M-1",
    role: "user",
    text: "Check the roles",
    at: "2026-11-22T09:00:00Z",
    clarification: null,
    proposals: [],
    ...overrides,
  };
}

/** The conversation as the backend sends it: empty, with the pills of the v1 prompt. */
export function refineState(overrides: Partial<RefineState> = {}): RefineState {
  return {
    messages: [],
    pills: ["Check the roles"],
    pending: null,
    failed: null,
    can_apply: true,
    cannot_apply_reason: null,
    prompt_version: 1,
    ...overrides,
  };
}

/** Stub the Refine calls. `state` is what getRefine answers, or a function for several answers.
 * The change calls are spied with no answer of their own: a test that reaches one gives it one. */
export function stubRefine(state: RefineState | (() => Promise<RefineState>) = refineState()) {
  const getRefine = vi
    .spyOn(refineApi, "getRefine")
    .mockImplementation(typeof state === "function" ? state : () => Promise.resolve(state));
  return {
    getRefine,
    askRefine: vi.spyOn(refineApi, "askRefine"),
    applyRefine: vi.spyOn(refineApi, "applyRefine"),
    discardRefine: vi.spyOn(refineApi, "discardRefine"),
    undoRefine: vi.spyOn(refineApi, "undoRefine"),
  };
}

// Synthetic answers from the Design API, for tests. Nothing here is BASF text: the vendors, products,
// quotes and requirements are made up. The counts of a state are worked out from its lines here,
// because a test fixture has no backend to count them.
import { vi } from "vitest";
import * as designApi from "../api/design";
import type {
  DesignLine,
  DesignRun,
  DesignState,
  LineDetails,
  StageTiming,
  SuggestedCategory,
  SuggestedProduct,
  Suggestions,
  TargetProfile,
  UnitRef,
} from "../api/design";
import * as frameApi from "../api/frame";

export const FITGAP_STAGES = [
  "Reading the target documents",
  "Drafting requirement text",
  "Classifying each requirement",
];

export const unit = (overrides: Partial<UnitRef> = {}): UnitRef => ({
  unit_id: "TU-001",
  source_id: "T1",
  location: "page 12",
  quote: "A mandatory field can be added to a permit type.",
  ...overrides,
});

/** One requirement and its fit-gap line (synthetic). The default is a Standard Fit with a quote. */
export function designLine(n: number, overrides: Partial<DesignLine> = {}): DesignLine {
  const id = String(n).padStart(3, "0");
  return {
    req_id: `REQ-${id}`,
    fg_id: `FG-${id}`,
    description: `Synthetic requirement ${id}`,
    today: `Synthetic rule words ${id}.`,
    needed: `A synthetic neutral need ${id}.`,
    must_have: "proposed_no",
    must_have_word: "No (proposed)",
    disposition: "Standard Fit",
    gap_type: "None",
    target_source: "T1, page 12",
    target_units: [unit({ unit_id: `TU-${id}` })],
    trigger_words: [],
    reading: null,
    local_change: null,
    question: null,
    search_partial: false,
    basis: "Stated",
    confidence: "High",
    provenance: "Automated",
    verification: "verified",
    rejected_reason: null,
    proposed_disposition: null,
    edited: false,
    rule_id: `SD-${n}`,
    source_id: "S1",
    location: "page 3",
    run_id: "run-0003",
    at: "2026-11-22T10:00:00Z",
    ...overrides,
  };
}

/** Ten synthetic lines, four of them with a recorded disposition and none a Must-Have gate blocker
 * unless a test says so. */
export function tenLines(): DesignLine[] {
  const none = { disposition: null, gap_type: null, target_source: null, target_units: [] };
  return [
    designLine(1),
    designLine(2, { disposition: "Configurable", gap_type: "Compliance or Control" }),
    designLine(3, { disposition: "Local Process Change", gap_type: "Process", edited: true }),
    designLine(4, {
      disposition: "Unsupported",
      gap_type: "Feature",
      must_have: "proposed_yes",
      must_have_word: "Yes (proposed)",
    }),
    designLine(5, none),
    designLine(6, none),
    designLine(7, none),
    designLine(8, none),
    designLine(9, none),
    designLine(10, none),
  ];
}

export function countsOf(lines: DesignLine[]): DesignState["counts"] {
  const by = (word: string) => lines.filter((line) => line.disposition === word).length;
  const open = lines
    .filter((line) => line.must_have === "proposed_yes" && line.disposition === null)
    .map((line) => line.req_id);
  return {
    requirements: lines.length,
    with_disposition: lines.filter((line) => line.disposition !== null).length,
    not_recorded: lines.filter((line) => line.disposition === null).length,
    standard_fit: by("Standard Fit"),
    configurable: by("Configurable"),
    local_process_change: by("Local Process Change"),
    unsupported: by("Unsupported"),
    not_evidenced: by("Not Evidenced"),
    must_have_proposed: lines.filter((line) => line.must_have === "proposed_yes").length,
    must_have_open: open,
  };
}

export const profile = (overrides: Partial<TargetProfile> = {}): TargetProfile => ({
  vendor: "Example Vendor",
  product: "Example Permit Product",
  edition: null,
  version: null,
  deployment: "Not Decided",
  stands: "Selected",
  chosen_from: "entered",
  category: null,
  label: "Example Vendor Example Permit Product",
  ...overrides,
});

export const suggestedProduct = (overrides: Partial<SuggestedProduct> = {}): SuggestedProduct => ({
  vendor: "Example Vendor One",
  product: "Example Permit Suite",
  name_certainty: "Confident this exists",
  solution_kind: "COTS product",
  deployment: "Cloud",
  fit_line: "Built around the permit life cycle.",
  watch_out: "It may need integration with other systems.",
  commonly_considered_for: ["Permit issue", "Isolation"],
  pick_id: "0.0",
  ...overrides,
});

export function suggestions(overrides: Partial<Suggestions> = {}): Suggestions {
  const categories: SuggestedCategory[] = [
    {
      category: "Permit-to-work platforms",
      why_relevant: "The findings describe permit issue and closure.",
      driven_by: ["REQ-001"],
      products: [
        suggestedProduct(),
        suggestedProduct({
          vendor: null,
          product: null,
          name_certainty: "Unsure",
          solution_kind: "Configurable platform",
          deployment: "Not known",
          fit_line: "A low-code platform that you configure yourself.",
          watch_out: "The controls are built and tested by you.",
          commonly_considered_for: [],
          pick_id: "0.1",
        }),
      ],
    },
  ];
  return {
    categories,
    basis: "General Knowledge",
    verify_externally: true,
    knowledge_may_be_out_of_date: true,
    notes: ["Names are examples, not a ranking."],
    run_id: "run-0001",
    at: "2026-11-22T09:00:00Z",
    ...overrides,
  };
}

export function designRun(overrides: Partial<DesignRun> = {}): DesignRun {
  return {
    run_id: "run-0003",
    mode: "live",
    status: "running",
    stages: [
      { name: FITGAP_STAGES[0] ?? "", status: "done" },
      { name: FITGAP_STAGES[1] ?? "", status: "in_progress" },
      { name: FITGAP_STAGES[2] ?? "", status: "waiting" },
    ],
    counts: { proposed: null, verified: null, rejected: null },
    warnings: [],
    error: null,
    kept: null,
    rejections: [],
    ...overrides,
  };
}

export const timing = (stage: string, seconds: number, status: StageTiming["status"] = "done") => ({
  stage,
  status,
  started_at: "2026-11-22T10:00:00Z",
  ended_at: "2026-11-22T10:00:12Z",
  seconds,
  reason: null,
});

const FROZEN_SENTENCE = "Version 0.1 is confirmed and frozen. Open version 0.2 to change it.";

/** The whole screen's state. The default is a fit-gap made for an entered target with one document:
 * ten lines, four with a disposition. */
export function designState(overrides: Partial<DesignState> = {}): DesignState {
  const lines = overrides.lines ?? tenLines();
  const base: DesignState = {
    initiative_id: "ini-00000002",
    name: "Synthetic discovery",
    reference: false,
    badge: null,
    target: profile(),
    suggestions: null,
    documents: [
      {
        id: "T1",
        file: "target-guide.pdf",
        role: "Target",
        pages: "60",
        origin: "design",
        units: 120,
      },
    ],
    reading: { sentence: "120 units were made from 60 pages.", not_read: [], units: 120 },
    lines,
    counts: countsOf(lines),
    phase: {
      chip: "In Progress",
      approved: false,
      frozen: false,
      version: "0.1",
      draft: "0.1",
      record: null,
      frozen_sentence: null,
      footer: null,
    },
    stale: { stale: false, reasons: [] },
    gate: {
      can_confirm: false,
      blocker: "REQ-004 is a Must-Have with no recorded disposition.",
      must_have_open: ["REQ-004"],
    },
    generated: {
      at: "2026-11-22T10:00:00Z",
      mode: "live",
      run_id: "run-0003",
      discover_version: "0.1",
      target_label: "Example Vendor Example Permit Product",
      search_coverage: "complete",
      documents: 1,
    },
    generated_line: "Generated 2026-11-22, run run-0003",
    run: null,
    run_kind: null,
    timings: [],
    sample: null,
    search_partial: false,
    cannot_run_reason: null,
    can_retry: false,
    cannot_suggest_reason: null,
    run_needs_model: true,
    refine_enabled: false,
    can_open_next_version: false,
  };
  return { ...base, ...overrides, counts: overrides.counts ?? countsOf(lines) };
}

/** Nothing chosen yet: the first step. */
export const noTargetState = (overrides: Partial<DesignState> = {}) =>
  designState({
    target: null,
    documents: [],
    reading: null,
    generated: null,
    generated_line: null,
    lines: [],
    gate: { can_confirm: false, blocker: "Choose a target solution first.", must_have_open: [] },
    ...overrides,
  });

/** A target and no fit-gap yet: the target documents step. */
export const documentsStepState = (overrides: Partial<DesignState> = {}) =>
  designState({
    documents: [],
    reading: null,
    generated: null,
    generated_line: null,
    lines: tenLines().map((line) => ({
      ...line,
      disposition: null,
      gap_type: null,
      target_source: null,
      target_units: [],
    })),
    ...overrides,
  });

/** A fit-gap confirmed and frozen. */
export const confirmedState = (overrides: Partial<DesignState> = {}) =>
  designState({
    phase: {
      chip: "Confirmed, Version 0.1",
      approved: true,
      frozen: true,
      version: "0.1",
      draft: null,
      record: null,
      frozen_sentence: FROZEN_SENTENCE,
      footer: "Fit-gap confirmed. Version 0.1 is frozen.",
    },
    gate: { can_confirm: false, blocker: null, must_have_open: [] },
    can_open_next_version: true,
    ...overrides,
  });

export function lineDetails(line: DesignLine, overrides: Partial<LineDetails> = {}): LineDetails {
  return {
    line,
    where_it_sits: [{ capability_id: "C-1", path: "1.1 Plan the work", status: "Evidenced" }],
    steps: [{ id: "ST-06", label: "Record gas levels before issue" }],
    sources_say: ["Gas levels are recorded before issue."],
    as_is: "Gas levels are recorded before issue (ST-06)",
    history: [],
    citable: [unit({ unit_id: "TU-001" }), unit({ unit_id: "TU-002", location: "page 15" })],
    ...overrides,
  };
}

/** Stub the Design calls. `state` is what getDesign answers, or a function for several answers. Every
 * change call is spied with no answer of its own: a test that reaches one gives it one. */
export function stubDesign(state: DesignState | (() => Promise<DesignState>)) {
  const getDesign = vi
    .spyOn(designApi, "getDesign")
    .mockImplementation(typeof state === "function" ? state : () => Promise.resolve(state));
  const resolved = typeof state === "function" ? null : state;
  return {
    getDesign,
    saveTarget: vi.spyOn(designApi, "saveTarget"),
    pickSuggestion: vi.spyOn(designApi, "pickSuggestion"),
    suggestOptions: vi.spyOn(designApi, "suggestOptions"),
    addTargetDocument: vi.spyOn(designApi, "addTargetDocument"),
    getLineDetails: vi.spyOn(designApi, "getLineDetails").mockImplementation((_id, reqId) => {
      const line = resolved?.lines.find((item) => item.req_id === reqId) ?? designLine(1);
      return Promise.resolve(lineDetails(line));
    }),
    editLine: vi.spyOn(designApi, "editLine"),
    deleteRequirement: vi.spyOn(designApi, "deleteRequirement"),
    runFitgap: vi.spyOn(designApi, "runFitgap"),
    confirmFitgap: vi.spyOn(designApi, "confirmFitgap"),
    openNextDesignVersion: vi.spyOn(designApi, "openNextDesignVersion"),
    cancelRun: vi.spyOn(frameApi, "cancelRun"),
  };
}

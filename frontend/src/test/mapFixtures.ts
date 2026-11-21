// Synthetic Process Map data for tests: four stages, three roles, six steps, four flows and the
// handovers and open items that follow from them. Every word is invented; nothing here is BASF text.
import { vi } from "vitest";
import * as mapApi from "../api/discoverMap";
import type {
  DiscoverFindings,
  MapFlow,
  MapStep,
  StepDetails,
  EvidenceItem,
} from "../api/discoverMap";

export const emptyFindings = (overrides: Partial<DiscoverFindings> = {}): DiscoverFindings => ({
  stages: [],
  lanes: [],
  variants: [],
  steps: [],
  flows: [],
  handovers: [],
  unknown_lane_edges: 0,
  unresolved_flows: 0,
  backward_flows: [],
  control_points: [],
  open_items: [],
  open_counts: { not_read: 0, outside_the_map: 0, total: 0 },
  needs_review: 0,
  map_version: "0.1",
  ...overrides,
});

export function step(id: string, overrides: Partial<MapStep> = {}): MapStep {
  return {
    id,
    label: `Synthetic step ${id}`,
    lane_id: "l-1",
    stage_id: "s-1",
    variant: null,
    basis: "Stated",
    confidence: "High",
    provenance: "Automated",
    verification: "verified",
    review: "not_reviewed",
    unit_ids: [`EU-S1-001-${id.slice(-2)}`],
    is_control: false,
    source_id: "S1",
    location: "p. 3",
    mode: "text",
    added_by_person: false,
    flags: { image_read_unchecked: false, inferred_low: false, has_open_item: false },
    needs_review: false,
    capability_paths: [{ l3_id: "C-1.1", l4_id: null }],
    outside_the_map: false,
    rejected: false,
    edited: false,
    handover: null,
    open_item_ids: [],
    flag_words: [],
    page: 3,
    source_line: "S1, page 3",
    ...overrides,
  };
}

export function flow(from: string, to: string, overrides: Partial<MapFlow> = {}): MapFlow {
  return {
    from_id: from,
    to_id: to,
    kind: "stated",
    removed: false,
    variant: null,
    source_id: "S1",
    location: "p. 3",
    basis: "Stated",
    confidence: "High",
    provenance: "Automated",
    verification: "verified",
    ...overrides,
  };
}

/** The synthetic map. ST-03 and ST-04 need review (a low-confidence inference and an image-read
 * step), ST-05 was added by a person, ST-06 is rejected. */
export function syntheticFindings(overrides: Partial<DiscoverFindings> = {}): DiscoverFindings {
  return emptyFindings({
    stages: [
      { id: "s-1", name: "Apply" },
      { id: "s-2", name: "Check" },
      { id: "s-3", name: "Approve" },
      { id: "s-4", name: "Release" },
    ],
    lanes: [
      { id: "l-1", name: "Clerk", variant: null, not_stated: false },
      { id: "l-2", name: "Manager", variant: null, not_stated: false },
      { id: "l-3", name: "Officer", variant: null, not_stated: false },
    ],
    steps: [
      step("ST-01", { label: "Receive the application", source_line: "S1, page 2", page: 2 }),
      step("ST-02", {
        label: "Check the identity papers",
        stage_id: "s-2",
        handover: "H1",
        source_line: "S1, page 4",
        page: 4,
      }),
      step("ST-03", {
        label: "Approve the file",
        lane_id: "l-2",
        stage_id: "s-3",
        basis: "Inferred",
        confidence: "Low",
        needs_review: true,
        handover: "H2",
        flags: { image_read_unchecked: false, inferred_low: true, has_open_item: true },
        flag_words: ["Low Confidence", "Open Item OI-1"],
        open_item_ids: ["OI-1"],
        is_control: true,
        source_line: "Control. S1, page 5",
        page: 5,
      }),
      step("ST-04", {
        label: "Sign the release form",
        lane_id: "l-3",
        stage_id: "s-4",
        mode: "vision",
        verification: "vision_spot_check_pending",
        needs_review: true,
        flags: { image_read_unchecked: true, inferred_low: false, has_open_item: false },
        flag_words: ["Image Page to Check"],
        source_line: "S1, page 24",
        page: 24,
      }),
      step("ST-05", {
        label: "Stamp the release",
        lane_id: "l-3",
        stage_id: "s-4",
        added_by_person: true,
        basis: "Added by You",
        provenance: "Manual",
        unit_ids: [],
        source_id: "Not stated in source",
        location: "Not stated in source",
        page: null,
        source_line: "Added by you, not in source",
      }),
      step("ST-06", {
        label: "Archive the copy",
        lane_id: "l-1",
        stage_id: "s-4",
        rejected: true,
        review: "rejected",
        verification: "rejected",
        source_line: "S1, page 9",
        page: 9,
      }),
    ],
    flows: [
      flow("ST-01", "ST-02"),
      flow("ST-02", "ST-03"),
      flow("ST-03", "ST-04"),
      flow("ST-04", "ST-05", {
        kind: "added",
        basis: "Added by You",
        provenance: "Manual",
        source_id: "Not stated in source",
      }),
    ],
    handovers: [
      {
        id: "H1",
        variant: null,
        from_lane: "l-1",
        to_lane: "l-2",
        from_step: "ST-02",
        to_step: "ST-03",
        backward: false,
      },
      {
        id: "H2",
        variant: null,
        from_lane: "l-2",
        to_lane: "l-3",
        from_step: "ST-03",
        to_step: "ST-04",
        backward: false,
      },
    ],
    control_points: [{ step_id: "ST-03", variant: null, via: "model", path_names: [] }],
    open_items: [
      {
        kind: "Outside the Map",
        id: "OI-1",
        source_id: "S1",
        page: 5,
        step_id: "ST-03",
        reason: "The step is not placed on the capability map.",
      },
    ],
    open_counts: { not_read: 0, outside_the_map: 1, total: 1 },
    needs_review: 2,
    ...overrides,
  });
}

/** The same map with two named variants: ST-01 and ST-02 in CW, ST-03 and ST-04 in HW, each with
 * its own lanes. */
export function variantFindings(): DiscoverFindings {
  const base = syntheticFindings();
  return {
    ...base,
    variants: ["CW", "HW"],
    lanes: [
      { id: "l-1", name: "Clerk", variant: "CW", not_stated: false },
      { id: "l-2", name: "Manager", variant: "CW", not_stated: false },
      { id: "l-4", name: "Clerk", variant: "HW", not_stated: false },
      { id: "l-5", name: "Officer", variant: "HW", not_stated: false },
    ],
    steps: base.steps.map((entry) =>
      entry.id === "ST-01" || entry.id === "ST-02"
        ? { ...entry, variant: "CW" }
        : entry.id === "ST-03"
          ? { ...entry, variant: "HW", lane_id: "l-4" }
          : { ...entry, variant: "HW", lane_id: "l-5" },
    ),
    flows: base.flows.filter((entry) => entry.from_id !== "ST-02"),
    handovers: [],
  };
}

export const evidence = (overrides: Partial<EvidenceItem> = {}): EvidenceItem => ({
  unit_id: "EU-S1-001-01",
  source_id: "S1",
  source_file: "training-deck.pdf",
  page: 3,
  quote: "The clerk receives the application and logs it.",
  line_index: 4,
  relation_from_arrow: false,
  mode: "text",
  verification: "verified",
  ...overrides,
});

/** The Details of a step, a text step by default. */
export function stepDetails(id = "ST-01", overrides: Partial<StepDetails> = {}): StepDetails {
  return {
    id,
    label: `Synthetic step ${id}`,
    lane: "Clerk",
    lane_id: "l-1",
    stage: "Apply",
    stage_id: "s-1",
    variant: "Not named in source",
    basis: "Stated",
    confidence: "High",
    confidence_source: null,
    provenance_text: "Automated",
    verification: "verified",
    review: "not_reviewed",
    review_label: "Not Reviewed",
    rejected_by_check: false,
    can_accept: true,
    can_edit: true,
    can_reject: true,
    can_restore: false,
    can_reset: false,
    flags: [],
    original_label: null,
    edit_reason: null,
    added_by_person: false,
    added_reason: null,
    control_point: { value: false, set_by_person: false, reason: null, path_names: [] },
    evidence: [evidence()],
    flow_from: [],
    flow_to: [
      {
        step_id: "ST-02",
        label: "Check the identity papers",
        kind: "stated",
        added_by_you: false,
        backward: false,
      },
    ],
    capability_paths: ["1 Plan / 1.1 Prepare / 1.1.2 Receive"],
    outside_the_map: false,
    roles: null,
    checks: [
      { ok: true, text: "Quote found on page 3" },
      { ok: true, text: "Location matches the source" },
    ],
    checks_recorded: true,
    comments: [],
    history: [],
    page_checks: [],
    ...overrides,
  };
}

/** An image-read step on page 24 of S1: its page waits for a check. */
export function imageReadDetails(id = "ST-04"): StepDetails {
  return stepDetails(id, {
    label: "Sign the release form",
    lane: "Officer",
    lane_id: "l-3",
    stage: "Release",
    stage_id: "s-4",
    basis: "Inferred",
    confidence: "Low",
    provenance_text: "Automated, pending a page check",
    verification: "vision_spot_check_pending",
    flags: ["Image Page to Check"],
    evidence: [
      evidence({
        page: 24,
        quote: "Sign the release form",
        mode: "vision",
        verification: "vision_spot_check_pending",
      }),
    ],
    checks: [{ ok: false, text: "Image-read page: the page has not been checked by a person" }],
    page_checks: [{ source_id: "S1", page: 24, units_to_check: 4, checked: false }],
    flow_from: [
      {
        step_id: "ST-03",
        label: "Approve the file",
        kind: "stated",
        added_by_you: false,
        backward: false,
      },
    ],
    flow_to: [],
  });
}

/** A step a person added: it has no source text, and its flows are marked Added by You. */
export function addedDetails(id = "ST-05"): StepDetails {
  return stepDetails(id, {
    label: "Stamp the release",
    lane: "Officer",
    lane_id: "l-3",
    stage: "Release",
    stage_id: "s-4",
    basis: "Added by You",
    confidence: "High",
    confidence_source: "rule",
    provenance_text: "Manual",
    verification: "verified_by_human",
    added_by_person: true,
    added_reason: "The documents do not show the stamp.",
    evidence: [],
    checks: [],
    checks_recorded: false,
    capability_paths: [],
    outside_the_map: true,
    flow_from: [
      {
        step_id: "ST-04",
        label: "Sign the release form",
        kind: "added",
        added_by_you: true,
        backward: false,
      },
    ],
    flow_to: [],
  });
}

/** Spies on every call the Process Map makes. A call a test reaches is given its answer there:
 * a spy with none would call the real function and reach for the network. */
export function stubMapApi() {
  return {
    getStepDetails: vi.spyOn(mapApi, "getStepDetails"),
    reviewStep: vi.spyOn(mapApi, "reviewStep"),
    editStep: vi.spyOn(mapApi, "editStep"),
    commentOnStep: vi.spyOn(mapApi, "commentOnStep"),
    addStep: vi.spyOn(mapApi, "addStep"),
    connectSteps: vi.spyOn(mapApi, "connectSteps"),
    disconnectSteps: vi.spyOn(mapApi, "disconnectSteps"),
    checkPage: vi.spyOn(mapApi, "checkPage"),
  };
}

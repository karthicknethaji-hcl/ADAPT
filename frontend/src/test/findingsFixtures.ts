// Synthetic data for the findings tabs after the Process Map (M6a), and the stub of their API. Every
// name, quote and id is made up; nothing here is BASF content.
import { vi } from "vitest";
import * as findings from "../api/discoverFindings";
import * as findingsRefine from "../api/discoverFindingsRefine";
import type { FindingsRefineState } from "../api/discoverFindingsRefine";
import type {
  BulkReviewResult,
  CellOut,
  CoverageState,
  ExtractState,
  GapsState,
  LetterOut,
  RolesState,
  RowOut,
} from "../api/discoverFindings";

export function letter(overrides: Partial<LetterOut> = {}): LetterOut {
  return {
    unit_id: "RC-01.R-01.R",
    letter: "R",
    meaning: "Responsible",
    kind: "stated",
    basis: "Stated",
    confidence: "High",
    review: "not_reviewed",
    quote: "The requester describes the job.",
    source_id: "S1",
    location: "p. 6",
    verb: null,
    note: null,
    rejected: false,
    ...overrides,
  };
}

export function cell(
  rowId: string,
  roleId: string,
  letters: LetterOut[],
  overrides: Partial<CellOut> = {},
): CellOut {
  return {
    row_id: rowId,
    role_id: roleId,
    letters,
    review: "not_reviewed",
    review_label: "No Issues Found",
    needs_review: false,
    comments: [],
    original: null,
    edit_reason: null,
    can_accept: true,
    can_reject: true,
    can_reset: false,
    ...overrides,
  };
}

export function row(overrides: Partial<RowOut> & { id: string }): RowOut {
  return {
    step_id: null,
    variant: "CW",
    label: `Synthetic step ${overrides.id}`,
    foot: "S1, p. 6",
    kind: "step",
    flags: [],
    needs_review: false,
    reviewed_by_you: false,
    cells: [],
    ...overrides,
  };
}

/** Four rows: one clean, one with no Accountable role, one with two, one that names no role. */
export function rolesState(overrides: Partial<RolesState> = {}): RolesState {
  const requesterR = letter({ unit_id: "RC-01.R-01.R" });
  const requesterA = letter({
    unit_id: "RC-01.R-01.A",
    letter: "A",
    meaning: "Accountable",
    quote: "The requester signs.",
  });
  const issuerC = letter({
    unit_id: "RC-01.R-02.C",
    letter: "C",
    meaning: "Consulted",
    kind: "inferred",
    basis: "Inferred",
    confidence: "Low",
    quote: "The issuer is told.",
    verb: "is told",
  });
  return {
    extracted: true,
    reference: true,
    cannot_extract_reason: null,
    roles: [
      {
        id: "R-01",
        name: "Requester",
        tier: "Core",
        counts: { r: 2, a: 2, c: 0, i: 0 },
        responsibilities: 1,
        rules: 1,
        status: "Found in Documents",
        status_kind: "documents",
        review: "not_reviewed",
        review_label: "Not Reviewed",
        can_review: true,
        can_reset_review: false,
      },
      {
        id: "R-02",
        name: "Issuer",
        tier: "Supporting",
        counts: { r: 0, a: 0, c: 1, i: 0 },
        responsibilities: 0,
        rules: 0,
        status: "Named in Frame, Confirmed",
        status_kind: "framed_found",
        review: "not_reviewed",
        review_label: "Not Reviewed",
        can_review: true,
        can_reset_review: false,
      },
    ],
    rows: [
      row({
        id: "RC-01",
        step_id: "ST-01",
        needs_review: true,
        cells: [
          cell("RC-01", "R-01", [requesterR, requesterA]),
          cell("RC-01", "R-02", [issuerC], { needs_review: true, review_label: "Not Reviewed" }),
        ],
      }),
      row({
        id: "RC-02",
        variant: "HW",
        flags: ["No A"],
        needs_review: true,
        cells: [cell("RC-02", "R-01", [letter({ unit_id: "RC-02.R-01.R" })])],
      }),
      row({
        id: "RC-03",
        variant: "CS",
        flags: ["Joint A"],
        needs_review: true,
        cells: [
          cell("RC-03", "R-01", [
            letter({ unit_id: "RC-03.R-01.A", letter: "A", meaning: "Accountable" }),
          ]),
          cell("RC-03", "R-02", [
            letter({ unit_id: "RC-03.R-02.A", letter: "A", meaning: "Accountable" }),
          ]),
        ],
      }),
      row({ id: "RC-04", flags: ["No Role"], needs_review: true, kind: "control_path" }),
    ],
    variants: ["CS", "CW", "HW"],
    coverage: {
      total: 4,
      one: 1,
      joint: 1,
      no_a: 1,
      no_role: 1,
      sentence:
        "1 of 4 rows have one Accountable role, 1 has two, 1 has none, and 1 names no role.",
    },
    needs_review: 4,
    rules: [
      {
        id: "SD-01",
        rule_type: "Segregation of duty",
        statement: "The issuer must not perform the work.",
        roles: ["R-01"],
        variants: ["CW"],
        source_id: "S1",
        location: "p. 12",
        foot: "S1, p. 12",
        verify_externally: false,
        must_have: "Yes",
        must_have_status: "proposed",
        criteria: null,
        trigger_words: null,
        basis: "Not recorded",
        requirement_id: null,
        review: "not_reviewed",
        review_label: "Not Reviewed",
        can_review: true,
        can_reset_review: false,
      },
      {
        id: "LG-01",
        rule_type: "Legal / audit reference",
        statement: "Records are kept as the regulation requires.",
        roles: ["R-02"],
        variants: [],
        source_id: "S2",
        location: "p. 3",
        foot: "S2, p. 3",
        verify_externally: true,
        must_have: null,
        must_have_status: null,
        criteria: null,
        trigger_words: null,
        basis: "Not recorded",
        requirement_id: "REQ-001",
        review: "not_reviewed",
        review_label: "Not Reviewed",
        can_review: true,
        can_reset_review: false,
      },
    ],
    conflicts: [
      {
        id: "A-01",
        topic: "Who signs the closure",
        roles: ["R-01", "R-02"],
        variants: ["CW"],
        says: ["The requester closes the permit."],
        interpretation: "Both may sign.",
        source_id: "S1",
        location: "p. 14",
        item_id: "A-01",
        in_questions: false,
      },
    ],
    conflicts_note: null,
    role_questions: [
      {
        item_id: "RG-001",
        type: "Role Gap",
        priority: null,
        title: "Steps with no Accountable role",
        in_questions: false,
      },
    ],
    rule_types: ["Legal / audit reference", "Segregation of duty"],
    ...overrides,
  };
}

export function coverageState(overrides: Partial<CoverageState> = {}): CoverageState {
  return {
    has_map: true,
    computed: true,
    reference: true,
    groups: [
      {
        id: "1",
        number: "1",
        name: "Plan the work",
        evidenced: 1,
        total: 2,
        rows: [
          {
            id: "1.1",
            number: "1.1",
            name: "Define the job",
            level: 3,
            units: 5,
            steps: null,
            status: "Evidenced",
            group_id: "1",
          },
          {
            id: "1.2",
            number: "1.2",
            name: "Prepare the site",
            level: 3,
            units: 0,
            steps: null,
            status: "Not Evidenced",
            group_id: "1",
          },
        ],
      },
    ],
    outside: null,
    note: "The status is worked out by the product from the evidence units placed on each capability.",
    ...overrides,
  };
}

export function gapsState(overrides: Partial<GapsState> = {}): GapsState {
  return {
    reference: true,
    items: [
      {
        id: "DF-01",
        type: "Difference",
        chip: "High",
        title: "Permit validity",
        in_questions: false,
        question_id: null,
      },
      {
        id: "RNS-01",
        type: "Not Supplied",
        chip: "Needed",
        title: "Authorisation matrix",
        in_questions: false,
        question_id: null,
      },
      {
        id: "RG-001",
        type: "Role Gap",
        chip: null,
        title: "Steps with no Accountable role",
        in_questions: false,
        question_id: null,
      },
    ],
    types: ["Difference", "Not Supplied", "Role Gap"],
    questions: [
      {
        id: "Q-01",
        number: 1,
        text: "Who approves a change in scope?",
        source_label: "Q-01",
        source_kind: "recorded",
        priority: "Blocking",
        can_remove: false,
        item_id: null,
        edited: false,
      },
    ],
    high_count: 1,
    notes: [],
    ...overrides,
  };
}

export const EXTRACT_STAGE_NAMES = ["Finding the roles", "Extracting rules and RACI"];

export function extractState(overrides: Partial<ExtractState> = {}): ExtractState {
  return {
    reference: false,
    can_extract: true,
    cannot_extract_reason: null,
    can_retry: false,
    extracted: false,
    completed: [],
    run: null,
    ...overrides,
  };
}

export function refineState(overrides: Partial<FindingsRefineState> = {}): FindingsRefineState {
  return {
    kind: "roles",
    messages: [],
    pills: ["Find rows with no Accountable role", "Check the Must-Have values"],
    pending: null,
    failed: null,
    can_apply: true,
    cannot_apply_reason: null,
    prompt_version: 1,
    ...overrides,
  };
}

/** Stub every call of the findings tabs. A call the test does not set is given a synthetic answer. */
/** A bulk review answer: what the server counted. Synthetic numbers. */
export function bulkResult(overrides: Partial<BulkReviewResult> = {}): BulkReviewResult {
  return {
    action: "accept",
    dry_run: false,
    changed: 3,
    unit_ids: ["RC-01.R-01.R", "RC-01.R-01.A", "RC-02.R-01.R"],
    skipped_low: 1,
    skipped_pending: 0,
    skipped_other: 0,
    already: 0,
    rows_left_flagged: 3,
    ...overrides,
  };
}

export function stubFindings(
  states: {
    roles?: RolesState;
    coverage?: CoverageState;
    gaps?: GapsState;
    extract?: ExtractState;
    refine?: FindingsRefineState;
  } = {},
) {
  const roles = states.roles ?? rolesState();
  return {
    getRoles: vi.spyOn(findings, "getRoles").mockResolvedValue(roles),
    getExtract: vi
      .spyOn(findings, "getExtract")
      .mockResolvedValue(states.extract ?? extractState()),
    getFindingsRefine: vi
      .spyOn(findingsRefine, "getFindingsRefine")
      .mockImplementation((_id, kind) => Promise.resolve(states.refine ?? refineState({ kind }))),
    askFindingsRefine: vi.spyOn(findingsRefine, "askFindingsRefine"),
    settleFindingsRefine: vi.spyOn(findingsRefine, "settleFindingsRefine"),
    startExtract: vi.spyOn(findings, "startExtract").mockResolvedValue(undefined),
    retryExtract: vi.spyOn(findings, "retryExtract").mockResolvedValue(undefined),
    getRoleDetails: vi.spyOn(findings, "getRoleDetails").mockImplementation((_id, roleId) =>
      Promise.resolve({
        id: roleId,
        name: roles.roles.find((r) => r.id === roleId)?.name ?? roleId,
        tier: "Core",
        status: "Found in Documents",
        status_kind: "documents",
        review: "not_reviewed",
        review_label: "Not Reviewed",
        can_review: true,
        can_reset_review: false,
        status_note: "Found in your documents. It is not named in Frame.",
        counts: { r: 2, a: 2, c: 0, i: 0 },
        involvement: [
          { row_id: "RC-01", step_id: "ST-01", label: "Synthetic step RC-01", letters: "R, A" },
        ],
        responsibilities: [{ text: "Synthetic responsibility.", foot: "S1, p. 6" }],
        authority: [],
        rules: ["SD-01"],
        question: null,
      }),
    ),
    reviewCell: vi.spyOn(findings, "reviewCell"),
    editCell: vi.spyOn(findings, "editCell"),
    commentOnCell: vi.spyOn(findings, "commentOnCell"),
    setRowReviewed: vi.spyOn(findings, "setRowReviewed"),
    acceptShown: vi.spyOn(findings, "acceptShown"),
    undoAcceptShown: vi.spyOn(findings, "undoAcceptShown"),
    reviewMany: vi.spyOn(findings, "reviewMany"),
    sendRuleToRequirements: vi.spyOn(findings, "sendRuleToRequirements"),
    sendRulesToRequirements: vi.spyOn(findings, "sendRulesToRequirements"),
    getCoverage: vi
      .spyOn(findings, "getCoverage")
      .mockResolvedValue(states.coverage ?? coverageState()),
    getCoverageDetails: vi.spyOn(findings, "getCoverageDetails").mockResolvedValue({
      id: "1.1",
      path: "1 Plan the work / 1.1 Define the job",
      status: "Evidenced",
      text: "Evidence units from your documents support this capability.",
      units: [
        {
          id: "EU-1",
          source_id: "S1",
          location: "p. 4",
          quote: "The job is described first.",
          mode: "text",
          awaiting_check: false,
        },
      ],
      placed_on_l4: [],
      steps: null,
    }),
    getGaps: vi.spyOn(findings, "getGaps").mockResolvedValue(states.gaps ?? gapsState()),
    getItemDetails: vi.spyOn(findings, "getItemDetails").mockResolvedValue({
      id: "DF-01",
      type: "Difference",
      chip: "High",
      says: ["The permit is valid for one shift."],
      question: null,
      cited: [],
    }),
    setItemQuestion: vi.spyOn(findings, "setItemQuestion"),
    addHighPriority: vi.spyOn(findings, "addHighPriority"),
    addQuestion: vi.spyOn(findings, "addQuestion"),
    editQuestion: vi.spyOn(findings, "editQuestion"),
    moveQuestion: vi.spyOn(findings, "moveQuestion"),
    removeQuestion: vi.spyOn(findings, "removeQuestion"),
  };
}

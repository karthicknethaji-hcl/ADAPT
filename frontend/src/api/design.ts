// The Design and validate calls (spec 06; M7): typed, guarded, and worded to name what failed. The
// state of the whole screen comes in one read (`GET .../design`); a change answers with the state
// again. A target document goes up as its raw bytes, one PDF per call. A value the backend did not
// record is null and the screen words it "Not recorded" (non-negotiable 1); nothing here turns a
// null into a 0. Counts, the gate and the Stale reasons are the backend's: the screens add nothing up.
import { ApiError, isRecord, request, understood } from "./client";
import { isRun, type RunView } from "./frame";

export type DesignRunKind = "suggest" | "fitgap";
export type StageKey = "reading" | "drafting" | "classifying";

/** The Target Solution Profile as the screen shows it (DSV-04). */
export interface TargetProfile {
  vendor: string;
  product: string;
  edition: string | null;
  version: string | null;
  deployment: string;
  stands: string | null;
  chosen_from: "entered" | "suggestion" | string;
  category: string | null;
  /** "Vendor Product", as the titles and the foot write the target. */
  label: string;
}

export interface TargetDocument {
  id: string;
  file: string | null;
  role: string;
  /** A number for an uploaded file; the reference records the pages as text. null: Not recorded. */
  pages: string | null;
  origin: "design" | "discover" | "reference";
  /** Units made from it, or null when the reading has not run for it. */
  units: number | null;
}

export interface Reading {
  sentence: string | null;
  /** "T1: pages 3, 4" for pages that could not be read; empty when every page was read. */
  not_read: string[];
  units: number;
}

export interface UnitRef {
  unit_id: string;
  source_id: string;
  location: string;
  quote: string;
}

/** A requirement and its fit-gap line, as the two tabs show them. */
export interface DesignLine {
  req_id: string;
  fg_id: string;
  description: string;
  today: string | null;
  needed: string | null;
  must_have: string | null;
  must_have_word: string;
  disposition: string | null;
  gap_type: string | null;
  target_source: string | null;
  target_units: UnitRef[];
  trigger_words: string[];
  reading: string | null;
  local_change: string | null;
  question: string | null;
  search_partial: boolean;
  basis: string | null;
  confidence: string | null;
  provenance: string | null;
  verification: string | null;
  rejected_reason: string | null;
  proposed_disposition: string | null;
  edited: boolean;
  rule_id: string | null;
  source_id: string;
  location: string;
  run_id: string | null;
  at: string | null;
}

export interface HistoryItem {
  at: string;
  actor: string;
  action: string;
  note: string | null;
  changes: string[];
}

export interface CoverageRef {
  capability_id: string;
  path: string;
  status: string | null;
}

export interface StepRef {
  id: string;
  label: string;
}

export interface LineDetails {
  line: DesignLine;
  where_it_sits: CoverageRef[];
  steps: StepRef[];
  sources_say: string[];
  as_is: string | null;
  history: HistoryItem[];
  /** The target units a person may cite for this line: every unit of the target documents. */
  citable: UnitRef[];
}

export interface DesignCounts {
  requirements: number;
  with_disposition: number;
  not_recorded: number;
  standard_fit: number;
  configurable: number;
  local_process_change: number;
  unsupported: number;
  not_evidenced: number;
  must_have_proposed: number;
  must_have_open: string[];
}

export interface DesignVersionRecord {
  version: string;
  date: string;
  confirmed_by: string;
  confirmed_at: string;
  target: string;
  frozen: string[];
  not_built: string[];
  checks_run: string[];
}

export interface DesignPhase {
  chip: string;
  approved: boolean;
  frozen: boolean;
  version: string;
  draft: string | null;
  record: DesignVersionRecord | null;
  frozen_sentence: string | null;
  footer: string | null;
}

export interface Gate {
  can_confirm: boolean;
  blocker: string | null;
  must_have_open: string[];
}

export interface Sample {
  line_ids: string[];
  selected_at: string;
  rule: string;
  agreement: string;
  read: number;
}

export interface SuggestedProduct {
  vendor: string | null;
  product: string | null;
  name_certainty: string;
  solution_kind: string;
  deployment: string;
  fit_line: string;
  watch_out: string;
  commonly_considered_for: string[];
  /** The id a pick sends back: "<category index>.<product index>". */
  pick_id: string;
}

export interface SuggestedCategory {
  category: string;
  why_relevant: string;
  driven_by: string[];
  products: SuggestedProduct[];
}

export interface Suggestions {
  categories: SuggestedCategory[];
  basis: string;
  verify_externally: boolean;
  knowledge_may_be_out_of_date: boolean;
  notes: string[];
  run_id: string | null;
  at: string | null;
}

export interface Rejection {
  unit: string | null;
  verifier: string;
  reason: string;
}

/** A run as the Design state carries it: the parts every run card shows, and what the verifiers
 * rejected (a verifier's name and reason; never document text). */
export type DesignRun = RunView & { rejections: Rejection[] };

export interface StageTiming {
  stage: string;
  status: "done" | "failed" | "cancelled" | "skipped";
  started_at: string;
  ended_at: string;
  seconds: number;
  reason: string | null;
}

export interface DesignState {
  initiative_id: string;
  name: string;
  reference: boolean;
  badge: "reference" | null;
  live?: boolean;
  target: TargetProfile | null;
  suggestions: Suggestions | null;
  documents: TargetDocument[];
  reading: Reading | null;
  lines: DesignLine[];
  counts: DesignCounts;
  phase: DesignPhase;
  stale: { stale: boolean; reasons: string[] };
  gate: Gate;
  generated: {
    at: string;
    mode: "live" | "deterministic";
    run_id: string | null;
    discover_version: string | null;
    target_label: string | null;
    search_coverage: "complete" | "partial" | null;
    documents: number;
  } | null;
  /** "Generated 2026-11-22, run run-0003", or null. */
  generated_line: string | null;
  run: DesignRun | null;
  run_kind: DesignRunKind | null;
  timings: StageTiming[];
  sample: Sample | null;
  search_partial: boolean;
  cannot_run_reason: string | null;
  can_retry: boolean;
  cannot_suggest_reason: string | null;
  run_needs_model: boolean;
  refine_enabled: boolean;
  can_open_next_version: boolean;
}

/** What a person types into the Describe the Product form (DSV-02). */
export interface TargetForm {
  vendor: string;
  product: string;
  edition: string | null;
  version: string | null;
  deployment: string;
  stands: string | null;
}

export interface LineEdit {
  reason: string;
  disposition?: string | null;
  gap_type?: string | null;
  must_have?: "yes" | "no" | "not_recorded" | null;
  description?: string | null;
  cite_unit_ids?: string[] | null;
  trigger_words?: string[] | null;
}

// --- guards ---------------------------------------------------------------------------------

type Guard<T> = (value: unknown) => value is T;
const str: Guard<string> = (v): v is string => typeof v === "string";
const num: Guard<number> = (v): v is number => typeof v === "number" && Number.isFinite(v);
const bool: Guard<boolean> = (v): v is boolean => typeof v === "boolean";
const orNull =
  <T>(guard: Guard<T>): Guard<T | null> =>
  (v): v is T | null =>
    v === null || guard(v);
const listOf =
  <T>(guard: Guard<T>): Guard<T[]> =>
  (v): v is T[] =>
    Array.isArray(v) && v.every(guard);
const oneOf =
  <T extends string>(...words: T[]): Guard<T> =>
  (v): v is T =>
    typeof v === "string" && (words as string[]).includes(v);
const shape =
  <T>(spec: { [K in keyof T]-?: (value: unknown) => boolean }): Guard<T> =>
  (v): v is T =>
    isRecord(v) && Object.entries(spec).every(([key, check]) => (check as Guard<unknown>)(v[key]));

const isProfile = shape<TargetProfile>({
  vendor: str,
  product: str,
  edition: orNull(str),
  version: orNull(str),
  deployment: str,
  stands: orNull(str),
  chosen_from: str,
  category: orNull(str),
  label: str,
});
const isDocument = shape<TargetDocument>({
  id: str,
  file: orNull(str),
  role: str,
  pages: orNull(str),
  origin: oneOf("design", "discover", "reference"),
  units: orNull(num),
});
const isReading = shape<Reading>({
  sentence: orNull(str),
  not_read: listOf(str),
  units: num,
});
const isUnitRef = shape<UnitRef>({ unit_id: str, source_id: str, location: str, quote: str });
const isLine = shape<DesignLine>({
  req_id: str,
  fg_id: str,
  description: str,
  today: orNull(str),
  needed: orNull(str),
  must_have: orNull(str),
  must_have_word: str,
  disposition: orNull(str),
  gap_type: orNull(str),
  target_source: orNull(str),
  target_units: listOf(isUnitRef),
  trigger_words: listOf(str),
  reading: orNull(str),
  local_change: orNull(str),
  question: orNull(str),
  search_partial: bool,
  basis: orNull(str),
  confidence: orNull(str),
  provenance: orNull(str),
  verification: orNull(str),
  rejected_reason: orNull(str),
  proposed_disposition: orNull(str),
  edited: bool,
  rule_id: orNull(str),
  source_id: str,
  location: str,
  run_id: orNull(str),
  at: orNull(str),
});
const isHistoryItem = shape<HistoryItem>({
  at: str,
  actor: str,
  action: str,
  note: orNull(str),
  changes: listOf(str),
});
const isLineDetails = shape<LineDetails>({
  line: isLine,
  where_it_sits: listOf(shape<CoverageRef>({ capability_id: str, path: str, status: orNull(str) })),
  steps: listOf(shape<StepRef>({ id: str, label: str })),
  sources_say: listOf(str),
  as_is: orNull(str),
  history: listOf(isHistoryItem),
  citable: listOf(isUnitRef),
});
const isCounts = shape<DesignCounts>({
  requirements: num,
  with_disposition: num,
  not_recorded: num,
  standard_fit: num,
  configurable: num,
  local_process_change: num,
  unsupported: num,
  not_evidenced: num,
  must_have_proposed: num,
  must_have_open: listOf(str),
});
const isVersionRecord = shape<DesignVersionRecord>({
  version: str,
  date: str,
  confirmed_by: str,
  confirmed_at: str,
  target: str,
  frozen: listOf(str),
  not_built: listOf(str),
  checks_run: listOf(str),
});
const isPhase = shape<DesignPhase>({
  chip: str,
  approved: bool,
  frozen: bool,
  version: str,
  draft: orNull(str),
  record: orNull(isVersionRecord),
  frozen_sentence: orNull(str),
  footer: orNull(str),
});
const isGate = shape<Gate>({
  can_confirm: bool,
  blocker: orNull(str),
  must_have_open: listOf(str),
});
const isSample = shape<Sample>({
  line_ids: listOf(str),
  selected_at: str,
  rule: str,
  agreement: str,
  read: num,
});
const isProduct = shape<SuggestedProduct>({
  vendor: orNull(str),
  product: orNull(str),
  name_certainty: str,
  solution_kind: str,
  deployment: str,
  fit_line: str,
  watch_out: str,
  commonly_considered_for: listOf(str),
  pick_id: str,
});
const isSuggestions = shape<Suggestions>({
  categories: listOf(
    shape<SuggestedCategory>({
      category: str,
      why_relevant: str,
      driven_by: listOf(str),
      products: listOf(isProduct),
    }),
  ),
  basis: str,
  verify_externally: bool,
  knowledge_may_be_out_of_date: bool,
  notes: listOf(str),
  run_id: orNull(str),
  at: orNull(str),
});
const isRejection = shape<Rejection>({ unit: orNull(str), verifier: str, reason: str });
const isDesignRun = (value: unknown): value is DesignRun =>
  isRun(value) &&
  isRecord(value) &&
  Array.isArray(value.rejections) &&
  value.rejections.every(isRejection);
const isTiming = shape<StageTiming>({
  stage: str,
  status: oneOf("done", "failed", "cancelled", "skipped"),
  started_at: str,
  ended_at: str,
  seconds: num,
  reason: orNull(str),
});
const isGenerated = shape<NonNullable<DesignState["generated"]>>({
  at: str,
  mode: oneOf("live", "deterministic"),
  run_id: orNull(str),
  discover_version: orNull(str),
  target_label: orNull(str),
  search_coverage: orNull(oneOf("complete", "partial")),
  documents: num,
});

const isDesignState = shape<DesignState>({
  initiative_id: str,
  name: str,
  reference: bool,
  badge: (v) => v === null || v === "reference",
  live: (v): v is boolean | undefined => v === undefined || typeof v === "boolean",
  target: orNull(isProfile),
  suggestions: orNull(isSuggestions),
  documents: listOf(isDocument),
  reading: orNull(isReading),
  lines: listOf(isLine),
  counts: isCounts,
  phase: isPhase,
  stale: shape<DesignState["stale"]>({ stale: bool, reasons: listOf(str) }),
  gate: isGate,
  generated: orNull(isGenerated),
  generated_line: orNull(str),
  run: orNull(isDesignRun),
  run_kind: orNull(oneOf<DesignRunKind>("suggest", "fitgap")),
  timings: listOf(isTiming),
  sample: orNull(isSample),
  search_partial: bool,
  cannot_run_reason: orNull(str),
  can_retry: bool,
  cannot_suggest_reason: orNull(str),
  run_needs_model: bool,
  refine_enabled: bool,
  can_open_next_version: bool,
});

// --- calls ----------------------------------------------------------------------------------

const base = (id: string): string => `/initiatives/${encodeURIComponent(id)}/design`;

/** Everything the Design screens need, in one read (a read changes nothing). */
export async function getDesign(id: string, signal?: AbortSignal): Promise<DesignState> {
  return understood(await request("GET", base(id), { signal }), isDesignState);
}

/** Save the Target Solution Profile from the Describe the Product form (DSV-02, DSV-04). */
export async function saveTarget(id: string, form: TargetForm): Promise<DesignState> {
  return understood(await request("POST", `${base(id)}/target`, { body: form }), isDesignState);
}

/** Choose a suggested product as the target (DSV-03). `pickId` is the product's own `pick_id`. */
export async function pickSuggestion(id: string, pickId: string): Promise<DesignState> {
  const body = { pick_id: pickId };
  return understood(await request("POST", `${base(id)}/target/pick`, { body }), isDesignState);
}

/** Ask the model for target suggestions (a run). The screen reads the state again for the run. */
export async function suggestOptions(id: string): Promise<DesignState> {
  return understood(await request("POST", `${base(id)}/suggest`), isDesignState);
}

/** Add one target document (DSV-05). The file goes up as its raw bytes; a file the backend refuses
 * comes back as an ApiError whose `detail` is the backend's plain reason. */
export async function addTargetDocument(id: string, file: File): Promise<DesignState> {
  const path = `${base(id)}/documents?name=${encodeURIComponent(file.name)}`;
  return understood(await request("POST", path, { file }), isDesignState);
}

/** Details of one requirement and its fit-gap line (DSV-13). */
export async function getLineDetails(
  id: string,
  reqId: string,
  signal?: AbortSignal,
): Promise<LineDetails> {
  const path = `${base(id)}/lines/${encodeURIComponent(reqId)}`;
  return understood(await request("GET", path, { signal }), isLineDetails);
}

/** Change a line, with a reason (DSV-14). A refusal's `detail` is the backend's own sentence. */
export async function editLine(id: string, reqId: string, body: LineEdit): Promise<LineDetails> {
  const path = `${base(id)}/lines/${encodeURIComponent(reqId)}`;
  return understood(await request("PATCH", path, { body }), isLineDetails);
}

/** Delete a requirement and its fit-gap line (DSV-15). Answers with the new state. */
export async function deleteRequirement(
  id: string,
  reqId: string,
  reason: string,
): Promise<DesignState> {
  const path = `${base(id)}/requirements/${encodeURIComponent(reqId)}/delete`;
  return understood(await request("POST", path, { body: { reason } }), isDesignState);
}

/** Run the fit-gap (DSV-09), or run again from a stage. The screen reads the state again. */
export async function runFitgap(id: string, fromStage?: StageKey): Promise<DesignState> {
  const body = fromStage === undefined ? {} : { from_stage: fromStage };
  return understood(await request("POST", `${base(id)}/fitgap/run`, { body }), isDesignState);
}

/** Confirm the fit-gap: a version is frozen (DSV-19). */
export async function confirmFitgap(id: string): Promise<DesignState> {
  return understood(await request("POST", `${base(id)}/confirm`), isDesignState);
}

/** Open the next version of a confirmed fit-gap as a draft. */
export async function openNextDesignVersion(id: string): Promise<DesignState> {
  return understood(await request("POST", `${base(id)}/open-next-version`), isDesignState);
}

export { ApiError };

// The Process Map's side of the Discover API (spec 05 DIS-10 to DIS-19; M5 plan sections 2 and 4): the
// findings that arrive with the state, the Details of one step, and the calls that change a step, a
// flow or a page. Typed and guarded like the rest of the client. A value the backend did not record
// is null (or the words "Not recorded") and nothing here turns it into 0 or an example.
//
// Every change that returns the step answers with its new Details; a flow call answers with the
// state's flows. The screen reads the whole Discover state again after a change, so the counts, the
// handovers and the Needs Review number are never worked out here.
import {
  ApiError,
  isCountOrNull,
  isRecord,
  isStringList,
  isStringOrNull,
  request,
  understood,
} from "./client";

export type ReviewState = "not_reviewed" | "accepted" | "edited" | "rejected";
export type FlowKind = "stated" | "added" | "reference";
export type StepMode = "text" | "vision" | "mixed";
export type StepReviewAction = "accept" | "reject" | "restore" | "reset";

export interface MapStage {
  id: string;
  name: string;
}

export interface MapLane {
  id: string;
  name: string;
  variant: string | null;
  not_stated: boolean;
}

export interface StepFlags {
  image_read_unchecked: boolean;
  inferred_low: boolean;
  has_open_item: boolean;
}

export interface CapabilityPath {
  l3_id: string;
  l4_id: string | null;
}

export interface MapStep {
  id: string;
  label: string;
  lane_id: string | null;
  stage_id: string | null;
  variant: string | null;
  basis: string;
  confidence: string;
  provenance: string;
  verification: string;
  review: ReviewState;
  unit_ids: string[] | null;
  is_control: boolean | null;
  source_id: string;
  location: string;
  mode: StepMode | null;
  added_by_person: boolean;
  flags: StepFlags;
  needs_review: boolean;
  capability_paths: CapabilityPath[] | null;
  outside_the_map: boolean | null;
  rejected: boolean;
  edited: boolean;
  /** The H number of the first handover from this step, else null. */
  handover: string | null;
  open_item_ids: string[];
  flag_words: string[];
  page: number | null;
  /** The card's source line, as the backend words it ("S1, page 6", "Added by you, not in source"). */
  source_line: string;
}

export interface MapFlow {
  from_id: string;
  to_id: string;
  kind: FlowKind;
  removed: boolean;
  variant: string | null;
  source_id: string;
  location: string;
  basis: string;
  confidence: string;
  provenance: string;
  verification: string;
}

export interface MapHandover {
  id: string;
  variant: string | null;
  from_lane: string;
  to_lane: string;
  from_step: string;
  to_step: string;
  backward: boolean;
}

export interface BackwardFlow {
  variant: string | null;
  from_step: string;
  to_step: string;
}

export interface ControlPoint {
  step_id: string;
  variant: string | null;
  via: "model" | "recorded_path" | "person";
  path_names: string[];
}

export interface OpenItem {
  kind: "Not Read" | "Outside the Map";
  id: string;
  source_id: string | null;
  page: number | null;
  step_id: string | null;
  reason: string;
}

export interface OpenCounts {
  not_read: number | null;
  outside_the_map: number | null;
  total: number | null;
}

/** The Process Map's read model: the same shape for an analysed initiative and for the reference. */
export interface DiscoverFindings {
  stages: MapStage[];
  lanes: MapLane[];
  variants: string[];
  steps: MapStep[];
  flows: MapFlow[];
  handovers: MapHandover[];
  unknown_lane_edges: number;
  unresolved_flows: number;
  backward_flows: BackwardFlow[];
  control_points: ControlPoint[];
  open_items: OpenItem[];
  open_counts: OpenCounts;
  needs_review: number;
  map_version: string | null;
}

export interface ApprovalVersion {
  version: string;
  date: string;
  confirmed_by: string;
  mode: "reference" | "live";
  map_version: string;
}

/** The approval of the Process Map baseline (R6, DIS-37). `version` is the one shown: the approved
 * one, an open draft, or 0.1 before the first approval. `frozen` and `not_built` read the same
 * before and after: they say what a version freezes and what it does not hold. `footer` is the line
 * the foot shows once there is an approval, else null. */
export interface ApprovalView {
  version: string;
  date: string | null;
  frozen: string[];
  not_built: string[];
  not_built_text: string;
  approved: boolean;
  draft: boolean;
  footer: string | null;
  versions: ApprovalVersion[];
}

/** Why the baseline cannot be approved now. `footer` is the backend's line for the blocker that
 * applies. */
export interface ApprovalBlockers {
  unchecked_image_steps: number;
  other: string | null;
  footer: string | null;
}

// --- the Details of one step ----------------------------------------------------------------

export interface EvidenceItem {
  unit_id: string | null;
  source_id: string;
  source_file: string | null;
  page: number | null;
  quote: string;
  line_index: number | null;
  /** A2: the quote sits on a drawn arrow ("relation read from a drawn arrow"). */
  relation_from_arrow: boolean;
  mode: "text" | "vision" | null;
  verification: string;
}

export interface FlowChip {
  step_id: string;
  label: string;
  kind: FlowKind;
  added_by_you: boolean;
  backward: boolean;
  /** The order was read from reading order; no unit states it (basis Inferred). */
  inferred?: boolean;
}

export interface ControlPointDetail {
  value: boolean | null;
  set_by_person: boolean;
  reason: string | null;
  path_names: string[];
}

export interface CheckItem {
  ok: boolean;
  text: string;
}

export interface CommentItem {
  at: string;
  actor: string;
  text: string;
}

export interface HistoryItem {
  at: string;
  actor: string;
  action: string;
  note: string | null;
  review_before: string;
  review_after: string;
  /** For an edit: the fields that changed, as they were and as they became. Absent in older data. */
  before?: Record<string, unknown> | null;
  after?: Record<string, unknown> | null;
}

export interface PageCheckState {
  source_id: string;
  page: number;
  units_to_check: number;
  checked: boolean;
}

export interface StepDetails {
  id: string;
  label: string;
  lane: string;
  lane_id: string | null;
  stage: string;
  stage_id: string | null;
  variant: string;
  basis: string;
  confidence: string;
  confidence_source: "rule" | null;
  provenance_text: string;
  verification: string;
  review: ReviewState;
  review_label: string;
  rejected_by_check: boolean;
  can_accept: boolean;
  can_edit: boolean;
  can_reject: boolean;
  can_restore: boolean;
  can_reset: boolean;
  flags: string[];
  original_label: string | null;
  edit_reason: string | null;
  added_by_person: boolean;
  added_reason: string | null;
  control_point: ControlPointDetail;
  evidence: EvidenceItem[];
  flow_from: FlowChip[];
  flow_to: FlowChip[];
  capability_paths: string[];
  outside_the_map: boolean | null;
  roles: null;
  checks: CheckItem[];
  checks_recorded: boolean;
  comments: CommentItem[];
  history: HistoryItem[];
  page_checks: PageCheckState[];
}

export interface PageCheckResult {
  units_affected: number;
  units_rejected_on_page: number;
  applied: boolean;
}

export interface StepEdit {
  label?: string;
  /** A lane's id or its exact name; null says the source states no role. */
  lane?: string | null;
  stage?: string | null;
  control_point?: boolean;
  reason: string;
}

export interface NewStep {
  label: string;
  lane: string | null;
  stage: string | null;
  comes_after?: string;
  flows_into?: string;
  reason: string;
  /** Needed only to place a step in the reference initiative when no connected step names one. */
  variant?: string;
}

// --- guards ---------------------------------------------------------------------------------

const REVIEW_STATES: readonly string[] = ["not_reviewed", "accepted", "edited", "rejected"];
const FLOW_KINDS: readonly string[] = ["stated", "added", "reference"];
const isReview = (value: unknown): value is ReviewState =>
  typeof value === "string" && REVIEW_STATES.includes(value);
const isFlowKind = (value: unknown): value is FlowKind =>
  typeof value === "string" && FLOW_KINDS.includes(value);
const isBool = (value: unknown): value is boolean => typeof value === "boolean";
const isBoolOrNull = (value: unknown): value is boolean | null => value === null || isBool(value);
const isStr = (value: unknown): value is string => typeof value === "string";
const listOf = <T>(value: unknown, guard: (item: unknown) => item is T): value is T[] =>
  Array.isArray(value) && value.every(guard);

function isStage(value: unknown): value is MapStage {
  return isRecord(value) && isStr(value.id) && isStr(value.name);
}

function isLane(value: unknown): value is MapLane {
  return (
    isRecord(value) &&
    isStr(value.id) &&
    isStr(value.name) &&
    isStringOrNull(value.variant) &&
    isBool(value.not_stated)
  );
}

function isFlags(value: unknown): value is StepFlags {
  return (
    isRecord(value) &&
    isBool(value.image_read_unchecked) &&
    isBool(value.inferred_low) &&
    isBool(value.has_open_item)
  );
}

function isPath(value: unknown): value is CapabilityPath {
  return isRecord(value) && isStr(value.l3_id) && isStringOrNull(value.l4_id);
}

function isStep(value: unknown): value is MapStep {
  return (
    isRecord(value) &&
    isStr(value.id) &&
    isStr(value.label) &&
    isStringOrNull(value.lane_id) &&
    isStringOrNull(value.stage_id) &&
    isStringOrNull(value.variant) &&
    isStr(value.basis) &&
    isStr(value.confidence) &&
    isStr(value.provenance) &&
    isStr(value.verification) &&
    isReview(value.review) &&
    (value.unit_ids === null || isStringList(value.unit_ids)) &&
    isBoolOrNull(value.is_control) &&
    isStr(value.source_id) &&
    isStr(value.location) &&
    (value.mode === null ||
      value.mode === "text" ||
      value.mode === "vision" ||
      value.mode === "mixed") &&
    isBool(value.added_by_person) &&
    isFlags(value.flags) &&
    isBool(value.needs_review) &&
    (value.capability_paths === null || listOf(value.capability_paths, isPath)) &&
    isBoolOrNull(value.outside_the_map) &&
    isBool(value.rejected) &&
    isBool(value.edited) &&
    isStringOrNull(value.handover) &&
    isStringList(value.open_item_ids) &&
    isStringList(value.flag_words) &&
    isCountOrNull(value.page) &&
    isStr(value.source_line)
  );
}

function isFlow(value: unknown): value is MapFlow {
  return (
    isRecord(value) &&
    isStr(value.from_id) &&
    isStr(value.to_id) &&
    isFlowKind(value.kind) &&
    isBool(value.removed) &&
    isStringOrNull(value.variant) &&
    isStr(value.source_id) &&
    isStr(value.location) &&
    isStr(value.basis) &&
    isStr(value.confidence) &&
    isStr(value.provenance) &&
    isStr(value.verification)
  );
}

function isHandover(value: unknown): value is MapHandover {
  return (
    isRecord(value) &&
    isStr(value.id) &&
    isStringOrNull(value.variant) &&
    isStr(value.from_lane) &&
    isStr(value.to_lane) &&
    isStr(value.from_step) &&
    isStr(value.to_step) &&
    isBool(value.backward)
  );
}

function isBackward(value: unknown): value is BackwardFlow {
  return (
    isRecord(value) &&
    isStringOrNull(value.variant) &&
    isStr(value.from_step) &&
    isStr(value.to_step)
  );
}

function isControl(value: unknown): value is ControlPoint {
  return (
    isRecord(value) &&
    isStr(value.step_id) &&
    isStringOrNull(value.variant) &&
    (value.via === "model" || value.via === "recorded_path" || value.via === "person") &&
    isStringList(value.path_names)
  );
}

function isOpenItem(value: unknown): value is OpenItem {
  return (
    isRecord(value) &&
    (value.kind === "Not Read" || value.kind === "Outside the Map") &&
    isStr(value.id) &&
    isStringOrNull(value.source_id) &&
    isCountOrNull(value.page) &&
    isStringOrNull(value.step_id) &&
    isStr(value.reason)
  );
}

export function isFindings(value: unknown): value is DiscoverFindings {
  return (
    isRecord(value) &&
    listOf(value.stages, isStage) &&
    listOf(value.lanes, isLane) &&
    isStringList(value.variants) &&
    listOf(value.steps, isStep) &&
    listOf(value.flows, isFlow) &&
    listOf(value.handovers, isHandover) &&
    isCountOrNull(value.unknown_lane_edges) &&
    isCountOrNull(value.unresolved_flows) &&
    listOf(value.backward_flows, isBackward) &&
    listOf(value.control_points, isControl) &&
    listOf(value.open_items, isOpenItem) &&
    isRecord(value.open_counts) &&
    isCountOrNull(value.open_counts.not_read) &&
    isCountOrNull(value.open_counts.outside_the_map) &&
    isCountOrNull(value.open_counts.total) &&
    isCountOrNull(value.needs_review) &&
    isStringOrNull(value.map_version)
  );
}

function isApprovalVersion(value: unknown): value is ApprovalVersion {
  return (
    isRecord(value) &&
    isStr(value.version) &&
    isStr(value.date) &&
    isStr(value.confirmed_by) &&
    (value.mode === "reference" || value.mode === "live") &&
    isStr(value.map_version)
  );
}

export function isApproval(value: unknown): value is ApprovalView {
  return (
    isRecord(value) &&
    isStr(value.version) &&
    isStringOrNull(value.date) &&
    isStringList(value.frozen) &&
    isStringList(value.not_built) &&
    isStr(value.not_built_text) &&
    isBool(value.approved) &&
    isBool(value.draft) &&
    isStringOrNull(value.footer) &&
    listOf(value.versions, isApprovalVersion)
  );
}

export function isApprovalBlockers(value: unknown): value is ApprovalBlockers {
  return (
    isRecord(value) &&
    isCountOrNull(value.unchecked_image_steps) &&
    value.unchecked_image_steps !== null &&
    isStringOrNull(value.other) &&
    isStringOrNull(value.footer)
  );
}

function isEvidence(value: unknown): value is EvidenceItem {
  return (
    isRecord(value) &&
    isStringOrNull(value.unit_id) &&
    isStr(value.source_id) &&
    isStringOrNull(value.source_file) &&
    isCountOrNull(value.page) &&
    isStr(value.quote) &&
    isCountOrNull(value.line_index) &&
    isBool(value.relation_from_arrow) &&
    (value.mode === null || value.mode === "text" || value.mode === "vision") &&
    isStr(value.verification)
  );
}

function isFlowChip(value: unknown): value is FlowChip {
  return (
    isRecord(value) &&
    isStr(value.step_id) &&
    isStr(value.label) &&
    isFlowKind(value.kind) &&
    isBool(value.added_by_you) &&
    isBool(value.backward) &&
    (value.inferred === undefined || isBool(value.inferred))
  );
}

function isControlDetail(value: unknown): value is ControlPointDetail {
  return (
    isRecord(value) &&
    isBoolOrNull(value.value) &&
    isBool(value.set_by_person) &&
    isStringOrNull(value.reason) &&
    isStringList(value.path_names)
  );
}

function isCheck(value: unknown): value is CheckItem {
  return isRecord(value) && isBool(value.ok) && isStr(value.text);
}

function isComment(value: unknown): value is CommentItem {
  return isRecord(value) && isStr(value.at) && isStr(value.actor) && isStr(value.text);
}

function isHistory(value: unknown): value is HistoryItem {
  return (
    isRecord(value) &&
    isStr(value.at) &&
    isStr(value.actor) &&
    isStr(value.action) &&
    isStringOrNull(value.note) &&
    isStr(value.review_before) &&
    isStr(value.review_after) &&
    isFieldsOrAbsent(value.before) &&
    isFieldsOrAbsent(value.after)
  );
}

/** The fields an edit changed: an object, null, or not sent at all. */
function isFieldsOrAbsent(value: unknown): boolean {
  return value === undefined || value === null || isRecord(value);
}

function isPageCheck(value: unknown): value is PageCheckState {
  return (
    isRecord(value) &&
    isStr(value.source_id) &&
    isCountOrNull(value.page) &&
    value.page !== null &&
    isCountOrNull(value.units_to_check) &&
    isBool(value.checked)
  );
}

export function isStepDetails(value: unknown): value is StepDetails {
  return (
    isRecord(value) &&
    isStr(value.id) &&
    isStr(value.label) &&
    isStr(value.lane) &&
    isStringOrNull(value.lane_id) &&
    isStr(value.stage) &&
    isStringOrNull(value.stage_id) &&
    isStr(value.variant) &&
    isStr(value.basis) &&
    isStr(value.confidence) &&
    (value.confidence_source === null || value.confidence_source === "rule") &&
    isStr(value.provenance_text) &&
    isStr(value.verification) &&
    isReview(value.review) &&
    isStr(value.review_label) &&
    isBool(value.rejected_by_check) &&
    isBool(value.can_accept) &&
    isBool(value.can_edit) &&
    isBool(value.can_reject) &&
    isBool(value.can_restore) &&
    isBool(value.can_reset) &&
    isStringList(value.flags) &&
    isStringOrNull(value.original_label) &&
    isStringOrNull(value.edit_reason) &&
    isBool(value.added_by_person) &&
    isStringOrNull(value.added_reason) &&
    isControlDetail(value.control_point) &&
    listOf(value.evidence, isEvidence) &&
    listOf(value.flow_from, isFlowChip) &&
    listOf(value.flow_to, isFlowChip) &&
    isStringList(value.capability_paths) &&
    isBoolOrNull(value.outside_the_map) &&
    value.roles === null &&
    listOf(value.checks, isCheck) &&
    isBool(value.checks_recorded) &&
    listOf(value.comments, isComment) &&
    listOf(value.history, isHistory) &&
    listOf(value.page_checks, isPageCheck)
  );
}

function isPageCheckResult(value: unknown): value is PageCheckResult {
  return (
    isRecord(value) &&
    isCountOrNull(value.units_affected) &&
    value.units_affected !== null &&
    isCountOrNull(value.units_rejected_on_page) &&
    value.units_rejected_on_page !== null &&
    isBool(value.applied)
  );
}

function isFlowList(value: unknown): value is MapFlow[] {
  return listOf(value, isFlow);
}

// --- calls ----------------------------------------------------------------------------------

const base = (id: string): string => `/initiatives/${encodeURIComponent(id)}/discover`;
const stepPath = (id: string, stepId: string): string =>
  `${base(id)}/steps/${encodeURIComponent(stepId)}`;

/** Everything the Details panel shows for one step (a read changes nothing). */
export async function getStepDetails(
  id: string,
  stepId: string,
  signal?: AbortSignal,
): Promise<StepDetails> {
  return understood(await request("GET", stepPath(id, stepId), { signal }), isStepDetails);
}

/** Accept, Reject, Restore or Reset Review of a step. `note` is kept for a Reject only. */
export async function reviewStep(
  id: string,
  stepId: string,
  action: StepReviewAction,
  note?: string,
): Promise<StepDetails> {
  const body = note === undefined ? { action } : { action, note };
  return understood(
    await request("POST", `${stepPath(id, stepId)}/review`, { body }),
    isStepDetails,
  );
}

/** Edit a step. The reason is required and the original stays in the history (DIS-16). */
export async function editStep(id: string, stepId: string, edit: StepEdit): Promise<StepDetails> {
  return understood(await request("PATCH", stepPath(id, stepId), { body: edit }), isStepDetails);
}

export async function commentOnStep(
  id: string,
  stepId: string,
  text: string,
): Promise<StepDetails> {
  return understood(
    await request("POST", `${stepPath(id, stepId)}/comments`, { body: { text } }),
    isStepDetails,
  );
}

/** Add a step the documents do not show (DIS-13). It comes back with its Details. */
export async function addStep(id: string, step: NewStep): Promise<StepDetails> {
  return understood(await request("POST", `${base(id)}/steps`, { body: step }), isStepDetails);
}

/** Connect two steps, left to right. The backend names the rule when it refuses. */
export async function connectSteps(id: string, from: string, to: string): Promise<MapFlow[]> {
  return understood(
    await request("POST", `${base(id)}/flows`, { body: { from_step: from, to_step: to } }),
    isFlowList,
  );
}

/** Remove a flow. A reason is needed for a flow the sources state (the backend says so). */
export async function disconnectSteps(
  id: string,
  from: string,
  to: string,
  reason?: string,
): Promise<MapFlow[]> {
  const body =
    reason === undefined
      ? { from_step: from, to_step: to }
      : { from_step: from, to_step: to, reason };
  return understood(await request("POST", `${base(id)}/flows/remove`, { body }), isFlowList);
}

/** What "Mark This Page as Checked" counts (confirm false: nothing changes) or did (confirm true). */
export async function checkPage(
  id: string,
  sourceId: string,
  page: number,
  confirm: boolean,
): Promise<PageCheckResult> {
  return understood(
    await request("POST", `${base(id)}/pages/${encodeURIComponent(sourceId)}/${page}/check`, {
      body: { confirm },
    }),
    isPageCheckResult,
  );
}

export { ApiError };

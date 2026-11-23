// The Discover calls (spec 05; M5 plan section 5): typed, guarded, and worded to name what failed. The
// state of the whole Discover page comes in one read (`GET .../discover`). A file goes up as its raw
// bytes, one PDF per call. A value the backend did not record is null and the screen words it "Not
// recorded" (non-negotiable 1); nothing here turns a null into a 0.
//
// The process-map findings and the calls that change a step are in discoverMap.ts; the state carries
// the findings as that file types them.
import { ApiError, isCountOrNull, isRecord, isStringOrNull, request, understood } from "./client";
import {
  isApproval,
  isApprovalBlockers,
  isFindings,
  type ApprovalBlockers,
  type ApprovalView,
  type DiscoverFindings,
} from "./discoverMap";
import { isRun, type RunView } from "./frame";

export type { ApprovalBlockers, ApprovalView, DiscoverFindings } from "./discoverMap";

export type DiscoverScreen = "collect" | "assess" | "running" | "process_map";
export type PhaseStepState = "done" | "current" | "todo";

/** The roles a source can have (DIS-03), in the order the select lists them. */
export const SOURCE_ROLES = ["As-Is", "Reference", "Target", "Brief"] as const;
export type SourceRole = (typeof SOURCE_ROLES)[number];

/** Pages of one source by how they will be read (DIS-04). Every page is in exactly one count. */
export interface CoverageView {
  read_as_text: number;
  read_from_images: number;
  cannot_be_read: number;
}

export interface SourceItem {
  id: string;
  file_name: string | null;
  /** null for a source of the reference initiative: its role is not recorded. */
  role: string | null;
  pages: number | null;
  /** The page count as the reference file wrote it. */
  pages_recorded: string | null;
  size_bytes: number | null;
  added_at: string | null;
  synthetic: boolean;
  /** null: no coverage recorded for this source ("Not recorded"). */
  coverage: CoverageView | null;
  slice_of_another_source: boolean;
}

export interface Totals {
  sources: number;
  pages: number | null;
  read_as_text: number | null;
  read_from_images: number | null;
  cannot_be_read: number | null;
}

export interface UnreadView {
  has_unreadable: boolean;
  pages: { source_id: string; pages: number[] }[];
  acknowledged: boolean;
  acknowledged_by: string | null;
  acknowledged_at: string | null;
}

/** A person's change to a Not Supplied item's disposition, kept with its reason (FND-11). */
export interface ItemEdit {
  at: string;
  actor: string;
  from_disposition: string | null;
  to_disposition: string;
  reason: string | null;
}

/** The two dispositions a person can give a Not Supplied item (DIS-07). A reference item may carry
 * another recorded value, which is shown as recorded. */
export const DISPOSITIONS = ["Needed", "Decide"] as const;
export type Disposition = (typeof DISPOSITIONS)[number];

export interface NotSuppliedItem {
  id: string;
  name: string;
  /** Needed or Decide as the model proposed it, or as a person set it; a reference item's own
   * recorded value, even when it is neither. */
  disposition: string | null;
  disposition_is_proposal: boolean;
  provenance: string;
  provenance_wording: string;
  source_id: string | null;
  location: string | null;
  /** True for an item the analysis found, false for one the reference file recorded. */
  proposed_by_model: boolean;
  changed_by_you: boolean;
  /** The disposition before a person's first change; null while it is unchanged. */
  original: string | null;
  /** Where the item comes from, in words: "Proposed by the model", "Proposed by the model, changed
   * by you", the recorded provenance of a reference item, or "Edited by you". */
  provenance_text: string;
  history: ItemEdit[];
}

export interface BaselineView {
  status: "confirmed" | "supplied" | "not_confirmed";
  confirmed: boolean;
  version: string | null;
  current_version: string | null;
}

export interface StaleView {
  stale: boolean;
  links_made_against: string | null;
  current_version: string | null;
}

/** The guard's answer. `reason` and `notice` are exact texts to show as written. */
export interface LiveAiView {
  allowed: boolean;
  reason: string | null;
  notice: string | null;
}

export interface PhaseHeaderView {
  /** "In Progress", "Process Map approved, Version 0.1" or "Version 0.2, Draft", as the backend
   * words it. */
  chip: string;
  version: string;
  approved: boolean;
  steps: { name: string; state: PhaseStepState }[];
}

export interface DiscoverState {
  initiative_id: string;
  name: string;
  screen: DiscoverScreen;
  phase: PhaseHeaderView;
  /** "reference" for the reference initiative, null otherwise. There is no Live badge. */
  badge: "reference" | null;
  live?: boolean;
  reference: boolean;
  sources: SourceItem[];
  totals: Totals;
  unread: UnreadView;
  /** null until the analysis has found the items. */
  mentioned_not_supplied: NotSuppliedItem[] | null;
  baseline: BaselineView;
  stale: StaleView;
  /** null for the reference initiative: nothing is sent for it. */
  live_ai: LiveAiView | null;
  can_start: boolean;
  /** The exact reason Start is disabled, or null when it may start. */
  cannot_start_reason: string | null;
  can_retry: boolean;
  run: RunView | null;
  findings: DiscoverFindings | null;
  /** The approval of the Process Map baseline (R6): nothing here closes Discover. */
  approval: ApprovalView;
  approval_blockers: ApprovalBlockers;
  /** True when "Approve Process Map Baseline" may be pressed now. */
  can_approve: boolean;
}

// --- guards ---------------------------------------------------------------------------------

const SCREENS: readonly string[] = ["collect", "assess", "running", "process_map"];
const STEP_STATES: readonly string[] = ["done", "current", "todo"];
const isCount = (value: unknown): value is number =>
  typeof value === "number" && Number.isInteger(value) && value >= 0;

function isCoverage(value: unknown): value is CoverageView {
  return (
    isRecord(value) &&
    isCount(value.read_as_text) &&
    isCount(value.read_from_images) &&
    isCount(value.cannot_be_read)
  );
}

function isSource(value: unknown): value is SourceItem {
  return (
    isRecord(value) &&
    typeof value.id === "string" &&
    isStringOrNull(value.file_name) &&
    isStringOrNull(value.role) &&
    isCountOrNull(value.pages) &&
    isStringOrNull(value.pages_recorded) &&
    isCountOrNull(value.size_bytes) &&
    isStringOrNull(value.added_at) &&
    typeof value.synthetic === "boolean" &&
    (value.coverage === null || isCoverage(value.coverage)) &&
    typeof value.slice_of_another_source === "boolean"
  );
}

function isTotals(value: unknown): value is Totals {
  return (
    isRecord(value) &&
    isCount(value.sources) &&
    isCountOrNull(value.pages) &&
    isCountOrNull(value.read_as_text) &&
    isCountOrNull(value.read_from_images) &&
    isCountOrNull(value.cannot_be_read)
  );
}

function isUnread(value: unknown): value is UnreadView {
  return (
    isRecord(value) &&
    typeof value.has_unreadable === "boolean" &&
    Array.isArray(value.pages) &&
    value.pages.every(
      (entry) =>
        isRecord(entry) &&
        typeof entry.source_id === "string" &&
        Array.isArray(entry.pages) &&
        entry.pages.every(isCount),
    ) &&
    typeof value.acknowledged === "boolean" &&
    isStringOrNull(value.acknowledged_by) &&
    isStringOrNull(value.acknowledged_at)
  );
}

function isItemEdit(value: unknown): value is ItemEdit {
  return (
    isRecord(value) &&
    typeof value.at === "string" &&
    typeof value.actor === "string" &&
    isStringOrNull(value.from_disposition) &&
    typeof value.to_disposition === "string" &&
    isStringOrNull(value.reason)
  );
}

function isNotSupplied(value: unknown): value is NotSuppliedItem {
  return (
    isRecord(value) &&
    typeof value.id === "string" &&
    typeof value.name === "string" &&
    isStringOrNull(value.disposition) &&
    typeof value.disposition_is_proposal === "boolean" &&
    typeof value.provenance === "string" &&
    typeof value.provenance_wording === "string" &&
    isStringOrNull(value.source_id) &&
    isStringOrNull(value.location) &&
    typeof value.proposed_by_model === "boolean" &&
    typeof value.changed_by_you === "boolean" &&
    isStringOrNull(value.original) &&
    typeof value.provenance_text === "string" &&
    Array.isArray(value.history) &&
    value.history.every(isItemEdit)
  );
}

/** The guard for one item, for the answer of an edit. */
export const isNotSuppliedItem = isNotSupplied;

function isBaseline(value: unknown): value is BaselineView {
  return (
    isRecord(value) &&
    (value.status === "confirmed" ||
      value.status === "supplied" ||
      value.status === "not_confirmed") &&
    typeof value.confirmed === "boolean" &&
    isStringOrNull(value.version) &&
    isStringOrNull(value.current_version)
  );
}

function isStale(value: unknown): value is StaleView {
  return (
    isRecord(value) &&
    typeof value.stale === "boolean" &&
    isStringOrNull(value.links_made_against) &&
    isStringOrNull(value.current_version)
  );
}

function isLiveAi(value: unknown): value is LiveAiView {
  return (
    isRecord(value) &&
    typeof value.allowed === "boolean" &&
    isStringOrNull(value.reason) &&
    isStringOrNull(value.notice)
  );
}

function isPhase(value: unknown): value is PhaseHeaderView {
  return (
    isRecord(value) &&
    typeof value.chip === "string" &&
    typeof value.version === "string" &&
    typeof value.approved === "boolean" &&
    Array.isArray(value.steps) &&
    value.steps.every(
      (step) =>
        isRecord(step) &&
        typeof step.name === "string" &&
        typeof step.state === "string" &&
        STEP_STATES.includes(step.state),
    )
  );
}

export function isDiscoverState(value: unknown): value is DiscoverState {
  return (
    isRecord(value) &&
    typeof value.initiative_id === "string" &&
    typeof value.name === "string" &&
    typeof value.screen === "string" &&
    SCREENS.includes(value.screen) &&
    isPhase(value.phase) &&
    (value.badge === null || value.badge === "reference") &&
    typeof value.reference === "boolean" &&
    Array.isArray(value.sources) &&
    value.sources.every(isSource) &&
    isTotals(value.totals) &&
    isUnread(value.unread) &&
    (value.mentioned_not_supplied === null ||
      (Array.isArray(value.mentioned_not_supplied) &&
        value.mentioned_not_supplied.every(isNotSupplied))) &&
    isBaseline(value.baseline) &&
    isStale(value.stale) &&
    (value.live_ai === null || isLiveAi(value.live_ai)) &&
    typeof value.can_start === "boolean" &&
    isStringOrNull(value.cannot_start_reason) &&
    typeof value.can_retry === "boolean" &&
    (value.run === null || isRun(value.run)) &&
    (value.findings === null || isFindings(value.findings)) &&
    isApproval(value.approval) &&
    isApprovalBlockers(value.approval_blockers) &&
    typeof value.can_approve === "boolean"
  );
}

// --- calls ----------------------------------------------------------------------------------

const base = (id: string): string => `/initiatives/${encodeURIComponent(id)}/discover`;

/** Everything the Discover screens need, in one read (a read changes nothing). */
export async function getDiscover(id: string, signal?: AbortSignal): Promise<DiscoverState> {
  return understood(await request("GET", base(id), { signal }), isDiscoverState);
}

/** Add one PDF as a source with the role As-Is (DIS-02). The file goes up as its raw bytes; a file the
 * backend refuses comes back as an ApiError whose message is the backend's plain reason. */
export async function addSource(id: string, file: File): Promise<DiscoverState> {
  const path = `${base(id)}/sources?name=${encodeURIComponent(file.name)}`;
  return understood(await request("POST", path, { file }), isDiscoverState);
}

/** Change a source's role (DIS-03). It is saved at once. */
export async function setRole(id: string, sourceId: string, role: string): Promise<DiscoverState> {
  const path = `${base(id)}/sources/${encodeURIComponent(sourceId)}`;
  return understood(await request("PATCH", path, { body: { role } }), isDiscoverState);
}

/** Record that the pages that cannot be read are acknowledged (DIS-06). */
export async function acknowledgeUnread(id: string): Promise<DiscoverState> {
  return understood(await request("POST", `${base(id)}/acknowledge`), isDiscoverState);
}

/** Start the As-Is Assessment run (DIS-08). The screen reads the state again for the run. */
export async function startAssessment(id: string): Promise<void> {
  await request("POST", `${base(id)}/analyse`);
}

/** Run again only what failed or was stopped (AIS-13). The screen reads the state again. */
export async function retryAssessment(id: string): Promise<void> {
  await request("POST", `${base(id)}/analyse/retry`);
}

/** Approve the Process Map baseline (R6): version 0.1 is frozen. Answers with the new state. */
export async function approveBaseline(id: string): Promise<DiscoverState> {
  return understood(await request("POST", `${base(id)}/approve`), isDiscoverState);
}

/** Open the next version (0.2) of an approved Process Map. Answers with the new state. */
export async function openNextVersion(id: string): Promise<DiscoverState> {
  return understood(await request("POST", `${base(id)}/versions`), isDiscoverState);
}

/** Change a Not Supplied item to Needed or Decide, with the reason (DIS-07). Refused with the
 * backend's own sentence after the baseline is approved, with no reason, or when it is already that
 * value. The model's original proposal stays in the item's history. */
export async function editItem(
  id: string,
  itemId: string,
  body: { disposition: Disposition; reason: string },
): Promise<NotSuppliedItem> {
  const path = `${base(id)}/items/${encodeURIComponent(itemId)}`;
  return understood(await request("PATCH", path, { body }), isNotSuppliedItem);
}

/** Where a page is drawn from the stored file (AIS-17). Used as an image address, never fetched
 * as text. */
export function pageImageUrl(id: string, sourceId: string, page: number): string {
  return `/api${base(id)}/pages/${encodeURIComponent(sourceId)}/${page}.png`;
}

export { ApiError };

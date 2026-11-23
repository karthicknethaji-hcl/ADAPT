// The Overview, Deliverables, Decide and Deliver calls (spec 07; M8): typed, guarded, read-only. A
// value the backend did not record is null and the screen words it "Not recorded" (non-negotiable
// 1); nothing here turns a null into a 0.
import { isRecord, request, requestFile, understood } from "./client";
import { offerFile } from "./frame";

export type Badge = "reference" | "synthetic";
export type StatusVariant = "green" | "amber" | "purple" | "neutral";
export type StaleState = "stale" | "current" | "not_evaluated";

export interface DeliverableFormat {
  id: string;
  label: string;
}

export interface DeliverableRow {
  key: string;
  phase: number;
  phase_name: string;
  name: string;
  kind: string;
  description: string;
  output_type: string;
  status: string;
  status_variant: StatusVariant;
  contents: string | null;
  exists: boolean;
  ready: boolean;
  reason: string | null;
  stale: StaleState;
  formats: DeliverableFormat[];
  /** Under /initiatives/<id>/, with a ?tab= for the tab that shows it. */
  open_path: string;
  open_enabled: boolean;
}

export interface DeliverablesState {
  initiative_id: string;
  name: string;
  badge: Badge | null;
  live?: boolean;
  rows: DeliverableRow[];
  ready_count: number;
  layer: string;
}

export interface NextAction {
  title: string;
  body: string;
  button: string;
  path: string;
}

export interface PipelineItem {
  number: number;
  name: string;
  line: string;
  status: string;
  state: "done" | "current" | "todo" | "upcoming";
  path: string;
}

export interface CountLine {
  label: string;
  value: string | null;
}

export interface Decision {
  text: string;
  path: string;
}

export interface Activity {
  at: string;
  text: string;
}

export interface OverviewState {
  initiative_id: string;
  name: string;
  badge: Badge | null;
  live?: boolean;
  next_action: NextAction;
  pipeline: PipelineItem[];
  counts: CountLine[];
  decisions: Decision[];
  not_evaluated: string[];
  activity: Activity[];
}

export interface TemplateRow {
  number: number;
  title: string;
  text: string;
  chip: string;
  variant: "green" | "amber" | "neutral";
}

export interface DecideState {
  initiative_id: string;
  name: string;
  badge: Badge | null;
  live?: boolean;
  banner: string;
  rows: TemplateRow[];
  pulled: CountLine[];
  can_do_later: string[];
}

export interface RoadmapCard {
  id: string;
  title: string;
  text: string;
}

export interface RoadmapColumnState {
  key: "now" | "next" | "later" | "unplaced";
  title: string;
  sub: string;
  cards: RoadmapCard[];
}

export interface DeliverState {
  initiative_id: string;
  name: string;
  badge: Badge | null;
  live?: boolean;
  banner: string;
  columns: RoadmapColumnState[];
  from_requirements: boolean;
  mapping_note: string;
  release_plan: CountLine[];
}

const isList = (value: unknown): value is unknown[] => Array.isArray(value);

function hasLists(value: unknown, keys: readonly string[]): boolean {
  return (
    isRecord(value) && typeof value["name"] === "string" && keys.every((k) => isList(value[k]))
  );
}

function isRow(value: unknown): value is DeliverableRow {
  return (
    isRecord(value) &&
    typeof value["key"] === "string" &&
    typeof value["name"] === "string" &&
    typeof value["status"] === "string" &&
    typeof value["ready"] === "boolean" &&
    isList(value["formats"])
  );
}

export function isDeliverablesState(value: unknown): value is DeliverablesState {
  return hasLists(value, ["rows"]) && (value as DeliverablesState).rows.every(isRow);
}

export function isOverviewState(value: unknown): value is OverviewState {
  return (
    hasLists(value, ["pipeline", "counts", "decisions", "not_evaluated", "activity"]) &&
    isRecord((value as OverviewState).next_action)
  );
}

export function isDecideState(value: unknown): value is DecideState {
  return hasLists(value, ["rows", "pulled", "can_do_later"]);
}

export function isDeliverState(value: unknown): value is DeliverState {
  return hasLists(value, ["columns", "release_plan"]);
}

const base = (id: string): string => `/initiatives/${encodeURIComponent(id)}`;

/** The 14 deliverables with their status, contents and formats (a read changes nothing). */
export async function getDeliverables(
  id: string,
  signal?: AbortSignal,
): Promise<DeliverablesState> {
  return understood(
    await request("GET", `${base(id)}/deliverables`, { signal }),
    isDeliverablesState,
  );
}

export async function getOverview(id: string, signal?: AbortSignal): Promise<OverviewState> {
  return understood(await request("GET", `${base(id)}/overview`, { signal }), isOverviewState);
}

export async function getDecide(id: string, signal?: AbortSignal): Promise<DecideState> {
  return understood(await request("GET", `${base(id)}/decide`, { signal }), isDecideState);
}

export async function getDeliver(id: string, signal?: AbortSignal): Promise<DeliverState> {
  return understood(await request("GET", `${base(id)}/deliver`, { signal }), isDeliverState);
}

/** Download one deliverable in one format (DLV-05). The file is built by the backend from what is
 * stored; a refusal comes back as an ApiError that names why and that nothing was made. */
export async function downloadDeliverable(id: string, key: string, format: string): Promise<void> {
  const path = `${base(id)}/deliverables/${encodeURIComponent(key)}/download?format=${encodeURIComponent(format)}`;
  const { blob, filename } = await requestFile(path);
  offerFile(blob, filename ?? `${key}.${format}`);
}

/** Download every deliverable that can be downloaded, as one zip with a manifest (DLV-07). */
export async function downloadAll(id: string): Promise<void> {
  const { blob, filename } = await requestFile(`${base(id)}/deliverables/download-all`);
  offerFile(blob, filename ?? "deliverables.zip");
}

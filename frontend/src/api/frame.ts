// The Frame calls (spec 04; M4 plan section 5): typed, guarded, and worded to name what failed. The
// browser never calls fetch anywhere else (frontend rules); a file goes to the backend as its raw
// bytes, and a download comes back as a file the page offers to save.
import {
  ApiError,
  isCountOrNull,
  isHomeEntry,
  isRecord,
  isStringList,
  isStringOrNull,
  request,
  requestFile,
  understood,
  type HomeEntry,
} from "./client";

export type FormMode = "generate" | "import";
export type FrameStage = "describe" | "generating" | "failed" | "review" | "confirmed";
export type NodeStatus = "proposed" | "supplied" | "refined" | "edited" | "confirmed" | "stale";
export type NodeOrigin = "generated" | "supplied" | "added";
export type MapMode = "generated" | "imported" | "reference";
export type MapState = "draft" | "confirmed";

export interface FrameInputs {
  exercise_about: string;
  who_for: string[];
  kpis: string[];
  extra_context: string;
}

/** The New Initiative form (FRM-02). Import mode sends only the name and the industry. */
export interface FrameForm extends FrameInputs {
  mode: FormMode;
  name: string;
  industry: string;
}

export interface Framework {
  name: string | null;
  why: string;
  basis: "General knowledge";
  verify_externally: true;
}

export interface MapNode {
  id: string;
  level: 1 | 2 | 3 | 4;
  name: string;
  parent_id: string | null;
  /** null is "Not recorded" (a supplied model carries no reason). */
  why: string | null;
  status: NodeStatus;
  origin: NodeOrigin;
  basis: "Stated" | "Inferred";
  provenance: "Automated" | "Edited" | "Manual";
  confidence: "Not recorded";
  verification: "verified" | "Not recorded";
  source: { kind: "run" | "file" | "reference" | "person"; ref: string; location: string | null };
  version: number;
}

export interface MapView {
  /** null until the baseline is confirmed: a supplied map shows "Supplied" (spec 10 5.4). */
  version: string | null;
  state: MapState;
  mode: MapMode;
  framework: Framework | null;
  run_id: string | null;
  nodes: MapNode[];
  /** Nodes per level, keys "1" to "4". */
  counts: Record<string, number>;
  checks: { run: string[]; warnings: string[] } | null;
  notes: string[];
  changes: number;
  from_baseline: boolean;
}

export type StageWord = "waiting" | "in_progress" | "done" | "failed" | "stopped" | "not_run";
export type RunStatus = "running" | "cancelling" | "completed" | "partial" | "failed" | "cancelled";

/** The parts of a run record the Frame screen shows (spec 02 section 4.4). */
export interface RunView {
  run_id: string;
  mode: "live" | "reference";
  status: RunStatus;
  stages: { name: string; status: StageWord }[];
  counts: { proposed: number | null; verified: number | null; rejected: number | null };
  warnings: string[];
  error: { kind: string; message: string; retryable: boolean; kept: string } | null;
  kept: number | null;
}

export type ProposalStatus = "pending" | "applied" | "discarded" | "undone";

/** One change the model proposed in a chat reply (spec 04 FRM-16): nothing changes until Apply. */
export interface ProposalView {
  id: string;
  op: "add" | "rename" | "move" | "remove" | "split" | "merge";
  title: string;
  detail: string;
  status: ProposalStatus;
  /** Undo is offered only while nothing else has changed since this proposal was applied. */
  can_undo: boolean;
}

export interface ChatMessageView {
  id: string;
  role: "user" | "assistant";
  text: string;
  at: string;
  clarification: string | null;
  proposals: ProposalView[];
}

/** The Refine with AI conversation of the map and what is running (spec 02 AIS-18). */
export interface ChatView {
  messages: ChatMessageView[];
  /** The suggested prompts from the prompt's own metadata. */
  suggestions: string[];
  /** A request that is running now, with the stage it is in. */
  pending: { run_id: string; status: "running" | "cancelling"; stage: string | null } | null;
  /** The latest request failed or was stopped after the last message and nothing answered it. */
  failed: { run_id: string; message: string; kept: string; retryable: boolean } | null;
}

export interface FrameState {
  stage: FrameStage;
  mode: FormMode | null;
  name: string;
  industry: string | null;
  inputs: FrameInputs | null;
  import_file: string | null;
  run: RunView | null;
  map: MapView | null;
  versions: { version: string; confirmed_at: string; confirmed_by: string }[];
  /** What depends on the map and is listed when a new version is made (FRM-19). */
  stale: string[];
  reference: boolean;
  badge: "reference" | "live" | null;
  live?: boolean;
  /** null when there is no map or it is frozen: Refine with AI is for a draft. */
  chat: ChatView | null;
}

export interface ImportCheck {
  ok: boolean;
  /** "1 top level, 5 groups, 15 capabilities, 33 sub-capabilities" when it could be counted. */
  summary: string | null;
  counts: Record<string, number>;
  declared: Record<string, number>;
  not_imported: string[];
  warnings: string[];
  problems: string[];
}

// --- guards ---------------------------------------------------------------------------------

const STAGES: readonly string[] = ["describe", "generating", "failed", "review", "confirmed"];
const STATUSES: readonly string[] = [
  "proposed",
  "supplied",
  "refined",
  "edited",
  "confirmed",
  "stale",
];
const RUN_STATUSES: readonly string[] = [
  "running",
  "cancelling",
  "completed",
  "partial",
  "failed",
  "cancelled",
];
const STAGE_WORDS: readonly string[] = [
  "waiting",
  "in_progress",
  "done",
  "failed",
  "stopped",
  "not_run",
];

function isNumberRecord(value: unknown): value is Record<string, number> {
  return (
    isRecord(value) &&
    Object.values(value).every((n) => typeof n === "number" && Number.isInteger(n) && n >= 0)
  );
}

function isInputs(value: unknown): value is FrameInputs {
  return (
    isRecord(value) &&
    typeof value.exercise_about === "string" &&
    isStringList(value.who_for) &&
    isStringList(value.kpis) &&
    typeof value.extra_context === "string"
  );
}

function isFramework(value: unknown): value is Framework {
  return (
    isRecord(value) &&
    isStringOrNull(value.name) &&
    typeof value.why === "string" &&
    value.basis === "General knowledge" &&
    value.verify_externally === true
  );
}

function isNode(value: unknown): value is MapNode {
  return (
    isRecord(value) &&
    typeof value.id === "string" &&
    typeof value.level === "number" &&
    [1, 2, 3, 4].includes(value.level) &&
    typeof value.name === "string" &&
    isStringOrNull(value.parent_id) &&
    isStringOrNull(value.why) &&
    typeof value.status === "string" &&
    STATUSES.includes(value.status) &&
    (value.origin === "generated" || value.origin === "supplied" || value.origin === "added") &&
    isRecord(value.source) &&
    typeof value.source.kind === "string" &&
    typeof value.source.ref === "string"
  );
}

export function isMapView(value: unknown): value is MapView {
  return (
    isRecord(value) &&
    isStringOrNull(value.version) &&
    (value.state === "draft" || value.state === "confirmed") &&
    (value.mode === "generated" || value.mode === "imported" || value.mode === "reference") &&
    (value.framework === null || isFramework(value.framework)) &&
    Array.isArray(value.nodes) &&
    value.nodes.every(isNode) &&
    isNumberRecord(value.counts) &&
    isStringList(value.notes) &&
    typeof value.changes === "number" &&
    typeof value.from_baseline === "boolean"
  );
}

export function isRun(value: unknown): value is RunView {
  return (
    isRecord(value) &&
    typeof value.run_id === "string" &&
    (value.mode === "live" || value.mode === "reference") &&
    typeof value.status === "string" &&
    RUN_STATUSES.includes(value.status) &&
    Array.isArray(value.stages) &&
    value.stages.every(
      (stage) =>
        isRecord(stage) &&
        typeof stage.name === "string" &&
        typeof stage.status === "string" &&
        STAGE_WORDS.includes(stage.status),
    ) &&
    isRecord(value.counts) &&
    isCountOrNull(value.counts.proposed) &&
    isCountOrNull(value.counts.verified) &&
    isCountOrNull(value.counts.rejected) &&
    isStringList(value.warnings) &&
    (value.error === null ||
      (isRecord(value.error) &&
        typeof value.error.message === "string" &&
        typeof value.error.retryable === "boolean" &&
        typeof value.error.kept === "string")) &&
    (value.kept === null || typeof value.kept === "number")
  );
}

function isProposal(value: unknown): value is ProposalView {
  return (
    isRecord(value) &&
    typeof value.id === "string" &&
    typeof value.op === "string" &&
    ["add", "rename", "move", "remove", "split", "merge"].includes(value.op) &&
    typeof value.title === "string" &&
    typeof value.detail === "string" &&
    typeof value.status === "string" &&
    ["pending", "applied", "discarded", "undone"].includes(value.status) &&
    typeof value.can_undo === "boolean"
  );
}

function isChatMessage(value: unknown): value is ChatMessageView {
  return (
    isRecord(value) &&
    typeof value.id === "string" &&
    (value.role === "user" || value.role === "assistant") &&
    typeof value.text === "string" &&
    typeof value.at === "string" &&
    isStringOrNull(value.clarification) &&
    Array.isArray(value.proposals) &&
    value.proposals.every(isProposal)
  );
}

function isChat(value: unknown): value is ChatView {
  return (
    isRecord(value) &&
    Array.isArray(value.messages) &&
    value.messages.every(isChatMessage) &&
    isStringList(value.suggestions) &&
    (value.pending === null ||
      (isRecord(value.pending) &&
        typeof value.pending.run_id === "string" &&
        (value.pending.status === "running" || value.pending.status === "cancelling") &&
        isStringOrNull(value.pending.stage))) &&
    (value.failed === null ||
      (isRecord(value.failed) &&
        typeof value.failed.run_id === "string" &&
        typeof value.failed.message === "string" &&
        typeof value.failed.kept === "string" &&
        typeof value.failed.retryable === "boolean"))
  );
}

function isFrameState(value: unknown): value is FrameState {
  return (
    isRecord(value) &&
    typeof value.stage === "string" &&
    STAGES.includes(value.stage) &&
    (value.mode === null || value.mode === "generate" || value.mode === "import") &&
    typeof value.name === "string" &&
    isStringOrNull(value.industry) &&
    (value.inputs === null || isInputs(value.inputs)) &&
    isStringOrNull(value.import_file) &&
    (value.run === null || isRun(value.run)) &&
    (value.map === null || isMapView(value.map)) &&
    Array.isArray(value.versions) &&
    isStringList(value.stale) &&
    typeof value.reference === "boolean" &&
    (value.badge === null || value.badge === "reference" || value.badge === "live") &&
    (value.chat === null || isChat(value.chat))
  );
}

function isImportCheck(value: unknown): value is ImportCheck {
  return (
    isRecord(value) &&
    typeof value.ok === "boolean" &&
    isStringOrNull(value.summary) &&
    isNumberRecord(value.counts) &&
    isNumberRecord(value.declared) &&
    isStringList(value.not_imported) &&
    isStringList(value.warnings) &&
    isStringList(value.problems)
  );
}

// --- calls ----------------------------------------------------------------------------------

const frameBase = (id: string): string => `/initiatives/${encodeURIComponent(id)}/frame`;

/** Create the initiative with what was entered (FRM-01 to FRM-05). */
export async function createInitiative(form: FrameForm): Promise<HomeEntry> {
  return understood(await request("POST", "/initiatives", { body: form }), isHomeEntry);
}

/** The whole Frame state of an initiative, in one read. */
export async function getFrame(id: string, signal?: AbortSignal): Promise<FrameState> {
  return understood(await request("GET", frameBase(id), { signal }), isFrameState);
}

/** Save the form and start the generation run (FRM-09). Resolves with the run as it begins. */
export async function startGeneration(id: string, form: FrameForm): Promise<RunView> {
  return understood(await request("POST", `${frameBase(id)}/generate`, { body: form }), isRun);
}

/** One run as it is now (the polling read of spec 02 AIS-11). */
export async function getRun(id: string, runId: string, signal?: AbortSignal): Promise<RunView> {
  const path = `/initiatives/${encodeURIComponent(id)}/runs/${encodeURIComponent(runId)}`;
  return understood(await request("GET", path, { signal }), isRun);
}

/** Ask a run to stop at its next safe point (FRM-10). */
export async function cancelRun(id: string, runId: string): Promise<RunView> {
  const path = `/initiatives/${encodeURIComponent(id)}/runs/${encodeURIComponent(runId)}/cancel`;
  return understood(await request("POST", path), isRun);
}

/** What a workbook holds, with nothing kept (FRM-07). */
export async function checkImport(file: File, signal?: AbortSignal): Promise<ImportCheck> {
  return understood(await request("POST", "/frame/import/check", { file, signal }), isImportCheck);
}

const importQuery = (name: string, industry: string, filename: string): string =>
  `name=${encodeURIComponent(name)}&industry=${encodeURIComponent(industry)}&filename=${encodeURIComponent(filename)}`;

/** Create an initiative from a supplied workbook (FRM-06). */
export async function createByImport(
  file: File,
  name: string,
  industry: string,
): Promise<HomeEntry> {
  const path = `/initiatives/import?${importQuery(name, industry, file.name)}`;
  return understood(await request("POST", path, { file }), isHomeEntry);
}

/** Keep a supplied workbook on an initiative that has no map yet. */
export async function importInto(
  id: string,
  file: File,
  name: string,
  industry: string,
): Promise<FrameState> {
  const path = `${frameBase(id)}/import?${importQuery(name, industry, file.name)}`;
  return understood(await request("POST", path, { file }), isFrameState);
}

async function mapChange(method: "POST" | "PATCH", path: string, body?: unknown): Promise<MapView> {
  return understood(await request(method, path, body === undefined ? {} : { body }), isMapView);
}

export const addNode = (id: string, body: { parent_id: string; name: string; why: string }) =>
  mapChange("POST", `${frameBase(id)}/nodes`, body);

export const editNode = (
  id: string,
  nodeId: string,
  body: { name?: string; why?: string; reason: string },
) => mapChange("PATCH", `${frameBase(id)}/nodes/${encodeURIComponent(nodeId)}`, body);

export const moveNode = (id: string, nodeId: string, body: { parent_id: string; reason: string }) =>
  mapChange("POST", `${frameBase(id)}/nodes/${encodeURIComponent(nodeId)}/move`, body);

export const removeNode = (id: string, nodeId: string, body: { reason: string }) =>
  mapChange("POST", `${frameBase(id)}/nodes/${encodeURIComponent(nodeId)}/remove`, body);

/** Freeze the map as the next version (FRM-18). */
export const confirmBaseline = (id: string) => mapChange("POST", `${frameBase(id)}/baseline`);

/** Open the next version of a frozen map for change (FRM-19). */
export const openNewVersion = (id: string) => mapChange("POST", `${frameBase(id)}/versions`);

/** Ask the model to propose a change to the map (spec 04 FRM-16). Nothing changes until Apply. */
export async function startRefine(
  id: string,
  body: { message: string; scope_ids: string[] },
): Promise<RunView> {
  return understood(await request("POST", `${frameBase(id)}/refine`, { body }), isRun);
}

const proposalPath = (id: string, proposalId: string, action: string): string =>
  `${frameBase(id)}/refine/proposals/${encodeURIComponent(proposalId)}/${action}`;

/** Apply a proposal: the affected items are marked Refined (FRM-16). */
export async function applyProposal(id: string, proposalId: string): Promise<FrameState> {
  return understood(await request("POST", proposalPath(id, proposalId, "apply")), isFrameState);
}

export async function discardProposal(id: string, proposalId: string): Promise<FrameState> {
  return understood(await request("POST", proposalPath(id, proposalId, "discard")), isFrameState);
}

/** Undo an applied proposal while nothing else has changed since (FRM-16, AIS-18). */
export async function undoProposal(id: string, proposalId: string): Promise<FrameState> {
  return understood(await request("POST", proposalPath(id, proposalId, "undo")), isFrameState);
}

/** Offer a file the backend built to the person for saving. */
export function offerFile(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

/** Download the Excel workbook of the map (FRM-21). */
export async function downloadMapWorkbook(id: string): Promise<void> {
  const { blob, filename } = await requestFile(`${frameBase(id)}/export.xlsx`);
  offerFile(blob, filename ?? "capability-map.xlsx");
}

/** Download the map as a PDF (FRM-21, DR-1). */
export async function downloadMapPdf(id: string): Promise<void> {
  const { blob, filename } = await requestFile(`${frameBase(id)}/export.pdf`);
  offerFile(blob, filename ?? "capability-map.pdf");
}

/** Download the import template. */
export async function downloadImportTemplate(): Promise<void> {
  const { blob, filename } = await requestFile("/frame/import-template.xlsx");
  offerFile(blob, filename ?? "capability-model-template.xlsx");
}

export { ApiError };

// All network access goes through this one module (frontend rules). A component never calls
// fetch. The browser talks only to its own origin; the dev server forwards /api to the backend,
// which listens on 127.0.0.1 and answers only this computer.

export interface Actor {
  id: string;
  name: string;
  initials: string;
  /** Null when none is recorded: the screen says "Not recorded". */
  role: string | null;
}

/** What a phase is in. `supplied` is "Supplied (imported), not confirmed" (M2 change request 4.3). */
export type PhaseState = "done" | "current" | "supplied" | "todo";

export interface LoadSummary {
  state: "loaded" | "incomplete";
  /** What did not match, in words. Empty when loaded. */
  problems: string[];
}

/** One initiative as Home shows it (spec 03 section 6). A value that is null is not recorded. */
export interface HomeEntry {
  id: string;
  name: string;
  industry: string | null;
  badge: "reference" | "synthetic" | null;
  /** Model calls generated content of this initiative: the Live badge (FND-07). */
  live?: boolean;
  /** The reference initiative: it cannot be renamed or deleted (HOM-12). */
  protected: boolean;
  updated_at: string;
  /** A capability map is stored. Opening an initiative with none goes to the form (HOM-09). */
  has_map: boolean;
  /** The capabilities in the stored map (its nodes at levels 1 to 4). null with no map. */
  capabilities: number | null;
  /** Frame, Discover, Design and Validate, Decide, Deliver. */
  phases: PhaseState[];
  open_items: number | null;
  /** Not Read plus Outside the Map, computed on read once Discover has analysed the sources (M5 R12).
   * null before then ("Not recorded"); a computed zero is 0. Never added into `open_items`. */
  computed_open_items: number | null;
  deliverables: number | null;
  next: string | null;
  attention: string | null;
  load: LoadSummary | null;
}

export interface UnreadableEntry {
  folder: string;
  path: string;
  reason: string;
}

export type ReferenceState =
  "idle" | "loading" | "loaded" | "incomplete" | "failed" | "file_missing" | "busy";

export interface ReferenceStatus {
  state: ReferenceState;
  step: string | null;
  steps_done: number;
  steps_total: number;
  message: string | null;
  problems: string[];
}

export interface InitiativesResponse {
  initiatives: HomeEntry[];
  unreadable: UnreadableEntry[];
  reference: ReferenceStatus;
}

export interface DeleteResult {
  deleted: true;
  /** What could not be removed yet; it goes when the app next starts. null when all went. */
  leftover: string | null;
}

/** A failure to get an answer, worded to name what failed and what to do. */
export class ApiError extends Error {
  readonly status: number | null;
  /** The form field a refusal is about, when the backend names one (spec 04 FRM-02). */
  readonly field: string | null;
  /** The reason as the backend wrote it, without this module's "The backend refused..." lead-in, for
   * a screen that shows a refusal on its own (a file the Discover page did not add). */
  readonly detail: string | null;

  constructor(
    message: string,
    status: number | null,
    field: string | null = null,
    detail: string | null = null,
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.field = field;
    this.detail = detail;
  }
}

const API_BASE = "/api";
const UNDERSTOOD = "The backend answered with something this version does not understand.";

type Method = "GET" | "POST" | "PATCH" | "DELETE";

interface RequestOptions {
  signal?: AbortSignal;
  /** Sent as JSON. */
  body?: unknown;
  /** Sent as the raw bytes of a file (an upload), with no multipart wrapping. */
  file?: Blob;
}

/** Sends the request and returns the answer, or throws an ApiError that names what failed. */
async function send(method: Method, path: string, options: RequestOptions): Promise<Response> {
  const { signal, body, file } = options;
  const headers: Record<string, string> = { Accept: "application/json" };
  let payload: BodyInit | undefined;
  if (file !== undefined) {
    headers["Content-Type"] = "application/octet-stream";
    payload = file;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, { method, signal, headers, body: payload });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new ApiError(
      "The backend could not be reached, so nothing was loaded. Start it with python -m app, then reload.",
      null,
    );
  }
  if (response.ok) return response;
  let detail: string | null = null;
  let field: string | null = null;
  try {
    const parsed: unknown = await response.json();
    if (typeof parsed === "object" && parsed !== null) {
      if ("detail" in parsed && typeof parsed.detail === "string") detail = parsed.detail;
      if ("field" in parsed && typeof parsed.field === "string") field = parsed.field;
    }
  } catch {
    // The body was not JSON, so the backend did not write it.
  }
  if (detail === null && response.status >= 500) {
    // The dev server's proxy answers 500 with no detail when nothing is listening behind it.
    throw new ApiError(
      `The backend did not answer properly (HTTP ${response.status}); it may not be running. Start it with python -m app, then reload.`,
      response.status,
    );
  }
  throw new ApiError(
    `The backend refused the request (HTTP ${response.status}). ${detail ?? (response.statusText || "No detail was given")}`,
    response.status,
    field,
    detail,
  );
}

export async function request(
  method: Method,
  path: string,
  options: RequestOptions = {},
): Promise<unknown> {
  const response = await send(method, path, options);
  try {
    return await response.json();
  } catch {
    throw new ApiError("The backend answered with something that is not JSON.", response.status);
  }
}

/** A file the backend builds (a download), with the name it gives it. */
export async function requestFile(
  path: string,
  signal?: AbortSignal,
): Promise<{ blob: Blob; filename: string | null }> {
  const response = await send("GET", path, { signal });
  const disposition = response.headers.get("Content-Disposition") ?? "";
  const named = /filename="([^"]+)"/.exec(disposition);
  return { blob: await response.blob(), filename: named?.[1] ?? null };
}

export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isActor(value: unknown): value is Actor {
  return (
    isRecord(value) &&
    typeof value.id === "string" &&
    typeof value.name === "string" &&
    typeof value.initials === "string" &&
    (value.role === null || typeof value.role === "string")
  );
}

const PHASE_STATES: readonly string[] = ["done", "current", "supplied", "todo"];
const REFERENCE_STATES: readonly string[] = [
  "idle",
  "loading",
  "loaded",
  "incomplete",
  "failed",
  "file_missing",
  "busy",
];

export const isStringOrNull = (value: unknown): value is string | null =>
  value === null || typeof value === "string";
export const isCountOrNull = (value: unknown): value is number | null =>
  value === null || (typeof value === "number" && Number.isInteger(value) && value >= 0);
export const isStringList = (value: unknown): value is string[] =>
  Array.isArray(value) && value.every((item) => typeof item === "string");

function isLoadSummary(value: unknown): value is LoadSummary {
  return (
    isRecord(value) &&
    (value.state === "loaded" || value.state === "incomplete") &&
    isStringList(value.problems)
  );
}

export function isHomeEntry(value: unknown): value is HomeEntry {
  return (
    isRecord(value) &&
    typeof value.id === "string" &&
    typeof value.name === "string" &&
    isStringOrNull(value.industry) &&
    (value.badge === null || value.badge === "reference" || value.badge === "synthetic") &&
    typeof value.protected === "boolean" &&
    typeof value.updated_at === "string" &&
    typeof value.has_map === "boolean" &&
    isCountOrNull(value.capabilities) &&
    Array.isArray(value.phases) &&
    value.phases.length === 5 &&
    value.phases.every((state) => typeof state === "string" && PHASE_STATES.includes(state)) &&
    isCountOrNull(value.open_items) &&
    isCountOrNull(value.computed_open_items) &&
    isCountOrNull(value.deliverables) &&
    isStringOrNull(value.next) &&
    isStringOrNull(value.attention) &&
    (value.load === null || isLoadSummary(value.load))
  );
}

function isUnreadable(value: unknown): value is UnreadableEntry {
  return (
    isRecord(value) &&
    typeof value.folder === "string" &&
    typeof value.path === "string" &&
    typeof value.reason === "string"
  );
}

function isReferenceStatus(value: unknown): value is ReferenceStatus {
  return (
    isRecord(value) &&
    typeof value.state === "string" &&
    REFERENCE_STATES.includes(value.state) &&
    isStringOrNull(value.step) &&
    typeof value.steps_done === "number" &&
    typeof value.steps_total === "number" &&
    isStringOrNull(value.message) &&
    isStringList(value.problems)
  );
}

function isInitiativesResponse(value: unknown): value is InitiativesResponse {
  return (
    isRecord(value) &&
    Array.isArray(value.initiatives) &&
    value.initiatives.every(isHomeEntry) &&
    Array.isArray(value.unreadable) &&
    value.unreadable.every(isUnreadable) &&
    isReferenceStatus(value.reference)
  );
}

function isDeleteResult(value: unknown): value is DeleteResult {
  return isRecord(value) && value.deleted === true && isStringOrNull(value.leftover);
}

export function understood<T>(value: unknown, guard: (candidate: unknown) => candidate is T): T {
  if (!guard(value)) throw new ApiError(UNDERSTOOD, null);
  return value;
}

/** The one local user (spec 08 USR-01). */
export async function getActor(signal?: AbortSignal): Promise<Actor> {
  return understood(await request("GET", "/actor", { signal }), isActor);
}

/** Every initiative, the folders that could not be read, and the reference load state. */
export async function getInitiatives(signal?: AbortSignal): Promise<InitiativesResponse> {
  return understood(await request("GET", "/initiatives", { signal }), isInitiativesResponse);
}

/** Save a new name (HOM-10). Resolves with the initiative as it now stands. */
export async function renameInitiative(id: string, name: string): Promise<HomeEntry> {
  const answer = await request("PATCH", `/initiatives/${encodeURIComponent(id)}`, {
    body: { name },
  });
  return understood(answer, isHomeEntry);
}

/** Delete an initiative and its uploads (HOM-11). */
export async function deleteInitiative(id: string): Promise<DeleteResult> {
  const answer = await request("DELETE", `/initiatives/${encodeURIComponent(id)}`);
  return understood(answer, isDeleteResult);
}

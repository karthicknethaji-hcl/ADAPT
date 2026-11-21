// Refine with AI on the Process Map (spec 05 DIS-38; spec 02 AIS-18, AIS-19; M5 plan sections 2 and 4):
// the conversation, the suggested requests (pills), and the calls that ask, apply, discard and undo.
// Typed and guarded like the rest of the client. The model proposes, a person applies: a proposal
// changes nothing until Apply. A refusal is the backend's own plain text, kept as the error's detail
// (for the R1 guard: "Live AI is off: data-handling clearance not recorded").
//
// Stopping a request that is running is `cancelRun` in frame.ts (the runs API is shared).
import { isRecord, isStringList, isStringOrNull, request, understood } from "./client";
import { isRun, type RunView } from "./frame";

export type RefineProposalStatus = "pending" | "applied" | "discarded" | "undone";

export type RefineOp =
  | "reassign_lane"
  | "reassign_stage"
  | "add_flow"
  | "remove_flow"
  | "add_step"
  | "reject_step"
  | "add_comment";

/** One proposal on a card. `detail` already holds the reason (the comment, for a comment). */
export interface RefineProposal {
  id: string;
  op: RefineOp;
  title: string;
  detail: string;
  reason: string;
  status: RefineProposalStatus;
  /** True only while Undo is allowed: applied, the map can be changed, and what it changed is as
   * the Apply left it. */
  can_undo: boolean;
}

export interface RefineMessage {
  id: string;
  role: "user" | "assistant";
  /** Plain text. A question the model asked, or "I could not offer that change: ...", is in it. */
  text: string;
  at: string;
  clarification: string | null;
  proposals: RefineProposal[];
}

export interface RefinePendingView {
  run_id: string;
  status: "running" | "cancelling";
  stage: string | null;
}

export interface RefineFailedView {
  run_id: string;
  message: string;
  kept: string;
  retryable: boolean;
}

export interface RefineState {
  messages: RefineMessage[];
  /** The suggested requests to show, only those the active prompt version can answer (A5). */
  pills: string[];
  pending: RefinePendingView | null;
  failed: RefineFailedView | null;
  /** Whether a proposal can be applied or undone now. Discard is allowed either way. */
  can_apply: boolean;
  /** Why not, in the backend's words (a frozen baseline, a run going). */
  cannot_apply_reason: string | null;
  prompt_version: number | null;
}

/** What a request is about: the steps named, or every step that is not rejected. */
export interface RefineScope {
  kind: "steps";
  ids: string[] | "all";
}

// --- guards ---------------------------------------------------------------------------------

const OPS: readonly string[] = [
  "reassign_lane",
  "reassign_stage",
  "add_flow",
  "remove_flow",
  "add_step",
  "reject_step",
  "add_comment",
];
const STATUSES: readonly string[] = ["pending", "applied", "discarded", "undone"];

function isProposal(value: unknown): value is RefineProposal {
  return (
    isRecord(value) &&
    typeof value.id === "string" &&
    typeof value.op === "string" &&
    OPS.includes(value.op) &&
    typeof value.title === "string" &&
    typeof value.detail === "string" &&
    typeof value.reason === "string" &&
    typeof value.status === "string" &&
    STATUSES.includes(value.status) &&
    typeof value.can_undo === "boolean"
  );
}

function isMessage(value: unknown): value is RefineMessage {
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

export function isRefineState(value: unknown): value is RefineState {
  return (
    isRecord(value) &&
    Array.isArray(value.messages) &&
    value.messages.every(isMessage) &&
    isStringList(value.pills) &&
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
        typeof value.failed.retryable === "boolean")) &&
    typeof value.can_apply === "boolean" &&
    isStringOrNull(value.cannot_apply_reason) &&
    (value.prompt_version === null || typeof value.prompt_version === "number")
  );
}

// --- calls ----------------------------------------------------------------------------------

const base = (id: string): string => `/initiatives/${encodeURIComponent(id)}/discover/refine`;

/** The conversation, the pills and the run state (a read changes nothing). */
export async function getRefine(id: string, signal?: AbortSignal): Promise<RefineState> {
  return understood(await request("GET", base(id), { signal }), isRefineState);
}

/** Ask the model to propose changes to the Process Map (DIS-38). Nothing changes until Apply. */
export async function askRefine(
  id: string,
  body: { message: string; scope: RefineScope },
): Promise<RunView> {
  return understood(await request("POST", base(id), { body }), isRun);
}

const proposalPath = (id: string, proposalId: string, action: string): string =>
  `${base(id)}/proposals/${encodeURIComponent(proposalId)}/${action}`;

/** Apply a proposal: the Process Map changes, and the change is logged. */
export async function applyRefine(id: string, proposalId: string): Promise<RefineState> {
  return understood(await request("POST", proposalPath(id, proposalId, "apply")), isRefineState);
}

/** Discard a proposal. The map is not changed. Allowed on a frozen baseline. */
export async function discardRefine(id: string, proposalId: string): Promise<RefineState> {
  return understood(await request("POST", proposalPath(id, proposalId, "discard")), isRefineState);
}

/** Undo an applied proposal while nothing else has changed what it changed. */
export async function undoRefine(id: string, proposalId: string): Promise<RefineState> {
  return understood(await request("POST", proposalPath(id, proposalId, "undo")), isRefineState);
}

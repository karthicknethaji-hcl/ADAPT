// Refine with AI on the Fit-Gap and Requirements screen (spec 06 5.3; spec 02 AIS-18, AIS-19; M7c): the
// conversation, the suggested requests (pills), and the calls that ask, apply, discard and undo. Typed
// and guarded like the rest of the client. The model proposes, a person applies: a proposal changes
// nothing until Apply. A refusal is the backend's own plain text, kept as the error's detail. Stopping a
// request that is running is `cancelRun` in frame.ts.
import { isRecord, isStringList, isStringOrNull, request, understood } from "./client";
import { isRun, type RunView } from "./frame";

export type DesignProposalStatus = "pending" | "applied" | "discarded" | "undone";

/** One proposal on a card. `detail` says what would change; `reason` is the model's why. */
export interface DesignProposal {
  id: string;
  op: string;
  title: string;
  detail: string;
  reason: string;
  status: DesignProposalStatus;
  /** True only while Undo is allowed. A recheck is never undone: its detail says so. */
  can_undo: boolean;
}

export interface DesignRefineMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  at: string;
  scope: { ids: string[] | "all" } | null;
  clarification: string | null;
  proposals: DesignProposal[];
}

export interface DesignRefineState {
  messages: DesignRefineMessage[];
  /** The suggested requests to show. */
  pills: string[];
  pending: { run_id: string; status: "running" | "cancelling"; stage: string | null } | null;
  failed: { run_id: string; message: string; kept: string; retryable: boolean } | null;
  can_apply: boolean;
  cannot_apply_reason: string | null;
  prompt_version: number | null;
  /** The lines a request can be about, with their ids, for the scope chip. */
  scope_ids: string[];
}

const STATUSES: readonly string[] = ["pending", "applied", "discarded", "undone"];

function isProposal(value: unknown): value is DesignProposal {
  return (
    isRecord(value) &&
    typeof value.id === "string" &&
    typeof value.op === "string" &&
    typeof value.title === "string" &&
    typeof value.detail === "string" &&
    typeof value.reason === "string" &&
    typeof value.status === "string" &&
    STATUSES.includes(value.status) &&
    typeof value.can_undo === "boolean"
  );
}

function isMessage(value: unknown): value is DesignRefineMessage {
  return (
    isRecord(value) &&
    typeof value.id === "string" &&
    (value.role === "user" || value.role === "assistant") &&
    typeof value.text === "string" &&
    typeof value.at === "string" &&
    (value.scope === null ||
      (isRecord(value.scope) && (value.scope.ids === "all" || isStringList(value.scope.ids)))) &&
    isStringOrNull(value.clarification) &&
    Array.isArray(value.proposals) &&
    value.proposals.every(isProposal)
  );
}

export function isDesignRefineState(value: unknown): value is DesignRefineState {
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
    (value.prompt_version === null || typeof value.prompt_version === "number") &&
    isStringList(value.scope_ids)
  );
}

// --- calls ----------------------------------------------------------------------------------

const base = (id: string): string => `/initiatives/${encodeURIComponent(id)}/design/refine`;

/** The conversation, the pills and the run state (a read changes nothing). */
export async function getDesignRefine(
  id: string,
  signal?: AbortSignal,
): Promise<DesignRefineState> {
  return understood(await request("GET", base(id), { signal }), isDesignRefineState);
}

/** Ask the model to propose changes to lines. Nothing changes until Apply. */
export async function askDesignRefine(
  id: string,
  body: { message: string; ids: string[] | "all" },
): Promise<RunView> {
  return understood(await request("POST", base(id), { body }), isRun);
}

/** Apply, discard or undo one proposal. A refusal's `detail` is the backend's sentence. */
export async function settleDesignRefine(
  id: string,
  proposalId: string,
  action: "apply" | "discard" | "undo",
): Promise<DesignRefineState> {
  const path = `${base(id)}/proposals/${encodeURIComponent(proposalId)}/${action}`;
  return understood(await request("POST", path), isDesignRefineState);
}

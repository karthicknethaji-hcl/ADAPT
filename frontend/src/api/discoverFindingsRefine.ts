// Refine with AI on the Roles and RACI tab and on the workshop questions (spec 05 DIS-45; spec 02
// AIS-18, AIS-19; M6c): the conversation, the suggested requests (pills), and the calls that ask,
// apply, discard and undo. Typed and guarded like the rest of the client. The model proposes, a
// person applies: a proposal changes nothing until Apply. A refusal is the backend's own plain text,
// kept as the error's detail. Stopping a request that is running is `cancelRun` in frame.ts.
import { isRecord, isStringList, isStringOrNull, request, understood } from "./client";
import { isRun, type RunView } from "./frame";

export type FindingsRefineKind = "roles" | "questions";
export type FindingsProposalStatus = "pending" | "applied" | "discarded" | "undone";

/** One proposal on a card. `detail` already holds the reason (the comment, for a comment). */
export interface FindingsProposal {
  id: string;
  op: string;
  title: string;
  detail: string;
  reason: string;
  status: FindingsProposalStatus;
  /** True only while Undo is allowed: applied, the baseline is open, and the units of that kind
   * are as the Apply left them. */
  can_undo: boolean;
}

export interface FindingsRefineMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  at: string;
  clarification: string | null;
  proposals: FindingsProposal[];
}

export interface FindingsRefineState {
  kind: FindingsRefineKind;
  messages: FindingsRefineMessage[];
  /** The suggested requests to show, only those the active prompt version can answer. */
  pills: string[];
  pending: { run_id: string; status: "running" | "cancelling"; stage: string | null } | null;
  failed: { run_id: string; message: string; kept: string; retryable: boolean } | null;
  can_apply: boolean;
  cannot_apply_reason: string | null;
  prompt_version: number | null;
}

const STATUSES: readonly string[] = ["pending", "applied", "discarded", "undone"];

function isProposal(value: unknown): value is FindingsProposal {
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

function isMessage(value: unknown): value is FindingsRefineMessage {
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

export function isFindingsRefineState(value: unknown): value is FindingsRefineState {
  return (
    isRecord(value) &&
    (value.kind === "roles" || value.kind === "questions") &&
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

const base = (id: string, kind: FindingsRefineKind): string =>
  `/initiatives/${encodeURIComponent(id)}/discover/refine/${kind}`;

/** The conversation, the pills and the run state (a read changes nothing). */
export async function getFindingsRefine(
  id: string,
  kind: FindingsRefineKind,
  signal?: AbortSignal,
): Promise<FindingsRefineState> {
  return understood(await request("GET", base(id, kind), { signal }), isFindingsRefineState);
}

/** Ask the model to propose changes (DIS-45). Nothing changes until Apply. */
export async function askFindingsRefine(
  id: string,
  kind: FindingsRefineKind,
  body: { message: string; ids: string[] | "all" },
): Promise<RunView> {
  return understood(await request("POST", base(id, kind), { body }), isRun);
}

const proposalPath = (
  id: string,
  kind: FindingsRefineKind,
  proposalId: string,
  action: string,
): string => `${base(id, kind)}/proposals/${encodeURIComponent(proposalId)}/${action}`;

/** Apply, discard or undo one proposal. Discard is allowed on a frozen baseline; the others are
 * not, and the backend says why. */
export async function settleFindingsRefine(
  id: string,
  kind: FindingsRefineKind,
  proposalId: string,
  action: "apply" | "discard" | "undo",
): Promise<FindingsRefineState> {
  return understood(
    await request("POST", proposalPath(id, kind, proposalId, action)),
    isFindingsRefineState,
  );
}

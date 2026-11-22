// Refine with AI on the Roles and RACI tab and on the workshop questions (spec 05 DIS-45; spec 02
// AIS-18, AIS-19; M6c), docked under the tab as the Process Map's Refine is and built from the same
// `RefineDock`. The model proposes, a person applies: a proposal changes nothing until Apply. The
// scope follows what is selected on the tab (a row, a role or a rule) and can be widened to
// everything. The suggestion pills are the ones the backend returns, and only those. Apply and Undo
// are off, with the backend's reason, while the baseline is approved or a request is being
// answered; Discard stays on. A refused request shows the backend's own words in the dock.
//
// One request, Apply, Discard or Undo acts at a time, and the guard is held until the tab has read
// its data again, so a second press cannot reach a proposal that is already settled.
import { useEffect, useMemo, useRef, useState } from "react";
import { ApiError } from "../../../api/client";
import {
  askFindingsRefine,
  settleFindingsRefine,
  type FindingsRefineKind,
  type FindingsRefineMessage,
} from "../../../api/discoverFindingsRefine";
import { cancelRun } from "../../../api/frame";
import { RefineDock, useToast, type ChatMessage } from "../../../ui";
import { useFindingsRefine } from "./useFindingsRefine";

/** The line on the closed Refine bar, by tab. */
export const REFINE_HINTS: Record<FindingsRefineKind, string> = {
  roles: "Ask for changes to letters, rule types, Must-Have values or roles.",
  questions: "Ask to reword, merge, split, reorder or remove questions.",
};
const ALL_LABEL: Record<FindingsRefineKind, string> = {
  roles: "All rows, roles and rules",
  questions: "All questions",
};
const CLEAR_LABEL: Record<FindingsRefineKind, string> = {
  roles: "Use All Rows, Roles and Rules",
  questions: "Use All Questions",
};
const APPLIED = "Applied. The change is logged.";

const reasonOf = (error: unknown, fallback: string): string => {
  if (error instanceof ApiError) return error.detail ?? error.message;
  return error instanceof Error ? error.message : fallback;
};

function toChatMessage(message: FindingsRefineMessage): ChatMessage {
  return {
    id: message.id,
    role: message.role,
    text: message.text,
    proposals: message.proposals.map((proposal) => ({
      id: proposal.id,
      title: proposal.title,
      detail: proposal.detail,
      status: proposal.status,
      canUndo: proposal.can_undo,
    })),
  };
}

export interface RefineScopeChoice {
  /** The id sent as the scope. */
  id: string;
  /** What the chip says, for example "RC-ST-01". */
  label: string;
}

interface FindingsRefineDockProps {
  initiativeId: string;
  kind: FindingsRefineKind;
  /** What is selected on the tab, or null for everything. */
  scope: RefineScopeChoice | null;
  /** Widen the scope to everything while something is selected. */
  onWiden: () => void;
  /** A proposal was applied or undone: the tab reads its data again. Resolves when it has. */
  onChanged: () => Promise<void>;
  /** Something did not work, in the backend's words (null clears it). */
  onProblem: (problem: { title: string; text: string } | null) => void;
}

export function FindingsRefineDock({
  initiativeId,
  kind,
  scope,
  onWiden,
  onChanged,
  onProblem,
}: FindingsRefineDockProps) {
  const toast = useToast();
  const { state, loadError, refresh } = useFindingsRefine(initiativeId, kind);
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState("");
  const [sendError, setSendError] = useState<string | null>(null);
  const acting = useRef(false);
  // The last request as it was sent, so Retry asks the same thing of the same scope even if the
  // selection has moved since.
  const lastSent = useRef<{ text: string; ids: string[] | "all" } | null>(null);

  const messages = useMemo(() => (state?.messages ?? []).map(toChatMessage), [state]);
  const pendingCount = messages.reduce(
    (sum, message) => sum + message.proposals.filter((item) => item.status === "pending").length,
    0,
  );

  if (state === null) {
    if (loadError !== null) return <Unavailable reason={loadError} onProblem={onProblem} />;
    return null;
  }

  const ids: string[] | "all" = scope === null ? "all" : [scope.id];

  const send = async (text: string, scopeIds: string[] | "all" = ids, fromBox = true) => {
    if (acting.current) return;
    acting.current = true;
    setSendError(null);
    lastSent.current = { text, ids: scopeIds };
    try {
      await askFindingsRefine(initiativeId, kind, { message: text, ids: scopeIds });
      // Only what was typed in the box is cleared: Retry must not wipe a new request being typed.
      if (fromBox) setDraft("");
      await refresh();
    } catch (failure: unknown) {
      setSendError(reasonOf(failure, "The request was not sent."));
    } finally {
      acting.current = false;
    }
  };

  const retry = () => {
    const last = [...messages].reverse().find((message) => message.role === "user");
    if (last === undefined) return;
    const sent = lastSent.current;
    void send(last.text, sent !== null ? sent.ids : ids, false);
  };

  const cancelAsk = async () => {
    if (state.pending === null) return;
    try {
      await cancelRun(initiativeId, state.pending.run_id);
    } catch {
      // The request may have ended in the instant before Cancel; the next read says how.
    }
    await refresh();
  };

  const settle = async (
    action: "apply" | "discard" | "undo",
    proposalId: string,
    done: string,
    changes: boolean,
  ) => {
    if (acting.current) return;
    acting.current = true;
    onProblem(null);
    try {
      await settleFindingsRefine(initiativeId, kind, proposalId, action);
      toast.show({ message: done });
    } catch (failure: unknown) {
      onProblem({ title: "That did not work", text: reasonOf(failure, "Nothing was changed.") });
    }
    try {
      // Held until the tab shows the new state: until then Apply is still on it.
      await refresh();
      if (changes) await onChanged();
    } finally {
      acting.current = false;
    }
  };

  return (
    <RefineDock
      scopeLabel={scope === null ? ALL_LABEL[kind] : scope.label}
      canClearScope={scope !== null}
      clearScopeLabel={CLEAR_LABEL[kind]}
      onClearScope={onWiden}
      open={open}
      onOpen={() => setOpen(true)}
      onMinimize={() => setOpen(false)}
      hint={REFINE_HINTS[kind]}
      messages={messages}
      suggestions={state.pills}
      draft={draft}
      onDraft={setDraft}
      onSend={() => void send(draft.trim())}
      pending={state.pending === null ? null : { stage: state.pending.stage }}
      onCancel={() => void cancelAsk()}
      failed={state.failed}
      onRetry={retry}
      error={sendError}
      onApply={(id) => void settle("apply", id, APPLIED, true)}
      onDiscard={(id) => void settle("discard", id, "Discarded. Nothing was changed.", false)}
      onUndo={(id) => void settle("undo", id, "Undone. It is as it was before.", true)}
      pendingCount={pendingCount}
      blockedReason={state.can_apply ? null : state.cannot_apply_reason}
    />
  );
}

/** Reports that the panel could not be read, to the screen's banner. It draws nothing. */
function Unavailable({
  reason,
  onProblem,
}: {
  reason: string;
  onProblem: FindingsRefineDockProps["onProblem"];
}) {
  useEffect(() => {
    onProblem({ title: "Refine with AI could not be loaded", text: reason });
  }, [reason, onProblem]);
  return null;
}

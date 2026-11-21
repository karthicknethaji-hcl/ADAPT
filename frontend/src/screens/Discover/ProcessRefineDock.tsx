// Refine with AI on the Process Map (spec 05 DIS-38; spec 02 AIS-18, AIS-19; M5 plan A5 and V2), docked
// under the map as the prototype draws it and built the way the capability map's Refine is: the
// same `RefineDock`, the same rules. The model proposes, a person applies: a proposal changes
// nothing until Apply. The scope follows the selected step ("Scope: ST-05") and can be widened to
// all steps. The suggestion pills are the ones the backend returns, and only those. Apply and Undo
// are off, with the backend's reason, while the baseline is approved or a request is being answered;
// Discard stays on. A refused request shows the backend's own words in the dock.
//
// One request, Apply, Discard or Undo acts at a time, and the guard is held until the screen has
// read the state again, so a second press cannot reach a proposal that is already settled.
import { useEffect, useMemo, useRef, useState } from "react";
import { ApiError } from "../../api/client";
import {
  applyRefine,
  askRefine,
  discardRefine,
  undoRefine,
  type RefineMessage,
  type RefineState,
} from "../../api/discoverRefine";
import { cancelRun } from "../../api/frame";
import { RefineDock, useToast, type ChatMessage } from "../../ui";
import { useRefine } from "./useRefine";

/** The line on the closed Refine bar (the prototype's words). */
export const REFINE_HINT = "Ask for changes to steps, roles or order.";

const reasonOf = (error: unknown, fallback: string): string => {
  if (error instanceof ApiError) return error.detail ?? error.message;
  return error instanceof Error ? error.message : fallback;
};

/** A message as the dock draws it. The text already holds a question the model asked and the
 * "I could not offer that change: ..." lines. */
function toChatMessage(message: RefineMessage): ChatMessage {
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

interface ProcessRefineDockProps {
  initiativeId: string;
  /** The step the scope is narrowed to; null is all steps. */
  scopeStepId: string | null;
  /** Widen the scope to all steps while a step is selected. */
  onWiden: () => void;
  /** The Process Map changed (a proposal was applied or undone): read its state again. Resolves
   * when the screen shows the new state. */
  onMapChanged: () => Promise<void>;
  /** Something did not work, in the backend's words (null clears it). */
  onProblem: (problem: { title: string; text: string } | null) => void;
}

export function ProcessRefineDock({
  initiativeId,
  scopeStepId,
  onWiden,
  onMapChanged,
  onProblem,
}: ProcessRefineDockProps) {
  const toast = useToast();
  const { state, loadError, refresh } = useRefine(initiativeId);
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState("");
  const [sendError, setSendError] = useState<string | null>(null);
  const acting = useRef(false);
  // The last request as it was sent, so Retry asks the same thing of the same steps even if the
  // selection has moved since.
  const lastSent = useRef<{ text: string; ids: string[] | "all" } | null>(null);

  const messages = useMemo(() => (state?.messages ?? []).map(toChatMessage), [state]);
  const pendingCount = messages.reduce(
    (sum, message) => sum + message.proposals.filter((item) => item.status === "pending").length,
    0,
  );

  if (state === null) {
    // The panel could not be read: say so once, in words, and draw nothing in its place.
    if (loadError !== null) {
      return <RefineUnavailable reason={loadError} onProblem={onProblem} />;
    }
    return null;
  }

  const ids: string[] | "all" = scopeStepId === null ? "all" : [scopeStepId];

  const send = async (text: string, scopeIds: string[] | "all" = ids, fromBox = true) => {
    if (acting.current) return;
    acting.current = true;
    setSendError(null);
    lastSent.current = { text, ids: scopeIds };
    try {
      await askRefine(initiativeId, { message: text, scope: { kind: "steps", ids: scopeIds } });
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
    // After a reload there is no record of the scope, and the one now on screen is used.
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
    action: (id: string, proposalId: string) => Promise<RefineState>,
    proposalId: string,
    done: string,
    changesMap: boolean,
  ) => {
    if (acting.current) return;
    acting.current = true;
    onProblem(null);
    try {
      await action(initiativeId, proposalId);
      toast.show({ message: done });
    } catch (failure: unknown) {
      onProblem({ title: "That did not work", text: reasonOf(failure, "Nothing was changed.") });
    }
    try {
      // Held until the screen shows the new state: until then Apply is still on it.
      await refresh();
      if (changesMap) await onMapChanged();
    } finally {
      acting.current = false;
    }
  };

  return (
    <RefineDock
      scopeLabel={scopeStepId === null ? "All steps" : scopeStepId}
      canClearScope={scopeStepId !== null}
      clearScopeLabel="Use All Steps"
      onClearScope={onWiden}
      open={open}
      onOpen={() => setOpen(true)}
      onMinimize={() => setOpen(false)}
      hint={REFINE_HINT}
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
      onApply={(id) => void settle(applyRefine, id, "Applied. The change is logged.", true)}
      onDiscard={(id) =>
        void settle(discardRefine, id, "Discarded. The Process Map was not changed.", false)
      }
      onUndo={(id) =>
        void settle(undoRefine, id, "Undone. The Process Map is as it was before.", true)
      }
      pendingCount={pendingCount}
      blockedReason={state.can_apply ? null : state.cannot_apply_reason}
    />
  );
}

/** Reports that the panel could not be read, to the screen's banner. It draws nothing. */
function RefineUnavailable({
  reason,
  onProblem,
}: {
  reason: string;
  onProblem: ProcessRefineDockProps["onProblem"];
}) {
  useEffect(() => {
    onProblem({ title: "Refine with AI could not be loaded", text: reason });
  }, [reason, onProblem]);
  return null;
}

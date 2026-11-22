// Refine with AI on the Fit-Gap and Requirements screen (spec 06 5.3; spec 02 AIS-18, AIS-19; M7c),
// docked under the table as the prototype draws it and built as the findings tabs' docks are, from the
// same `RefineDock`. The model proposes, a person applies: a proposal changes nothing until Apply. The
// scope follows the selected line ("Scope: FG-002") and can be widened to all lines. The pills are the
// ones the backend returns, and only those. Apply and Undo are off, with the backend's reason, while
// the version is confirmed or a request is being answered; Discard stays on. A refused request shows
// the backend's own words in the dock. A recheck is not undone: its card says so.
//
// One request, Apply, Discard or Undo acts at a time, and the guard is held until the screen has read
// its state again, so a second press cannot reach a proposal that is already settled.
import { useMemo, useRef, useState } from "react";
import {
  askDesignRefine,
  settleDesignRefine,
  type DesignRefineMessage,
} from "../../api/designRefine";
import { cancelRun } from "../../api/frame";
import { RefineDock, useToast, type ChatMessage } from "../../ui";
import { reasonOf } from "./designModel";
import { useDesignRefine } from "./useDesignRefine";

/** The line on the closed Refine bar (the prototype's words). */
export const REFINE_HINT = "Ask about dispositions and requirements.";
const ALL_LABEL = "All lines";
const CLEAR_LABEL = "Use All Lines";
const APPLIED = "Applied. The change is logged.";

/** A message as the dock draws it. A card says what would change, then the model's reason. */
function toChatMessage(message: DesignRefineMessage): ChatMessage {
  return {
    id: message.id,
    role: message.role,
    text: message.text,
    proposals: message.proposals.map((proposal) => {
      const reason = proposal.reason.trim();
      const detail = proposal.detail.trim();
      const why = reason === "" || detail.includes(reason) ? "" : `Reason: ${reason}`;
      return {
        id: proposal.id,
        title: proposal.title,
        detail: [detail, why].filter((part) => part !== "").join(" "),
        status: proposal.status,
        canUndo: proposal.can_undo,
      };
    }),
  };
}

interface FitGapRefineDockProps {
  initiativeId: string;
  /** The line chosen on the screen (its fit-gap id, such as FG-002), or null for all lines. */
  scopeId: string | null;
  /** Widen the scope to all lines while a line is chosen. */
  onWiden: () => void;
  /** A proposal was applied or undone: read the screen's state again. Resolves when it has. */
  onChanged: () => Promise<void>;
  /** Something did not work, in the backend's words (null clears it). */
  onProblem: (problem: { title: string; text: string } | null) => void;
  /** Changes when the version is confirmed or opened again, so the conversation is read again. */
  watch?: string;
}

export function FitGapRefineDock({
  initiativeId,
  scopeId,
  onWiden,
  onChanged,
  onProblem,
  watch = "",
}: FitGapRefineDockProps) {
  const toast = useToast();
  const { state, loadError, refresh } = useDesignRefine(initiativeId, true, watch);
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState("");
  const [sendError, setSendError] = useState<string | null>(null);
  const acting = useRef(false);
  // The last request as it was sent, so Retry asks the same thing of the same lines even if the
  // selection has moved since.
  const lastSent = useRef<{ text: string; ids: string[] | "all" } | null>(null);

  const messages = useMemo(() => (state?.messages ?? []).map(toChatMessage), [state]);
  const pendingCount = messages.reduce(
    (sum, message) => sum + message.proposals.filter((item) => item.status === "pending").length,
    0,
  );

  // The dock draws nothing until it has a conversation. When it cannot be read there is nothing to
  // offer, so no second message is drawn.
  if (state === null || loadError !== null) return null;

  // A line the backend does not list as one a request can be about is not sent as the scope.
  const scopedId = scopeId !== null && state.scope_ids.includes(scopeId) ? scopeId : null;
  const ids: string[] | "all" = scopedId === null ? "all" : [scopedId];

  const send = async (text: string, scopeIds: string[] | "all" = ids, fromBox = true) => {
    if (acting.current) return;
    acting.current = true;
    setSendError(null);
    lastSent.current = { text, ids: scopeIds };
    try {
      await askDesignRefine(initiativeId, { message: text, ids: scopeIds });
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
    const last = [...state.messages].reverse().find((message) => message.role === "user");
    if (last === undefined) return;
    // The scope as it was sent: from this session, or else as the backend stored it.
    const sent = lastSent.current;
    void send(last.text, sent !== null ? sent.ids : (last.scope?.ids ?? ids), false);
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
      await settleDesignRefine(initiativeId, proposalId, action);
      toast.show({ message: done });
    } catch (failure: unknown) {
      onProblem({ title: "That did not work", text: reasonOf(failure, "Nothing was changed.") });
    }
    try {
      // Held until the screen shows the new state: until then Apply is still on it.
      await refresh();
      if (changes) await onChanged();
    } finally {
      acting.current = false;
    }
  };

  return (
    <RefineDock
      scopeLabel={scopedId ?? ALL_LABEL}
      canClearScope={scopedId !== null}
      clearScopeLabel={CLEAR_LABEL}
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
      onApply={(id) => void settle("apply", id, APPLIED, true)}
      onDiscard={(id) => void settle("discard", id, "Discarded. Nothing was changed.", false)}
      onUndo={(id) => void settle("undo", id, "Undone. It is as it was before.", true)}
      pendingCount={pendingCount}
      blockedReason={state.can_apply ? null : state.cannot_apply_reason}
    />
  );
}

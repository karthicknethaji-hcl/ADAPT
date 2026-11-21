import { useEffect, useId, useRef } from "react";
import { Button } from "../Button/Button";
import { Chip } from "../Chip/Chip";
import { Icon } from "../Icon/Icon";
import { CollapsedBar } from "./CollapsedBar";
import { Composer } from "./Composer";
import { LinkButton } from "./LinkButton";
import { MessageLog } from "./MessageLog";
import { ResizeHandle } from "./ResizeHandle";
import { useChatHeight } from "./useChatHeight";
import type { ChatMessage, ProposalBlock, RefineFailure, RefinePending } from "./types";
import styles from "./RefineDock.module.css";

export type { ChatMessage, Proposal, ProposalStatus, RefineFailure, RefinePending } from "./types";

interface RefineDockProps {
  /** What the AI may change: "Whole map", or the number and name of the chosen node. */
  scopeLabel: string;
  /** Whether the scope is narrower than the whole map, so "Use the Whole Map" is offered. */
  canClearScope: boolean;
  onClearScope: () => void;
  open: boolean;
  onOpen: () => void;
  onMinimize: () => void;
  /** The line on the closed bar, for example "Ask for changes to the map in plain words." */
  hint: string;
  messages: readonly ChatMessage[];
  /** Ready-made requests, shown while the conversation is empty. One fills the box. */
  suggestions: readonly string[];
  draft: string;
  onDraft: (text: string) => void;
  onSend: () => void;
  /** A request is running: "Thinking…", the stage and Cancel are shown and Send is off. */
  pending: RefinePending | null;
  onCancel: () => void;
  /** An answer could not be given: what failed, what was kept, and Retry. */
  failed: RefineFailure | null;
  onRetry: () => void;
  /** A send that was refused, said in a line under the box. */
  error: string | null;
  onApply: (proposalId: string) => void;
  onDiscard: (proposalId: string) => void;
  onUndo: (proposalId: string) => void;
  /** Proposals that wait for Apply or Discard; the closed bar says "<n> to review". */
  pendingCount: number;
  /** The words of the link that widens the scope. The map's screen says "Use the Whole Map". */
  clearScopeLabel?: string;
  /** Why Apply and Undo are off for now, for example a frozen baseline. They are disabled and the
   * reason is said once in the panel; Discard stays on. Absent: nothing is blocked. */
  blockedReason?: string | null;
}

/**
 * Refine with AI, the chat in the dock (spec 02 AIS-18, AIS-19; spec 04 FRM-16): a closed bar and
 * an open panel, drawn as the prototype draws them. The AI proposes, the person applies: a
 * proposal changes nothing until Apply, and Undo takes an applied one back. It fills the chat slot
 * of Dock.
 *
 * It is controlled and fetches nothing: the screen owns the conversation, the draft, whether the
 * panel is open and every request. Added to what the prototype draws, with the rule that forces
 * each: the scope chip shows the scope in words (FND-17), the failed answer and the refused send
 * (AIS-13), the stage name beside "Thinking…" (AIS-11), and the note "Nothing changes until you
 * apply a proposal." without the prototype's "recorded examples" (it is not a prototype here).
 */
export function RefineDock({
  scopeLabel,
  canClearScope,
  onClearScope,
  open,
  onOpen,
  onMinimize,
  hint,
  messages,
  suggestions,
  draft,
  onDraft,
  onSend,
  pending,
  onCancel,
  failed,
  onRetry,
  error,
  onApply,
  onDiscard,
  onUndo,
  pendingCount,
  clearScopeLabel = "Use the Whole Map",
  blockedReason = null,
}: RefineDockProps) {
  const noteId = useId();
  const blockedId = useId();
  const errorId = useId();
  const bar = useRef<HTMLButtonElement>(null);
  const [chatHeight, setChatHeight] = useChatHeight();
  const log = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);

  // Opening puts the cursor in the box; minimising puts focus back on the bar. Neither happens on
  // the first render, so a panel that starts open does not take focus from the screen.
  const wasOpen = useRef(open);
  useEffect(() => {
    if (wasOpen.current === open) return;
    wasOpen.current = open;
    if (open) input.current?.focus();
    else bar.current?.focus();
  }, [open]);

  if (!open) {
    return (
      <CollapsedBar
        ref={bar}
        scopeLabel={scopeLabel}
        hint={hint}
        pendingCount={pendingCount}
        onOpen={onOpen}
      />
    );
  }

  const canSend = draft.trim() !== "" && pending === null;
  // The reason is said only while a card has something it would stop (Apply or Undo).
  const blocked: ProposalBlock | undefined =
    blockedReason !== null &&
    messages.some((message) =>
      message.proposals.some((item) => item.status === "pending" || item.status === "applied"),
    )
      ? { reason: blockedReason, noteId: blockedId }
      : undefined;
  // The error line comes first, as it does on the page, so it is the first thing read.
  const describedBy = error ? `${errorId} ${noteId}` : noteId;
  return (
    <section className={styles.panel} aria-label="Refine with AI">
      <ResizeHandle height={chatHeight} onHeight={setChatHeight} target={log} />
      <div className={styles.header}>
        <span className={styles.sparkle}>
          <Icon name="refine" />
        </span>
        <strong className={styles.title}>Refine with AI</strong>
        <Chip variant="purple">{`Scope: ${scopeLabel}`}</Chip>
        {canClearScope ? <LinkButton onClick={onClearScope}>{clearScopeLabel}</LinkButton> : null}
        <span className={styles.tools}>
          <Button
            variant="secondary"
            icon="chevron-down"
            iconOnly
            aria-expanded
            onClick={onMinimize}
          >
            Minimize chat
          </Button>
        </span>
      </div>
      <MessageLog
        listRef={log}
        maxHeight={chatHeight ?? undefined}
        messages={messages}
        pending={pending}
        failed={failed}
        onCancel={onCancel}
        onRetry={onRetry}
        onApply={onApply}
        onDiscard={onDiscard}
        onUndo={onUndo}
        blocked={blocked}
      />
      {blocked ? (
        <p id={blockedId} className={styles.blocked}>
          {blocked.reason}
        </p>
      ) : null}
      {messages.length === 0 ? (
        <div className={styles.suggestions} role="group" aria-label="Suggested requests">
          {suggestions.map((text) => (
            <Button
              key={text}
              variant="pill"
              onClick={() => {
                onDraft(text);
                input.current?.focus();
              }}
            >
              {text}
            </Button>
          ))}
        </div>
      ) : null}
      <Composer
        inputRef={input}
        draft={draft}
        onDraft={onDraft}
        onSend={onSend}
        canSend={canSend}
        invalid={error !== null}
        describedBy={describedBy}
      />
      {error ? (
        <div id={errorId} className={styles.error} role="alert">
          <Icon name="error" size="sm" />
          <span>{error}</span>
        </div>
      ) : null}
      <p id={noteId} className={styles.note}>
        Nothing changes until you apply a proposal.
      </p>
    </section>
  );
}

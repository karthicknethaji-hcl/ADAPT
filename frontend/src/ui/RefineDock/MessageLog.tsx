import { useEffect, useRef, type RefObject } from "react";
import { ScrollBox } from "../layout/ScrollBox";
import { FailedBubble } from "./FailedBubble";
import { MessageBubble } from "./MessageBubble";
import { ThinkingBubble } from "./ThinkingBubble";
import type { ChatMessage, ProposalBlock, RefineFailure, RefinePending } from "./types";
import styles from "./MessageLog.module.css";

interface MessageLogProps {
  messages: readonly ChatMessage[];
  pending: RefinePending | null;
  failed: RefineFailure | null;
  onCancel: () => void;
  onRetry: () => void;
  onApply: (proposalId: string) => void;
  onDiscard: (proposalId: string) => void;
  onUndo: (proposalId: string) => void;
  blocked?: ProposalBlock;
  /** How tall the log may grow before it scrolls, as the person dragged it; the usual if absent. */
  maxHeight?: number;
  /** The scrolling element, for the handle that sizes it. */
  listRef?: RefObject<HTMLDivElement | null>;
}

/**
 * The conversation: a log that is a polite live region, so a new message, a new stage name and a
 * failure are announced as they arrive. It is in the page before anything is in it, because a live
 * region announces only what is added to a region that already exists. It scrolls past 210 px,
 * newest at the bottom and scrolled to when something arrives. Once it has something to scroll it
 * can take focus, so a keyboard user can read back along it.
 */
export function MessageLog({
  messages,
  pending,
  failed,
  onCancel,
  onRetry,
  onApply,
  onDiscard,
  onUndo,
  blocked,
  maxHeight,
  listRef,
}: MessageLogProps) {
  const log = useRef<HTMLDivElement>(null);
  const stage = pending?.stage ?? null;
  const running = pending !== null;
  const hasFailed = failed !== null;
  const lastId = messages.at(-1)?.id ?? null;

  // Keep the newest line in view: when the panel opens, a message is added, a request starts or
  // moves to a new stage, or an answer fails.
  useEffect(() => {
    const element = log.current;
    if (element) element.scrollTop = element.scrollHeight;
  }, [messages.length, lastId, running, stage, hasFailed]);

  const hasContent = messages.length > 0 || running || hasFailed;
  return (
    <ScrollBox
      ref={(element) => {
        log.current = element;
        if (listRef) listRef.current = element;
      }}
      className={styles.log}
      maxHeight={maxHeight}
      role="log"
      aria-live="polite"
      aria-label="Conversation with the AI"
      tabIndex={hasContent ? 0 : undefined}
    >
      {messages.map((message) => (
        <MessageBubble
          key={message.id}
          message={message}
          onApply={onApply}
          onDiscard={onDiscard}
          onUndo={onUndo}
          blocked={blocked}
        />
      ))}
      {running ? <ThinkingBubble stage={stage} onCancel={onCancel} /> : null}
      {failed ? <FailedBubble failure={failed} onRetry={onRetry} /> : null}
    </ScrollBox>
  );
}

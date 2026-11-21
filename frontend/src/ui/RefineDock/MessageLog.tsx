import { useEffect, useRef } from "react";
import { FailedBubble } from "./FailedBubble";
import { MessageBubble } from "./MessageBubble";
import { ThinkingBubble } from "./ThinkingBubble";
import type { ChatMessage, RefineFailure, RefinePending } from "./types";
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
  /** How tall the log may grow before it scrolls: a step from useChatSize (the usual is 1). */
  size?: number;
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
  size = 1,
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
    <div
      ref={log}
      className={styles.log}
      data-size={size}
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
        />
      ))}
      {running ? <ThinkingBubble stage={stage} onCancel={onCancel} /> : null}
      {failed ? <FailedBubble failure={failed} onRetry={onRetry} /> : null}
    </div>
  );
}

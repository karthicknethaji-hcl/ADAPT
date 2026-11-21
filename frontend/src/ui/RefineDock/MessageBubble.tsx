import { Bubble } from "./Bubble";
import { ProposalCard } from "./ProposalCard";
import type { ChatMessage, ProposalBlock } from "./types";
import styles from "./MessageBubble.module.css";

interface MessageBubbleProps {
  message: ChatMessage;
  onApply: (proposalId: string) => void;
  onDiscard: (proposalId: string) => void;
  onUndo: (proposalId: string) => void;
  blocked?: ProposalBlock;
}

/** One message of the conversation, with the proposals the assistant offered in it. */
export function MessageBubble({
  message,
  onApply,
  onDiscard,
  onUndo,
  blocked,
}: MessageBubbleProps) {
  return (
    <Bubble from={message.role}>
      {/* Plain text: a line break the person typed is kept, nothing is read as HTML. */}
      <p className={styles.text}>{message.text}</p>
      {message.proposals.map((proposal) => (
        <ProposalCard
          key={proposal.id}
          proposal={proposal}
          onApply={onApply}
          onDiscard={onDiscard}
          onUndo={onUndo}
          blocked={blocked}
        />
      ))}
    </Bubble>
  );
}

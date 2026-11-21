import { Bubble } from "./Bubble";
import { ProposalCard } from "./ProposalCard";
import type { ChatMessage } from "./types";
import styles from "./MessageBubble.module.css";

interface MessageBubbleProps {
  message: ChatMessage;
  onApply: (proposalId: string) => void;
  onDiscard: (proposalId: string) => void;
  onUndo: (proposalId: string) => void;
}

/** One message of the conversation, with the proposals the assistant offered in it. */
export function MessageBubble({ message, onApply, onDiscard, onUndo }: MessageBubbleProps) {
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
        />
      ))}
    </Bubble>
  );
}

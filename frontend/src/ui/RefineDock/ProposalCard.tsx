import { useEffect, useId, useRef } from "react";
import { Button } from "../Button/Button";
import { Chip } from "../Chip/Chip";
import { LinkButton } from "./LinkButton";
import type { Proposal, ProposalBlock } from "./types";
import styles from "./ProposalCard.module.css";

interface ProposalCardProps {
  proposal: Proposal;
  onApply: (proposalId: string) => void;
  onDiscard: (proposalId: string) => void;
  onUndo: (proposalId: string) => void;
  /** Apply and Undo are off, and this is why (Discard is still allowed). */
  blocked?: ProposalBlock;
}

/**
 * A change the AI offers, inside its bubble (AIS-18): what would change, and the one thing to do
 * next. Pending offers Apply and Discard; once decided, a word says how it ended. The title names
 * the card for a screen reader and describes each button, so several cards in one conversation
 * can be told apart while every button keeps its plain name.
 */
export function ProposalCard({ proposal, onApply, onDiscard, onUndo, blocked }: ProposalCardProps) {
  const titleId = useId();
  const { id, status } = proposal;
  const card = useRef<HTMLDivElement>(null);
  const shownStatus = useRef(status);

  // Apply and Discard disappear when pressed. Focus goes to what is left to do (Undo), or to the
  // card itself, so it is never left on a control that is gone (FND-17).
  useEffect(() => {
    if (shownStatus.current === status) return;
    shownStatus.current = status;
    // Only when focus was on the card (the button just pressed is gone, so it fell to the page):
    // a person who moved on while the request ran is not pulled back.
    const active = document.activeElement;
    if (active !== document.body && !card.current?.contains(active)) return;
    const next = card.current?.querySelector<HTMLElement>("button") ?? card.current;
    next?.focus({ preventScroll: true });
  }, [status]);

  return (
    <div ref={card} tabIndex={-1} className={styles.card} role="group" aria-labelledby={titleId}>
      <strong id={titleId} className={styles.title}>
        {proposal.title}
      </strong>
      <p className={styles.detail}>{proposal.detail}</p>
      {status === "pending" ? (
        <div className={styles.actions}>
          <Button
            aria-describedby={blocked ? `${titleId} ${blocked.noteId}` : titleId}
            disabled={blocked !== undefined}
            onClick={() => onApply(id)}
          >
            Apply
          </Button>
          <Button variant="secondary" aria-describedby={titleId} onClick={() => onDiscard(id)}>
            Discard
          </Button>
        </div>
      ) : null}
      {status === "applied" ? (
        <div className={styles.actions}>
          <Chip variant="green">Applied</Chip>
          {proposal.canUndo || blocked ? (
            <LinkButton
              aria-describedby={blocked ? `${titleId} ${blocked.noteId}` : titleId}
              disabled={blocked !== undefined}
              onClick={() => onUndo(id)}
            >
              Undo
            </LinkButton>
          ) : null}
        </div>
      ) : null}
      {status === "discarded" ? <Chip variant="neutral">Discarded</Chip> : null}
      {status === "undone" ? <Chip variant="neutral">Undone</Chip> : null}
    </div>
  );
}

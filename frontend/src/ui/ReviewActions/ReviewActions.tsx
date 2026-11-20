// The review buttons for one unit (spec 01 FND-11): Accept, Edit, Reject, Reset Review and Comment.
// DISPLAY ONLY in M1: the callbacks are optional and nothing here changes a unit. The rules it
// shows are the ones in app/services/review.py: no Accept or Edit on a unit a verifier rejected,
// no Accept twice, no Reject twice, and Reset only once there is something to reset.
import { Button } from "../Button/Button";
import { Chip, type ChipVariant } from "../Chip/Chip";
import { Text } from "../Text/Text";
import styles from "./ReviewActions.module.css";

export type ReviewState = "not_reviewed" | "accepted" | "edited" | "rejected";

const STATE: Record<ReviewState, { variant: ChipVariant; label: string }> = {
  not_reviewed: { variant: "neutral", label: "Not reviewed" },
  accepted: { variant: "green", label: "Accepted" },
  edited: { variant: "blue", label: "Edited" },
  rejected: { variant: "red", label: "Rejected" },
};

interface ReviewActionsProps {
  review: ReviewState;
  /** A verifier rejected the unit. It can be neither accepted nor edited. */
  failedVerifier?: boolean;
  onAccept?: () => void;
  onEdit?: () => void;
  onReject?: () => void;
  onReset?: () => void;
  onComment?: () => void;
}

export function ReviewActions({
  review,
  failedVerifier = false,
  onAccept,
  onEdit,
  onReject,
  onReset,
  onComment,
}: ReviewActionsProps) {
  const state = STATE[review];
  return (
    <div role="group" aria-label="Review actions" className={styles.group}>
      <div className={styles.status}>
        <Text small tone="muted" as="span">
          Review:
        </Text>
        <Chip variant={state.variant}>{state.label}</Chip>
      </div>
      <div className={styles.buttons}>
        <Button
          variant="primary"
          icon="check"
          disabled={failedVerifier || review === "accepted"}
          onClick={onAccept}
        >
          Accept
        </Button>
        <Button variant="secondary" icon="edit" disabled={failedVerifier} onClick={onEdit}>
          Edit
        </Button>
        <Button variant="danger" icon="close" disabled={review === "rejected"} onClick={onReject}>
          Reject
        </Button>
        {review !== "not_reviewed" ? (
          <Button variant="tertiary" icon="reset" onClick={onReset}>
            Reset Review
          </Button>
        ) : null}
        <Button variant="tertiary" icon="comment" onClick={onComment}>
          Comment
        </Button>
      </div>
      {failedVerifier ? (
        <Text small tone="muted">
          A verifier rejected this unit, so it cannot be accepted or edited. A failed unit is
          rejected, not repaired.
        </Text>
      ) : null}
    </div>
  );
}

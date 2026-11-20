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
  /** The unit's label. With hundreds of units on a page, "Accept" alone does not say which one, so
   * the group and each button name it for a screen reader. */
  unitLabel?: string;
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
  unitLabel,
  failedVerifier = false,
  onAccept,
  onEdit,
  onReject,
  onReset,
  onComment,
}: ReviewActionsProps) {
  const state = STATE[review];
  const named = (action: string) => (unitLabel ? `${action} ${unitLabel}` : undefined);
  return (
    <div
      role="group"
      aria-label={unitLabel ? `Review actions for ${unitLabel}` : "Review actions"}
      className={styles.group}
    >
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
          aria-label={named("Accept")}
          disabled={failedVerifier || review === "accepted"}
          onClick={onAccept}
        >
          Accept
        </Button>
        <Button
          variant="secondary"
          icon="edit"
          aria-label={named("Edit")}
          disabled={failedVerifier}
          onClick={onEdit}
        >
          Edit
        </Button>
        <Button
          variant="danger"
          icon="close"
          aria-label={named("Reject")}
          disabled={review === "rejected"}
          onClick={onReject}
        >
          Reject
        </Button>
        {review !== "not_reviewed" ? (
          <Button
            variant="tertiary"
            icon="reset"
            aria-label={named("Reset Review of")}
            onClick={onReset}
          >
            Reset Review
          </Button>
        ) : null}
        <Button
          variant="tertiary"
          icon="comment"
          aria-label={named("Comment on")}
          onClick={onComment}
        >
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

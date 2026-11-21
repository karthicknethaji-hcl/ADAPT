// The review buttons for one unit (spec 01 FND-11): Accept, Edit, Reject, Restore, Reset Review and
// Comment. The callbacks are optional and nothing here changes a unit: the screen that uses it does.
// The rules it shows are the ones in app/services/review.py: no Accept or Edit on a unit a verifier
// rejected, no Accept twice, no Reject twice, and Reset only once there is something to reset. A
// screen whose rejected units can be brought back (the Process Map's steps) passes `canRestore`:
// Restore then takes the place of Reject, as the prototype draws it. A screen that has its own
// comment box passes `showComment={false}`. `locked` switches every action off and says why (an
// approved baseline).
import type { ReactNode } from "react";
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
  /** The screen's own answer to "may this be accepted / edited now": false switches the button off.
   * They add to the rules above and never lift them. */
  canAccept?: boolean;
  canEdit?: boolean;
  /** A rejected unit can be restored: Restore is offered in place of Reject. */
  canRestore?: boolean;
  /** Whether the Comment button is drawn. A screen with a comment box of its own turns it off. */
  showComment?: boolean;
  /** Every action is off, and this is why, in words. */
  locked?: string;
  /** More chips after the state chip, in the same row (the reasons a step needs review). */
  flags?: ReactNode;
  /** Whether the words "Review:" come before the state chip. A screen that already has a
   * "Review" heading above leaves them out. */
  labelled?: boolean;
  onAccept?: () => void;
  onEdit?: () => void;
  onReject?: () => void;
  onReset?: () => void;
  onRestore?: () => void;
  onComment?: () => void;
}

export function ReviewActions({
  review,
  unitLabel,
  failedVerifier = false,
  canAccept = true,
  canEdit = true,
  canRestore = false,
  showComment = true,
  locked,
  flags,
  labelled = true,
  onAccept,
  onEdit,
  onReject,
  onReset,
  onRestore,
  onComment,
}: ReviewActionsProps) {
  const state = STATE[review];
  const off = locked !== undefined;
  const named = (action: string) => (unitLabel ? `${action} ${unitLabel}` : undefined);
  return (
    <div
      role="group"
      aria-label={unitLabel ? `Review actions for ${unitLabel}` : "Review actions"}
      className={styles.group}
    >
      <div className={styles.status}>
        {labelled ? (
          <Text small tone="muted" as="span">
            Review:
          </Text>
        ) : null}
        <Chip variant={state.variant}>{state.label}</Chip>
        {flags}
      </div>
      <div className={styles.buttons}>
        <Button
          variant="primary"
          icon="check"
          aria-label={named("Accept")}
          disabled={off || !canAccept || failedVerifier || review === "accepted"}
          onClick={onAccept}
        >
          Accept
        </Button>
        <Button
          variant="secondary"
          icon="edit"
          aria-label={named("Edit")}
          disabled={off || !canEdit || failedVerifier}
          onClick={onEdit}
        >
          Edit
        </Button>
        {canRestore && review === "rejected" ? (
          <Button
            variant="secondary"
            icon="reset"
            aria-label={named("Restore")}
            disabled={off}
            onClick={onRestore}
          >
            Restore
          </Button>
        ) : (
          <Button
            variant="danger"
            icon="close"
            aria-label={named("Reject")}
            disabled={off || review === "rejected"}
            onClick={onReject}
          >
            Reject
          </Button>
        )}
        {review !== "not_reviewed" ? (
          <Button
            variant="tertiary"
            icon="reset"
            aria-label={named("Reset Review of")}
            disabled={off}
            onClick={onReset}
          >
            Reset Review
          </Button>
        ) : null}
        {showComment ? (
          <Button
            variant="tertiary"
            icon="comment"
            aria-label={named("Comment on")}
            onClick={onComment}
          >
            Comment
          </Button>
        ) : null}
      </div>
      {off ? (
        <Text small tone="muted">
          {locked}
        </Text>
      ) : null}
      {failedVerifier ? (
        <Text small tone="muted">
          A verifier rejected this unit, so it cannot be accepted or edited. A failed unit is
          rejected, not repaired.
        </Text>
      ) : null}
    </div>
  );
}

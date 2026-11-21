import { cx } from "../cx";
import styles from "./StepBadge.module.css";

/**
 * A small badge on a step card or in a list of steps (the prototype's pmb badges). The meaning is
 * always words, never colour alone (R14):
 *   open-item  an open item is attached to the step; shows its id, for example U-05
 *   handover   the step hands over to another role; shows H1, H2 and so on
 *   review     the step needs a person's attention
 *   edited     a person changed the step
 *   rejected   a verifier or a person rejected the step
 *   to-check   an image-read step whose page has not been checked by a person
 */
export type StepBadgeSpec =
  | { kind: "open-item"; id: string }
  | { kind: "handover"; label: string }
  | { kind: "review" }
  | { kind: "edited" }
  | { kind: "rejected" }
  | { kind: "to-check" };

/** The badge in plain words, for a screen reader and for a card's accessible name. */
export function badgeWords(badge: StepBadgeSpec): string {
  switch (badge.kind) {
    case "open-item":
      return `Open item ${badge.id}`;
    case "handover":
      return `Handover ${badge.label}`;
    case "review":
      return "Review";
    case "edited":
      return "Edited";
    case "rejected":
      return "Rejected";
    case "to-check":
      return "To check";
  }
}

interface StepBadgeProps {
  badge: StepBadgeSpec;
  /** On a dimmed card: muted text, neutral border, surface fill. */
  dimmed?: boolean;
}

export function StepBadge({ badge, dimmed = false }: StepBadgeProps) {
  // The visible text is short (U-05, H1); the words before it are for a screen reader.
  const [prefix, shown] =
    badge.kind === "open-item"
      ? ["Open item ", badge.id]
      : badge.kind === "handover"
        ? ["Handover ", badge.label]
        : ["", badgeWords(badge)];
  return (
    <span className={cx(styles.badge, dimmed ? styles.dimmed : styles[badge.kind])}>
      {prefix ? <span className="visually-hidden">{prefix}</span> : null}
      {shown}
    </span>
  );
}

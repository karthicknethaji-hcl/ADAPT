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
 *   no-a       a RACI row with no Accountable role (M6; the prototype's "No A")
 *   joint-a    a RACI row with two Accountable roles ("Joint A")
 *   no-role    a RACI row that names no role ("No Role")
 */
export type StepBadgeSpec =
  | { kind: "open-item"; id: string }
  | { kind: "handover"; label: string }
  | { kind: "review" }
  | { kind: "edited" }
  | { kind: "rejected" }
  | { kind: "to-check" }
  | { kind: "no-a" }
  | { kind: "joint-a" }
  | { kind: "no-role" };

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
    case "no-a":
      return "No A";
    case "joint-a":
      return "Joint A";
    case "no-role":
      return "No Role";
  }
}

/** What a RACI flag means, shown as a tooltip on hover (UIR-14). The same words as the Key. */
const FLAG_MEANING: Partial<Record<StepBadgeSpec["kind"], string>> = {
  "no-a": "No Accountable role is stated for this step.",
  "joint-a": "Two roles are Accountable.",
  "no-role": "No role is stated for this step.",
};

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
    <span
      className={cx(styles.badge, dimmed ? styles.dimmed : styles[badge.kind])}
      title={FLAG_MEANING[badge.kind]}
    >
      {prefix ? <span className="visually-hidden">{prefix}</span> : null}
      {shown}
    </span>
  );
}

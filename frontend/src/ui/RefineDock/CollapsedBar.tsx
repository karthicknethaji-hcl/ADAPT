import type { Ref } from "react";
import { Chip } from "../Chip/Chip";
import { Icon } from "../Icon/Icon";
import styles from "./CollapsedBar.module.css";

interface CollapsedBarProps {
  scopeLabel: string;
  hint: string;
  /** Proposals that wait for Apply or Discard. */
  pendingCount: number;
  onOpen: () => void;
  /** Lets the panel return focus here when it is minimised. */
  ref?: Ref<HTMLButtonElement>;
}

/**
 * The Refine with AI panel when it is closed (the prototype's bar): the whole row is one button.
 * It names the scope and says whether anything waits for review.
 */
export function CollapsedBar({ scopeLabel, hint, pendingCount, onOpen, ref }: CollapsedBarProps) {
  const review = pendingCount > 0 ? `${pendingCount} to review` : null;
  return (
    <button
      ref={ref}
      type="button"
      className={styles.bar}
      aria-expanded={false}
      // The words of the bar are repeated in the name, with the count when there is one.
      aria-label={`Refine with AI, scope ${scopeLabel}${review ? `, ${review}` : ""}`}
      onClick={onOpen}
    >
      <span className={styles.sparkle}>
        <Icon name="refine" />
      </span>
      <strong className={styles.title}>Refine with AI</strong>
      <span className={styles.hint}>{hint}</span>
      <span className={styles.chips}>
        <Chip variant="purple">{`Scope: ${scopeLabel}`}</Chip>
        <Chip variant="plain">{review ?? "Open chat"}</Chip>
      </span>
    </button>
  );
}

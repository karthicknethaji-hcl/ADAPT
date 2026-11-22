// A full-width button that holds a bold line and a small line under it: one entry in a list of
// things to open, such as an initiative in Needs Your Attention. It is the prototype's row button.
import type { ReactNode } from "react";
import { cx } from "../cx";
import styles from "./RowButton.module.css";

interface RowButtonProps {
  title: string;
  description: string;
  onClick: () => void;
  /** The accessible name, when it should say more than the title (for example the action). */
  label?: string;
  /** Chips or an id above the title (the Role Conflicts list: its id and a Conflict chip). */
  lead?: ReactNode;
  /** The row is the chosen one: it takes the tint and the purple edge. */
  selected?: boolean;
}

export function RowButton({
  title,
  description,
  onClick,
  label,
  lead,
  selected = false,
}: RowButtonProps) {
  return (
    <button
      type="button"
      className={cx(styles.row, selected && styles.selected)}
      aria-label={label}
      aria-current={selected ? "true" : undefined}
      onClick={onClick}
    >
      {lead ? <span className={styles.lead}>{lead}</span> : null}
      <span className={styles.title}>{title}</span>
      <span className={styles.description}>{description}</span>
    </button>
  );
}

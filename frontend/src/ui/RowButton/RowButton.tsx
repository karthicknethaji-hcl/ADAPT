// A full-width button that holds a bold line and a small line under it: one entry in a list of
// things to open, such as an initiative in Needs Your Attention. It is the prototype's row button.
import styles from "./RowButton.module.css";

interface RowButtonProps {
  title: string;
  description: string;
  onClick: () => void;
  /** The accessible name, when it should say more than the title (for example the action). */
  label?: string;
}

export function RowButton({ title, description, onClick, label }: RowButtonProps) {
  return (
    <button type="button" className={styles.row} aria-label={label} onClick={onClick}>
      <span className={styles.title}>{title}</span>
      <span className={styles.description}>{description}</span>
    </button>
  );
}

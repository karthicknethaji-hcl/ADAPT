import { Value } from "../Value/Value";
import styles from "./ProgressBar.module.css";

interface ProgressBarProps {
  /** What is progressing, for the screen reader. */
  label: string;
  /** null (or a value that is not a number) means progress is not recorded. There is no bar then,
   * and it says so. */
  value: number | null;
  max?: number;
}

export function ProgressBar({ label, value, max = 100 }: ProgressBarProps) {
  if (value === null || !Number.isFinite(value)) {
    return (
      <p>
        {label}: <Value value={null} />
      </p>
    );
  }
  return <progress className={styles.bar} aria-label={label} value={value} max={max} />;
}

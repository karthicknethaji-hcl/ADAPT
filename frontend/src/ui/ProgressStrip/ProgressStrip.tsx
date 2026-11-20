import { cx } from "../cx";
import styles from "./ProgressStrip.module.css";

export type StepState = "done" | "current" | "todo";

export interface Step {
  label: string;
  state: StepState;
}

const STATE_TEXT: Record<StepState, string> = {
  done: "Done",
  current: "Current",
  todo: "Not started",
};

interface ProgressStripProps {
  /** Names the strip, for example "Progress by phase". */
  label: string;
  steps: Step[];
}

/**
 * One segment per step. A done step is solid teal, the current one is solid purple and taller, and
 * a step not started is hollow with a dashed edge, so the strip does not rely on colour alone (and
 * still reads in Windows High Contrast, where colours are replaced). Each segment also carries its
 * state as text for a screen reader and as a tooltip.
 */
export function ProgressStrip({ label, steps }: ProgressStripProps) {
  return (
    <ol className={styles.strip} aria-label={label}>
      {steps.map((step) => (
        <li
          key={step.label}
          className={cx(styles.segment, styles[step.state])}
          title={`${step.label}: ${STATE_TEXT[step.state]}`}
        >
          <span className="visually-hidden">
            {step.label}: {STATE_TEXT[step.state]}
          </span>
        </li>
      ))}
    </ol>
  );
}

import { cx } from "../cx";
import styles from "./ProgressStrip.module.css";

export type StepState = "done" | "current" | "supplied" | "todo";

export interface Step {
  label: string;
  state: StepState;
}

const STATE_TEXT: Record<StepState, string> = {
  done: "Done",
  current: "Current",
  supplied: "Supplied (imported), not confirmed",
  todo: "Not started",
};

interface ProgressStripProps {
  /** Names the strip, for example "Progress by phase". */
  label: string;
  steps: Step[];
}

/**
 * One segment per step. A done step is solid teal, the current one is solid purple and taller, a
 * step whose artefact was supplied and is not confirmed is hollow with a SOLID teal edge, and a
 * step not started is hollow with a dashed grey edge, so the strip does not rely on colour alone
 * (and still reads in Windows High Contrast, where colours are replaced). Each segment also carries
 * its state as text for a screen reader and as a tooltip. The supplied look is proposed and waits
 * for the Designer (M2 change request, section 4.3).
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

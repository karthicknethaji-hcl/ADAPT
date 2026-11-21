// The steps of one phase, in a row (the prototype's phase header strip, spec 01 FND-03). A step is
// done, current or not reached yet. The state is also written as text a screen reader hears, so the
// ring and the underline are never the only carrier of it (FND-17). A done step that has somewhere
// to go is a button; every other step is plain text.
import { cx } from "../cx";
import { Icon } from "../Icon/Icon";
import styles from "./StepNav.module.css";

export type StepNavState = "done" | "current" | "upcoming";

export interface StepNavStep {
  label: string;
  state: StepNavState;
  /** Makes a done step a button that goes back to that step. Ignored for the others. */
  onSelect?: () => void;
  /** A done step that cannot be opened for now, for example while a run is in progress. */
  disabled?: boolean;
}

const STATE_TEXT: Record<StepNavState, string> = {
  done: "done",
  current: "current",
  upcoming: "not reached yet",
};

interface StepNavProps {
  /** Names the navigation for a screen reader, for example "Steps in Frame". */
  label: string;
  steps: readonly StepNavStep[];
}

export function StepNav({ label, steps }: StepNavProps) {
  return (
    <nav aria-label={label} className={styles.nav}>
      <ol className={styles.list} role="list">
        {steps.map((step) => {
          const contents = (
            <>
              <span
                aria-hidden="true"
                className={cx(
                  styles.dot,
                  step.state === "done" && styles.dotDone,
                  step.state === "current" && styles.dotCurrent,
                )}
              >
                {step.state === "done" ? <Icon name="check" size="sm" /> : null}
              </span>
              <span>{step.label}</span>
              <span className="visually-hidden">: {STATE_TEXT[step.state]}</span>
            </>
          );
          return (
            <li
              key={step.label}
              className={styles.item}
              aria-current={step.state === "current" ? "step" : undefined}
            >
              {step.state === "done" && step.onSelect ? (
                <button
                  type="button"
                  className={cx(styles.step, styles.link)}
                  disabled={step.disabled}
                  onClick={step.onSelect}
                >
                  {contents}
                </button>
              ) : (
                <span
                  className={cx(
                    styles.step,
                    step.state === "current" && styles.current,
                    step.state === "upcoming" && styles.upcoming,
                  )}
                >
                  {contents}
                </span>
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

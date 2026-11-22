import { cx } from "../cx";
import { Chip, type ChipVariant } from "../Chip/Chip";
import { Icon } from "../Icon/Icon";
import type { PipelineStepSpec } from "./Pipeline";
import styles from "./Pipeline.module.css";

/** done: the phase's gate is passed. current: the work is here. todo: waits. upcoming: a later
 * release (Decide and Deliver). */
export type PipelineStepState = "done" | "current" | "todo" | "upcoming";

const CHIPS: Record<PipelineStepState, ChipVariant> = {
  done: "green",
  current: "purple",
  todo: "neutral",
  upcoming: "neutral",
};

export function PipelineTile({ step, onOpen }: { step: PipelineStepSpec; onOpen: () => void }) {
  return (
    <button
      type="button"
      className={cx(styles.tile, step.state === "current" && styles.current)}
      onClick={onOpen}
    >
      <span
        className={cx(
          styles.marker,
          step.state === "done" && styles.markerDone,
          step.state === "current" && styles.markerCurrent,
        )}
      >
        {step.state === "done" ? <Icon name="check" size="sm" /> : step.number}
      </span>
      <span className={styles.name}>{step.name}</span>
      <span className={styles.line}>{step.line}</span>
      <Chip variant={CHIPS[step.state]}>{step.status}</Chip>
    </button>
  );
}

import { PipelineTile, type PipelineStepState } from "./PipelineTile";
import styles from "./Pipeline.module.css";

export type { PipelineStepState };

export interface PipelineStepSpec {
  /** 1 to 5: the phase's place in the pipeline. */
  number: number;
  name: string;
  /** What the phase is, for example "Capability Map Creation". */
  line: string;
  /** The phase's state in words, for example "Baseline Version 0.1". */
  status: string;
  state: PipelineStepState;
}

interface PipelineProps {
  /** Names the list for a screen reader. */
  label: string;
  steps: readonly PipelineStepSpec[];
  /** Opens the phase. */
  onOpen: (step: PipelineStepSpec) => void;
}

/**
 * The Overview's Pipeline (the prototype's `track`): the five phases as tiles that wrap onto a
 * second row, each with a numbered marker or a tick, its name, what it is and its state in words.
 * A tile opens its phase. The state is a word first; colour only adds to it (FND-17).
 */
export function Pipeline({ label, steps, onOpen }: PipelineProps) {
  return (
    <ol className={styles.track} aria-label={label}>
      {steps.map((step) => (
        <li key={step.number} className={styles.item}>
          <PipelineTile step={step} onOpen={() => onOpen(step)} />
        </li>
      ))}
    </ol>
  );
}

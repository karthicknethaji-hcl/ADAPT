// The Design and Validate phase header (FND-03; spec 06 DSV-01, DSV-05, DSV-12): "Design and Validate",
// its status chip, the Reference run badge on the reference initiative only (there is no Live chip),
// the three steps and, when what the fit-gap rests on has changed, an amber "Stale" chip. There is no
// Download here (M7 does not build one). A finished step is a button back to its screen.
import type { DesignState } from "../../api/design";
import { PhaseBar } from "../../shell";
import { Chip } from "../../ui";
import { phaseSteps, staleText, statusWords, type DesignStep } from "./designModel";

interface DesignPhaseBarProps {
  state: DesignState;
  step: DesignStep;
  onOpen: (step: DesignStep) => void;
  /** A run is going: the finished steps cannot be opened for now. */
  locked: boolean;
}

export function DesignPhaseBar({ state, step, onOpen, locked }: DesignPhaseBarProps) {
  return (
    <PhaseBar
      title="Design and Validate"
      status={statusWords(state)}
      statusVariant={state.phase.approved ? "green" : "purple"}
      stepsLabel="Steps in Design and Validate"
      badge={state.badge ?? undefined}
      actions={
        state.stale.stale ? (
          <span title={staleText(state.stale.reasons)}>
            <Chip variant="amber">Stale</Chip>
          </span>
        ) : undefined
      }
      steps={phaseSteps(state, step, onOpen, locked)}
    />
  );
}

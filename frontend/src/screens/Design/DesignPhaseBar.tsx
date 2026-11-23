// The Design and Validate phase header (FND-03; spec 06 DSV-01, DSV-05, DSV-12): "Design and Validate",
// its status chip, the Reference run badge on the reference initiative and the Live badge where model calls made content,
// the three steps and, when what the fit-gap rests on has changed, an amber "Stale" chip. There is no
// Download only on the fit-gap step: the menu of the open tab's deliverable comes in `download` (M8b).
// A finished step is a button back to its screen.
import type { DesignState } from "../../api/design";
import { PhaseBar } from "../../shell";
import type { ReactNode } from "react";
import { Chip } from "../../ui";
import { phaseSteps, staleText, statusWords, type DesignStep } from "./designModel";

interface DesignPhaseBarProps {
  state: DesignState;
  step: DesignStep;
  onOpen: (step: DesignStep) => void;
  /** A run is going: the finished steps cannot be opened for now. */
  locked: boolean;
  /** The Download menu of the open tab's deliverable, where there is one (M8b). */
  download?: ReactNode;
}

export function DesignPhaseBar({ state, step, onOpen, locked, download }: DesignPhaseBarProps) {
  return (
    <PhaseBar
      title="Design and Validate"
      status={statusWords(state)}
      statusVariant={state.phase.approved ? "green" : "purple"}
      stepsLabel="Steps in Design and Validate"
      badge={state.badge ?? undefined}
      live={state.live}
      actions={
        state.stale.stale || download ? (
          <>
            {state.stale.stale ? (
              <span title={staleText(state.stale.reasons)}>
                <Chip variant="amber">Stale</Chip>
              </span>
            ) : null}
            {download}
          </>
        ) : undefined
      }
      steps={phaseSteps(state, step, onOpen, locked)}
    />
  );
}

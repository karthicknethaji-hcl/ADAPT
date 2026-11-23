// The Discover phase header (FND-03; M5 plan section 4): "Discover", its status chip, the Reference
// run badge on the reference initiative only (there is no Live chip, M4 decision 49), the four steps
// and, when Frame has moved on since the links were made, an amber "Stale" chip with its text (R9).
// The Download menu of the open tab's deliverable is in `actions` (M8b). A finished step is a button
// back to its screen.
import type { DiscoverState } from "../../api/discover";
import { PhaseBar } from "../../shell";
import type { ReactNode } from "react";
import { Chip } from "../../ui";
import { phaseSteps, type ChosenView } from "./discoverModel";

interface DiscoverPhaseBarProps {
  state: DiscoverState;
  onOpen: (view: ChosenView) => void;
  /** The Download menu of the open tab's deliverable, where there is one (M8b). */
  download?: ReactNode;
}

export function DiscoverPhaseBar({ state, onOpen, download }: DiscoverPhaseBarProps) {
  const running = state.screen === "running";
  return (
    <PhaseBar
      title="Discover"
      status={state.phase.chip}
      statusVariant={state.phase.approved ? "green" : "purple"}
      stepsLabel="Steps in Discover"
      badge={state.badge ?? undefined}
      live={state.live}
      actions={
        state.stale.stale || download ? (
          <>
            {state.stale.stale ? <Chip variant="amber">Stale</Chip> : null}
            {download}
          </>
        ) : undefined
      }
      steps={phaseSteps(state).map((step) => {
        const { opens } = step;
        return {
          label: step.label,
          state: step.state,
          onSelect: opens === null ? undefined : () => onOpen(opens),
          disabled: running,
        };
      })}
    />
  );
}

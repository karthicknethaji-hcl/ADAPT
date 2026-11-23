// The Frame phase header (FND-03): "Frame", the three steps and, once the baseline is confirmed,
// Download. Describe goes back to the form when the screen allows it. The status chip is beside the
// Capability Map heading, not here (UIR-04).
import type { ReactNode } from "react";
import { PhaseBar } from "../../shell";
import type { PhaseHeaderModel } from "./frameModel";

interface FramePhaseBarProps {
  model: PhaseHeaderModel;
  /** reference for replayed content, live for content made now, none for a supplied model. */
  badge?: "reference" | "live" | null;
  live?: boolean;
  /** Makes the finished Describe step a button that goes back to the form. */
  onDescribe?: () => void;
  actions?: ReactNode;
  /** 2 over a form that has its own page title. */
  titleLevel?: 1 | 2;
}

export function FramePhaseBar({
  model,
  badge,
  live,
  onDescribe,
  actions,
  titleLevel,
}: FramePhaseBarProps) {
  return (
    <PhaseBar
      title="Frame"
      stepsLabel="Steps in Frame"
      badge={badge ?? undefined}
      live={live}
      actions={actions}
      titleLevel={titleLevel}
      steps={model.steps.map((step, index) => ({
        label: step.label,
        state: step.state,
        onSelect: index === 0 && step.state === "done" ? onDescribe : undefined,
      }))}
    />
  );
}

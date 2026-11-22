// The phase header of the fit-gap step with the Download menu of the open tab's deliverable (M8b):
// Fit-Gap Analysis or Requirements. A component of its own so the menu is read again when the tab
// changes.
import type { DesignState } from "../../api/design";
import { useHeaderDownload } from "../Deliverables/useDownloads";
import { DesignPhaseBar } from "./DesignPhaseBar";
import type { DesignStep } from "./designModel";

interface FitGapHeaderProps {
  state: DesignState;
  step: DesignStep;
  tab: string;
  locked: boolean;
  onOpen: (step: DesignStep) => void;
}

export function FitGapHeader({ state, step, tab, locked, onOpen }: FitGapHeaderProps) {
  const downloads = useHeaderDownload(
    state.initiative_id,
    `${tab}-${state.phase.chip}-${state.counts.requirements}-${state.generated?.at ?? ""}`,
  );
  return (
    <DesignPhaseBar
      state={state}
      step={step}
      onOpen={onOpen}
      locked={locked}
      download={downloads(tab === "requirements" ? "requirements" : "fitgap")}
    />
  );
}

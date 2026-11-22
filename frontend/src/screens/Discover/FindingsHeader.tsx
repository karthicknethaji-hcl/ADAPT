// The phase header of the findings screen with the Download menu of the open tab's deliverable (M8b).
// It is a component of its own so the menu is read again each time the tab changes: a deliverable
// made on another tab (roles extracted, questions chosen) shows its menu when its tab is opened.
import type { DiscoverState } from "../../api/discover";
import { useHeaderDownload } from "../Deliverables/useDownloads";
import { DiscoverPhaseBar } from "./DiscoverPhaseBar";
import type { ChosenView } from "./discoverModel";

/** The deliverable each findings tab downloads: the prototype's header Download. */
const FINDINGS_DOWNLOADS: Record<string, string> = {
  process: "process",
  roles: "roles",
  coverage: "coverage",
  gaps: "questions",
};

interface FindingsHeaderProps {
  state: DiscoverState;
  tab: string;
  onOpen: (view: ChosenView) => void;
}

export function FindingsHeader({ state, tab, onOpen }: FindingsHeaderProps) {
  const downloads = useHeaderDownload(
    state.initiative_id,
    `${tab}-${state.approval.version}-${state.approval.approved}`,
  );
  return (
    <DiscoverPhaseBar
      state={state}
      onOpen={onOpen}
      download={downloads(FINDINGS_DOWNLOADS[tab] ?? "")}
    />
  );
}

// The Process Map tab of the findings screen (spec 05 DIS-10 to DIS-19). Another slice of M5 builds
// it; until then the tab says so with the pending-page pattern and nothing is drawn in its place. It
// is a component of its own, so that slice replaces this file and nothing around it.
import type { DiscoverState } from "../../api/discover";
import { DISCOVER_TAB_PAGES } from "../Initiative/pages";
import { PendingNotice } from "../Initiative/PendingNotice";

interface ProcessMapTabProps {
  /** The state the Process Map is read from (its `findings`). Not used until the tab is built. */
  state: DiscoverState;
}

export function ProcessMapTab({ state }: ProcessMapTabProps) {
  void state;
  const page = DISCOVER_TAB_PAGES["process"];
  if (page === undefined) return null;
  return <PendingNotice page={page} title="Built in the next slice" />;
}

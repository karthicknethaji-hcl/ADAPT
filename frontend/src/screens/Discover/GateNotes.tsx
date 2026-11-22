// The notes above the Discover screens that say why the work may not go on, or why it may be out of
// date: no confirmed Frame baseline (R9) and a Frame version newer than the links (R9, Stale). The
// handling note of the reference data is not shown here: the map needs the room (Nethaji, 22 Nov
// 2026). It stays on Home.
import { Link } from "react-router";
import type { DiscoverState } from "../../api/discover";
import { Banner } from "../../ui";
import { NO_BASELINE_NOTE, staleText } from "./discoverModel";

export function GateNotes({ state }: { state: DiscoverState }) {
  const frame = `/initiatives/${encodeURIComponent(state.initiative_id)}/frame`;
  return (
    <>
      {!state.reference && !state.baseline.confirmed ? (
        <Banner variant="warning" lead="No baseline.">
          {NO_BASELINE_NOTE} <Link to={frame}>Go to Frame</Link>
        </Banner>
      ) : null}
      {state.stale.stale ? (
        <Banner variant="warning" lead="Stale.">
          {staleText(state.stale)} <Link to={frame}>Go to Frame</Link>
        </Banner>
      ) : null}
    </>
  );
}

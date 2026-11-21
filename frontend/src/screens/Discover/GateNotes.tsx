// The notes above the Discover screens that say why the work may not go on, or why it may be out of
// date: no confirmed Frame baseline (R9), a Frame version newer than the links (R9, Stale), and the
// handling note of the reference data (REF-10). The Live AI guard's own text is shown in the foot,
// exactly as the backend wrote it, because that is where Start says why it is disabled.
import { Link } from "react-router";
import type { DiscoverState } from "../../api/discover";
import { Banner } from "../../ui";
import { REFERENCE_HANDLING_NOTE } from "../Home/EntryNotice";
import { NO_BASELINE_NOTE, staleText } from "./discoverModel";

export function GateNotes({ state }: { state: DiscoverState }) {
  const frame = `/initiatives/${encodeURIComponent(state.initiative_id)}/frame`;
  return (
    <>
      {state.reference ? <Banner variant="info">{REFERENCE_HANDLING_NOTE}</Banner> : null}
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

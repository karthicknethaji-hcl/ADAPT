// What the Roles and RACI tab shows until roles, rules and RACI exist (spec 05 DIS-20 to DIS-30; M6b):
// the one empty state with the Extract button, the staged card while the extraction runs, and when it
// did not finish what failed and what was kept, with Retry. The backend names the stages and counts
// what the verifiers kept; this only draws them. A reason the button is off is the backend's own
// sentence, shown on the button and under it.
import { useCallback, useEffect, useState } from "react";
import { cancelRun } from "../../../api/frame";
import {
  getExtract,
  retryExtract,
  startExtract,
  type ExtractState,
} from "../../../api/discoverFindings";
import { Banner, Button, Cluster, EmptyState, RunCard, Text, useToast } from "../../../ui";
import { keptText } from "../discoverModel";
import { POLL_MS } from "../useDiscover";
import styles from "./Findings.module.css";
import { reasonOf, useLoaded } from "./useLoaded";

export const EXTRACT_TITLE = "Extracting Roles, Rules and RACI";
export const EXTRACT_DETAIL = "Each role, rule and letter is checked against its source unit.";
export const EXTRACT_BUTTON = "Extract Roles, Rules and RACI";

interface ExtractPanelProps {
  initiativeId: string;
  /** The extraction finished: the tab reads roles, rules and RACI again. */
  onExtracted: () => void;
}

const running = (state: ExtractState): boolean =>
  state.run?.status === "running" || state.run?.status === "cancelling";

export function ExtractPanel({ initiativeId, onExtracted }: ExtractPanelProps) {
  const toast = useToast();
  const { load, reload, retry } = useLoaded(
    (signal) => getExtract(initiativeId, signal),
    initiativeId,
    "The extraction state could not be loaded.",
  );
  const [busy, setBusy] = useState(false);
  const [refusal, setRefusal] = useState<string | null>(null);
  const state = load.status === "ready" ? load.value : null;
  const going = state !== null && running(state);
  const extracted = state?.extracted === true;

  // The state is asked for again once a second while the run goes on, as the analysis is.
  useEffect(() => {
    if (!going) return;
    const timer = setTimeout(() => void reload(), POLL_MS);
    return () => clearTimeout(timer);
  }, [going, load, reload]);
  useEffect(() => {
    if (extracted) onExtracted();
  }, [extracted, onExtracted]);

  const act = useCallback(
    async (call: () => Promise<void>) => {
      setBusy(true);
      setRefusal(null);
      try {
        await call();
        await reload();
      } catch (error: unknown) {
        setRefusal(reasonOf(error, "The extraction could not be started."));
        toast.show({ message: "The extraction was not started.", kind: "error" });
      } finally {
        setBusy(false);
      }
    },
    [reload, toast],
  );

  if (load.status === "loading") return <Text>Loading the extraction state.</Text>;
  if (load.status === "error") {
    return (
      <Banner
        variant="error"
        title="The extraction state could not be loaded"
        action={<Button onClick={retry}>Retry</Button>}
      >
        {load.message}
      </Banner>
    );
  }
  const value = load.value;
  const run = value.run;
  if (run !== null && (running(value) || run.status !== "completed")) {
    const ended = !running(value);
    return (
      <div className={styles.extractRun}>
        {refusal !== null ? (
          <Banner variant="error" title="The extraction was not started">
            {refusal}
          </Banner>
        ) : null}
        <RunCard
          title={EXTRACT_TITLE}
          detail={EXTRACT_DETAIL}
          mode={run.mode}
          status={run.status}
          stages={run.stages}
          counts={run.counts}
          error={run.error}
          keptText={keptText(run.kept)}
          onCancel={() => void act(async () => void (await cancelRun(initiativeId, run.run_id)))}
          onRetry={value.can_retry ? () => void act(() => retryExtract(initiativeId)) : undefined}
        />
        {ended && value.can_retry && run.status !== "failed" ? (
          <Cluster gap="3">
            <Button
              icon="reset"
              disabled={busy}
              onClick={() => void act(() => retryExtract(initiativeId))}
            >
              Retry
            </Button>
          </Cluster>
        ) : null}
      </div>
    );
  }
  return (
    <>
      {refusal !== null ? (
        <Banner variant="error" title="The extraction was not started">
          {refusal}
        </Banner>
      ) : null}
      <EmptyState
        icon="discover"
        title="Roles, rules and RACI have not been extracted"
        description={
          value.cannot_extract_reason ??
          "The roles, rules and RACI letters are read from the same documents as the process map, and each one is checked against its source unit."
        }
        action={
          <Button
            disabled={!value.can_extract || busy}
            title={value.cannot_extract_reason ?? undefined}
            onClick={() => void act(() => startExtract(initiativeId))}
          >
            {EXTRACT_BUTTON}
          </Button>
        }
      />
    </>
  );
}

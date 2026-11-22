// The analysis running (spec 05 DIS-08; spec 02 AIS-11 to AIS-13; the prototype's staged card): the
// card in the middle of the area, five stages named by the backend, the counts the verifiers made,
// Cancel while it runs, and when it did not finish what failed and what was kept, with Retry. A run
// that ended without a result also offers a way back to the sources.
import { useEffect, useRef, type ReactNode } from "react";
import type { RunView } from "../../api/frame";
import { Button, Cluster, RunCard, useToast, type RunCardStatus } from "../../ui";
import styles from "./Discover.module.css";
import { keptText, RUN_DETAIL, RUN_TITLE, stillRunningText } from "./discoverModel";

interface AnalysisRunningProps {
  run: RunView;
  /** A refusal of Start or Retry, drawn above the card. */
  notes?: ReactNode;
  canRetry: boolean;
  onCancel: () => void;
  onRetry: () => void;
  onBackToSources: () => void;
}

const CARD_STATUS: Record<RunView["status"], RunCardStatus> = {
  running: "running",
  cancelling: "cancelling",
  completed: "completed",
  partial: "partial",
  failed: "failed",
  cancelled: "cancelled",
};

export function AnalysisRunning({
  run,
  notes,
  canRetry,
  onCancel,
  onRetry,
  onBackToSources,
}: AnalysisRunningProps) {
  const ended = run.status === "failed" || run.status === "partial" || run.status === "cancelled";
  // A note the run raises (a reply asked about again, a page that could not be read) is never an
  // amber box in the card, where beside "Running" it reads like a failure. While the run goes on it
  // is a toast, worded to say it is still running, that has a Dismiss button and closes itself
  // after ten seconds. Notes already there when the page opens, and notes of a run that has ended,
  // are not raised: the card says how the run ended, and the notes stay on the run record.
  const toast = useToast();
  const raised = useRef({ runId: run.run_id, count: run.warnings.length });
  useEffect(() => {
    if (raised.current.runId !== run.run_id) raised.current = { runId: run.run_id, count: 0 };
    if (ended) {
      raised.current.count = run.warnings.length;
      return;
    }
    for (const note of run.warnings.slice(raised.current.count)) {
      toast.show({ message: stillRunningText(note), kind: "warning" });
    }
    raised.current.count = run.warnings.length;
  }, [run.run_id, run.warnings, ended, toast]);
  return (
    <div className={styles.run}>
      {notes}
      <RunCard
        title={RUN_TITLE}
        detail={RUN_DETAIL}
        mode={run.mode}
        status={CARD_STATUS[run.status]}
        stages={run.stages}
        counts={run.counts}
        error={run.error}
        keptText={keptText(run.kept)}
        onCancel={onCancel}
        onRetry={canRetry ? onRetry : undefined}
      />
      {ended ? (
        <Cluster gap="3">
          {canRetry && run.status !== "failed" ? (
            <Button icon="reset" onClick={onRetry}>
              Retry
            </Button>
          ) : null}
          <Button variant="secondary" onClick={onBackToSources}>
            Back to the Sources
          </Button>
        </Cluster>
      ) : null}
    </div>
  );
}

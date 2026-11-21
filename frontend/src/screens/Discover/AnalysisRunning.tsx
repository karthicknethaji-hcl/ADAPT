// The analysis running (spec 05 DIS-08; spec 02 AIS-11 to AIS-13; the prototype's staged card): the
// card in the middle of the area, five stages named by the backend, the counts the verifiers made,
// Cancel while it runs, and when it did not finish what failed and what was kept, with Retry. A run
// that ended without a result also offers a way back to the sources.
import type { ReactNode } from "react";
import type { RunView } from "../../api/frame";
import { Button, Cluster, RunCard, type RunCardStatus } from "../../ui";
import styles from "./Discover.module.css";
import { keptText, RUN_DETAIL, RUN_TITLE } from "./discoverModel";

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
        warnings={run.warnings}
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

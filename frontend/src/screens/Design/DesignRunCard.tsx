// A run of Design and validate on screen (spec 06 section 5.5: Loading, Partial, Error, Rejected; spec
// 02 AIS-11 to AIS-13): the staged card with the stages the backend names, the counts the verifiers
// made, Cancel while it goes on, and when it did not finish what failed, what was kept and Retry. For
// the fit-gap each stage also says how long it took (measured, or "Not recorded") and a failed stage
// offers Retry from this stage. What the verifiers rejected is listed with the rule and the reason;
// no document text is shown. The prototype draws one running state of its own; the rest are proposed.
import type { DesignRun, DesignRunKind, StageKey, StageTiming } from "../../api/design";
import {
  Button,
  CheckList,
  Cluster,
  DetailList,
  Heading,
  RunCard,
  Stack,
  Text,
  type RunCardStatus,
} from "../../ui";
import styles from "./Design.module.css";
import {
  FITGAP_RUN_DETAIL,
  FITGAP_RUN_TITLE,
  keptWords,
  stageKey,
  SUGGEST_RUN_DETAIL,
  SUGGEST_RUN_TITLE,
  timingWords,
} from "./designModel";

interface DesignRunCardProps {
  kind: DesignRunKind;
  run: DesignRun;
  timings: readonly StageTiming[];
  /** The backend says a repeat can be started now. */
  canRetry: boolean;
  /** A request is on its way: the buttons wait. */
  busy?: boolean;
  onCancel: () => void;
  onRetry: () => void;
  onRetryFrom?: (key: StageKey) => void;
}

const CARD_STATUS: Record<DesignRun["status"], RunCardStatus> = {
  running: "running",
  cancelling: "cancelling",
  completed: "completed",
  partial: "partial",
  failed: "failed",
  cancelled: "cancelled",
};

/** The verifiers' rejections of a run, one line each: the unit, the rule and the reason. */
export function RejectionList({ run }: { run: DesignRun }) {
  if (run.rejections.length === 0) return null;
  return (
    <Stack gap="2">
      <Heading level={3} small>
        What the checks did not keep
      </Heading>
      <CheckList
        label="Proposals the checks did not keep"
        items={run.rejections.map((rejection) => ({
          ok: false,
          text: `${rejection.unit === null ? "" : `${rejection.unit}: `}${rejection.verifier}: ${rejection.reason}`,
        }))}
      />
    </Stack>
  );
}

export function DesignRunCard({
  kind,
  run,
  timings,
  canRetry,
  busy = false,
  onCancel,
  onRetry,
  onRetryFrom,
}: DesignRunCardProps) {
  const ended = run.status === "failed" || run.status === "partial" || run.status === "cancelled";
  const failedStages = run.stages
    .map((stage, index) => ({ stage, index }))
    .filter(({ stage }) => stage.status === "failed" || stage.status === "stopped");
  return (
    <div className={styles.run}>
      <RunCard
        title={kind === "fitgap" ? FITGAP_RUN_TITLE : SUGGEST_RUN_TITLE}
        detail={kind === "fitgap" ? FITGAP_RUN_DETAIL : SUGGEST_RUN_DETAIL}
        mode={run.mode}
        status={CARD_STATUS[run.status]}
        stages={run.stages}
        counts={run.counts}
        error={run.error}
        keptText={keptWords(run.kept)}
        warnings={ended ? run.warnings : []}
        onCancel={onCancel}
        onRetry={canRetry && !busy ? onRetry : undefined}
      />
      {ended && canRetry && run.status !== "failed" ? (
        <Cluster gap="3">
          <Button icon="reset" disabled={busy} onClick={onRetry}>
            Retry
          </Button>
        </Cluster>
      ) : null}
      {ended && kind === "fitgap" && onRetryFrom !== undefined && failedStages.length > 0 ? (
        <Stack gap="2">
          {failedStages.map(({ stage, index }) => {
            const key = stageKey(run, index);
            if (key === null) return null;
            return (
              <Cluster key={stage.name} gap="3" role="group" aria-label={stage.name}>
                <Text as="span">{stage.name}</Text>
                <Button variant="secondary" disabled={busy} onClick={() => onRetryFrom(key)}>
                  Retry from this stage
                </Button>
              </Cluster>
            );
          })}
        </Stack>
      ) : null}
      {kind === "fitgap" ? (
        <Stack gap="2">
          <Heading level={3} small>
            Time taken by each stage
          </Heading>
          <DetailList
            items={run.stages.map((stage, index) => ({
              label: stage.name,
              value: timingWords(run, index, timings),
            }))}
            wide
          />
        </Stack>
      ) : null}
      {ended ? <RejectionList run={run} /> : null}
    </div>
  );
}

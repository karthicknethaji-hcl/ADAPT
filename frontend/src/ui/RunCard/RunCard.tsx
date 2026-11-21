import { Badge } from "../Badge/Badge";
import { Banner } from "../Banner/Banner";
import { Button } from "../Button/Button";
import { Cluster } from "../layout/Cluster";
import { Panel } from "../Panel/Panel";
import { StageList, type StageItem } from "../StageList/StageList";
import { Text } from "../Text/Text";
import { Value } from "../Value/Value";
import styles from "./RunCard.module.css";

/**
 * Where a run stands. The prototype draws one state: running. The others are proposed, not
 * approved: cancelling (a Cancel that has been asked for and not yet heard), failed, partial (the
 * user stopped it after some units were kept), cancelled (stopped, nothing kept) and completed.
 */
export type RunCardStatus =
  "running" | "cancelling" | "completed" | "partial" | "failed" | "cancelled";

/** Counted by the verifiers, never by the model. A count not yet known is null: "Not recorded". */
export interface RunCounts {
  proposed: number | null;
  verified: number | null;
  rejected: number | null;
}

export interface RunCardError {
  /** What failed, as the backend says it. */
  message: string;
  /** What was kept, as the backend says it, for example "No unit was kept." */
  kept: string;
  /** Whether a repeat is likely to help. Every failure still offers Retry (AIS-13); one a repeat
   * may not fix, such as a rejected key, says so beside it. */
  retryable: boolean;
}

interface RunCardProps {
  /** The prototype's title, for example "Generating Your Capability Map". */
  title: string;
  /** One sentence on what the run does, for example "The map is built in stages, then checked." */
  detail: string;
  /** live: a model is being called now. reference: recorded replies are being replayed. */
  mode: "live" | "reference";
  status: RunCardStatus;
  stages: readonly StageItem[];
  /** Shown when given (spec 02 AIS-11). Leave it off for a run that counts nothing. */
  counts?: RunCounts;
  error?: RunCardError | null;
  /** Said when a stopped run kept something, for example "12 verified units were kept." */
  keptText?: string;
  warnings?: readonly string[];
  onCancel?: () => void;
  onRetry?: () => void;
  /** Opens the loaded reference data. It is not a replay, so it is not worded "Use Reference
   * run": that wording is kept for a replay, which a person chooses (AIS-14). */
  onOpenReference?: () => void;
}

/**
 * The staged-progress card (the prototype's "Generating Your Capability Map" and "Running the
 * As-Is Assessment"): a title, one line, the named stages and Cancel, in a card at most 720 px wide.
 *
 * Added to what the prototype draws, with the rule that forces each: a Live or Reference run badge
 * (FND-07), the line for a live run saying nothing about a replay (non-negotiable 4), the counts
 * (AIS-11), and the stopped, failed and partial states (AIS-12, AIS-13).
 */
export function RunCard({
  title,
  detail,
  mode,
  status,
  stages,
  counts,
  error,
  keptText,
  warnings = [],
  onCancel,
  onRetry,
  onOpenReference,
}: RunCardProps) {
  // The prototype's line begins "Replaying a recorded run." That is true only of a replay.
  const note = mode === "reference" ? `Replaying a recorded run. ${detail}` : detail;
  return (
    <div className={styles.wrap}>
      <Panel
        title={title}
        size="roomy"
        aside={mode === "reference" ? <Badge kind="reference" /> : undefined}
      >
        <Text>{note}</Text>
        <StageList label="Progress of this run" stages={stages} />
        {counts ? <Counts counts={counts} /> : null}
        {warnings.map((warning, index) => (
          <Banner key={`${index}-${warning}`} variant="warning">
            {warning}
          </Banner>
        ))}
        <Outcome
          status={status}
          error={error ?? null}
          keptText={keptText}
          onRetry={onRetry}
          onOpenReference={onOpenReference}
        />
        {(status === "running" && onCancel) || status === "cancelling" ? (
          <div className={styles.actions}>
            {/* One button for both states, so a keyboard user who presses Cancel keeps
                their place; it is aria-disabled, not disabled, for the same reason. */}
            <Button
              variant="secondary"
              aria-disabled={status === "cancelling"}
              onClick={status === "cancelling" ? undefined : onCancel}
            >
              {status === "cancelling" ? "Cancelling…" : "Cancel"}
            </Button>
            {/* The status region stays in the page, so the words are announced when they
                appear in it. */}
            <div role="status">
              {status === "cancelling" ? (
                <Text small>
                  Stopping at the next safe point. A request that is already sent cannot be
                  recalled, so this can take a short while.
                </Text>
              ) : null}
            </div>
          </div>
        ) : null}
      </Panel>
    </div>
  );
}

function Counts({ counts }: { counts: RunCounts }) {
  return (
    <Cluster gap="5" role="group" aria-label="Units counted by the verifiers">
      <Text as="span" small>
        Proposed: <Value value={counts.proposed} />
      </Text>
      <Text as="span" small>
        Verified: <Value value={counts.verified} />
      </Text>
      <Text as="span" small>
        Rejected: <Value value={counts.rejected} />
      </Text>
    </Cluster>
  );
}

interface OutcomeProps {
  status: RunCardStatus;
  error: RunCardError | null;
  keptText: string | undefined;
  onRetry: (() => void) | undefined;
  onOpenReference: (() => void) | undefined;
}

/** What a run that has ended says: what failed, what was kept, and what to do next (AIS-13). */
function Outcome({ status, error, keptText, onRetry, onOpenReference }: OutcomeProps) {
  if (status === "failed" && !error) {
    // A failed run always has a reason. If one did not arrive, say so; never show nothing.
    return (
      <Banner variant="error" title="This run failed">
        No reason was recorded for the failure.
      </Banner>
    );
  }
  if (status === "failed" && error) {
    // Spec 02 AIS-13 and 4.6: every failure names what failed, what was kept, and offers Retry.
    const canRetry = onRetry !== undefined;
    return (
      <Banner
        variant="error"
        title="This run failed"
        action={
          canRetry || onOpenReference ? (
            <Cluster gap="3">
              {canRetry ? (
                <Button icon="reset" onClick={onRetry}>
                  Retry
                </Button>
              ) : null}
              {onOpenReference ? (
                <Button variant="secondary" onClick={onOpenReference}>
                  Open reference data
                </Button>
              ) : null}
            </Cluster>
          ) : undefined
        }
      >
        {error.message} {error.kept}
        {error.retryable ? "" : " A repeat may fail the same way until the cause is fixed."}
      </Banner>
    );
  }
  if (status === "partial") {
    return (
      <Banner variant="warning" title="Stopped by you: this result is partial">
        {keptText ?? "It stopped before it finished."}
      </Banner>
    );
  }
  if (status === "cancelled") {
    return (
      <Banner variant="info" title="Stopped by you">
        Nothing was kept.
      </Banner>
    );
  }
  return null;
}

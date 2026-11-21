// The generation screen (spec 04 FRM-09, FRM-10; spec 02 AIS-11 to AIS-14): the staged card in the
// middle of the area, with Cancel while it runs, and what failed and what was kept when it does not
// finish. The stage names are the real steps of the run (FRM-23). Retry runs it again with what was
// entered; "Open reference data" opens the loaded SWIFT PTW initiative, which is not a replay.
import { useNavigate } from "react-router";
import type { RunView } from "../../api/frame";
import { Banner, RunCard, Stack, type RunCardStatus } from "../../ui";

interface GenerateStageProps {
  run: RunView;
  /** What a refused Retry said, shown above the card. */
  retryError: string | null;
  /** The loaded reference initiative, when there is one to open. */
  referenceId: string | null;
  onCancel: () => void;
  onRetry: () => void;
}

const CARD_STATUS: Record<RunView["status"], RunCardStatus> = {
  running: "running",
  cancelling: "cancelling",
  completed: "completed",
  partial: "partial",
  failed: "failed",
  cancelled: "cancelled",
};

export function GenerateStage({
  run,
  retryError,
  referenceId,
  onCancel,
  onRetry,
}: GenerateStageProps) {
  const navigate = useNavigate();
  return (
    <Stack gap="4">
      {retryError ? (
        <Banner variant="error" title="The map was not started again">
          {retryError}
        </Banner>
      ) : null}
      <RunCard
        title="Generating Your Capability Map"
        detail="The map is built in stages, then checked."
        mode={run.mode}
        status={CARD_STATUS[run.status]}
        stages={run.stages}
        counts={run.counts}
        error={run.error}
        warnings={run.warnings}
        onCancel={onCancel}
        onRetry={onRetry}
        onOpenReference={
          referenceId === null
            ? undefined
            : () => navigate(`/initiatives/${encodeURIComponent(referenceId)}/frame`)
        }
      />
    </Stack>
  );
}

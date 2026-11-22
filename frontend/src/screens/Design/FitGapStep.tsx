// Step 3 of Design and Validate, "Fit-Gap and Requirements" (spec 06 DSV-08 to DSV-23; the prototype's
// `06-fitgap`, `06-requirements`, `06-fitgap-detail`): the phase header over a tab strip that stays put
// while the card scrolls, the amber note about what the fit-gap is, the card of the chosen tab, and the
// foot with the gate. A line opens its Details in the right-hand panel. While a run goes on the card
// of the run is shown instead; a run that ended without a result is shown above the lines it kept.
// Nothing is counted here: the counts, the gate and the Stale reasons are the backend's.
import { useCallback, useEffect, useId, useRef, useState, type ReactNode } from "react";
import { useNavigate } from "react-router";
import {
  confirmFitgap,
  openNextDesignVersion,
  runFitgap,
  type DesignState,
  type StageKey,
} from "../../api/design";
import { cancelRun } from "../../api/frame";
import { DetailsContent, useSidePanel } from "../../shell";
import {
  Banner,
  Button,
  Cluster,
  Dock,
  ScreenFrame,
  Stack,
  TabList,
  TabPanel,
  Text,
  useToast,
} from "../../ui";
import { DesignRunCard, RejectionList } from "./DesignRunCard";
import {
  confirmedToast,
  fitgapHint,
  fitgapNote,
  isRunning,
  nextVersion,
  PARTIAL_SEARCH_NOTE,
  reasonOf,
  SAMPLE_NOTE,
  sampleText,
  staleText,
} from "./designModel";
import { FitGapRefineDock } from "./FitGapRefineDock";
import { FitGapTab } from "./FitGapTab";
import { LineDetailsPanel } from "./LineDetailsPanel";
import { RequirementsTab } from "./RequirementsTab";
import styles from "./Design.module.css";

const TABS = [
  { id: "fitgap", label: "Fit-Gap" },
  { id: "requirements", label: "Requirements" },
] as const;

interface FitGapStepProps {
  state: DesignState;
  /** The phase header, which this screen fixes above its tab strip. */
  header: ReactNode;
  apply: (state: DesignState) => void;
  refresh: () => Promise<DesignState | null>;
}

interface Problem {
  title: string;
  text: string;
}

const problemOf = (title: string, error: unknown, fallback: string): Problem => ({
  title,
  text: reasonOf(error, fallback),
});

export function FitGapStep({ state, header, apply, refresh }: FitGapStepProps) {
  const base = useId();
  const toast = useToast();
  const navigate = useNavigate();
  const side = useSidePanel();
  const [tab, setTab] = useState<string>(TABS[0].id);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [problem, setProblem] = useState<Problem | null>(null);
  const [busy, setBusy] = useState(false);
  // The line the scope was widened for: choosing another line narrows the scope again.
  const [widenedFor, setWidenedFor] = useState<string | null>(null);
  // A proposal applied or undone changes lines, so the open Details are read again.
  const [changes, setChanges] = useState(0);

  const frozen = state.phase.frozen;
  const initiativeId = state.initiative_id;
  const run = state.run_kind === "fitgap" ? state.run : null;

  // --- the right-hand panel ------------------------------------------------------------------

  const selected = state.lines.find((line) => line.req_id === selectedId) ?? null;
  const openDetails = side?.openDetails;
  const closeDetails = side?.closeDetails;
  const panel = side?.panel;
  const chip = selected === null ? null : `${selected.fg_id} / ${selected.req_id}`;
  const heading = selected === null ? null : selected.description;
  useEffect(() => {
    if (chip !== null && heading !== null) openDetails?.({ chip, heading });
  }, [chip, heading, openDetails]);
  // A line that is gone (deleted) leaves nothing to show beside the table.
  useEffect(() => {
    if (selectedId !== null && selected === null) closeDetails?.();
  }, [selectedId, selected, closeDetails]);
  // Closing the panel puts the selection away, so nothing stays marked with nothing beside it.
  const wasOpen = useRef(false);
  useEffect(() => {
    if (panel === "details") wasOpen.current = true;
    else if (panel === "closed" && wasOpen.current) {
      wasOpen.current = false;
      setSelectedId(null);
    }
  }, [panel]);

  // --- actions -------------------------------------------------------------------------------

  const start = useCallback(
    async (from?: StageKey) => {
      if (busy) return;
      setBusy(true);
      setProblem(null);
      try {
        apply(await runFitgap(initiativeId, from));
      } catch (error: unknown) {
        setProblem(
          problemOf("The fit-gap was not started", error, "The fit-gap could not be started."),
        );
      } finally {
        setBusy(false);
      }
    },
    [busy, apply, initiativeId],
  );

  const cancel = async () => {
    try {
      if (state.run) await cancelRun(initiativeId, state.run.run_id);
    } catch {
      // The run may have ended in the instant before Cancel; the next read says how it ended.
    }
    await refresh();
  };

  const confirm = async () => {
    if (busy) return;
    setBusy(true);
    setProblem(null);
    try {
      const next = await confirmFitgap(initiativeId);
      apply(next);
      toast.show({ message: confirmedToast(next.phase.version) });
    } catch (error: unknown) {
      setProblem(
        problemOf("The fit-gap was not confirmed", error, "The fit-gap could not be confirmed."),
      );
    } finally {
      setBusy(false);
    }
  };

  const openNext = async () => {
    if (busy) return;
    setBusy(true);
    setProblem(null);
    try {
      const next = await openNextDesignVersion(initiativeId);
      apply(next);
      toast.show({
        message: `Version ${next.phase.version} is open. Version ${state.phase.version} stays frozen.`,
      });
    } catch (error: unknown) {
      setProblem(
        problemOf(
          "The next version was not opened",
          error,
          "The next version could not be opened.",
        ),
      );
    } finally {
      setBusy(false);
    }
  };

  // --- a run that is going on ----------------------------------------------------------------

  if (run !== null && isRunning(state)) {
    return (
      <ScreenFrame centerBody header={header}>
        <DesignRunCard
          kind="fitgap"
          run={run}
          timings={state.timings}
          canRetry={false}
          onCancel={() => void cancel()}
          onRetry={() => void start()}
        />
      </ScreenFrame>
    );
  }

  // --- the card of the chosen tab ------------------------------------------------------------

  const ended = run !== null && run.status !== "completed";
  const sample = sampleText(state);
  const hint = fitgapHint(state);
  const nextLabel = nextVersion(state.phase.version);
  const select = (reqId: string) => setSelectedId(reqId);

  return (
    <ScreenFrame
      fill
      header={
        <>
          {header}
          <TabList
            look="underline"
            label="Fit-gap and requirements"
            tabs={TABS}
            value={tab}
            onChange={setTab}
            idBase={base}
          />
        </>
      }
      dock={
        <Dock
          chat={
            state.refine_enabled ? (
              <FitGapRefineDock
                key={initiativeId}
                initiativeId={initiativeId}
                watch={`${state.phase.version}:${state.phase.frozen ? "frozen" : "open"}`}
                scopeId={
                  selected !== null && widenedFor !== selected.req_id ? selected.fg_id : null
                }
                onWiden={() => setWidenedFor(selectedId)}
                onChanged={async () => {
                  setChanges((count) => count + 1);
                  await refresh();
                }}
                onProblem={setProblem}
              />
            ) : undefined
          }
          hint={
            <div className={styles.hint}>
              <span>{hint}</span>
              {sample ? (
                <span>
                  {sample} {SAMPLE_NOTE}.
                </span>
              ) : null}
            </div>
          }
          action={
            <Cluster gap="3">
              {state.can_retry ? (
                <Button variant="secondary" disabled={busy} onClick={() => void start()}>
                  Retry
                </Button>
              ) : null}
              {state.phase.approved ? (
                <Button onClick={() => void navigate(`/initiatives/${initiativeId}/decide`)}>
                  Continue to Decide
                </Button>
              ) : (
                <Button disabled={!state.gate.can_confirm || busy} onClick={() => void confirm()}>
                  Confirm Fit-Gap
                </Button>
              )}
            </Cluster>
          }
        />
      }
    >
      <Stack gap="3">
        {state.stale.stale ? (
          <Banner variant="warning" lead="Stale.">
            {staleText(state.stale.reasons)}
          </Banner>
        ) : null}
        {frozen ? (
          <Banner
            variant="info"
            action={
              state.can_open_next_version ? (
                <Button variant="secondary" disabled={busy} onClick={() => void openNext()}>
                  Open Version {nextLabel}
                </Button>
              ) : undefined
            }
          >
            {state.phase.frozen_sentence ??
              `Version ${state.phase.version} is confirmed and frozen.`}
          </Banner>
        ) : null}
        {problem ? (
          <Banner variant="error" title={problem.title} onDismiss={() => setProblem(null)}>
            {problem.text}
          </Banner>
        ) : null}
        {ended && run !== null ? (
          <DesignRunCard
            kind="fitgap"
            run={run}
            timings={state.timings}
            canRetry={state.can_retry}
            busy={busy}
            onCancel={() => void cancel()}
            onRetry={() => void start()}
            onRetryFrom={(key) => void start(key)}
          />
        ) : run !== null && (run.warnings.length > 0 || run.rejections.length > 0) ? (
          <Banner variant="warning" title="Some proposals were not kept">
            <Stack gap="2">
              {run.warnings.map((warning) => (
                <span key={warning}>{warning}</span>
              ))}
              <RejectionList run={run} />
            </Stack>
          </Banner>
        ) : null}
        <Banner variant="warning" icon="none">
          {fitgapNote(state)}
          {state.search_partial ? ` ${PARTIAL_SEARCH_NOTE}` : ""}
        </Banner>
        {state.generated_line ? <Text small>{state.generated_line}</Text> : null}
        {TABS.map((entry) => (
          <TabPanel
            key={entry.id}
            idBase={base}
            id={entry.id}
            selected={entry.id === tab}
            keepMounted
            fill
          >
            {entry.id === "fitgap" ? (
              <FitGapTab state={state} selectedId={selectedId} onSelect={select} />
            ) : (
              <RequirementsTab state={state} selectedId={selectedId} onSelect={select} />
            )}
          </TabPanel>
        ))}
      </Stack>
      <DetailsContent>
        {selected === null ? (
          <Text tone="muted">Select a line to see its evidence and edit it.</Text>
        ) : (
          <LineDetailsPanel
            key={`${selected.req_id}-${changes}`}
            initiativeId={initiativeId}
            reqId={selected.req_id}
            frozen={frozen ? (state.phase.frozen_sentence ?? "This version is confirmed.") : null}
            onChanged={async () => {
              await refresh();
            }}
            onDeleted={(next) => {
              setSelectedId(null);
              closeDetails?.();
              apply(next);
            }}
          />
        )}
      </DetailsContent>
    </ScreenFrame>
  );
}

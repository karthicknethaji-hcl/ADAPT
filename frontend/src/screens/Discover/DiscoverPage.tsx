// The Discover page of an initiative (spec 05; M5 plan sections 2 and 4): the screen its state calls
// for. Nothing added yet: Collect Evidence. Sources: Assess, the table and the reading coverage. A
// run going, or one that ended without a result: the staged card. The findings: Validate Findings.
// The state comes from the backend in one read and is asked for again once a second while an
// analysis runs. A finished step of the header goes back to its screen.
import { useEffect, useRef, useState } from "react";
import { useOutletContext } from "react-router";
import {
  acknowledgeUnread,
  addSource,
  approveBaseline,
  editItem,
  openNextVersion,
  retryAssessment,
  setRole,
  startAssessment,
  ApiError,
  type DiscoverState,
  type Disposition,
} from "../../api/discover";
import type { HomeEntry } from "../../api/client";
import { cancelRun } from "../../api/frame";
import { useInitiatives } from "../../initiatives/useInitiatives";
import { focusPageTitle } from "../../shell/focusPageTitle";
import { useDocumentTitle } from "../../shell/useDocumentTitle";
import { useHelp } from "../../shell/useHelp";
import { Banner, Button, Dock, Page, ScreenFrame, Stack, Text, useToast } from "../../ui";
import { AnalysisRunning } from "./AnalysisRunning";
import { AssessScreen } from "./AssessScreen";
import { CollectEvidence } from "./CollectEvidence";
import { chooseView, footModel, plural, type ChosenView } from "./discoverModel";
import { useHeaderDownload } from "../Deliverables/useDownloads";
import { DiscoverPhaseBar } from "./DiscoverPhaseBar";
import { FindingsScreen } from "./FindingsScreen";
import { GateNotes } from "./GateNotes";
import { helpFor } from "./help";
import { frozenReason } from "./processMapModel";
import { useDiscover } from "./useDiscover";

interface Refusal {
  name: string;
  reason: string;
}

const reasonOf = (error: unknown, fallback: string): string => {
  if (error instanceof ApiError) return error.detail ?? error.message;
  return error instanceof Error ? error.message : fallback;
};

/** The page is keyed by the initiative, so opening another one starts from a clean state and never
 * shows the first one's sources under the second's id. */
/** The deliverable each findings tab downloads: the prototype's header Download (M8b). */
const FINDINGS_DOWNLOADS: Record<string, string> = {
  process: "process",
  roles: "roles",
  coverage: "coverage",
  gaps: "questions",
};

export function DiscoverPage() {
  const entry = useOutletContext<HomeEntry>();
  return <DiscoverBody key={entry.id} entry={entry} />;
}

function DiscoverBody({ entry }: { entry: HomeEntry }) {
  useDocumentTitle(`Discover - ${entry.name}`);
  const { load, refresh, apply, retry } = useDiscover(entry.id);
  const initiatives = useInitiatives();
  const toast = useToast();
  const [chosen, setChosen] = useState<ChosenView>(null);
  const [leftRun, setLeftRun] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const [refused, setRefused] = useState<Refusal[]>([]);
  const [problem, setProblem] = useState<{ title: string; text: string } | null>(null);
  const [starting, setStarting] = useState(false);
  // The Download menu of the findings header follows its tab (M8b).
  const downloads = useHeaderDownload(
    entry.id,
    load.status === "ready"
      ? `${load.discover.approval.version}-${load.discover.approval.approved}`
      : "",
  );
  const busy = useRef(false);

  const state = load.status === "ready" ? load.discover : null;
  const view = state === null ? null : chooseView(state, chosen, leftRun);
  useHelp(view === null ? null : helpFor(view));

  // Keep Home, the rail and the open path right when the work moved on.
  const screen = state?.screen ?? null;
  const { refresh: refreshInitiatives } = initiatives;
  useEffect(() => {
    if (screen === "process_map" || screen === "assess") void refreshInitiatives();
  }, [screen, refreshInitiatives]);

  // The route change put focus on the content area while the page loaded; once the title exists,
  // focus goes to it, unless the person has already moved on (FND-17).
  const ready = load.status === "ready";
  const focused = useRef(false);
  useEffect(() => {
    if (!ready || focused.current) return;
    focused.current = true;
    if (document.activeElement === document.querySelector("main")) focusPageTitle();
  }, [ready]);

  if (load.status === "loading") {
    return (
      <Page>
        <Text tone="muted">Loading the Discover page…</Text>
      </Page>
    );
  }
  if (load.status === "error" || state === null || view === null) {
    return (
      <Page>
        <Banner
          variant="error"
          title="The Discover page could not be loaded"
          action={
            <Button variant="secondary" onClick={retry}>
              Retry
            </Button>
          }
        >
          {load.status === "error" ? load.message : "The page has no state to show."}
        </Banner>
      </Page>
    );
  }

  const open = (next: ChosenView) => {
    setChosen(next);
    setProblem(null);
    focusPageTitle();
  };

  // Files are posted one after another. A file the backend refuses is named with its plain reason
  // and nothing else changes; the others are still added (DIS-02).
  const addFiles = async (files: File[]) => {
    if (busy.current) return;
    busy.current = true;
    setAdding(true);
    setRefused([]);
    setProblem(null);
    const failed: Refusal[] = [];
    let added = 0;
    for (const file of files) {
      try {
        apply(await addSource(entry.id, file));
        added += 1;
      } catch (error: unknown) {
        failed.push({ name: file.name, reason: reasonOf(error, "The file was not added.") });
      }
    }
    setRefused(failed);
    setAdding(false);
    busy.current = false;
    if (added > 0) {
      setChosen(null);
      toast.show({ message: `${plural(added, "source", "sources")} added.` });
    }
    focusPageTitle();
  };

  const changeRole = async (sourceId: string, role: string) => {
    setProblem(null);
    try {
      apply(await setRole(entry.id, sourceId, role));
      toast.show({ message: `Role of ${sourceId} set to ${role}.` });
    } catch (error: unknown) {
      setProblem({
        title: `The role of ${sourceId} was not changed`,
        text: reasonOf(error, "The role was not saved."),
      });
    }
  };

  // A Not Supplied item is changed to Needed or Decide with a reason (DIS-07). The refusal is the
  // backend's own sentence and goes back to the form that asked; the screen shows what was kept.
  const changeItem = async (itemId: string, disposition: Disposition, reason: string) => {
    await editItem(entry.id, itemId, { disposition, reason }).catch((error: unknown) => {
      throw new Error(reasonOf(error, "Nothing was changed."));
    });
    await refresh();
    toast.show({ message: `${itemId} is now ${disposition}. The change is logged.` });
  };

  const acknowledge = async () => {
    setProblem(null);
    try {
      apply(await acknowledgeUnread(entry.id));
    } catch (error: unknown) {
      setProblem({
        title: "The pages that can't be read were not acknowledged",
        text: reasonOf(error, "The acknowledgement was not saved."),
      });
    }
  };

  const start = async () => {
    if (starting) return;
    setStarting(true);
    setProblem(null);
    try {
      await startAssessment(entry.id);
      setChosen(null);
      await refresh();
      focusPageTitle();
    } catch (error: unknown) {
      setProblem({
        title: "The assessment was not started",
        text: reasonOf(error, "The assessment could not be started."),
      });
    } finally {
      setStarting(false);
    }
  };

  const cancel = async () => {
    try {
      if (state.run) await cancelRun(entry.id, state.run.run_id);
    } catch {
      // The run may have ended in the instant before Cancel; the next read says how it ended.
    }
    await refresh();
  };

  const retryRun = async () => {
    if (starting) return;
    setStarting(true);
    setProblem(null);
    try {
      await retryAssessment(entry.id);
      setChosen(null);
      await refresh();
    } catch (error: unknown) {
      setProblem({
        title: "The assessment was not started again",
        text: reasonOf(error, "The assessment could not be started again."),
      });
    } finally {
      setStarting(false);
    }
  };

  const header = <DiscoverPhaseBar state={state} onOpen={open} />;
  const findingsHeader = (tab: string) => (
    <DiscoverPhaseBar
      state={state}
      onOpen={open}
      download={downloads(FINDINGS_DOWNLOADS[tab] ?? "")}
    />
  );
  const notes = (
    <>
      <GateNotes state={state} />
      {refused.map((item, index) => (
        <Banner
          key={`${index}-${item.name}`}
          variant="error"
          title={`${item.name} was not added`}
          onDismiss={() => setRefused((current) => current.filter((_, at) => at !== index))}
        >
          {item.reason}
        </Banner>
      ))}
      {problem ? (
        <Banner variant="error" title={problem.title} onDismiss={() => setProblem(null)}>
          {problem.text}
        </Banner>
      ) : null}
    </>
  );

  const changed = async () => {
    await refresh();
  };

  // Approving freezes version 0.1. The button that was pressed is gone afterwards, so focus goes to
  // the page title, and the foot says what is frozen (R6).
  const approve = async () => {
    if (starting) return;
    setStarting(true);
    setProblem(null);
    try {
      const approved = await approveBaseline(entry.id);
      apply(approved);
      focusPageTitle();
      toast.show({
        message: `Process Map baseline approved. Version ${approved.phase.version} is frozen.`,
      });
    } catch (error: unknown) {
      setProblem({
        title: "The baseline was not approved",
        text: reasonOf(error, "The baseline could not be approved."),
      });
    } finally {
      setStarting(false);
    }
  };

  const openNext = async () => {
    const next = await openNextVersion(entry.id);
    apply(next);
    toast.show({ message: `Version ${next.phase.version} is open. Version 0.1 stays frozen.` });
  };

  if (view === "findings") {
    return (
      <FindingsScreen
        state={state}
        header={findingsHeader}
        problem={problem}
        approving={starting}
        onChanged={changed}
        onApprove={approve}
        onOpenNextVersion={openNext}
        onRetry={() => void retryRun()}
      />
    );
  }

  if (view === "run" && state.run !== null) {
    return (
      <ScreenFrame centerBody header={header}>
        <AnalysisRunning
          run={state.run}
          notes={
            problem ? (
              <Banner variant="error" title={problem.title}>
                {problem.text}
              </Banner>
            ) : null
          }
          canRetry={state.can_retry}
          onCancel={() => void cancel()}
          onRetry={() => void retryRun()}
          onBackToSources={() => setLeftRun(state.run?.run_id ?? null)}
        />
      </ScreenFrame>
    );
  }

  const foot = (
    <DiscoverFoot
      state={state}
      starting={starting}
      onStart={() => void start()}
      onBackToFindings={() => open("findings")}
    />
  );

  if (view === "collect" && !state.reference) {
    return (
      <ScreenFrame centerBody header={header} dock={foot}>
        <CollectEvidence onFiles={(files) => void addFiles(files)} busy={adding} notes={notes} />
      </ScreenFrame>
    );
  }

  // Assess. The reference initiative's Collect Evidence step shows the same read-only sources.
  return (
    <ScreenFrame header={header} dock={foot}>
      <Stack gap="3">
        {notes}
        {adding ? <Banner variant="info">Adding files…</Banner> : null}
        <AssessScreen
          state={state}
          readOnly={state.reference}
          onRole={(sourceId, role) => void changeRole(sourceId, role)}
          onAddFiles={(files) => void addFiles(files)}
          adding={adding}
          onAcknowledge={() => void acknowledge()}
          onEditItem={changeItem}
          lockedReason={state.phase.approved ? frozenReason(state.approval.version) : null}
          rolesLocked={state.findings !== null}
        />
      </Stack>
    </ScreenFrame>
  );
}

interface DiscoverFootProps {
  state: DiscoverState;
  starting: boolean;
  onStart: () => void;
  onBackToFindings: () => void;
}

/** The foot of the Collect Evidence and Assess screens: what the sources add up to and why Start is
 * disabled, then "Start As-Is Assessment". The Live AI guard's texts are the backend's, as written. */
function DiscoverFoot({ state, starting, onStart, onBackToFindings }: DiscoverFootProps) {
  const foot = footModel(state);
  const hasWords = foot.lines.length > 0 || foot.notice !== null;
  return (
    <Dock
      hint={
        hasWords ? (
          <Stack gap="1">
            {foot.lines.length > 0 ? <span>{foot.lines.join(" ")}</span> : null}
            {foot.notice ? <span>{foot.notice}</span> : null}
          </Stack>
        ) : undefined
      }
      action={
        foot.startShown ? (
          <Button disabled={!foot.startEnabled || starting} onClick={onStart}>
            Start As-Is Assessment
          </Button>
        ) : (
          <Button onClick={onBackToFindings}>Back to the Findings</Button>
        )
      }
    />
  );
}

// The Design and Validate page of an initiative (spec 06; M7): the step its state calls for. No target:
// "Which Target Solution?". A target and no fit-gap: the target documents. A fit-gap made, or a run on
// its way: Fit-Gap and Requirements. The state comes from the backend in one read and is asked for
// again once a second while a run goes on. A finished step of the header goes back to its screen.
import { useEffect, useRef, useState } from "react";
import { useOutletContext } from "react-router";
import type { HomeEntry } from "../../api/client";
import type { DesignState } from "../../api/design";
import { useInitiatives } from "../../initiatives/useInitiatives";
import { focusPageTitle } from "../../shell/focusPageTitle";
import { useDocumentTitle } from "../../shell/useDocumentTitle";
import { useHelp } from "../../shell/useHelp";
import { Banner, Button, Page, Text } from "../../ui";
import { defaultStep, isRunning, type DesignStep } from "./designModel";
import { useHeaderDownload } from "../Deliverables/useDownloads";
import { DesignPhaseBar } from "./DesignPhaseBar";
import { DocumentsStep } from "./DocumentsStep";
import { FitGapStep } from "./FitGapStep";
import { helpFor } from "./help";
import { TargetStep } from "./TargetStep";
import { useDesign } from "./useDesign";

/** The page is keyed by the initiative, so opening another one starts from a clean state and never
 * shows the first one's lines under the second's id. */
export function DesignPage() {
  const entry = useOutletContext<HomeEntry>();
  return <DesignBody key={entry.id} entry={entry} />;
}

function DesignBody({ entry }: { entry: HomeEntry }) {
  useDocumentTitle(`Design and Validate - ${entry.name}`);
  const { load, refresh, apply, retry } = useDesign(entry.id);
  const initiatives = useInitiatives();

  // The route change put focus on the content area while the page loaded; once the title exists,
  // focus goes to it, unless the person has already moved on (FND-17).
  const ready = load.status === "ready";
  const focused = useRef(false);
  useEffect(() => {
    if (!ready || focused.current) return;
    focused.current = true;
    if (document.activeElement === document.querySelector("main")) focusPageTitle();
  }, [ready]);

  // Keep Home, the rail and the open path right once the fit-gap is confirmed.
  const approved = load.status === "ready" && load.design.phase.approved;
  const { refresh: refreshInitiatives } = initiatives;
  useEffect(() => {
    if (approved) void refreshInitiatives();
  }, [approved, refreshInitiatives]);

  if (load.status === "loading") {
    return (
      <Page>
        <Text tone="muted">Loading the Design and Validate page…</Text>
      </Page>
    );
  }
  if (load.status === "error") {
    return (
      <Page>
        <Banner
          variant="error"
          title="The Design and Validate page could not be loaded"
          action={
            <Button variant="secondary" onClick={retry}>
              Retry
            </Button>
          }
        >
          {load.message}
        </Banner>
      </Page>
    );
  }
  return <DesignScreens state={load.design} apply={apply} refresh={refresh} />;
}

interface DesignScreensProps {
  state: DesignState;
  apply: (state: DesignState) => void;
  refresh: () => Promise<DesignState | null>;
}

function DesignScreens({ state, apply, refresh }: DesignScreensProps) {
  // Chosen once from the first state; after that only the person (or a started run) moves it.
  const [step, setStep] = useState<DesignStep>(() => defaultStep(state));
  useHelp(helpFor(step));
  // The header's Download menu follows the tab of the fit-gap step: Fit-Gap or Requirements.
  const downloads = useHeaderDownload(
    state.initiative_id,
    `${state.phase.chip}-${state.counts.requirements}-${state.generated?.at ?? ""}`,
  );

  const open = (next: DesignStep) => {
    setStep(next);
    focusPageTitle();
  };
  const header = (
    <DesignPhaseBar state={state} step={step} onOpen={open} locked={isRunning(state)} />
  );

  if (step === 1) {
    return (
      <TargetStep
        state={state}
        header={header}
        apply={apply}
        refresh={refresh}
        onContinue={() => open(2)}
      />
    );
  }
  if (step === 2) {
    return <DocumentsStep state={state} header={header} apply={apply} onStarted={() => open(3)} />;
  }
  const withDownload = (tab: string) => (
    <DesignPhaseBar
      state={state}
      step={step}
      onOpen={open}
      locked={isRunning(state)}
      download={downloads(tab === "requirements" ? "requirements" : "fitgap")}
    />
  );
  return <FitGapStep state={state} header={withDownload} apply={apply} refresh={refresh} />;
}

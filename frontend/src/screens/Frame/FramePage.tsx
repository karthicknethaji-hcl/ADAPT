// The Frame page of an initiative (spec 04): the screen its state calls for. No map: the form, with
// what was entered. A run in progress, or one that failed: the staged card. A map: the review, and
// once confirmed the frozen baseline. The state comes from the backend in one read and is asked for
// again once a second while a map is being generated.
import { useEffect, useRef, useState } from "react";
import { useLocation, useOutletContext } from "react-router";
import type { HomeEntry } from "../../api/client";
import {
  cancelRun,
  importInto,
  startGeneration,
  type FrameForm,
  type FrameInputs,
  type FrameState,
} from "../../api/frame";
import { useInitiatives } from "../../initiatives/useInitiatives";
import { useHelp } from "../../shell/useHelp";
import { useDocumentTitle } from "../../shell/useDocumentTitle";
import { Banner, Button, Page, ScreenFrame, Text, useToast } from "../../ui";
import { DescribeForm, type DescribeFormInitial } from "./DescribeForm";
import { FramePhaseBar } from "./FramePhaseBar";
import { phaseHeader } from "./frameModel";
import { GenerateStage } from "./GenerateStage";
import { helpFor } from "./help";
import { MapReview } from "./MapReview";
import { useFrame } from "./useFrame";

const NO_INPUTS: FrameInputs = { exercise_about: "", who_for: [], kpis: [], extra_context: "" };

/** A notice carried from the New Initiative page: the map could not be started after the initiative
 * was made. */
function noticeFrom(state: unknown): string | null {
  if (typeof state === "object" && state !== null && "notice" in state) {
    const { notice } = state;
    return typeof notice === "string" ? notice : null;
  }
  return null;
}

function formFrom(state: FrameState): DescribeFormInitial {
  return {
    mode: state.mode ?? "generate",
    name: state.name,
    industry: state.industry ?? "",
    inputs: state.inputs ?? NO_INPUTS,
  };
}

/** The page is keyed by the initiative, so opening another one (for example the reference data from
 * a failed run) starts from a clean state and never shows the first one's map under the second's id. */
export function FramePage() {
  const entry = useOutletContext<HomeEntry>();
  return <FrameBody key={entry.id} entry={entry} />;
}

function FrameBody({ entry }: { entry: HomeEntry }) {
  useDocumentTitle(`Frame - ${entry.name}`);
  const { load, refresh, retry } = useFrame(entry.id);
  useHelp(load.status === "ready" ? helpFor(load.frame) : null);
  const initiatives = useInitiatives();
  const toast = useToast();
  const location = useLocation();
  const [notice, setNotice] = useState<string | null>(() => noticeFrom(location.state));
  const [editing, setEditing] = useState(false);
  const [retryError, setRetryError] = useState<string | null>(null);
  const retrying = useRef(false);

  // Keep Home, the rail and the open path right when the stage or the map moved.
  const stage = load.status === "ready" ? load.frame.stage : null;
  const versionKey =
    load.status === "ready" && load.frame.map
      ? `${load.frame.map.state}:${load.frame.map.version ?? ""}`
      : "";
  const { refresh: refreshInitiatives } = initiatives;
  useEffect(() => {
    if (stage === "review" || stage === "confirmed") void refreshInitiatives();
  }, [stage, versionKey, refreshInitiatives]);

  // Say so when Cancel returned the person to the form (FRM-10).
  const lastStage = useRef<string | null>(null);
  useEffect(() => {
    if (lastStage.current === "generating" && stage === "describe") {
      toast.show({ message: "Cancelled generation.", kind: "warning" });
    }
    lastStage.current = stage;
  }, [stage, toast]);

  if (load.status === "loading") {
    return (
      <Page>
        <Text tone="muted">Loading the Frame page…</Text>
      </Page>
    );
  }
  if (load.status === "error") {
    return (
      <Page>
        <Banner
          variant="error"
          title="The Frame page could not be loaded"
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

  const { frame } = load;
  const referenceId =
    initiatives.state.status === "ready"
      ? (initiatives.state.data.initiatives.find((item) => item.badge === "reference")?.id ?? null)
      : null;

  const generate = async (form: FrameForm) => {
    await startGeneration(entry.id, form);
    setNotice(null);
    setRetryError(null);
    setEditing(false);
    await refresh();
  };

  const importModel = async (file: File, name: string, industry: string) => {
    await importInto(entry.id, file, name, industry);
    setNotice(null);
    setEditing(false);
    await refresh();
  };

  const cancel = async () => {
    try {
      if (frame.run) await cancelRun(entry.id, frame.run.run_id);
    } catch {
      // The run may have ended in the instant before Cancel; the next read says how it ended.
    }
    await refresh();
  };

  const retryRun = async () => {
    if (retrying.current) return; // a second click while the first is on its way
    retrying.current = true;
    setRetryError(null);
    const form = formFrom(frame);
    try {
      await startGeneration(entry.id, {
        ...form.inputs,
        mode: "generate",
        name: form.name,
        industry: form.industry,
      });
      await refresh();
    } catch (error: unknown) {
      setRetryError(error instanceof Error ? error.message : "The map could not be started.");
    } finally {
      retrying.current = false;
    }
  };

  if (frame.map !== null && (frame.stage === "review" || frame.stage === "confirmed")) {
    return (
      <MapReview
        initiativeId={entry.id}
        frame={frame}
        map={frame.map}
        onChanged={async () => {
          await refresh();
        }}
      />
    );
  }

  if ((frame.stage === "generating" || frame.stage === "failed") && frame.run && !editing) {
    return (
      <ScreenFrame
        centerBody
        header={
          <FramePhaseBar
            model={phaseHeader(frame)}
            badge={frame.badge ?? (frame.run.mode === "live" ? "live" : "reference")}
            onDescribe={frame.stage === "failed" ? () => setEditing(true) : undefined}
          />
        }
      >
        <GenerateStage
          run={frame.run}
          retryError={retryError}
          referenceId={referenceId}
          onCancel={() => void cancel()}
          onRetry={() => void retryRun()}
        />
      </ScreenFrame>
    );
  }

  return (
    <ScreenFrame
      header={<FramePhaseBar model={phaseHeader({ ...frame, stage: "describe" })} titleLevel={2} />}
    >
      <DescribeForm
        initial={formFrom(frame)}
        notice={notice}
        onGenerate={generate}
        onImport={importModel}
      />
    </ScreenFrame>
  );
}

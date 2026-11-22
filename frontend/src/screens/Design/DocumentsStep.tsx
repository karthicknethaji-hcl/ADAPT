// Step 2 of Design and Validate, "Add Documents for <target>" (spec 06 DSV-05 to DSV-07; the
// prototype's `06-target-docs` and `06-target-docs-added`): one centred panel with the dashed drop zone,
// then a real table of the target sources, and the foot with "Run the Fit-Gap". The person can go on
// with no target document: every line then reads "Not Evidenced" and the foot says so. Target
// documents never count as as-is evidence.
import { useRef, useState, type ReactNode } from "react";
import {
  addTargetDocument,
  runFitgap,
  type DesignState,
  type TargetDocument,
} from "../../api/design";
import {
  Banner,
  Button,
  Chip,
  Cluster,
  DataTable,
  Dock,
  FileButton,
  FileDrop,
  NOT_RECORDED,
  Panel,
  ScreenFrame,
  Stack,
  Text,
  type Column,
} from "../../ui";
import { documentsHint, reasonOf } from "./designModel";
import styles from "./Design.module.css";

interface Refusal {
  name: string;
  reason: string;
}

const COLUMNS: Column<TargetDocument>[] = [
  {
    key: "id",
    header: "Source",
    rowHeader: true,
    fit: true,
    render: (item) => <strong>{item.id}</strong>,
  },
  { key: "file", header: "File", render: (item) => item.file ?? NOT_RECORDED },
  { key: "role", header: "Role", fit: true, render: () => <Chip variant="blue">Target</Chip> },
  { key: "pages", header: "Pages", fit: true, render: (item) => item.pages ?? NOT_RECORDED },
  {
    key: "units",
    header: "Units",
    fit: true,
    render: (item) => (item.units === null ? NOT_RECORDED : item.units),
  },
];

const ACCEPT = ".pdf,application/pdf";

interface DocumentsStepProps {
  state: DesignState;
  header: ReactNode;
  apply: (state: DesignState) => void;
  /** The fit-gap was asked for: the screen moves to the fit-gap. */
  onStarted: () => void;
}

export function DocumentsStep({ state, header, apply, onStarted }: DocumentsStepProps) {
  const [adding, setAdding] = useState(false);
  const [starting, setStarting] = useState(false);
  const [refused, setRefused] = useState<Refusal[]>([]);
  const [problem, setProblem] = useState<{ title: string; text: string } | null>(null);
  const busy = useRef(false);
  const frozen = state.phase.frozen;
  const label = state.target?.label ?? NOT_RECORDED;
  const hasDocuments = state.documents.length > 0;

  // Files are posted one after another. A file the backend refuses is named with its plain reason and
  // nothing else changes; the others are still added.
  const addFiles = async (files: File[]) => {
    if (busy.current) return;
    busy.current = true;
    setAdding(true);
    setRefused([]);
    setProblem(null);
    const failed: Refusal[] = [];
    for (const file of files) {
      try {
        apply(await addTargetDocument(state.initiative_id, file));
      } catch (error: unknown) {
        failed.push({ name: file.name, reason: reasonOf(error, "The file was not added.") });
      }
    }
    setRefused(failed);
    setAdding(false);
    busy.current = false;
  };

  const run = async () => {
    if (starting) return;
    setStarting(true);
    setProblem(null);
    try {
      apply(await runFitgap(state.initiative_id));
      onStarted();
    } catch (error: unknown) {
      setProblem({
        title: "The fit-gap was not started",
        text: reasonOf(error, "The fit-gap could not be started."),
      });
    } finally {
      setStarting(false);
    }
  };

  return (
    <ScreenFrame
      centerBody
      header={header}
      dock={
        <Dock
          hint={documentsHint(state)}
          action={
            <Button
              disabled={state.cannot_run_reason !== null || frozen || starting || adding}
              onClick={() => void run()}
            >
              Run the Fit-Gap
            </Button>
          }
        />
      }
    >
      <div className={styles.docs}>
        <Stack gap="3">
          {frozen && state.phase.frozen_sentence ? (
            <Banner variant="info">{state.phase.frozen_sentence}</Banner>
          ) : null}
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
          <Panel title={`Add Documents for ${label}`}>
            <Text tone="muted">
              The fit-gap compares today&rsquo;s process with what the target can do. Without target
              documents, every line would read &ldquo;Not Evidenced&rdquo;.
            </Text>
            {hasDocuments ? (
              <>
                <DataTable
                  caption="Target documents"
                  columns={COLUMNS}
                  rows={state.documents}
                  rowKey={(item) => item.id}
                />
                <Cluster gap="3">
                  <FileButton
                    accept={ACCEPT}
                    multiple
                    disabled={frozen || adding}
                    onFiles={(files) => void addFiles(files)}
                  >
                    Add More Files
                  </FileButton>
                  {adding ? (
                    <Text as="span" small>
                      Adding files&hellip;
                    </Text>
                  ) : null}
                </Cluster>
                <Text small>Target documents are never counted as as-is evidence.</Text>
              </>
            ) : (
              <FileDrop
                title="Add the Target Documentation"
                description=""
                accept={ACCEPT}
                multiple
                disabled={frozen}
                busy={adding}
                dropHint="or drop files here"
                onFiles={(files) => void addFiles(files)}
              />
            )}
            {state.reading?.sentence ? <Text small>{state.reading.sentence}</Text> : null}
            {state.reading !== null && state.reading.not_read.length > 0 ? (
              <Banner variant="warning" title="Some pages could not be read">
                {state.reading.not_read.join("; ")}.
              </Banner>
            ) : null}
          </Panel>
        </Stack>
      </div>
    </ScreenFrame>
  );
}

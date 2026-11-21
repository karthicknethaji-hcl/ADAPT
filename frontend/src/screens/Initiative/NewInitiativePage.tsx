// The New Initiative screen (spec 04 FRM-01 to FRM-08): the form on a page of its own, before the
// initiative exists. Submitting creates the initiative with what was entered, then starts the map
// (Generate) or keeps the workbook (Import), and goes to its Frame page. An initiative that exists
// but has no map shows the same form on its own Frame page.
import { useNavigate } from "react-router";
import { createByImport, createInitiative, startGeneration, type FrameForm } from "../../api/frame";
import { useInitiatives } from "../../initiatives/useInitiatives";
import { useHelp } from "../../shell/useHelp";
import { useDocumentTitle } from "../../shell/useDocumentTitle";
import { ScreenFrame } from "../../ui";
import { DescribeForm } from "../Frame/DescribeForm";
import { FramePhaseBar } from "../Frame/FramePhaseBar";
import { DESCRIBE_HELP } from "../Frame/help";
import { DESCRIBE_HEADER } from "../Frame/frameModel";

export function NewInitiativePage() {
  useDocumentTitle("New Initiative");
  useHelp(DESCRIBE_HELP);
  const navigate = useNavigate();
  const { upsert, refresh } = useInitiatives();

  const generate = async (form: FrameForm) => {
    const entry = await createInitiative(form);
    upsert(entry);
    // The initiative exists now. If the run cannot start (live AI is switched off, say), the person
    // goes to its Frame page with the reason, so a second try does not make a second initiative.
    let notice: string | null = null;
    try {
      await startGeneration(entry.id, form);
    } catch (error: unknown) {
      notice = error instanceof Error ? error.message : "The map could not be started.";
    }
    void refresh();
    navigate(`/initiatives/${encodeURIComponent(entry.id)}/frame`, {
      state: notice === null ? undefined : { notice },
    });
  };

  const importModel = async (file: File, name: string, industry: string) => {
    const entry = await createByImport(file, name, industry);
    upsert(entry);
    navigate(`/initiatives/${encodeURIComponent(entry.id)}/frame`);
  };

  return (
    <ScreenFrame header={<FramePhaseBar model={DESCRIBE_HEADER} titleLevel={2} />}>
      <DescribeForm onGenerate={generate} onImport={importModel} />
    </ScreenFrame>
  );
}

// Collect Evidence (spec 05 DIS-01, DIS-02; the prototype's `drop`): a roomy dashed zone in the
// middle of the area with the two sentences of DIS-01, Browse Files and "or drop files here". More
// than one file may be added. The zone is the same on the way back to add more files.
import type { ReactNode } from "react";
import { Banner, FileDrop, Stack, Text } from "../../ui";
import styles from "./Discover.module.css";

const COLLECT_TITLE = "Add Your As-Is Evidence";
const COLLECT_DESCRIPTION = [
  "Upload the training material, forms and procedures that show how the work is done today.",
  "Every step, role and control we find is traced back to its source page.",
] as const;
const LOCKED_NOTE = "Documents and roles are fixed once the analysis has built the map.";
const COLLECT_NOTE = "Each source is logged with an ID and a role you can change.";

interface CollectEvidenceProps {
  onFiles: (files: File[]) => void;
  /** Files are being added: the zone says so and takes no more until they are done. */
  busy: boolean;
  /** Notes and refusals, drawn above the zone in the same column. */
  notes?: ReactNode;
  /** The analysis has built the map: no file can be added now, so the zone is off and says why
   * (DIS-02, FND-17: a control that cannot work is disabled with its reason). */
  locked?: boolean;
}

export function CollectEvidence({ onFiles, busy, notes, locked = false }: CollectEvidenceProps) {
  return (
    <div className={styles.drop}>
      <Stack gap="4">
        {notes}
        {locked ? <Banner variant="info">{LOCKED_NOTE}</Banner> : null}
        <FileDrop
          title={COLLECT_TITLE}
          description={COLLECT_DESCRIPTION}
          accept=".pdf,application/pdf"
          multiple
          size="roomy"
          busy={busy}
          disabled={locked}
          dropHint="or drop files here"
          onFiles={onFiles}
        >
          <Text small>{COLLECT_NOTE}</Text>
        </FileDrop>
      </Stack>
    </div>
  );
}

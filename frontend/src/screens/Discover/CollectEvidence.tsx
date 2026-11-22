// Collect Evidence (spec 05 DIS-01, DIS-02; the prototype's `drop`): a roomy dashed zone in the
// middle of the area with the two sentences of DIS-01, Browse Files and "or drop files here". More
// than one file may be added. It is the whole screen only while nothing has been added; after that,
// files are added from the sources panel on Assess.
import type { ReactNode } from "react";
import { FileDrop, Stack } from "../../ui";
import styles from "./Discover.module.css";

const COLLECT_TITLE = "Add Your As-Is Evidence";
const COLLECT_DESCRIPTION = [
  "Upload the training material, forms and procedures that show how the work is done today.",
  "Every step, role and control we find is traced back to its source page.",
] as const;

interface CollectEvidenceProps {
  onFiles: (files: File[]) => void;
  /** Files are being added: the zone says so and takes no more until they are done. */
  busy: boolean;
  /** Notes and refusals, drawn above the zone in the same column. */
  notes?: ReactNode;
}

export function CollectEvidence({ onFiles, busy, notes }: CollectEvidenceProps) {
  return (
    <div className={styles.drop}>
      <Stack gap="4">
        {notes}
        <FileDrop
          title={COLLECT_TITLE}
          description={COLLECT_DESCRIPTION}
          accept=".pdf,application/pdf"
          multiple
          size="roomy"
          busy={busy}
          browseLabel="Upload"
          dropHint="or drop files here"
          onFiles={onFiles}
        />
      </Stack>
    </div>
  );
}

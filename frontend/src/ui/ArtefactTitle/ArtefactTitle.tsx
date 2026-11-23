// The title of the thing a phase produces, with its status chip beside it (UIR-04): "Capability Map
// [Baseline Version 0.1] 7 groups, 22 capabilities". The chip says what state the artefact is in, so it
// sits by the artefact's name and not in the phase header, which names the phase. The text after the
// chip is optional (the counts of the Capability Map). The chip is drawn only when there is a status,
// so a screen with no artefact yet (a form, a running generation) shows the title alone.
import type { ReactNode } from "react";
import { Chip, type ChipVariant } from "../Chip/Chip";
import { Cluster } from "../layout/Cluster";
import { Heading } from "../Heading/Heading";
import { Text } from "../Text/Text";

interface ArtefactTitleProps {
  title: string;
  /** The state in words, for example "Baseline Version 0.1". Null or absent: no chip. */
  status?: string | null;
  /** green for an approved or confirmed version, purple for everything else. */
  statusVariant?: ChipVariant;
  /** A line after the chip, such as the counts. */
  children?: ReactNode;
}

export function ArtefactTitle({
  title,
  status = null,
  statusVariant = "purple",
  children,
}: ArtefactTitleProps) {
  return (
    <Cluster gap="3" align="baseline">
      <Heading level={2} navy>
        {title}
      </Heading>
      {status ? <Chip variant={statusVariant}>{status}</Chip> : null}
      {children ? <Text as="span">{children}</Text> : null}
    </Cluster>
  );
}

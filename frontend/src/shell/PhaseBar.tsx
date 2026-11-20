// The phase bar (spec 01 FND-03): the phase title, a status chip, a progress strip for that phase,
// the Reference run or Live badge (FND-07, placed here per spec 01 S-F3), and a Download control
// where the screen has downloadable output. The status words are the prototype's. How a stored
// phase state maps to one is for spec 03 and spec 04 (change request item 6), so this takes the
// word, not the state.
import {
  Badge,
  Button,
  Chip,
  Heading,
  ProgressStrip,
  type BadgeKind,
  type ChipVariant,
  type Step,
} from "../ui";
import styles from "./PhaseBar.module.css";

export type PhaseStatus = "Not Started" | "In Progress" | "Approved";

const STATUS_VARIANT: Record<PhaseStatus, ChipVariant> = {
  "Not Started": "neutral",
  "In Progress": "blue",
  Approved: "green",
};

interface PhaseBarProps {
  title: string;
  status: PhaseStatus;
  /** The progress strip for this phase's own steps. */
  steps: Step[];
  /** reference for replayed content, live for content made now. Never both, never neither. */
  badge: Extract<BadgeKind, "reference" | "live">;
  /** Present only where the screen has downloadable output. */
  onDownload?: () => void;
  downloadLabel?: string;
}

export function PhaseBar({
  title,
  status,
  steps,
  badge,
  onDownload,
  downloadLabel = "Download",
}: PhaseBarProps) {
  return (
    <header className={styles.bar}>
      <div className={styles.top}>
        <div className={styles.title}>
          <Heading level={1}>{title}</Heading>
          <Chip variant={STATUS_VARIANT[status]}>{status}</Chip>
          <Badge kind={badge} />
        </div>
        {onDownload ? (
          <Button variant="secondary" icon="download" onClick={onDownload}>
            {downloadLabel}
          </Button>
        ) : null}
      </div>
      <ProgressStrip label={`Progress in ${title}`} steps={steps} />
    </header>
  );
}

// "Where They Are" (spec 03 HOM-03): one stacked bar, a segment for each phase sized by how many
// initiatives are in it, and a legend that says each count in words. The colours are decoration and
// the legend carries the meaning, so it never relies on colour alone (FND-17). A phase with no
// initiative has no segment but still has its legend entry, as in the prototype.
import { useId, type ReactNode } from "react";
import { cx } from "../cx";
import { Heading } from "../Heading/Heading";
import { Weighted } from "../layout/Weighted";
import { Text } from "../Text/Text";
import styles from "./PhaseBar.module.css";

export interface PhaseBarSegment {
  /** The phase name, for example "Discover". */
  label: string;
  /** How many initiatives are in it. */
  count: number;
}

interface PhaseBarProps {
  title: string;
  /** Said at the right of the title, for example "3 in progress". */
  summary: string;
  /** In phase order: Frame, Discover, Design and Validate, Decide, Deliver. */
  segments: PhaseBarSegment[];
  /** A line under the legend, for a count that belongs to no phase. */
  note?: ReactNode;
}

// One fixed colour for each of the five positions, set in the stylesheet from the tokens.
const TONES = ["frame", "discover", "design", "decide", "deliver"] as const;

export function PhaseBar({ title, summary, segments, note }: PhaseBarProps) {
  const headingId = useId();
  const total = segments.reduce((sum, segment) => sum + segment.count, 0);
  const description = segments.map((segment) => `${segment.count} in ${segment.label}`).join(", ");
  return (
    <section className={styles.panel} aria-labelledby={headingId}>
      <div className={styles.head}>
        <Heading level={2} small id={headingId}>
          {title}
        </Heading>
        <Text small>{summary}</Text>
      </div>
      <div className={styles.bar} role="img" aria-label={description}>
        {total === 0
          ? null
          : segments.map((segment, index) =>
              segment.count === 0 ? null : (
                <Weighted
                  key={segment.label}
                  weight={segment.count}
                  className={cx(styles.segment, styles[TONES[index] ?? "deliver"])}
                />
              ),
            )}
      </div>
      <ul className={styles.legend} aria-label="Initiatives in each phase">
        {segments.map((segment, index) => (
          <li key={segment.label} className={styles.entry}>
            <span className={cx(styles.swatch, styles[TONES[index] ?? "deliver"])} />
            {segment.count} {segment.label}
          </li>
        ))}
      </ul>
      {note}
    </section>
  );
}

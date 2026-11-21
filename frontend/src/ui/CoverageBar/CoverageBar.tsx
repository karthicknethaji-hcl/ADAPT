// How the pages of a source (or of every source) will be read (spec 05 DIS-04, DIS-05; the
// prototype's `pbar` and `leg`). One stacked bar: teal for pages read as text, amber for pages read
// from images (they get a spot-check), red and hatched for pages that cannot be read. The hatch is
// the cue that is not colour; the numbers are the legend and the accessible name. A source with no
// recorded coverage says "Not recorded" and has no bar (FND-06): an empty bar would read as zero.
import { cx } from "../cx";
import { Weighted } from "../layout/Weighted";
import { Text } from "../Text/Text";
import { NOT_RECORDED } from "../Value/Value";
import styles from "./CoverageBar.module.css";

export interface CoverageNumbers {
  read_as_text: number;
  read_from_images: number;
  cannot_be_read: number;
}

interface CoverageBarProps {
  /** null: the coverage is not recorded. */
  coverage: CoverageNumbers | null;
  /** Names the bar for a screen reader, for example "Coverage of S1". The numbers are added. */
  label: string;
  /** row: the 10 px bar in a table row. total: the 18 px bar over all sources. */
  size?: "row" | "total";
  /** Draw the legend under the bar: "72 as text", "5 from images", "1 can't be read". */
  legend?: boolean;
}

/** "72 read as text, 5 read from images, 1 can't be read", the words a screen reader hears. */
export function coverageSentence(coverage: CoverageNumbers): string {
  return `${coverage.read_as_text} read as text, ${coverage.read_from_images} read from images, ${coverage.cannot_be_read} can't be read`;
}

export function CoverageBar({ coverage, label, size = "row", legend = false }: CoverageBarProps) {
  if (coverage === null) {
    return <Text as="span">{NOT_RECORDED}</Text>;
  }
  const total = coverage.read_as_text + coverage.read_from_images + coverage.cannot_be_read;
  if (total === 0) {
    // Nothing to read is a fact, not a gap in the record: it is said, and no bar is drawn.
    return <Text as="span">No pages</Text>;
  }
  return (
    <div className={styles.wrap}>
      <div
        role="img"
        aria-label={`${label}: ${coverageSentence(coverage)}`}
        className={cx(styles.bar, size === "total" && styles.total)}
      >
        {coverage.read_as_text > 0 ? (
          <Weighted weight={coverage.read_as_text} className={styles.asText} />
        ) : null}
        {coverage.read_from_images > 0 ? (
          <Weighted weight={coverage.read_from_images} className={styles.asImages} />
        ) : null}
        {coverage.cannot_be_read > 0 ? (
          <Weighted weight={coverage.cannot_be_read} className={styles.unread} />
        ) : null}
      </div>
      {legend ? (
        <ul className={styles.legend}>
          <li className={styles.item}>
            <span aria-hidden="true" className={cx(styles.swatch, styles.asText)} />
            {coverage.read_as_text} as text
          </li>
          <li className={styles.item}>
            <span aria-hidden="true" className={cx(styles.swatch, styles.asImages)} />
            {coverage.read_from_images} from images
          </li>
          <li className={styles.item}>
            <span aria-hidden="true" className={cx(styles.swatch, styles.unread)} />
            {coverage.cannot_be_read} can&apos;t be read
          </li>
        </ul>
      ) : null}
    </div>
  );
}

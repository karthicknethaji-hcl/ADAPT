// The capability list of Map vs Evidence (spec 05 DIS-31; the prototype's `l2b` group bars and `tbtn`
// rows): each group a heading with "2 of 3 evidenced", under it its capabilities, each a button with
// its number, name, the units and steps behind it, and a status chip. The status is a word in a chip
// with its own look (solid green, amber, dashed neutral), never colour alone. The counts are the
// backend's; a count that is not recorded reads "Not recorded".
import { cx } from "../cx";
import { Chip, type ChipVariant } from "../Chip/Chip";
import { NOT_RECORDED } from "../Value/Value";
import styles from "./CoverageList.module.css";

export type CoverageStatusWord = "Evidenced" | "Partly Evidenced" | "Not Evidenced";

const VARIANT: Record<CoverageStatusWord, ChipVariant> = {
  Evidenced: "green",
  "Partly Evidenced": "amber",
  "Not Evidenced": "neutral",
};

export function coverageVariant(status: CoverageStatusWord): ChipVariant {
  return VARIANT[status];
}

export interface CoverageListRow {
  id: string;
  number: string;
  name: string;
  /** null: the units are not placed on the map yet. */
  units: number | null;
  /** null: the steps' units are not recorded. */
  steps: number | null;
  status: CoverageStatusWord | null;
}

export interface CoverageListGroup {
  id: string;
  number: string;
  name: string;
  /** null: nothing is placed on the map yet, so nothing is evidenced or not. */
  evidenced: number | null;
  total: number;
  rows: CoverageListRow[];
}

const plural = (count: number, one: string, many: string): string =>
  `${count} ${count === 1 ? one : many}`;

interface CoverageListProps {
  groups: CoverageListGroup[];
  selectedId: string | null;
  onSelect: (rowId: string) => void;
}

export function CoverageList({ groups, selectedId, onSelect }: CoverageListProps) {
  return (
    <ul className={styles.list}>
      {groups.map((group) => (
        <li key={group.id}>
          <div className={styles.group}>
            <strong className={styles.groupName}>
              {group.number} {group.name}
            </strong>
            <span className={styles.small}>
              {group.evidenced === null
                ? `evidenced ${NOT_RECORDED}`
                : `${group.evidenced} of ${group.total} evidenced`}
            </span>
          </div>
          <ul className={styles.rows}>
            {group.rows.map((row) => (
              <li key={row.id}>
                <button
                  type="button"
                  className={cx(styles.row, selectedId === row.id && styles.on)}
                  aria-current={selectedId === row.id ? "true" : undefined}
                  onClick={() => onSelect(row.id)}
                >
                  <span className={styles.name}>
                    {row.number} {row.name}
                  </span>
                  <span className={styles.small}>
                    {row.units === null
                      ? `units ${NOT_RECORDED}`
                      : plural(row.units, "unit", "units")}
                    ,{" "}
                    {row.steps === null
                      ? `steps ${NOT_RECORDED}`
                      : plural(row.steps, "step", "steps")}
                  </span>
                  {row.status ? (
                    <Chip variant={VARIANT[row.status]}>{row.status}</Chip>
                  ) : (
                    <Chip variant="neutral">{NOT_RECORDED}</Chip>
                  )}
                </button>
              </li>
            ))}
          </ul>
        </li>
      ))}
    </ul>
  );
}

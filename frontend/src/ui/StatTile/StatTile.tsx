import { Value } from "../Value/Value";
import styles from "./StatTile.module.css";

interface StatTileProps {
  label: string;
  /** A count. null means it is not recorded, and the tile says so. It is never shown as 0. */
  value: number | null;
  /** One more line under the figure, for a count kept apart from it ("plus 3 computed"). */
  note?: string;
}

export function StatTile({ label, value, note }: StatTileProps) {
  return (
    <dl className={styles.tile}>
      <dt className={styles.label}>{label}</dt>
      <dd className={styles.value}>
        <Value value={value} compact />
        {note ? <span className={styles.note}>{note}</span> : null}
      </dd>
    </dl>
  );
}

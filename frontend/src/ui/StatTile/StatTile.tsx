import { Value } from "../Value/Value";
import styles from "./StatTile.module.css";

interface StatTileProps {
  label: string;
  /** A count. null means it is not recorded, and the tile says so. It is never shown as 0. */
  value: number | null;
}

export function StatTile({ label, value }: StatTileProps) {
  return (
    <dl className={styles.tile}>
      <dt className={styles.label}>{label}</dt>
      <dd className={styles.value}>
        <Value value={value} compact />
      </dd>
    </dl>
  );
}

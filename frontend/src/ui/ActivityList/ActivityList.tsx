import styles from "./ActivityList.module.css";

export interface ActivityItem {
  /** What changed, in words ("Approved the Process Map baseline, version 0.1"). */
  text: string;
  /** When, in the app's date words ("22 Nov 2026, 14:05 UTC"). */
  when: string;
  /** The same moment as a machine-readable timestamp. */
  at: string;
}

interface ActivityListProps {
  items: readonly ActivityItem[];
  /** Said when there is nothing yet. */
  empty: string;
  label: string;
}

/**
 * The Overview's Recent Activity: the latest changes, newest first, each with what changed and when
 * (spec 07 OVW-06). The prototype's line has no time; the spec adds it, so each item carries one
 * under its text. With nothing to show it says so instead of hiding the panel.
 */
export function ActivityList({ items, empty, label }: ActivityListProps) {
  if (items.length === 0) return <p className={styles.empty}>{empty}</p>;
  return (
    <ol className={styles.list} aria-label={label}>
      {items.map((item) => (
        <li key={`${item.at}-${item.text}`} className={styles.item}>
          <span>{item.text}</span>
          <time className={styles.when} dateTime={item.at}>
            {item.when}
          </time>
        </li>
      ))}
    </ol>
  );
}

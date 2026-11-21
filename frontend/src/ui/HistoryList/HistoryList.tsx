import styles from "./HistoryList.module.css";

/** One changed field of an edit, written for a person: the value before and the value after. */
export interface HistoryChange {
  field: string;
  before: string;
  after: string;
}

export interface HistoryListItem {
  /** What was done, in plain words: "Accepted", "Edited", "Page checked". */
  action: string;
  /** Who did it: "You". */
  who: string;
  /** When, in the app's date words, for example "22 Nov 2026, 14:05 UTC". */
  when: string;
  /** The same moment as a machine-readable timestamp, for assistive technology. */
  at: string;
  /** The reason or note that was kept with the entry. */
  note?: string | null;
  /** The word before the note: "Reason" for an edit or a rejection, "Note" otherwise. */
  noteLabel?: string;
  /** For an edit: each field that changed, with its value before and after. */
  changes?: readonly HistoryChange[];
}

interface HistoryListProps {
  items: readonly HistoryListItem[];
  /** Names the list for a screen reader, for example "History of ST-05". */
  label: string;
}

/**
 * What was done to a step, oldest first (spec 05 HistoryList; FND-11 "the original stays in
 * history"): the action in words, who, when, the reason or note, and for an edit the fields that
 * changed with their values before and after. Nothing is drawn with colour alone.
 */
export function HistoryList({ items, label }: HistoryListProps) {
  return (
    <ol className={styles.list} aria-label={label}>
      {items.map((item, index) => (
        <li key={`${index}-${item.at}`} className={styles.item}>
          <p className={styles.head}>
            <strong>{item.action}</strong> by {item.who},{" "}
            <time dateTime={item.at}>{item.when}</time>
          </p>
          {item.note ? (
            <p className={styles.line}>
              {item.noteLabel ?? "Note"}: {item.note}
            </p>
          ) : null}
          {item.changes !== undefined && item.changes.length > 0 ? (
            <ul className={styles.changes}>
              {item.changes.map((change) => (
                <li key={change.field} className={styles.line}>
                  {change.field}: was {change.before}, now {change.after}
                </li>
              ))}
            </ul>
          ) : null}
        </li>
      ))}
    </ol>
  );
}

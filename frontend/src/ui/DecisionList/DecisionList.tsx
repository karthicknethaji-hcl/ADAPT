import styles from "./DecisionList.module.css";

export interface DecisionItem {
  /** The decision, in words ("Confirm the baseline"). */
  text: string;
  /** Goes to where it is made. */
  onOpen: () => void;
}

interface DecisionListProps {
  items: readonly DecisionItem[];
  /** Said, in the same box, when nothing waits for the person. It is not a button. */
  empty: string;
  /** Checks that did not run, in words. Said apart, never as "nothing" or as a zero. */
  notEvaluated?: readonly string[];
  label: string;
}

/**
 * The Overview's Needs Your Decision (the prototype's full-width secondary buttons): one button for
 * each decision waiting, left-aligned, each going to where it is made. With none waiting the same
 * box says so and does nothing. A check that did not run is listed under the buttons in words.
 */
export function DecisionList({ items, empty, notEvaluated = [], label }: DecisionListProps) {
  return (
    <div className={styles.wrap}>
      {items.length === 0 ? (
        <p className={styles.none}>{empty}</p>
      ) : (
        <ul className={styles.list} aria-label={label}>
          {items.map((item) => (
            <li key={item.text}>
              <button type="button" className={styles.button} onClick={item.onOpen}>
                {item.text}
              </button>
            </li>
          ))}
        </ul>
      )}
      {notEvaluated.map((note) => (
        <p key={note} className={styles.note}>
          {note}
        </p>
      ))}
    </div>
  );
}

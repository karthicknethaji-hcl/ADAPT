import styles from "./BulletList.module.css";

interface BulletListProps {
  items: readonly string[];
  /** Names the list for a screen reader. */
  label: string;
}

/** A plain bulleted list of short lines (the prototype's `olist` with discs: what Decide says a
 * person will be able to do). Text only; each line is a sentence. */
export function BulletList({ items, label }: BulletListProps) {
  return (
    <ul className={styles.list} aria-label={label}>
      {items.map((item) => (
        <li key={item}>{item}</li>
      ))}
    </ul>
  );
}

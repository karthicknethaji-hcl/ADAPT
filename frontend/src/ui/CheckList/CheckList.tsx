import { Icon } from "../Icon/Icon";
import styles from "./CheckList.module.css";

export interface CheckListItem {
  ok: boolean;
  text: string;
}

interface CheckListProps {
  items: readonly CheckListItem[];
  /** Names the list for a screen reader, for example "Checks on ST-05". */
  label: string;
}

/**
 * What was checked about a step, one line each (the prototype's Checks): a green tick for a check
 * that passed, an amber triangle for one that needs a look. Each icon has a word for a screen
 * reader and the line says in words which it is, so the meaning is never the colour.
 */
export function CheckList({ items, label }: CheckListProps) {
  return (
    <ul className={styles.list} aria-label={label}>
      {items.map((item, index) => (
        <li key={`${index}-${item.text}`} className={styles.item}>
          <span className={item.ok ? styles.pass : styles.warn}>
            <Icon
              name={item.ok ? "check" : "warning"}
              label={item.ok ? "Passed" : "Needs a look"}
            />
          </span>
          <span>{item.text}</span>
        </li>
      ))}
    </ul>
  );
}

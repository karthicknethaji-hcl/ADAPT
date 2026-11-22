import type { ReactNode } from "react";
import styles from "./TemplateList.module.css";

export interface TemplateItem {
  number: number;
  title: string;
  /** One line under the title. */
  text: string;
  /** The status chip at the right: a Chip, so its meaning is a word and a colour. */
  chip: ReactNode;
}

interface TemplateListProps {
  items: readonly TemplateItem[];
  label: string;
}

/**
 * The Decide page's Business Case Template (the prototype's numbered rows): a numbered circle, a bold
 * title with one line under it, and a status chip at the right, with a rule between rows. It is a
 * list of the parts of a template; nothing in it saves.
 */
export function TemplateList({ items, label }: TemplateListProps) {
  return (
    <ol className={styles.list} aria-label={label}>
      {items.map((item) => (
        <li key={item.number} className={styles.row}>
          <span className={styles.number} aria-hidden="true">
            {item.number}
          </span>
          <div className={styles.body}>
            <strong>{item.title}</strong>
            <span className={styles.text}>{item.text}</span>
          </div>
          {item.chip}
        </li>
      ))}
    </ol>
  );
}

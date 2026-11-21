import { Fragment, type ReactNode } from "react";
import styles from "./DetailList.module.css";

export interface DetailItem {
  label: string;
  /** A blank value is the caller's to word ("Not recorded"); this does not invent one. */
  value: ReactNode;
}

/**
 * Labels and values in a two-column grid, as a real description list: the prototype's detail grid
 * in the right-hand panel (Status, Basis, Why It Is Here). The labels are muted, the values are not.
 */
export function DetailList({ items }: { items: readonly DetailItem[] }) {
  return (
    <dl className={styles.list}>
      {items.map((item) => (
        <Fragment key={item.label}>
          <dt className={styles.label}>{item.label}</dt>
          <dd className={styles.value}>{item.value}</dd>
        </Fragment>
      ))}
    </dl>
  );
}

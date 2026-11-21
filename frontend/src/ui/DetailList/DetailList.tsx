import { Fragment, type ReactNode } from "react";
import { cx } from "../cx";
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
export function DetailList({
  items,
  wide = false,
}: {
  items: readonly DetailItem[];
  /** A wider label column (150 px), for a panel whose labels are longer, such as Reading Coverage. */
  wide?: boolean;
}) {
  return (
    <dl className={cx(styles.list, wide && styles.wide)}>
      {items.map((item) => (
        <Fragment key={item.label}>
          <dt className={styles.label}>{item.label}</dt>
          <dd className={styles.value}>{item.value}</dd>
        </Fragment>
      ))}
    </dl>
  );
}

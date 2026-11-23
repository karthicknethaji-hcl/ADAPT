// The bar over a table whose rows can be ticked (change request BRV-11, BRV-12, 23 Nov 2026). It
// says how many rows are ticked and how many of them the filters hide, offers Select All Shown when
// nothing is ticked and Clear Selection when something is, and holds the actions beside them. The
// screen owns what is ticked; the bar only draws it.
import type { ReactNode } from "react";
import { LinkButton } from "../LinkButton/LinkButton";
import styles from "./SelectionBar.module.css";

interface SelectionBarProps {
  /** Names the bar for a screen reader, for example "Roles selection". */
  label: string;
  /** How many rows can be ticked among those shown. */
  selectable: number;
  /** How many are ticked. */
  selected: number;
  /** How many of the ticked rows the filters hide now. */
  hidden?: number;
  onSelectAll: () => void;
  onClear: () => void;
  /** Why ticking is off (the baseline is frozen), shown as the title of Select All Shown. */
  locked?: string;
  /** The actions that work on the ticked rows. */
  children?: ReactNode;
}

export function SelectionBar({
  label,
  selectable,
  selected,
  hidden = 0,
  onSelectAll,
  onClear,
  locked,
  children,
}: SelectionBarProps) {
  return (
    <div className={styles.bar} role="group" aria-label={label}>
      {selected > 0 ? (
        <>
          <span className={styles.count} role="status">
            {selected} selected{hidden > 0 ? `, ${hidden} hidden by the filters` : ""}
          </span>
          <LinkButton onClick={onClear}>Clear Selection</LinkButton>
        </>
      ) : selectable > 0 ? (
        <LinkButton disabled={locked !== undefined} title={locked} onClick={onSelectAll}>
          Select All Shown ({selectable})
        </LinkButton>
      ) : null}
      <div className={styles.actions}>{children}</div>
    </div>
  );
}

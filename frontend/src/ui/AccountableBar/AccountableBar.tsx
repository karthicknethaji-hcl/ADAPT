// The Accountable Role Coverage bar (spec 05 DIS-22; the prototype's `rsum` bar): one stacked bar of
// the rows by how many Accountable roles they have: teal for one, amber for two, grey hatched for
// none, red hatched for rows that name no role. The sentence beside it carries the counts; the bar is
// named by the same sentence for a screen reader. Counts only, never a percentage.
import { Weighted } from "../layout/Weighted";
import styles from "./AccountableBar.module.css";

export interface AccountableNumbers {
  one: number;
  joint: number;
  no_a: number;
  no_role: number;
}

interface AccountableBarProps {
  numbers: AccountableNumbers;
  /** The sentence the backend wrote, for example "5 of 17 steps have one Accountable role, ...". */
  sentence: string;
}

export function AccountableBar({ numbers, sentence }: AccountableBarProps) {
  return (
    <div role="img" aria-label={sentence} className={styles.bar}>
      {numbers.one > 0 ? <Weighted weight={numbers.one} className={styles.one} /> : null}
      {numbers.joint > 0 ? <Weighted weight={numbers.joint} className={styles.joint} /> : null}
      {numbers.no_a > 0 ? <Weighted weight={numbers.no_a} className={styles.noA} /> : null}
      {numbers.no_role > 0 ? <Weighted weight={numbers.no_role} className={styles.noRole} /> : null}
    </div>
  );
}

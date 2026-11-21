import type { ReactNode } from "react";
import { cx } from "../cx";
import styles from "./layout.module.css";

interface ColumnsProps {
  /** The wide column, on the left. */
  main: ReactNode;
  /** The narrower column beside it. Below the narrow width it goes under the main one. */
  side: ReactNode;
  /** wide: the main column twice as wide as the side one, and each column as tall as its own
   * content (the prototype's Assess screen). The default is 1.6 to 1 and equal heights. */
  proportion?: "default" | "wide";
}

/** Two columns, the main one about 1.6 times as wide as the side one, as tall as each other. */
export function Columns({ main, side, proportion = "default" }: ColumnsProps) {
  return (
    <div className={cx(styles.columns, proportion === "wide" && styles.wideColumns)}>
      <div className={styles.main}>{main}</div>
      <div className={styles.side}>{side}</div>
    </div>
  );
}

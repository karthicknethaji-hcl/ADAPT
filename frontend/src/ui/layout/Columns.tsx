import type { ReactNode } from "react";
import styles from "./layout.module.css";

interface ColumnsProps {
  /** The wide column, on the left. */
  main: ReactNode;
  /** The narrower column beside it. Below the narrow width it goes under the main one. */
  side: ReactNode;
}

/** Two columns, the main one about 1.6 times as wide as the side one, as tall as each other. */
export function Columns({ main, side }: ColumnsProps) {
  return (
    <div className={styles.columns}>
      <div className={styles.main}>{main}</div>
      <div className={styles.side}>{side}</div>
    </div>
  );
}

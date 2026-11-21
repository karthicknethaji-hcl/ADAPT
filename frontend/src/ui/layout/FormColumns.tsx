import type { ReactNode } from "react";
import styles from "./FormColumns.module.css";

interface FormColumnsProps {
  /** The left column's fields, one under another. */
  left: ReactNode;
  /** The right column's fields. */
  right: ReactNode;
}

/** The two equal columns of the New Initiative form. Each column stacks its fields; both stack
 * under each other on a narrow screen. */
export function FormColumns({ left, right }: FormColumnsProps) {
  return (
    <div className={styles.columns}>
      <div className={styles.column}>{left}</div>
      <div className={styles.column}>{right}</div>
    </div>
  );
}

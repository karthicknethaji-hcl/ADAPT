import type { ReactNode } from "react";
import styles from "./IdChip.module.css";

/**
 * The short identifier of the item a panel is about, such as the number of a node in the capability
 * tree. White on navy, the prototype's id chip. It is a label, not a status, so it takes no variant.
 */
export function IdChip({ children }: { children: ReactNode }) {
  return <span className={styles.chip}>{children}</span>;
}

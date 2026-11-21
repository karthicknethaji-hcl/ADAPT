import type { ReactNode } from "react";
import styles from "./OnNavy.module.css";

/** A navy strip for previews of components that only exist on the navy top bar. */
export function OnNavy({ children }: { children: ReactNode }) {
  return <div className={styles.strip}>{children}</div>;
}

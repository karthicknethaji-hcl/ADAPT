import type { ReactNode } from "react";
import styles from "./FormPage.module.css";

/** The column of the New Initiative form: narrower than other pages and centred in the content
 * area of a ScreenFrame, which supplies the padding. */
export function FormPage({ children }: { children: ReactNode }) {
  return <div className={styles.page}>{children}</div>;
}

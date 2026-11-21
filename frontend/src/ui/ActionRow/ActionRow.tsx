import type { ReactNode } from "react";
import { Text } from "../Text/Text";
import styles from "./ActionRow.module.css";

interface ActionRowProps {
  /** Says why the action is not ready, or what it will do. It wraps; it is not a status message. */
  hint?: string;
  /** The primary action, usually one Button. */
  children: ReactNode;
}

/**
 * The row at the foot of a form: a short hint, then the primary action, both at the right. On a
 * narrow screen they wrap, the action staying at the right. The space above the row is the
 * parent's gap, not the row's own.
 */
export function ActionRow({ hint, children }: ActionRowProps) {
  return (
    <div className={styles.row}>
      {hint ? (
        <Text as="span" small>
          {hint}
        </Text>
      ) : null}
      {children}
    </div>
  );
}

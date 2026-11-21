import { Icon } from "../Icon/Icon";
import styles from "./ConnectPort.module.css";

export type PortSide = "prev" | "next";

interface ConnectPortProps {
  side: PortSide;
  /** The id of the step the port belongs to, for example ST-04. */
  stepId: string;
  /** Show the port now, for example because the step is selected. Otherwise it shows when the
   * card is pointed at or has focus. It stays in the focus order either way (R14). */
  shown?: boolean;
  onClick: () => void;
}

/** The words of a port, as the prototype words them. */
export function portLabel(side: PortSide, stepId: string): string {
  return side === "prev"
    ? `Connect a previous step to ${stepId}`
    : `Connect ${stepId} to a next step`;
}

/**
 * One of the two round buttons at the sides of a step card that start connect mode: the left one
 * for a step before, the right one for a step after. The circle is 24 px; the button around it is
 * 44 px, so it is easy to hit (RD-2). The card shows the port when it is pointed at, has focus or
 * is selected, by the card's own style sheet (it looks for data-connect-port).
 */
export function ConnectPort({ side, stepId, shown = false, onClick }: ConnectPortProps) {
  const label = portLabel(side, stepId);
  return (
    <button
      type="button"
      className={side === "prev" ? styles.prev : styles.next}
      data-connect-port=""
      data-shown={shown ? "" : undefined}
      aria-label={label}
      title={label}
      onClick={onClick}
    >
      <span className={styles.dot}>
        <Icon name="plus" size="sm" />
      </span>
    </button>
  );
}

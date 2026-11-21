import type { KeyboardEvent } from "react";
import { Button } from "../Button/Button";
import styles from "./ConnectBar.module.css";

interface ConnectBarProps {
  /** The bold sentence, for example "Choose the step that follows ST-04." */
  children: string;
  onCancel: () => void;
}

/**
 * The amber band under a card's header while connect mode is on (the prototype's connbar). It is a
 * status region, so starting connect is announced; Escape in it cancels, as it does on the map (R14).
 */
export function ConnectBar({ children, onCancel }: ConnectBarProps) {
  function onKeyDown(event: KeyboardEvent) {
    if (event.key === "Escape") {
      event.stopPropagation();
      onCancel();
    }
  }
  return (
    // The Escape handler is a convenience for a keyboard user who is on the Cancel button; the
    // button itself is the accessible way to cancel.
    <div role="status" className={styles.bar} onKeyDown={onKeyDown}>
      <strong>{children}</strong>
      <span className={styles.rule}>
        Flows run left to right. Steps you can connect are outlined.
      </span>
      <span className={styles.spacer} />
      <Button variant="secondary" onClick={onCancel}>
        Cancel
      </Button>
    </div>
  );
}

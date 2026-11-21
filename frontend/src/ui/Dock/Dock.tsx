import type { ReactNode } from "react";
import styles from "./Dock.module.css";

interface DockProps {
  /** The Refine with AI panel, above the foot. It comes with M4b; until then there is none. */
  chat?: ReactNode;
  /** A short line at the left of the foot, in the smallest text. */
  hint?: ReactNode;
  /** The one primary action of the screen, at the right of the foot. */
  action?: ReactNode;
}

/**
 * The bottom region of a screen (the prototype's dock): an optional chat panel above a foot that
 * holds a hint at the left and the screen's primary action at the right. It is white with a rule
 * above it. A ScreenFrame fixes it to the bottom of the screen.
 */
export function Dock({ chat, hint, action }: DockProps) {
  return (
    <div className={styles.dock}>
      {chat}
      <div className={styles.foot}>
        {hint ? <div className={styles.hint}>{hint}</div> : null}
        {action ? <div className={styles.action}>{action}</div> : null}
      </div>
    </div>
  );
}

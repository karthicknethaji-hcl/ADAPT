import type { ReactNode } from "react";
import { cx } from "../cx";
import styles from "./ScreenFrame.module.css";

interface ScreenFrameProps {
  /** Fixed at the top of the screen, for example the phase header. It never scrolls. */
  header?: ReactNode;
  /** Fixed at the bottom of the screen, for example a Dock. It never scrolls. */
  dock?: ReactNode;
  /** Put the body's content in the middle of the area, both ways (the generation card). */
  centerBody?: boolean;
  /** The body's content takes the height of the area, at least `--size-fill-min`, and the block
   * inside it that grows (the Process Map's card) scrolls inside itself. Below that height the body
   * scrolls as a whole. */
  fill?: boolean;
  /** The body: the only part of the screen that scrolls. */
  children: ReactNode;
}

/**
 * A screen that fills the height of the main column in three parts: a header at the top, a body
 * that scrolls, and a dock at the bottom (the prototype's phase header, scrolling area and dock).
 * The body has the prototype's room around it, 16 px above and below and 24 px at the sides, and
 * the same widest line of content as a Page. Home and the other pages do not use it: they scroll
 * as a whole, as before.
 */
export function ScreenFrame({
  header,
  dock,
  centerBody = false,
  fill = false,
  children,
}: ScreenFrameProps) {
  return (
    <div className={styles.frame}>
      {header ? <div className={styles.header}>{header}</div> : null}
      <div className={styles.body}>
        <div className={cx(styles.content, centerBody && styles.centered, fill && styles.fill)}>
          {children}
        </div>
      </div>
      {dock ? <div className={styles.dock}>{dock}</div> : null}
    </div>
  );
}

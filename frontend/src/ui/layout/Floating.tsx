import type { ReactNode, Ref } from "react";
import { createPortal } from "react-dom";
import { cx } from "../cx";
import styles from "./layout.module.css";

interface FloatingProps {
  /** Where the box goes, in pixels from the top and left of the window. These are measured from
   * the element it belongs to, not designed, so they are numbers and not tokens. */
  top: number;
  left: number;
  className?: string;
  ref?: Ref<HTMLDivElement>;
  children: ReactNode;
}

/**
 * A box drawn on the page itself (a child of <body>), above everything, at a measured position.
 * A menu or a popover that is drawn inside a table, a scrolling list or a card is clipped by it and
 * makes it scroll; drawn here it cannot be. Events still bubble to the component that rendered it.
 * Like the other layout helpers it is allowed an inline style (FND-24), and only for the position.
 */
export function Floating({ top, left, className, ref, children }: FloatingProps) {
  return createPortal(
    <div
      ref={ref}
      className={cx(styles.floating, className)}
      style={{ top: `${top}px`, left: `${left}px` }}
    >
      {children}
    </div>,
    document.body,
  );
}

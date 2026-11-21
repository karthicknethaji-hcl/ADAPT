import type { ReactNode } from "react";
import { cx } from "../cx";
import styles from "./layout.module.css";

interface DrawingProps {
  width: number;
  height: number;
  className?: string;
  children: ReactNode;
}

/**
 * A drawing layer over a positioned diagram: one SVG the size of the diagram that takes no pointer
 * events, so the boxes under it stay clickable. It is decorative (the same facts are in the text
 * of the boxes), so it is hidden from a screen reader. Inline SVG is allowed only here and in the
 * Icon component (FND-25); this is where a drawn line is not an icon.
 */
export function Drawing({ width, height, className, children }: DrawingProps) {
  return (
    <svg
      className={cx(styles.drawing, className)}
      width={width}
      height={height}
      viewBox={`0 0 ${width} ${height}`}
      aria-hidden="true"
      focusable="false"
    >
      {children}
    </svg>
  );
}

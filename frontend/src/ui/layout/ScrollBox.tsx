// A box that scrolls when its content is taller than a height the person chose (a draggable panel).
// Layout helpers are the one place an inline style is allowed (FND-24): here it is one number, the
// tallest the box may grow, passed in as a prop. Without it the box keeps the height its own
// stylesheet class gives. Everything else about a box (its role, label, focus) is the caller's.
import type { HTMLAttributes, Ref } from "react";
import { cx } from "../cx";
import styles from "./layout.module.css";

interface ScrollBoxProps extends Omit<HTMLAttributes<HTMLDivElement>, "style"> {
  /** The tallest the box may grow before it scrolls, in pixels. */
  maxHeight?: number;
  ref?: Ref<HTMLDivElement>;
}

export function ScrollBox({ maxHeight, className, ref, ...rest }: ScrollBoxProps) {
  return (
    <div
      ref={ref}
      className={cx(styles.scrollBox, className)}
      style={maxHeight === undefined ? undefined : { maxHeight }}
      {...rest}
    />
  );
}

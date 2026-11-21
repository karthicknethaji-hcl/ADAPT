import type { HTMLAttributes, Ref } from "react";
import { cx } from "../cx";
import styles from "./layout.module.css";

interface PlacedProps extends Omit<HTMLAttributes<HTMLDivElement>, "style"> {
  /** Distances in pixels from the top left of the nearest positioned parent. They are computed by a
   * layout engine (the swimlane), not designed, so they are numbers and not tokens. Left is used
   * when place is absolute only; top also when it is sticky. */
  left?: number;
  top?: number;
  width: number;
  height: number;
  /**
   * absolute (the default): at left and top inside the parent.
   * relative: in the flow, at this size; the parent for boxes that are absolute.
   * sticky: stays at the top of the scrolling box while its parent is in view (a header). Top
   * then leaves that much room above it inside the parent.
   */
  place?: "absolute" | "relative" | "sticky";
  ref?: Ref<HTMLDivElement>;
}

const CLASS_OF = {
  absolute: styles.placed,
  relative: styles.sized,
  sticky: styles.sticky,
} as const;

/**
 * A box at a computed position and size, for a diagram whose geometry a layout engine decides (the
 * process map's swimlane). Like the other layout helpers it is allowed an inline style (FND-24),
 * and only for its place and size, as numbers.
 */
export function Placed({
  left = 0,
  top = 0,
  width,
  height,
  place = "absolute",
  className,
  ref,
  ...rest
}: PlacedProps) {
  return (
    <div
      ref={ref}
      className={cx(CLASS_OF[place], className)}
      style={
        place === "absolute"
          ? { left, top, width, height }
          : place === "sticky"
            ? { marginTop: top, width, height }
            : { width, height }
      }
      {...rest}
    />
  );
}

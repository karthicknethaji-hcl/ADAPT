import type { ReactNode } from "react";
import { cx } from "../cx";
import styles from "./layout.module.css";
import { spaceVar, type Space } from "./space";

interface GridProps {
  gap?: Space;
  /** Exactly three equal columns, as the three counts of Home, instead of as many as fit. */
  three?: boolean;
  as?: "div" | "ul" | "ol";
  children: ReactNode;
  "aria-label"?: string;
}

/** Cards in as many columns as fit, each at least --size-card-min wide. */
export function Grid({ gap = "4", three = false, as: Tag = "div", children, ...rest }: GridProps) {
  return (
    <Tag
      className={cx(styles.grid, three && styles.three)}
      style={{ gap: spaceVar(gap) }}
      {...rest}
    >
      {children}
    </Tag>
  );
}

import type { ReactNode } from "react";
import styles from "./layout.module.css";
import { spaceVar, type Space } from "./space";

interface GridProps {
  gap?: Space;
  as?: "div" | "ul" | "ol";
  children: ReactNode;
  "aria-label"?: string;
}

/** Cards in as many columns as fit, each at least --size-card-min wide. */
export function Grid({ gap = "4", as: Tag = "div", children, ...rest }: GridProps) {
  return (
    <Tag className={styles.grid} style={{ gap: spaceVar(gap) }} {...rest}>
      {children}
    </Tag>
  );
}

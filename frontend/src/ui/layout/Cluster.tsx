import type { ReactNode } from "react";
import { cx } from "../cx";
import styles from "./layout.module.css";
import { spaceVar, type Space } from "./space";

interface ClusterProps {
  gap?: Space;
  align?: "start" | "center" | "end" | "baseline";
  justify?: "start" | "between" | "end";
  wrap?: boolean;
  /** Sit at the foot of a Stack that has `grow`. */
  bottom?: boolean;
  as?: "div" | "ul" | "ol" | "nav" | "header" | "footer";
  children: ReactNode;
  id?: string;
  role?: "group" | "toolbar";
  "aria-label"?: string;
  "aria-labelledby"?: string;
}

/** Children side by side, wrapping onto the next line when there is no room. */
export function Cluster({
  gap = "2",
  align = "center",
  justify = "start",
  wrap = true,
  bottom = false,
  as: Tag = "div",
  children,
  ...rest
}: ClusterProps) {
  return (
    <Tag
      className={cx(
        styles.cluster,
        styles[`align-${align}`],
        styles[`justify-${justify}`],
        wrap && styles.wrap,
        bottom && styles.bottom,
      )}
      style={{ gap: spaceVar(gap) }}
      {...rest}
    >
      {children}
    </Tag>
  );
}

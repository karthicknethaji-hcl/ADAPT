import type { ReactNode } from "react";
import { cx } from "../cx";
import styles from "./Text.module.css";

interface TextProps {
  as?: "p" | "span" | "div";
  /** muted is secondary text; small is the 12 px size. Neither changes meaning, only emphasis. */
  tone?: "default" | "muted";
  small?: boolean;
  id?: string;
  children: ReactNode;
}

export function Text({ as: Tag = "p", tone = "default", small = false, id, children }: TextProps) {
  return (
    <Tag
      id={id}
      className={cx(styles.text, tone === "muted" && styles.muted, small && styles.small)}
    >
      {children}
    </Tag>
  );
}

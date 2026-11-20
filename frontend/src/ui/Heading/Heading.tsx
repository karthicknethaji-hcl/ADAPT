import type { ReactNode } from "react";
import { cx } from "../cx";
import styles from "./Heading.module.css";

interface HeadingProps {
  /** The real heading level, for the outline a screen reader reads. */
  level: 1 | 2 | 3 | 4;
  children: ReactNode;
  id?: string;
}

const TAGS = { 1: "h1", 2: "h2", 3: "h3", 4: "h4" } as const;

export function Heading({ level, children, id }: HeadingProps) {
  const Tag = TAGS[level];
  return (
    <Tag id={id} className={cx(styles.heading, styles[Tag])}>
      {children}
    </Tag>
  );
}

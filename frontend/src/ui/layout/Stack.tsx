// Layout helpers are the one place an inline style is allowed (FND-24), and only as a space-scale
// step passed in as a prop. Nothing here takes a raw size or colour.
import type { ReactNode } from "react";
import { cx } from "../cx";
import styles from "./layout.module.css";
import { spaceVar, type Space } from "./space";

interface StackProps {
  gap?: Space;
  as?: "div" | "ul" | "ol" | "section" | "nav" | "header" | "footer" | "form";
  /** Take the height left in a card or panel, so a Cluster with `bottom` inside can sit at its foot. */
  grow?: boolean;
  children: ReactNode;
  id?: string;
  "aria-label"?: string;
  "aria-labelledby"?: string;
}

/** Children one under another, with a gap from the spacing scale. */
export function Stack({ gap = "3", as: Tag = "div", grow = false, children, ...rest }: StackProps) {
  return (
    <Tag className={cx(styles.stack, grow && styles.grow)} style={{ gap: spaceVar(gap) }} {...rest}>
      {children}
    </Tag>
  );
}

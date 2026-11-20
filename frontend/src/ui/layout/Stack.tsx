// Layout helpers are the one place an inline style is allowed (FND-24), and only as a space-scale
// step passed in as a prop. Nothing here takes a raw size or colour.
import type { ReactNode } from "react";
import styles from "./layout.module.css";
import { spaceVar, type Space } from "./space";

interface StackProps {
  gap?: Space;
  as?: "div" | "ul" | "ol" | "section" | "nav" | "header" | "footer" | "form";
  children: ReactNode;
  id?: string;
  "aria-label"?: string;
  "aria-labelledby"?: string;
}

/** Children one under another, with a gap from the spacing scale. */
export function Stack({ gap = "3", as: Tag = "div", children, ...rest }: StackProps) {
  return (
    <Tag className={styles.stack} style={{ gap: spaceVar(gap) }} {...rest}>
      {children}
    </Tag>
  );
}

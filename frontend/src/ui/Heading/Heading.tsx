import type { ReactNode } from "react";
import { cx } from "../cx";
import styles from "./Heading.module.css";

interface HeadingProps {
  /** The real heading level, for the outline a screen reader reads. */
  level: 1 | 2 | 3 | 4;
  children: ReactNode;
  id?: string;
  /** A level-one title at the 26 px page-title size. The prototype uses it on Home only; every
   * other page title is 22 px. */
  large?: boolean;
  /** A heading at the 14 px label size whatever its level, for a panel title that the prototype
   * sets as a bold label while the outline still needs the level. */
  small?: boolean;
  /** The page-title look (22 px navy) at any level, for a title that is not the page's level-one
   * heading: the phase header's "Frame" above a form that has its own page title. */
  title?: boolean;
  /** The brand navy at the size of the level, for a heading that names a whole region (the
   * capability map's title: a step above its groups, in the colour of the phase title). */
  navy?: boolean;
}

const TAGS = { 1: "h1", 2: "h2", 3: "h3", 4: "h4" } as const;

export function Heading({
  level,
  children,
  id,
  large = false,
  small = false,
  title = false,
  navy = false,
}: HeadingProps) {
  const Tag = TAGS[level];
  return (
    <Tag
      id={id}
      className={cx(
        styles.heading,
        styles[Tag],
        title && styles.title,
        large && styles.large,
        small && styles.small,
        navy && styles.navy,
      )}
    >
      {children}
    </Tag>
  );
}

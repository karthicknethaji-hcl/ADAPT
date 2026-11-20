import { useId, type ReactNode } from "react";
import { cx } from "../cx";
import { Heading } from "../Heading/Heading";
import styles from "./Panel.module.css";

interface PanelProps {
  /** A visible heading. With one, the panel is a labelled region. */
  title?: string;
  titleLevel?: 2 | 3 | 4;
  tone?: "white" | "surface";
  children: ReactNode;
}

/** A bordered block that groups related content (Common Region). */
export function Panel({ title, titleLevel = 2, tone = "white", children }: PanelProps) {
  const headingId = useId();
  return (
    <section
      className={cx(styles.panel, tone === "surface" && styles.surface)}
      aria-labelledby={title ? headingId : undefined}
    >
      {title ? (
        <Heading level={titleLevel} id={headingId}>
          {title}
        </Heading>
      ) : null}
      {children}
    </section>
  );
}

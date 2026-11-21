import { useId, type ReactNode } from "react";
import { cx } from "../cx";
import { Heading } from "../Heading/Heading";
import styles from "./Panel.module.css";

interface PanelProps {
  /** A visible heading. With one, the panel is a labelled region. */
  title?: string;
  titleLevel?: 2 | 3 | 4;
  tone?: "white" | "surface";
  /** roomy is the 24 px padding the prototype gives its staged-progress panel; the default is 16. */
  size?: "default" | "roomy";
  /** Something at the right of the heading, such as a badge. Needs a title. */
  aside?: ReactNode;
  children: ReactNode;
}

/** A bordered block that groups related content (Common Region). */
export function Panel({
  title,
  titleLevel = 2,
  tone = "white",
  size = "default",
  aside,
  children,
}: PanelProps) {
  const headingId = useId();
  return (
    <section
      className={cx(
        styles.panel,
        tone === "surface" && styles.surface,
        size === "roomy" && styles.roomy,
      )}
      aria-labelledby={title ? headingId : undefined}
    >
      {title && aside ? (
        <div className={styles.head}>
          <Heading level={titleLevel} id={headingId}>
            {title}
          </Heading>
          {aside}
        </div>
      ) : title ? (
        <Heading level={titleLevel} id={headingId}>
          {title}
        </Heading>
      ) : null}
      {children}
    </section>
  );
}

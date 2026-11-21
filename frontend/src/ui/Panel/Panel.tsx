import { useId, type ReactNode } from "react";
import { cx } from "../cx";
import { Heading } from "../Heading/Heading";
import styles from "./Panel.module.css";

type PanelProps = {
  titleLevel?: 2 | 3 | 4;
  tone?: "white" | "surface";
  /** roomy is the 24 px padding the prototype gives its staged-progress panel; the default is 16. */
  size?: "default" | "roomy" | "form";
  children: ReactNode;
} & (
  | {
      /** A visible heading. With one, the panel is a labelled region. */
      title: string;
      /** Something at the right of the heading, such as a badge. It needs a title, so the type
       * refuses an aside without one rather than dropping it. */
      aside?: ReactNode;
    }
  | { title?: undefined; aside?: never }
);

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
        size === "form" && styles.form,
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

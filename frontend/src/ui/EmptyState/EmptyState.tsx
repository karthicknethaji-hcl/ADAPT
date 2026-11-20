import { useId, type ReactNode } from "react";
import { Heading } from "../Heading/Heading";
import { Icon, type IconName } from "../Icon/Icon";
import { Text } from "../Text/Text";
import styles from "./EmptyState.module.css";

interface EmptyStateProps {
  icon?: IconName;
  /** Say what belongs here. */
  title: string;
  /** One sentence on what it holds. */
  description: string;
  /** The one action that starts it. */
  action?: ReactNode;
  titleLevel?: 2 | 3;
}

export function EmptyState({ icon, title, description, action, titleLevel = 2 }: EmptyStateProps) {
  const headingId = useId();
  return (
    <section className={styles.empty} aria-labelledby={headingId}>
      {icon ? <Icon name={icon} size="lg" /> : null}
      <Heading level={titleLevel} id={headingId}>
        {title}
      </Heading>
      <Text tone="muted">{description}</Text>
      {action}
    </section>
  );
}

import type { ReactNode } from "react";
import { Heading } from "../Heading/Heading";
import { Text } from "../Text/Text";
import styles from "./PageHeader.module.css";

interface PageHeaderProps {
  title: string;
  description?: string;
  /** Badges and chips that sit beside the title. */
  badges?: ReactNode;
  /** The one primary action of the screen, and any others. */
  actions?: ReactNode;
}

export function PageHeader({ title, description, badges, actions }: PageHeaderProps) {
  return (
    <header className={styles.header}>
      <div className={styles.text}>
        <div className={styles.title}>
          <Heading level={1}>{title}</Heading>
          {badges}
        </div>
        {description ? <Text tone="muted">{description}</Text> : null}
      </div>
      {actions ? <div className={styles.actions}>{actions}</div> : null}
    </header>
  );
}

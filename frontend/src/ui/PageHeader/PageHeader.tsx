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
  /** The 26 px title of Home. Every other screen keeps the 22 px default. */
  large?: boolean;
}

export function PageHeader({ title, description, badges, actions, large }: PageHeaderProps) {
  return (
    <header className={styles.header}>
      <div className={styles.text}>
        <div className={styles.title}>
          <Heading level={1} large={large}>
            {title}
          </Heading>
          {badges}
        </div>
        {description ? <Text>{description}</Text> : null}
      </div>
      {actions ? <div className={styles.actions}>{actions}</div> : null}
    </header>
  );
}

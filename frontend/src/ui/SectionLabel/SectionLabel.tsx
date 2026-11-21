import type { ReactNode } from "react";
import { cx } from "../cx";
import styles from "./SectionLabel.module.css";

interface SectionLabelProps {
  children: ReactNode;
  /** The first label of a panel: no rule above it and no space above the rule's place. */
  first?: boolean;
}

/**
 * The heading of one section of the right-hand panel (Where It Sits, Status and Basis): 12 px bold
 * navy under a rule. It is a real third-level heading, so the panel has an outline.
 */
export function SectionLabel({ children, first = false }: SectionLabelProps) {
  return <h3 className={cx(styles.label, first && styles.first)}>{children}</h3>;
}

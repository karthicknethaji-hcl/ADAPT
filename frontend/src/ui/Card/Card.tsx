import type { ReactNode } from "react";
import { cx } from "../cx";
import styles from "./Card.module.css";

interface CardProps {
  as?: "article" | "div" | "li";
  /** A card that can be opened lifts a little when pointed at. */
  interactive?: boolean;
  children: ReactNode;
}

/** The base of every card. Variants (an initiative card, a question card) compose it. */
export function Card({ as: Tag = "article", interactive = false, children }: CardProps) {
  return <Tag className={cx(styles.card, interactive && styles.interactive)}>{children}</Tag>;
}

import type { ReactNode } from "react";
import { cx } from "../cx";
import styles from "./Card.module.css";

interface CardProps {
  as?: "article" | "div" | "li";
  /** A card that can be opened lifts a little when pointed at. */
  interactive?: boolean;
  /** roomy is the prototype's initiative card padding; the default is for a plain card. */
  size?: "default" | "roomy";
  /** editing is a card that holds a form in place of its content: a purple edge. */
  tone?: "default" | "editing";
  children: ReactNode;
}

/** The base of every card. Variants (an initiative card, a question card) compose it. */
export function Card({
  as: Tag = "article",
  interactive = false,
  size = "default",
  tone = "default",
  children,
}: CardProps) {
  return (
    <Tag
      className={cx(
        styles.card,
        interactive && styles.interactive,
        size === "roomy" && styles.roomy,
        tone === "editing" && styles.editing,
      )}
    >
      {children}
    </Tag>
  );
}
